"""
Section-aware chunking for insurance policy PDFs.

Extracts text via PyMuPDF, splits into semantically meaningful chunks
preserving section structure, and generates metadata (clause_id,
section_title, page_number) for each chunk.
"""

import re
import logging
from dataclasses import dataclass

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

# Page boundary marker injected between pages during extraction
PAGE_MARKER_RE = re.compile(r"<<PAGE:(\d+)>>")

# Repeated header/footer on every page of the sample policy
HEADER_FOOTER_RE = re.compile(
    r"Health On\s*[–—-]\s*Policy Wordings\s*\n"
    r".*?Apollo Munich.*?\n"
    r".*?UIN:.*?\n"
    r".*?Page\s*\|\s*\d+\s*\n",
    re.DOTALL,
)

# Major section headers like "Section I. Inpatient Benefits"
SECTION_HEADER_RE = re.compile(
    r"^(Section\s+[IVX]+[\s.]+.*?)$", re.MULTILINE
)

# Annexure header
ANNEXURE_RE = re.compile(r"^(Annexure\s+.+?)$", re.MULTILINE)

MIN_CHUNK_CHARS = 200
MAX_CHUNK_CHARS = 1200
OVERLAP_CHARS = 150


@dataclass
class PolicyChunk:
    """A single chunk of policy text with metadata."""

    chunk_id: str
    text: str
    section_title: str
    page_number: int
    page_number_end: int | None = None


def chunk_policy(pdf_path: str) -> list[PolicyChunk]:
    """Main entry point: extract and chunk a policy PDF.

    Returns a list of PolicyChunk objects with clause_id, section_title,
    and page_number metadata suitable for vector DB indexing.
    """
    marked_text = extract_pages_with_markers(pdf_path)
    raw_sections = _split_into_sections(marked_text)
    chunks: list[PolicyChunk] = []

    for section in raw_sections:
        section_id = section["section_id"]
        section_title = section["section_title"]
        section_text = section["text"]

        # Split section into subsection-level pieces
        sub_pieces = _split_section_into_subsections(section_text, section_id)

        for piece in sub_pieces:
            piece_id = piece["sub_id"]
            piece_text = piece["text"]

            # Enforce size bounds
            if len(piece_text) > MAX_CHUNK_CHARS:
                split_texts = _split_by_size(piece_text, MAX_CHUNK_CHARS, OVERLAP_CHARS)
                for part_idx, part_text in enumerate(split_texts):
                    cid = f"{piece_id}_p{part_idx}" if len(split_texts) > 1 else piece_id
                    chunks.append(_make_chunk(cid, part_text, section_title, marked_text))
            else:
                chunks.append(_make_chunk(piece_id, piece_text, section_title, marked_text))

    # Merge undersized chunks with their next sibling
    chunks = _merge_small_chunks(chunks)
    return chunks


def extract_pages_with_markers(pdf_path: str) -> str:
    """Extract text from all PDF pages, inserting page boundary markers."""
    doc = fitz.open(pdf_path)
    parts: list[str] = []
    for page_num in range(doc.page_count):
        parts.append(f"<<PAGE:{page_num + 1}>>")
        page_text = doc.load_page(page_num).get_text()
        # Strip the repeated header/footer that appears on every page
        page_text = HEADER_FOOTER_RE.sub("", page_text)
        parts.append(page_text)
    doc.close()
    return "\n".join(parts)


# ------------------------------------------------------------------
# Section splitting
# ------------------------------------------------------------------

def _split_into_sections(full_text: str) -> list[dict]:
    """Split full text at major Section / Annexure boundaries."""
    # Build a combined pattern that catches both Section and Annexure headers
    combined_re = re.compile(
        r"^((?:Section\s+[IVX]+[\s.]+.*?)|(?:Annexure\s+.*?))$",
        re.MULTILINE,
    )

    parts = combined_re.split(full_text)
    sections: list[dict] = []

    # parts[0] is text before the first section header (preamble)
    if parts[0].strip():
        sections.append({
            "section_id": "PREAMBLE",
            "section_title": "Preamble",
            "text": parts[0].strip(),
        })

    # After split, parts alternate: [header, body, header, body, ...]
    for i in range(1, len(parts) - 1, 2):
        header = parts[i].strip()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        sid = _section_id_from_header(header)
        sections.append({
            "section_id": sid,
            "section_title": header,
            "text": (header + "\n" + body).strip(),
        })

    return sections


def _section_id_from_header(header: str) -> str:
    """Derive a short ID from a section header string.

    'Section I. Inpatient Benefits' -> 'SEC_I'
    'Annexure I' -> 'ANNEX_I'
    """
    header_clean = header.strip().rstrip(".")

    annex_match = re.match(r"Annexure\s+(\S+)", header_clean)
    if annex_match:
        return f"ANNEX_{annex_match.group(1)}"

    sec_match = re.match(r"Section\s+([IVX]+)", header_clean)
    if sec_match:
        return f"SEC_{sec_match.group(1)}"

    return "SEC_UNKNOWN"


# ------------------------------------------------------------------
# Subsection splitting
# ------------------------------------------------------------------

def _split_section_into_subsections(section_text: str, section_id: str) -> list[dict]:
    """Split a section into subsection chunks using lettered/numbered patterns."""
    # Try lettered subsections first: "a. Something", "b. Something"
    lettered_re = re.compile(r"^([a-z]\.\s+)", re.MULTILINE)
    pieces = _split_by_pattern(section_text, lettered_re, section_id)
    if len(pieces) > 1:
        return pieces

    # Try numbered items: "1. Something", "2. Something"  (with digit + period + space)
    numbered_re = re.compile(r"^(\d{1,3}\.\s+)", re.MULTILINE)
    pieces = _split_by_pattern(section_text, numbered_re, section_id)
    if len(pieces) > 1:
        return pieces

    # No subsection structure found — return whole section as one chunk
    return [{"sub_id": f"{section_id}_0", "text": section_text}]


def _split_by_pattern(text: str, pattern: re.Pattern, section_id: str) -> list[dict]:
    """Split text at regex pattern boundaries and assign sub-IDs."""
    split_positions: list[int] = []
    labels: list[str] = []

    for match in pattern.finditer(text):
        split_positions.append(match.start())
        # Use the matched prefix (e.g. "a." or "3.") as part of the sub-ID
        label = match.group(1).strip().rstrip(".")
        labels.append(label)

    if not split_positions:
        return [{"sub_id": f"{section_id}_0", "text": text}]

    pieces: list[dict] = []

    # Text before the first match
    preamble = text[: split_positions[0]].strip()
    if preamble:
        pieces.append({"sub_id": f"{section_id}_pre", "text": preamble})

    # Track label occurrences to deduplicate IDs when the same letter/number
    # appears multiple times (e.g. two-column layouts with parallel lettered lists)
    label_counts: dict[str, int] = {}

    # Each subsection
    for i, pos in enumerate(split_positions):
        end = split_positions[i + 1] if i + 1 < len(split_positions) else len(text)
        chunk_text = text[pos:end].strip()
        label = labels[i]
        label_counts[label] = label_counts.get(label, 0) + 1
        # Append occurrence number if this label has been seen before
        if label_counts[label] > 1:
            sub_id = f"{section_id}_{label}_v{label_counts[label]}"
        else:
            sub_id = f"{section_id}_{label}"
        pieces.append({"sub_id": sub_id, "text": chunk_text})

    return pieces


# ------------------------------------------------------------------
# Size enforcement
# ------------------------------------------------------------------

def _split_by_size(text: str, max_chars: int, overlap: int) -> list[str]:
    """Split text into windows of up to max_chars, breaking at sentence or line boundaries."""
    # Split at sentence endings, double newlines, or single newlines
    # (single newline fallback handles dense list-style content like Annexure tables)
    sentences = re.split(r"(?<=[.?!])\s+|\n+", text)
    sentences = [s.strip() for s in sentences if s.strip()]
    parts: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        if current_len + len(sentence) > max_chars and current:
            parts.append(" ".join(current))
            # Keep overlap by retaining trailing sentences
            overlap_text = " ".join(current)
            overlap_sentences: list[str] = []
            overlap_len = 0
            for s in reversed(current):
                if overlap_len + len(s) > overlap:
                    break
                overlap_sentences.insert(0, s)
                overlap_len += len(s) + 1
            current = overlap_sentences
            current_len = sum(len(s) for s in current) + len(current)

        current.append(sentence)
        current_len += len(sentence) + 1

    if current:
        parts.append(" ".join(current))

    return parts if parts else [text]


def _merge_small_chunks(chunks: list[PolicyChunk]) -> list[PolicyChunk]:
    """Merge chunks smaller than MIN_CHUNK_CHARS with the next chunk."""
    if not chunks:
        return chunks

    merged: list[PolicyChunk] = []
    carry: PolicyChunk | None = None

    for chunk in chunks:
        if carry is not None:
            # Merge carry into this chunk
            merged_chunk = PolicyChunk(
                chunk_id=carry.chunk_id,
                text=carry.text + "\n\n" + chunk.text,
                section_title=carry.section_title,
                page_number=carry.page_number,
                page_number_end=chunk.page_number_end or chunk.page_number,
            )
            if len(merged_chunk.text) <= MAX_CHUNK_CHARS * 1.5:
                merged.append(merged_chunk)
                carry = None
            else:
                # Carry was too small but merging makes it too big — keep both
                merged.append(carry)
                merged.append(chunk)
                carry = None
        elif len(chunk.text) < MIN_CHUNK_CHARS:
            carry = chunk
        else:
            merged.append(chunk)

    # If the last chunk was undersized, append it anyway
    if carry is not None:
        if merged:
            last = merged[-1]
            merged[-1] = PolicyChunk(
                chunk_id=last.chunk_id,
                text=last.text + "\n\n" + carry.text,
                section_title=last.section_title,
                page_number=last.page_number,
                page_number_end=carry.page_number_end or carry.page_number,
            )
        else:
            merged.append(carry)

    return merged


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _make_chunk(
    chunk_id: str,
    text: str,
    section_title: str,
    full_marked_text: str,
) -> PolicyChunk:
    """Create a PolicyChunk, resolving page_number from page markers in the text."""
    # Find position of this chunk's text in the full marked text
    # to determine which page it falls on
    clean_text = PAGE_MARKER_RE.sub("", text).strip()
    page_number = _find_page_for_text(text, full_marked_text)

    return PolicyChunk(
        chunk_id=chunk_id,
        text=clean_text,
        section_title=section_title,
        page_number=page_number,
    )


def _find_page_for_text(chunk_text: str, full_marked_text: str) -> int:
    """Find the page number for a chunk by locating it in the page-marked text."""
    # Extract a search snippet from the chunk (first 80 non-marker chars).
    # Try progressively shorter snippets if the full one isn't found
    # (size-split chunks may have slightly altered whitespace).
    clean_snippet = PAGE_MARKER_RE.sub("", chunk_text).strip()
    for length in (80, 50, 30):
        snippet = clean_snippet[:length]
        if not snippet:
            return 1
        pos = full_marked_text.find(snippet)
        if pos != -1:
            preceding_text = full_marked_text[:pos]
            markers = list(PAGE_MARKER_RE.finditer(preceding_text))
            if markers:
                return int(markers[-1].group(1))
            return 1
    return 1
