"""
RAG Retriever — Semantic Search & Context Injection
─────────────────────────────────────────────────────
Exposes high-level semantic search and context injection utilities
used by agents to enrich their reasoning with retrieved policy documents.
"""

import logging
from typing import TYPE_CHECKING

from rag.document_store import RAGDocumentStore
from rag.ingestion import run_ingestion_pipeline

if TYPE_CHECKING:
    from memory.short_term import AgentState

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# SINGLETON RAG STORE (initialised once per session)
# ─────────────────────────────────────────────────────────────────

_rag_store: RAGDocumentStore | None = None


def get_rag_store(persist_dir: str = "./data/chroma_db") -> RAGDocumentStore:
    """
    Get or create the singleton RAG document store.
    Runs ingestion pipeline on first creation if store is empty.
    """
    global _rag_store
    if _rag_store is None:
        _rag_store = RAGDocumentStore(persist_dir=persist_dir)
        if _rag_store.count() == 0:
            logger.info("[RAG] Store is empty — running initial ingestion...")
            run_ingestion_pipeline(_rag_store)
    return _rag_store


# ─────────────────────────────────────────────────────────────────
# SEARCH & CONTEXT INJECTION
# ─────────────────────────────────────────────────────────────────

def search_documents(query: str, n_results: int = 3) -> list[dict]:
    """
    Perform semantic search over the knowledge base.

    Parameters
    ----------
    query     : str — natural language query
    n_results : int — number of top results to return

    Returns
    -------
    list of {"id", "content", "metadata", "score"} dicts
    """
    store = get_rag_store()
    results = store.search(query, n_results=n_results)
    logger.debug(f"[RAG] Query: '{query}' → {len(results)} results from {store.backend}")
    return results


def get_context_for_policy(policy: dict, metrics: dict) -> str:
    """
    Build a RAG context string relevant to the current policy and metrics.
    Used by agents to enrich their reasoning traces.

    Returns a formatted context string with citations.
    """
    # Build a targeted query from policy state
    query_parts = []
    if metrics.get("gridlock_days", 0) > 0:
        query_parts.append("ICU overflow triage mortality lockdown")
    if not policy.get("vaccination_campaign"):
        query_parts.append("vaccination herd immunity rollout rate")
    if not policy.get("mask_mandate"):
        query_parts.append("mask mandate transmission reduction")
    if policy.get("use_dynamic_lockdown"):
        query_parts.append("lockdown economic GDP cost")
    query_parts.append("pandemic policy cost-effective intervention")

    query = " ".join(query_parts[:3])

    results = search_documents(query, n_results=3)
    if not results:
        return ""

    context_lines = ["[RAG Policy Context — Retrieved Documents]"]
    for i, res in enumerate(results, 1):
        source  = res.get("metadata", {}).get("source", "Unknown")
        title   = res.get("metadata", {}).get("title",  "Document")
        snippet = res.get("content", "")[:200]
        score   = res.get("score", 0.0)
        context_lines.append(
            f"  [{i}] {title} ({source}) [relevance: {score:.2f}]\n"
            f"      → {snippet}..."
        )
    return "\n".join(context_lines)


def inject_rag_context(state: "AgentState") -> "AgentState":
    """
    Retrieve relevant policy documents and inject them into the state.
    Called by the Orchestrator before the Epidemiologist node runs.
    """
    try:
        context = get_context_for_policy(
            policy  = state["current_policy"],
            metrics = state["eval_metrics"],
        )
        state["rag_context"] = context
        if context:
            logger.info("[RAG] Context injected into AgentState.")
    except Exception as e:
        logger.warning(f"[RAG] Context injection failed: {e}")
        state["rag_context"] = ""
    return state
