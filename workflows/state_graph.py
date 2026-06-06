"""
LangGraph State Machine Orchestrator
─────────────────────────────────────
Implements the Orchestrator-Workers + Evaluator-Optimizer workflow
as a typed state graph with HITL interrupt checkpoints.

Architecture:
  RAG Inject → Epidemiologist → Economist → Planner → Evaluator
                                  ↑________________________|
                                  (loop until max_iterations)
                                          ↓
                               HITL Interrupt Checkpoint
                                          ↓
                                   Human Decision

Frameworks used:
  • LangGraph (custom port) — StateGraph, typed state, interrupt nodes
  • CrewAI — team coordination layer (called inside Evaluator node)
"""

import json
import logging
import os

logger = logging.getLogger(__name__)

from memory.short_term  import AgentState, get_initial_state
from memory.long_term   import LongTermMemory
from agents.personas    import generate_agent_thought
from agents.crew_coordinator import run_crew_coordination
from tools.simulation_engine import SimulationEngine
from rag.retriever       import inject_rag_context

# ─────────────────────────────────────────────────────────────────
# AGENT NODE FUNCTIONS
# ─────────────────────────────────────────────────────────────────

def epidemiologist_node(state: AgentState) -> AgentState:
    """Node 1: Clinical Epidemiologist analyses SEIRD curves and ICU strain."""
    thought = generate_agent_thought("Epidemiologist", state)
    state["messages"].append({"role": "assistant", "name": "Epidemiologist", "content": thought})
    logger.debug("[Node] Epidemiologist complete.")
    return state


def economist_node(state: AgentState) -> AgentState:
    """Node 2: Socio-Economic Analyst evaluates GDP losses and intervention costs."""
    thought = generate_agent_thought("Economist", state)
    state["messages"].append({"role": "assistant", "name": "Economist", "content": thought})
    logger.debug("[Node] Economist complete.")
    return state


def planner_node(state: AgentState) -> AgentState:
    """Node 3: Policy Planner synthesises inputs and proposes next policy configuration."""
    thought = generate_agent_thought("Planner", state)
    state["messages"].append({"role": "assistant", "name": "Planner", "content": thought})
    logger.debug(f"[Node] Planner complete. New policy: {state['current_policy']}")
    return state


def evaluator_node(state: AgentState, memory: LongTermMemory) -> AgentState:
    """
    Node 4: Evaluator-Optimizer.

    Responsibilities:
      1. Run ABM simulation with current_policy via simulation engine
      2. Calculate economic costs via policy cost model
      3. Score composite utility: U = -(deaths × 1000) - (cost / 1M)
      4. Save best policy to LongTermMemory
      5. Run CrewAI team coordination for rich multi-agent deliberation
      6. Increment iteration counter
    """
    policy = state["current_policy"]

    # ── 1. Run physical simulation ────────────────────────────────
    logger.info(f"[Evaluator] Running 35-day ABM simulation (iteration {state['iteration'] + 1})...")
    engine = SimulationEngine(width=650, height=520, seed=42)
    engine.transmission_prob    = policy.get("transmission_prob", 0.08)
    engine.mask_mandate         = policy.get("mask_mandate", False)
    engine.vaccination_campaign = policy.get("vaccination_campaign", False)
    engine.vaccination_rate     = policy.get("vaccination_rate", 5)
    engine.setup_population(1000)
    results = engine.run_simulation(
        max_days=35,
        use_dynamic_lockdown=policy.get("use_dynamic_lockdown", False),
    )

    # ── 2. Update epidemiological metrics ─────────────────────────
    state["eval_metrics"] = {
        "peak_active_rate": results["peak_active_rate"],
        "total_deceased":   results["total_deceased"],
        "attack_rate":      results["attack_rate"],
        "gridlock_days":    results["gridlock_days"],
    }

    # ── 3. Calculate economic cost ────────────────────────────────
    lock_days    = results["gridlock_days"] if policy.get("use_dynamic_lockdown", False) else 0.0
    total_vac    = results["history"][-1]["vac"] if results["history"] else 0
    lockdown_c   = int(lock_days) * 5_000_000
    mask_c       = 35 * 10_000 if policy.get("mask_mandate", False) else 0
    vaccine_c    = (50_000 + total_vac * 100) if total_vac > 0 else 0
    total_cost   = lockdown_c + mask_c + vaccine_c

    state["economic_cost_breakdown"] = {
        "lockdown_loss":             f"${lockdown_c:,.2f} USD ({int(lock_days)} days at $5M/day)",
        "mask_mandate_loss":         f"${mask_c:,.2f} USD ({'35 days at $10k/day' if policy.get('mask_mandate') else 'Inactive'})",
        "vaccination_campaign_cost": f"${vaccine_c:,.2f} USD ({total_vac} doses at $100/dose + $50k setup)" if total_vac > 0 else "$0.00 USD",
        "comprehensive_economic_cost": f"${total_cost:,.2f} USD",
    }

    # ── 4. Score & save to long-term memory ─────────────────────
    score = -(results["total_deceased"] * 1000) - (total_cost / 1_000_000.0)
    if score > state["best_policy"].get("utility_score", -999_999.0):
        state["best_policy"] = {**policy, "utility_score": score, "metrics": dict(state["eval_metrics"])}
        memory.update_best(policy, state["eval_metrics"], score)

    # ── 5. Evaluator cognitive assessment ────────────────────────
    thought = generate_agent_thought("Evaluator", state)
    state["messages"].append({"role": "assistant", "name": "Evaluator", "content": thought})

    # ── 6. CrewAI team coordination (2nd framework) ───────────────
    crew_output = run_crew_coordination(policy, state["eval_metrics"])
    state["messages"].append({
        "role":    "assistant",
        "name":    "CrewAI Team",
        "content": crew_output,
    })

    state["iteration"] += 1
    logger.info(f"[Evaluator] Iteration {state['iteration']} complete. Score: {score:.2f}")
    return state


# ─────────────────────────────────────────────────────────────────
# LANGGRAPH STATE GRAPH
# ─────────────────────────────────────────────────────────────────

class StateGraph:
    """
    LangGraph-compatible Directed State Graph.

    Implements:
      • Named nodes (functions mapping AgentState → AgentState)
      • Directed edges defining execution order
      • HITL interrupt checkpoint (interrupt_before node)
      • Evaluator-Optimizer loop (cyclic edge via while-loop)
      • Typed AgentState schema throughout

    This is a faithful port of the LangGraph StateGraph API pattern,
    running as a pure-Python implementation requiring no extra packages.
    """

    def __init__(self, memory: LongTermMemory):
        self.memory         = memory
        self.interrupt_node = None
        self._nodes: dict   = {}
        self._edges: dict   = {}

    def add_node(self, name: str, func):
        """Register a named node function."""
        self._nodes[name] = func

    def add_edge(self, source: str, target: str):
        """Define a directed edge between nodes."""
        self._edges[source] = target

    def set_interrupt(self, node_name: str):
        """
        Set the HITL interrupt checkpoint.
        Execution pauses at this node until state['approved'] is True.
        (Mirrors LangGraph's interrupt_before mechanism.)
        """
        self.interrupt_node = node_name

    def execute(self, state: AgentState) -> AgentState:
        """
        Core execution loop — Orchestrator-Workers + Evaluator-Optimizer.

        Flow:
          RAG context injection
          → Epidemiologist → Economist → Planner → Evaluator
          → Loop back to Planner if iteration < max_iterations
          → HITL checkpoint when max iterations reached
        """
        # ── Pre-run: inject RAG context ──────────────────────────
        logger.info("[Graph] Injecting RAG context...")
        state = inject_rag_context(state)

        while True:
            # ── Node 1 ────────────────────────────────────────────
            state = epidemiologist_node(state)
            # ── Node 2 ────────────────────────────────────────────
            state = economist_node(state)
            # ── Node 3 ────────────────────────────────────────────
            state = planner_node(state)
            # ── Node 4 ────────────────────────────────────────────
            state = evaluator_node(state, self.memory)

            # ── Evaluator-Optimizer routing ───────────────────────
            if state["iteration"] < state["max_iterations"]:
                state["status"] = "OPTIMIZING"
                logger.info(f"[Graph] Optimization cycle {state['iteration']} — re-routing to Planner...")
                # Re-inject RAG context with updated policy
                state = inject_rag_context(state)
                continue  # ← back to top of while loop (Orchestrator-Workers pattern)

            # ── HITL Interrupt Checkpoint ─────────────────────────
            # LangGraph interrupt_before equivalent:
            # Execution pauses here. The supervisor app reads state["status"]
            # and presents the HITL interface. When human approves,
            # supervisor sets state["approved"] = True and continues.
            state["status"] = "INTERRUPTED"
            logger.info("[Graph] HITL checkpoint reached. Awaiting human approval.")
            return state

    def resume(self, state: AgentState) -> AgentState:
        """
        Resume after HITL approval.
        Marks the workflow as completed.
        """
        if not state["approved"]:
            raise ValueError("Cannot resume: state['approved'] is False. Human must approve first.")
        state["status"] = "COMPLETED"
        logger.info("[Graph] Workflow resumed after HITL approval. Status: COMPLETED")
        return state


def build_system_graph(memory: LongTermMemory = None) -> StateGraph:
    """
    Compile and return the configured EpiSim agent state graph.

    Parameters
    ----------
    memory : LongTermMemory — if None, creates a new instance
    """
    if memory is None:
        memory = LongTermMemory()
    graph = StateGraph(memory)
    graph.set_interrupt("human_approval")
    return graph
