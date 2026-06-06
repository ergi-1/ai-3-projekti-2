"""
EpiSim-ABM FastMCP Simulation Server
──────────────────────────────────────
Exposes the ABM simulation engine to agents via the Model Context Protocol.

Primitives exposed:
  🔧 Tool:     run_simulation(...)          — 35-day spatial ABM run
  🔧 Tool:     search_documents(query)      — RAG semantic policy search
  📦 Resource: simulation://current_run     — Latest run telemetry
  📦 Resource: knowledge://documents        — Available knowledge base metadata
  📝 Prompt:   scenario_analysis_prompt     — Clinical epidemiologist system prompt
"""

import json
import logging
import sys
import os

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from mcp.server.fastmcp import FastMCP
from tools.simulation_engine import SimulationEngine
from rag.retriever import search_documents, get_rag_store

# ── Server initialisation ─────────────────────────────────────────
mcp = FastMCP("EpiSim Simulation Server")

# ── Session cache for Resource primitive ─────────────────────────
_LATEST_RUN: dict = {
    "peak_active_rate": 0,
    "total_deceased":   0,
    "attack_rate":      0,
    "gridlock_days":    0.0,
    "history":          [],
}


# ─────────────────────────────────────────────────────────────────
# RESOURCE PRIMITIVES
# ─────────────────────────────────────────────────────────────────

@mcp.resource("simulation://current_run")
def get_current_run() -> str:
    """
    Returns the telemetry history and epidemiological summary
    metrics of the most recently executed simulation run.
    """
    return json.dumps(_LATEST_RUN, indent=2)


@mcp.resource("knowledge://documents")
def get_knowledge_metadata() -> str:
    """
    Returns metadata for all documents available in the
    policy knowledge base RAG store.
    """
    store = get_rag_store()
    return json.dumps({
        "backend":       store.backend,
        "total_chunks":  store.count(),
        "sources": [
            "WHO Pandemic Response Framework (WHO, 2021)",
            "CDC Vaccination Policy Framework (CDC, 2022)",
            "Economic Impact of Lockdown Policies (IMF/NBER, 2022)",
        ],
    }, indent=2)


# ─────────────────────────────────────────────────────────────────
# PROMPT PRIMITIVE
# ─────────────────────────────────────────────────────────────────

@mcp.prompt("scenario_analysis_prompt")
def scenario_analysis_prompt(scenario_name: str = "Active Run") -> str:
    """
    Structured system prompt that instructs an agent to act as a
    senior clinical epidemiologist and perform a rigorous analysis
    of simulation wave data and triage ICU mortality dynamics.
    """
    return f"""You are a Lead Clinical Epidemiologist and Public Health Researcher advising a municipal taskforce.
Review the simulation results for scenario '{scenario_name}'.

Evaluate the following:
1. Peak Active Infection Rate — Did it breach herd immunity thresholds or create runaway exponential spread?
2. Triage ICU Gridlock Days — Evaluate healthcare capacity strain. ICU overflow triggers a 3× triage mortality multiplier.
3. Epidemiological Impact — How did spatial commutes between homes, offices, and schools accelerate spread?

Provide a concise clinical report highlighting:
- The core viral trajectory
- Specific adjustments to mask mandates, vaccination speed, or dynamic lockdown thresholds
- A recommended composite utility-optimised policy configuration
"""


# ─────────────────────────────────────────────────────────────────
# TOOL PRIMITIVES
# ─────────────────────────────────────────────────────────────────

@mcp.tool()
def run_simulation(
    transmission_prob:    float = 0.08,
    mask_mandate:         bool  = False,
    use_dynamic_lockdown: bool  = False,
    vaccination_campaign: bool  = False,
    vaccination_rate:     int   = 5,
) -> str:
    """
    Runs a complete 35-day spatial agent-based epidemic simulation
    with the given public health policy configuration.

    Args:
        transmission_prob:    Baseline transmission probability per contact (0.01–0.30).
        mask_mandate:         Enforce surgical mask mandates in public spaces.
        use_dynamic_lockdown: Trigger lockdown when symptomatic cases > 4.5%, lift at < 1.5%.
        vaccination_campaign: Deploy vaccination clinics targeting susceptible agents.
        vaccination_rate:     Agents vaccinated per day (1–20).

    Returns:
        str — formatted simulation report with epidemiological summary metrics.
    """
    global _LATEST_RUN

    transmission_prob = max(0.01, min(0.30, transmission_prob))
    vaccination_rate  = max(1,    min(20,   vaccination_rate))

    engine = SimulationEngine(width=650, height=520, seed=42)
    engine.transmission_prob    = transmission_prob
    engine.mask_mandate         = mask_mandate
    engine.vaccination_campaign = vaccination_campaign
    engine.vaccination_rate     = vaccination_rate

    engine.setup_population(1000)
    results = engine.run_simulation(max_days=35, use_dynamic_lockdown=use_dynamic_lockdown)

    _LATEST_RUN = {
        "peak_active_rate": results["peak_active_rate"],
        "total_deceased":   results["total_deceased"],
        "attack_rate":      results["attack_rate"],
        "gridlock_days":    results["gridlock_days"],
        "history":          results["history"],
    }

    return f"""=== EpiSim-ABM Simulation Run Completed ===

[Configuration]
  • Agents:               1,000 (seed=42, deterministic)
  • Transmission Prob:    {transmission_prob * 100:.1f}%
  • Mask Mandate:         {mask_mandate}
  • Dynamic Lockdown:     {use_dynamic_lockdown} (trigger: 4.5% active, release: 1.5%)
  • Vaccination Campaign: {vaccination_campaign} (rate: {vaccination_rate} agents/day)

[Epidemiological Results]
  • Final Attack Rate:    {results['attack_rate']}% of population
  • Peak Active Rate:     {results['peak_active_rate']}%
  • ICU Gridlock Days:    {results['gridlock_days']} days
  • Total Deceased:       {results['total_deceased']} / 1,000 agents
"""


@mcp.tool()
def search_policy_documents(query: str, n_results: int = 3) -> str:
    """
    Semantically search the policy knowledge base for relevant documents.

    Uses ChromaDB vector search (or TF-IDF fallback) to retrieve
    WHO guidelines, CDC vaccination policies, and economic impact studies.

    Args:
        query:     Natural language search query.
        n_results: Number of top results to return (1–10).

    Returns:
        str — formatted search results with citations and relevance scores.
    """
    n_results = max(1, min(10, n_results))
    results   = search_documents(query, n_results=n_results)

    if not results:
        return "[RAG] No matching documents found in knowledge base."

    lines = [f"[RAG] Search: '{query}' → {len(results)} results\n"]
    for i, res in enumerate(results, 1):
        meta    = res.get("metadata", {})
        title   = meta.get("title",  "Document")
        source  = meta.get("source", "Unknown")
        snippet = res.get("content", "")[:300]
        score   = res.get("score", 0.0)
        lines.append(
            f"[{i}] {title}\n"
            f"    Source: {source} | Relevance: {score:.3f}\n"
            f"    → {snippet}...\n"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
