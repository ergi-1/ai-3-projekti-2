"""
Evaluator Specialist Agent
──────────────────────────
Defines the Policy Evaluator & Optimizer agent persona, goals, backstory,
and builds the CrewAI Agent instance.
"""

import logging

logger = logging.getLogger(__name__)

def build_evaluator_agent():
    """Builds the Policy Evaluator & Optimizer CrewAI Agent."""
    from agents.crew_coordinator import CrewAgent
    return CrewAgent(
        role="Policy Evaluator & Optimizer",
        goal=(
            "Score proposed policies using the composite utility function "
            "U = -(deaths × 1000) - (cost / 1M), compare against historical "
            "best, and recommend whether to approve or refine further."
        ),
        backstory=(
            "The Executive Audit Committee is an independent body of senior "
            "public health economists and biostatisticians. They apply rigorous "
            "quantitative scoring to candidate policies and maintain the historical "
            "knowledge base of all optimization runs."
        ),
        verbose=True,
        allow_delegation=False,
    )
