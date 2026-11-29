"""Retriever Interface and Haystack BM25 Implementation.

Provides an abstract BaseRetriever interface (for future vector/hybrid upgrades)
and a robust Haystack 2.x BM25Retriever implementation with:
- Symmetrical text normalization
- Query-time stopword filtering for high-precision retrieval
- Strict language filtering with automatic cross-lingual fallback
- Intent-driven chunk force-inclusion
- Configurable minimum retrieval score threshold
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Any

from haystack import Document
from haystack.document_stores.in_memory import InMemoryDocumentStore
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever

from app.chunker import Chunk, load_and_chunk_all
from app.normalization import normalize_text

@dataclass
class SearchResult:
    chunk_id: str
    title: str
    content: str
    score: float
    lang: str
    topic: str
    section_id: str
    source_file: str

@dataclass
class RetrievalOutput:
    results: List[SearchResult]
    has_sufficient_context: bool
    queried_lang: str
    fallback_used: bool
    intent_section: Optional[str] = None

class BaseRetriever(ABC):
    """Abstract base class for all retrieval engines."""

    @abstractmethod
    def search(
        self,
        query: str,
        lang: str = "en",
        top_k: int = 5,
        intent_section: Optional[str] = None
    ) -> RetrievalOutput:
        """Search the knowledge base for relevant chunks."""
        pass

    @abstractmethod
    def get_index_size(self) -> int:
        """Return the number of indexed chunks."""
        pass

class HaystackBM25Retriever(BaseRetriever):
    """In-memory BM25 retriever powered by Haystack 2.x."""

    def __init__(
        self,
        data_dir: Path,
        min_score: float = 0.35,
        top_k: int = 5
    ):
        self.data_dir = data_dir
        self.min_score = min_score
        self.top_k = top_k
        self.document_store = InMemoryDocumentStore()
        self.chunks_by_id: Dict[str, Chunk] = {}
        self.chunks_by_section_and_lang: Dict[tuple, List[Chunk]] = {}
        self._build_index()
        self.retriever = InMemoryBM25Retriever(
            document_store=self.document_store,
            top_k=self.top_k
        )

    def _build_index(self):
        """Chunk all markdown files and index into InMemoryDocumentStore."""
        chunks = load_and_chunk_all(self.data_dir)
        documents = []

        for chunk in chunks:
            self.chunks_by_id[chunk.id] = chunk
            key = (chunk.section_id, chunk.lang)
            if key not in self.chunks_by_section_and_lang:
                self.chunks_by_section_and_lang[key] = []
            self.chunks_by_section_and_lang[key].append(chunk)

            # Store Document where content is the normalized searchable text
            meta = {
                "chunk_id": chunk.id,
                "title": chunk.title,
                "lang": chunk.lang,
                "topic": chunk.topic,
                "section_id": chunk.section_id,
                "source_file": chunk.source_file,
                "display_content": chunk.content
            }
            doc = Document(
                id=chunk.id,
                content=chunk.searchable_text,
                meta=meta
            )
            documents.append(doc)

        self.document_store.write_documents(documents)

    def get_index_size(self) -> int:
        return len(self.chunks_by_id)

    def search(
        self,
        query: str,
        lang: str = "en",
        top_k: Optional[int] = None,
        intent_section: Optional[str] = None
    ) -> RetrievalOutput:
        k = top_k or self.top_k
        # Use query normalization with stopword filtering for high search precision
        norm_query = normalize_text(query, lang=lang, filter_stopwords=True)
        fallback_used = False

        # 1. Primary search: filtered by detected language
        filters = {"field": "meta.lang", "operator": "==", "value": lang}
        res = self.retriever.run(query=norm_query, top_k=k, filters=filters)
        raw_docs = res.get("documents", [])

        # Check if score meets minimum threshold
        top_score = max((d.score or 0.0 for d in raw_docs), default=0.0)

        # 2. Cross-language fallback if no matches or score is below threshold
        if (not raw_docs or top_score < self.min_score) and not intent_section:
            fallback_res = self.retriever.run(query=norm_query, top_k=k)
            fallback_docs = fallback_res.get("documents", [])
            fallback_top_score = max((d.score or 0.0 for d in fallback_docs), default=0.0)
            if fallback_top_score > top_score:
                raw_docs = fallback_docs
                top_score = fallback_top_score
                fallback_used = True

        results: List[SearchResult] = []
        seen_ids = set()

        # 3. If intent router matched a section, force-include matching chunks for this lang
        if intent_section:
            intent_chunks = self.chunks_by_section_and_lang.get((intent_section, lang), [])
            if not intent_chunks:
                # Try english if specific language chunks not found
                intent_chunks = self.chunks_by_section_and_lang.get((intent_section, "en"), [])
            for c in intent_chunks:
                if c.id not in seen_ids:
                    seen_ids.add(c.id)
                    results.append(SearchResult(
                        chunk_id=c.id,
                        title=c.title,
                        content=c.content,
                        score=max(top_score, 1.0),
                        lang=c.lang,
                        topic=c.topic,
                        section_id=c.section_id,
                        source_file=c.source_file
                    ))

        # 4. Add retrieved BM25 documents
        for doc in raw_docs:
            chunk_id = doc.meta.get("chunk_id", doc.id)
            if chunk_id in seen_ids:
                continue
            seen_ids.add(chunk_id)
            results.append(SearchResult(
                chunk_id=chunk_id,
                title=doc.meta.get("title", ""),
                content=doc.meta.get("display_content", doc.content),
                score=doc.score or 0.0,
                lang=doc.meta.get("lang", lang),
                topic=doc.meta.get("topic", ""),
                section_id=doc.meta.get("section_id", ""),
                source_file=doc.meta.get("source_file", "")
            ))

        # Limit to top k
        results = results[:k]
        top_final_score = max((r.score for r in results), default=0.0)
        has_context = bool(results and (top_final_score >= self.min_score or intent_section is not None))

        return RetrievalOutput(
            results=results,
            has_sufficient_context=has_context,
            queried_lang=lang,
            fallback_used=fallback_used,
            intent_section=intent_section
        )
