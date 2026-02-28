"""
Reusable PDF extraction tool for CrewAI agents.

Usage with a CrewAI agent::

    from crewaiapp.tools.pdf_reader import PDFReaderTool

    # Text extraction (default)
    pdf_tool = PDFReaderTool()

    # Table-aware extraction (text + tables as JSON blocks)
    pdf_tool = PDFReaderTool(extraction_mode="tables", max_pages=50)

    # OCR for scanned documents (falls back to text if tesseract missing)
    pdf_tool = PDFReaderTool(extraction_mode="ocr")

    # Attach to an agent
    @agent
    def my_agent(self) -> Agent:
        return Agent(
            config=self.agents_config['my_agent'],
            tools=[pdf_tool],
            verbose=True,
        )
"""

import json
import logging
import os
from typing import Optional, Type

import fitz  # PyMuPDF
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class PDFReaderToolInput(BaseModel):
    """Input schema for PDFReaderTool."""

    file_path: str = Field(..., description="Absolute or relative path to the PDF file to extract content from.")


class PDFReaderTool(BaseTool):
    """Extracts text, tables, or OCR content from PDF files.

    Supports three extraction modes configured at instantiation time:
    - "text":   Full text via PyMuPDF (fast, default)
    - "tables": Text + tables as JSON blocks via pdfplumber
    - "ocr":    OCR via pytesseract + pdf2image (falls back to text if unavailable)
    """

    name: str = "pdf_reader"
    description: str = (
        "Reads a PDF file and returns its extracted content as text. "
        "Supports full-text extraction, table-aware extraction, and OCR for scanned documents."
    )
    args_schema: Type[BaseModel] = PDFReaderToolInput

    extraction_mode: str = Field(
        default="text",
        description="Extraction mode: 'text', 'tables', or 'ocr'.",
    )
    max_pages: Optional[int] = Field(
        default=None,
        description="Maximum number of pages to process. None means all pages.",
    )
    include_metadata: bool = Field(
        default=True,
        description="Whether to prepend document metadata to the output.",
    )

    def _run(self, file_path: str) -> str:
        if not os.path.isfile(file_path):
            return f"[ERROR] File not found: {file_path}"

        mode = self.extraction_mode

        # OCR requires optional dependencies — fall back to text if unavailable
        if mode == "ocr":
            try:
                import pdf2image  # noqa: F401
                import pytesseract  # noqa: F401
            except ImportError:
                logger.warning(
                    "pytesseract or pdf2image not installed. Falling back to text mode."
                )
                mode = "text"

        try:
            parts: list[str] = []

            if self.include_metadata:
                meta = self._extract_metadata(file_path)
                if meta:
                    parts.append(meta)

            if mode == "text":
                parts.append(self._extract_text(file_path))
            elif mode == "tables":
                parts.append(self._extract_tables(file_path))
            elif mode == "ocr":
                parts.append(self._extract_ocr(file_path))
            else:
                return f"[ERROR] Unknown extraction_mode: '{self.extraction_mode}'. Use 'text', 'tables', or 'ocr'."

            return "\n\n".join(parts)

        except Exception as e:
            return f"[ERROR] Failed to process PDF '{file_path}': {e}"

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def _extract_metadata(self, file_path: str) -> str:
        """Return a formatted metadata header using PyMuPDF."""
        doc = fitz.open(file_path)
        meta = doc.metadata or {}
        page_count = doc.page_count
        doc.close()

        lines = [
            "--- Document Metadata ---",
            f"Title:         {meta.get('title') or 'N/A'}",
            f"Author:        {meta.get('author') or 'N/A'}",
            f"Page Count:    {page_count}",
            f"Creation Date: {meta.get('creationDate') or 'N/A'}",
            "-------------------------",
        ]
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Text mode (PyMuPDF)
    # ------------------------------------------------------------------

    def _extract_text(self, file_path: str) -> str:
        doc = fitz.open(file_path)
        pages_to_read = self._page_range(doc.page_count)
        text_parts: list[str] = []

        for page_num in pages_to_read:
            page = doc.load_page(page_num)
            text_parts.append(page.get_text())

        doc.close()
        return "\n".join(text_parts)

    # ------------------------------------------------------------------
    # Table mode (pdfplumber)
    # ------------------------------------------------------------------

    def _extract_tables(self, file_path: str) -> str:
        import pdfplumber

        pdf = pdfplumber.open(file_path)
        pages_to_read = self._page_range(len(pdf.pages))
        parts: list[str] = []

        for page_num in pages_to_read:
            page = pdf.pages[page_num]

            # Extract regular text
            page_text = page.extract_text()
            if page_text:
                parts.append(page_text)

            # Extract tables and serialize as delimited JSON blocks
            tables = page.extract_tables()
            for table in tables:
                # Each table is a list of rows; each row is a list of cell strings
                parts.append("[TABLE_START]")
                parts.append(json.dumps(table, indent=2))
                parts.append("[TABLE_END]")

        pdf.close()
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # OCR mode (pytesseract + pdf2image)
    # ------------------------------------------------------------------

    def _extract_ocr(self, file_path: str) -> str:
        from pdf2image import convert_from_path
        import pytesseract

        max_pg = self.max_pages  # pdf2image accepts its own page limits
        # last_page is 1-indexed and inclusive in pdf2image
        kwargs: dict = {}
        if max_pg is not None:
            kwargs["last_page"] = max_pg

        images = convert_from_path(file_path, **kwargs)
        text_parts: list[str] = []

        for image in images:
            text_parts.append(pytesseract.image_to_string(image))

        return "\n".join(text_parts)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _page_range(self, total_pages: int) -> range:
        """Return a 0-indexed range of pages to process, respecting max_pages."""
        if self.max_pages is not None:
            return range(min(self.max_pages, total_pages))
        return range(total_pages)
