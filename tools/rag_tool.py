"""
Lightweight, dependency-light RAG for the optional uploaded report
(quarterly report, market research doc, etc).

Uses TF-IDF cosine similarity for retrieval so it runs fully offline
with no external embeddings API and no model download. For production
use, swap `ReportIndex` for real embeddings (e.g. Voyage AI, which
Anthropic recommends pairing with Claude) plus a real vector store
(Chroma, pgvector, Pinecone...) -- the `search()` interface below is the
only thing agents/tools depend on, so the swap is contained to this file.
"""
from __future__ import annotations

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .base import Tool


def _read_text(path: str) -> str:
    if path.lower().endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return chunks


class ReportIndex:
    """A tiny in-memory TF-IDF vector index over one report's chunks."""

    def __init__(self, chunks: list[str]):
        self.chunks = chunks
        self._vectorizer = None
        self._matrix = None
        if chunks:
            self._vectorizer = TfidfVectorizer(stop_words="english")
            self._matrix = self._vectorizer.fit_transform(chunks)

    @classmethod
    def from_file(cls, path: str, chunk_size: int = 800, overlap: int = 120) -> "ReportIndex":
        text = _read_text(path)
        return cls(chunk_text(text, chunk_size, overlap))

    @property
    def is_empty(self) -> bool:
        return not self.chunks

    def search(self, query: str, k: int = 4) -> list[str]:
        if self.is_empty:
            return []
        query_vec = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self._matrix)[0]
        top_idx = scores.argsort()[::-1][:k]
        return [self.chunks[i] for i in top_idx if scores[i] > 0]


class ReportSearchTool(Tool):
    name = "search_report"
    description = (
        "Semantic search over the optional uploaded business report. "
        "Returns the most relevant excerpts for a query. Only useful if "
        "a report was uploaded for this run."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to look for in the report."}
        },
        "required": ["query"],
    }

    def __init__(self, index: ReportIndex, top_k: int = 4):
        self._index = index
        self._top_k = top_k
        self.history: list[str] = []

    def run(self, query: str) -> str:
        self.history.append(query)
        if self._index.is_empty:
            return "No report was uploaded for this run."
        hits = self._index.search(query, self._top_k)
        if not hits:
            return "No relevant excerpts found for that query."
        return "\n---\n".join(hits)
