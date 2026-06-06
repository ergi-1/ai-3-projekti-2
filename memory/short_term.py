"""
Short-Term Memory — AgentState Session Context
───────────────────────────────────────────────
Defines the shared in-memory state TypedDict that flows through
all agent nodes in the LangGraph state machine.

This implements the short-term / working memory layer: every agent
reads from and writes into this shared context during a single run.
"""

from typing import List, Dict, Any
from workflows.state_schema import AgentState


def get_initial_state(max_iterations: int = 3, best_known_score: float = -999_999.0,
                      best_known_policy: dict = None) -> AgentState:
    """
    Factory function returning a clean initial AgentState.

    Parameters
    ----------
    max_iterations:    Number of Evaluator-Optimizer cycles to run
    best_known_score:  Loaded from LongTermMemory to seed best_policy
    best_known_policy: Best policy dict from LongTermMemory
    """
    _default_policy = {
        "transmission_prob":    0.08,
        "mask_mandate":         False,
        "use_dynamic_lockdown": False,
        "vaccination_campaign": False,
        "vaccination_rate":     0,
    }
    return AgentState(
        messages=[],
        current_policy=dict(_default_policy),
        best_policy={
            "utility_score": best_known_score,
            **(best_known_policy or _default_policy),
        },
        eval_metrics={
            "peak_active_rate": 0,
            "total_deceased":   0,
            "attack_rate":      0,
            "gridlock_days":    0.0,
        },
        economic_cost_breakdown={
            "lockdown_loss":             "$0.00 USD",
            "mask_mandate_loss":         "$0.00 USD",
            "vaccination_campaign_cost": "$0.00 USD",
            "comprehensive_economic_cost": "$0.00 USD",
        },
        rag_context="",
        iteration=0,
        max_iterations=max_iterations,
        human_feedback="",
        approved=False,
        status="START",
    )
