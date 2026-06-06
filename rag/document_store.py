"""
RAG Document Store — ChromaDB Vector Database
───────────────────────────────────────────────
Manages document ingestion, embedding, and semantic retrieval
using ChromaDB as the vector database backend.

If ChromaDB is not installed, falls back to a lightweight TF-IDF
keyword matcher that still provides meaningful context injection.
"""

import os
import re
import logging
import math
from typing import Any
from collections import defaultdict

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# CHROMADB IMPORT WITH GRACEFUL FALLBACK
# ─────────────────────────────────────────────────────────────────

try:
    import chromadb
    from chromadb.config import Settings
    _CHROMA_AVAILABLE = True
    logger.info("[RAG] ChromaDB loaded successfully.")
except ImportError:
    _CHROMA_AVAILABLE = False
    logger.warning("[RAG] ChromaDB not installed. Using TF-IDF fallback. "
                   "Run: pip install chromadb  for full vector search.")


# ─────────────────────────────────────────────────────────────────
# TF-IDF FALLBACK RETRIEVER
# ─────────────────────────────────────────────────────────────────

class TFIDFRetriever:
    """Lightweight TF-IDF keyword retriever — no dependencies required."""

    def __init__(self):
        self.docs: list[dict] = []
        self.idf: dict[str, float] = {}
        self._built = False

    def add_documents(self, documents: list[dict]):
        """Add documents as list of {id, content, metadata} dicts."""
        self.docs.extend(documents)
        self._build_idf()

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())

    def _build_idf(self):
        N   = len(self.docs)
        df  = defaultdict(int)
        for doc in self.docs:
            tokens = set(self._tokenize(doc["content"]))
            for t in tokens:
                df[t] += 1
        self.idf = {t: math.log((N + 1) / (v + 1)) + 1.0 for t, v in df.items()}
        self._built = True

    def _tf_idf_score(self, query_tokens: list[str], doc_text: str) -> float:
        doc_tokens  = self._tokenize(doc_text)
        total       = len(doc_tokens) or 1
        freq        = defaultdict(int)
        for t in doc_tokens:
            freq[t] += 1
        return sum((freq[t] / total) * self.idf.get(t, 0.0) for t in query_tokens)

    def query(self, query_text: str, n_results: int = 3) -> list[dict]:
        if not self._built or not self.docs:
            return []
        tokens  = self._tokenize(query_text)
        scored  = [(doc, self._tf_idf_score(tokens, doc["content"])) for doc in self.docs]
        scored.sort(key=lambda x: x[1], reverse=True)
        results = []
        for doc, score in scored[:n_results]:
            results.append({
                "id":       doc["id"],
                "content":  doc["content"][:500],  # first 500 chars as snippet
                "metadata": doc.get("metadata", {}),
                "score":    score,
            })
        return results


# ─────────────────────────────────────────────────────────────────
# CHROMADB DOCUMENT STORE
# ─────────────────────────────────────────────────────────────────

class RAGDocumentStore:
    """
    Manages the policy knowledge base using ChromaDB (or TF-IDF fallback).

    Usage
    -----
    store = RAGDocumentStore(persist_dir="./data/chroma_db")
    store.ingest_documents(chunks)
    results = store.search("vaccination ICU overflow", n=5)
    """
    COLLECTION_NAME = "policy_knowledge"

    def __init__(self, persist_dir: str = "./data/chroma_db"):
        self.persist_dir = persist_dir
        self._collection = None
        self._fallback   = TFIDFRetriever()
        self._use_chroma = _CHROMA_AVAILABLE

        if self._use_chroma:
            self._init_chroma()

    def _init_chroma(self):
        try:
            os.makedirs(self.persist_dir, exist_ok=True)
            client = chromadb.PersistentClient(path=self.persist_dir)
            self._collection = client.get_or_create_collection(
                name=self.COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(f"[RAG] ChromaDB collection '{self.COLLECTION_NAME}' ready. "
                        f"Docs: {self._collection.count()}")
        except Exception as e:
            logger.warning(f"[RAG] ChromaDB init failed: {e}. Falling back to TF-IDF.")
            self._use_chroma = False

    def ingest_documents(self, chunks: list[dict]) -> int:
        """
        Ingest document chunks into the vector store.

        Parameters
        ----------
        chunks : list of {"id": str, "content": str, "metadata": dict}

        Returns
        -------
        int — number of chunks ingested
        """
        if not chunks:
            return 0

        # Always populate TF-IDF fallback
        self._fallback.add_documents(chunks)

        if self._use_chroma and self._collection is not None:
            try:
                # Skip chunks already in collection
                existing_ids = set(self._collection.get()["ids"])
                new_chunks   = [c for c in chunks if c["id"] not in existing_ids]
                if new_chunks:
                    self._collection.add(
                        ids       = [c["id"] for c in new_chunks],
                        documents = [c["content"] for c in new_chunks],
                        metadatas = [c.get("metadata", {}) for c in new_chunks],
                    )
                    logger.info(f"[RAG] Ingested {len(new_chunks)} new chunks into ChromaDB.")
                return len(new_chunks)
            except Exception as e:
                logger.warning(f"[RAG] ChromaDB ingest failed: {e}")
        return len(chunks)

    def search(self, query: str, n_results: int = 3) -> list[dict]:
        """
        Semantic search over the knowledge base.

        Returns list of {"id", "content", "metadata", "score"} dicts.
        """
        if self._use_chroma and self._collection is not None:
            try:
                count = self._collection.count()
                if count == 0:
                    return []
                results = self._collection.query(
                    query_texts=[query],
                    n_results=min(n_results, count),
                )
                out = []
                ids       = results["ids"][0]
                docs      = results["documents"][0]
                metadatas = results["metadatas"][0]
                distances = results["distances"][0]
                for i, doc_id in enumerate(ids):
                    out.append({
                        "id":       doc_id,
                        "content":  docs[i][:500],
                        "metadata": metadatas[i],
                        "score":    1.0 - distances[i],   # cosine similarity
                    })
                return out
            except Exception as e:
                logger.warning(f"[RAG] ChromaDB query failed: {e}. Falling back to TF-IDF.")

        # TF-IDF fallback
        return self._fallback.query(query, n_results=n_results)

    def count(self) -> int:
        """Return the number of stored chunks."""
        if self._use_chroma and self._collection is not None:
            try:
                return self._collection.count()
            except Exception:
                pass
        return len(self._fallback.docs)

    @property
    def backend(self) -> str:
        return "ChromaDB" if (self._use_chroma and self._collection is not None) else "TF-IDF"
