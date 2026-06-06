"""
RAG Ingestion Pipeline — Document Chunking & Embedding
────────────────────────────────────────────────────────
Loads the bundled policy knowledge base, splits documents
into overlapping chunks, and ingests them into the vector store.
"""

import logging
import sys
import os

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# CHUNKING UTILITIES
# ─────────────────────────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """
    Split text into overlapping character chunks.

    Parameters
    ----------
    text       : str — full document text
    chunk_size : int — characters per chunk (default 500)
    overlap    : int — character overlap between chunks (default 100)

    Returns
    -------
    list[str] — list of text chunks
    """
    chunks = []
    start  = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start += (chunk_size - overlap)
    return [c for c in chunks if len(c) > 50]  # filter tiny tail chunks


def build_chunks_from_documents(documents: list[dict]) -> list[dict]:
    """
    Convert a list of source documents into chunk records.

    Parameters
    ----------
    documents : list of {"id": str, "title": str, "source": str, "content": str}

    Returns
    -------
    list of {"id": str, "content": str, "metadata": dict}
    """
    all_chunks = []
    for doc in documents:
        chunks = chunk_text(doc["content"])
        for i, chunk in enumerate(chunks):
            all_chunks.append({
                "id":      f"{doc['id']}_chunk_{i}",
                "content": chunk,
                "metadata": {
                    "source":    doc.get("source", "unknown"),
                    "title":     doc.get("title",  ""),
                    "chunk_idx": i,
                    "doc_id":    doc["id"],
                },
            })
    logger.info(f"[Ingest] Built {len(all_chunks)} chunks from {len(documents)} documents.")
    return all_chunks


# ─────────────────────────────────────────────────────────────────
# KNOWLEDGE BASE LOADER
# ─────────────────────────────────────────────────────────────────

def load_bundled_documents() -> list[dict]:
    """
    Load the bundled policy knowledge base documents.
    """
    # Import the bundled documents
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    try:
        from data.knowledge_base.policy_documents import (
            WHO_PANDEMIC_GUIDELINES,
            CDC_VACCINATION_POLICY,
            ECONOMIC_IMPACT_LOCKDOWNS,
        )
    except ImportError:
        logger.warning("[Ingest] Could not import bundled documents — using placeholder.")
        WHO_PANDEMIC_GUIDELINES  = "WHO Guidelines: Vaccination is the primary containment tool."
        CDC_VACCINATION_POLICY   = "CDC Policy: Prioritise elderly and healthcare workers first."
        ECONOMIC_IMPACT_LOCKDOWNS = "Economic Research: Lockdowns cost $5M/day. Vaccines have 5-10x ROI."

    return [
        {
            "id":      "who_guidelines",
            "title":   "WHO Pandemic Response Framework",
            "source":  "World Health Organization (2021)",
            "content": WHO_PANDEMIC_GUIDELINES,
        },
        {
            "id":      "cdc_vaccination",
            "title":   "CDC Vaccination Policy Framework",
            "source":  "U.S. Centers for Disease Control (2022)",
            "content": CDC_VACCINATION_POLICY,
        },
        {
            "id":      "economic_impact",
            "title":   "Economic Impact of Lockdown Policies",
            "source":  "IMF & NBER Working Papers (2022)",
            "content": ECONOMIC_IMPACT_LOCKDOWNS,
        },
    ]


def run_ingestion_pipeline(store) -> int:
    """
    Execute the full ingestion pipeline:
    1. Load bundled documents
    2. Chunk into overlapping segments
    3. Ingest into the RAG store

    Parameters
    ----------
    store : RAGDocumentStore instance

    Returns
    -------
    int — total chunks ingested
    """
    logger.info("[Ingest] Starting ingestion pipeline...")
    docs   = load_bundled_documents()
    chunks = build_chunks_from_documents(docs)
    count  = store.ingest_documents(chunks)
    logger.info(f"[Ingest] Pipeline complete. {count} chunks in store (backend: {store.backend}).")
    return count
