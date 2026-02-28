"""
RAG retrieval tool for insurance policy clauses.

Provides a CrewAI BaseTool that agents call with a natural-language query
to retrieve the most relevant policy clauses from a ChromaDB collection.
Handles lazy ingestion (indexes on first use if collection is empty).

Usage with a CrewAI agent::

    from crewaiapp.tools.policy_retrieval import PolicyRetrievalTool

    policy_tool = PolicyRetrievalTool()
    # Or with custom config:
    policy_tool = PolicyRetrievalTool(
        pdf_path="./my_policy.pdf",
        persist_dir="./my_chroma_store",
        force_reindex=True,
    )

    @agent
    def insurance_policy_analyzer(self) -> Agent:
        return Agent(
            config=self.agents_config['insurance_policy_analyzer'],
            tools=[policy_tool],
            verbose=True,
        )
"""

import logging
import os
from typing import Optional, Type

import chromadb
from crewai.tools import BaseTool
from pydantic import BaseModel, Field, PrivateAttr

from crewaiapp.tools.policy_chunker import PolicyChunk, chunk_policy

logger = logging.getLogger(__name__)

DEFAULT_PDF_PATH = os.environ.get("POLICY_PDF_PATH", "./goldenYearsInsurance.pdf")
DEFAULT_PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_store")
COLLECTION_NAME = "insurance_policy_clauses"


class PolicyRetrievalToolInput(BaseModel):
    """Input schema for PolicyRetrievalTool."""

    query: str = Field(
        ...,
        description=(
            "Natural language query describing the insurance policy "
            "clause or coverage information to retrieve. Example: "
            "'What is covered under inpatient treatment?' or "
            "'exclusions for pre-existing conditions'"
        ),
    )
    n_results: int = Field(
        default=5,
        description="Number of relevant clauses to retrieve (1-10).",
    )


class PolicyRetrievalTool(BaseTool):
    """Retrieves relevant insurance policy clauses from a ChromaDB vector store.

    On first use, automatically chunks the policy PDF and indexes it.
    Subsequent calls (even across process restarts) use the persisted index.
    """

    name: str = "policy_clause_retriever"
    description: str = (
        "Searches the insurance policy document and returns the most "
        "relevant clauses for a given query. Each result includes the "
        "clause text, clause_id, section_title, and page_number. "
        "Use this to find specific coverage terms, exclusions, "
        "waiting periods, conditions, and definitions."
    )
    args_schema: Type[BaseModel] = PolicyRetrievalToolInput

    # Configuration fields
    pdf_path: str = Field(default=DEFAULT_PDF_PATH)
    persist_dir: str = Field(default=DEFAULT_PERSIST_DIR)
    force_reindex: bool = Field(default=False)

    # Private state — not serialized by Pydantic
    _collection: Optional[object] = PrivateAttr(default=None)
    _client: Optional[object] = PrivateAttr(default=None)

    def _run(self, query: str, n_results: int = 5) -> str:
        try:
            collection = self._ensure_collection()
        except Exception as e:
            return f"[ERROR] Failed to initialize policy index: {e}"

        n_results = max(1, min(n_results, 10))
        count = collection.count()
        if count == 0:
            return "[ERROR] Policy index is empty. No chunks were indexed."

        try:
            results = collection.query(
                query_texts=[query],
                n_results=min(n_results, count),
            )
        except Exception as e:
            return f"[ERROR] Query failed: {e}"

        if not results["ids"] or not results["ids"][0]:
            return "[NO RESULTS] No relevant policy clauses found for the query."

        formatted_parts: list[str] = []
        for i, doc_id in enumerate(results["ids"][0]):
            text = results["documents"][0][i]
            meta = results["metadatas"][0][i]
            distance = results["distances"][0][i] if results.get("distances") else None

            # Cosine distance: lower = more similar. Convert to a 0-1 relevance score.
            relevance = f"{1 - distance:.3f}" if distance is not None else "N/A"

            formatted_parts.append(
                f"--- Clause {i + 1} ---\n"
                f"clause_id: {meta.get('clause_id', doc_id)}\n"
                f"section_title: {meta.get('section_title', 'Unknown')}\n"
                f"page_number: {meta.get('page_number', 'N/A')}\n"
                f"relevance_score: {relevance}\n"
                f"\n{text}\n"
            )

        header = f"Retrieved {len(formatted_parts)} policy clauses for query: \"{query}\"\n\n"
        return header + "\n".join(formatted_parts)

    def _ensure_collection(self) -> chromadb.Collection:
        """Lazily initialize ChromaDB client and populate collection if empty."""
        if self._collection is not None and not self.force_reindex:
            return self._collection

        self._client = chromadb.PersistentClient(path=self.persist_dir)

        if self.force_reindex:
            # Drop and recreate for a clean reindex
            try:
                self._client.delete_collection(COLLECTION_NAME)
            except ValueError:
                pass  # Collection didn't exist

        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

        if self._collection.count() == 0:
            self._ingest()

        # Reset flag after first use so subsequent calls don't re-index
        self.force_reindex = False
        return self._collection

    def _ingest(self) -> None:
        """Chunk the policy PDF and add all chunks to ChromaDB."""
        if not os.path.isfile(self.pdf_path):
            raise FileNotFoundError(f"Policy PDF not found: {self.pdf_path}")

        logger.info("Indexing policy PDF: %s", self.pdf_path)
        chunks: list[PolicyChunk] = chunk_policy(self.pdf_path)

        if not chunks:
            logger.warning("No chunks produced from PDF: %s", self.pdf_path)
            return

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        for chunk in chunks:
            ids.append(chunk.chunk_id)
            documents.append(chunk.text)
            metadatas.append({
                "clause_id": chunk.chunk_id,
                "section_title": chunk.section_title,
                "page_number": chunk.page_number,
            })

        # ChromaDB has batch size limits; add in batches of 100
        batch_size = 100
        for i in range(0, len(ids), batch_size):
            self._collection.add(
                ids=ids[i : i + batch_size],
                documents=documents[i : i + batch_size],
                metadatas=metadatas[i : i + batch_size],
            )

        logger.info("Indexed %d chunks into ChromaDB collection '%s'", len(ids), COLLECTION_NAME)
