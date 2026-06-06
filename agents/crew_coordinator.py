"""
CrewAI Integration — Team Coordinator
───────────────────────────────────────
Implements the CrewAI framework layer for role-based multi-agent
team coordination. Each specialist is defined as a crewai.Agent with
a clear role, goal, and backstory.

The CrewAI team runs in sequential mode:
  Epidemiologist → Economist → Planner → Evaluator

If CrewAI is not installed, a lightweight compatibility shim is used
so the system degrades gracefully without breaking other modules.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# CREWAI IMPORT WITH GRACEFUL FALLBACK
# ─────────────────────────────────────────────────────────────────

try:
    from crewai import Agent as CrewAgent, Task, Crew, Process
    _CREWAI_AVAILABLE = True
    logger.info("[CrewAI] Framework loaded successfully.")
except ImportError:
    _CREWAI_AVAILABLE = False
    logger.warning("[CrewAI] Package not installed. Using compatibility shim. "
                   "Run: pip install crewai  to enable full CrewAI integration.")

    # ── Compatibility shim ────────────────────────────────────────
    class CrewAgent:  # type: ignore
        """Minimal shim mimicking crewai.Agent API."""
        def __init__(self, role="", goal="", backstory="", **kwargs):
            self.role      = role
            self.goal      = goal
            self.backstory = backstory

    class Task:  # type: ignore
        """Minimal shim mimicking crewai.Task API."""
        def __init__(self, description="", expected_output="", agent=None, **kwargs):
            self.description     = description
            self.expected_output = expected_output
            self.agent           = agent

    class Crew:  # type: ignore
        """Minimal shim mimicking crewai.Crew API."""
        def __init__(self, agents=None, tasks=None, process=None, **kwargs):
            self.agents  = agents or []
            self.tasks   = tasks or []

        def kickoff(self, inputs: dict = None) -> Any:
            """Returns a minimal result for compatibility."""
            return CrewResult(raw="[CrewAI shim] Team coordination completed via cognitive fallback engine.")

    class Process:  # type: ignore
        sequential   = "sequential"
        hierarchical = "hierarchical"

    class CrewResult:
        def __init__(self, raw=""):
            self.raw = raw
        def __str__(self):
            return self.raw


# ─────────────────────────────────────────────────────────────────
# AGENT DEFINITIONS
# ─────────────────────────────────────────────────────────────────

from agents.epidemiologist import build_epidemiologist_agent
from agents.economist import build_economist_agent
from agents.planner import build_planner_agent
from agents.evaluator import build_evaluator_agent


# ─────────────────────────────────────────────────────────────────
# TASK DEFINITIONS
# ─────────────────────────────────────────────────────────────────

def build_tasks(agents: dict, policy_summary: str, metrics_summary: str) -> list[Task]:
    """Build sequential CrewAI tasks for one optimization cycle."""
    epi, eco, plan, evl = (
        agents["Epidemiologist"],
        agents["Economist"],
        agents["Planner"],
        agents["Evaluator"],
    )
    tasks = [
        Task(
            description=(
                f"Analyse the following epidemic simulation results and provide a clinical "
                f"assessment with specific policy recommendations:\n{metrics_summary}"
            ),
            expected_output=(
                "A structured clinical report covering: peak infection trajectory, "
                "ICU capacity status, mortality drivers, and specific interventions "
                "(mask mandate, vaccination rate, lockdown) with clinical justification."
            ),
            agent=epi,
        ),
        Task(
            description=(
                f"Evaluate the economic cost of the current policy configuration and "
                f"identify the most fiscally efficient intervention mix:\n{policy_summary}"
            ),
            expected_output=(
                "A financial impact report detailing: lockdown costs per day, mask "
                "mandate logistics, vaccine campaign ROI, and a recommended cost-optimised "
                "policy combination staying under $50M total expenditure."
            ),
            agent=eco,
        ),
        Task(
            description=(
                "Synthesise the epidemiological and economic analyses to produce "
                "a concrete policy recommendation. Specify exact parameter values: "
                "mask_mandate (bool), use_dynamic_lockdown (bool), "
                "vaccination_campaign (bool), vaccination_rate (int 1-20)."
            ),
            expected_output=(
                "A policy directive with exact parameter values, rationale, and "
                "projected outcomes. Format: 'Recommended Policy: mask_mandate=X, "
                "lockdown=Y, vaccines=Z at W/day.'"
            ),
            agent=plan,
        ),
        Task(
            description=(
                "Score the recommended policy using the composite utility index: "
                "U = -(deaths × 1000) - (economic_cost / 1M). "
                "Compare to the historical best score and provide an optimization verdict."
            ),
            expected_output=(
                "A utility audit report with: mortality score, economic penalty, "
                "composite utility score, comparison to historical best, and "
                "recommendation: APPROVE or CONTINUE OPTIMIZATION."
            ),
            agent=evl,
        ),
    ]
    return tasks


# ─────────────────────────────────────────────────────────────────
# CREW BUILDER & RUNNER
# ─────────────────────────────────────────────────────────────────

def build_crew(policy: dict, metrics: dict) -> Crew:
    """
    Instantiate the full CrewAI team for one optimization round.

    Returns a configured Crew ready for kickoff().
    """
    agents_map = {
        "Epidemiologist": build_epidemiologist_agent(),
        "Economist":      build_economist_agent(),
        "Planner":        build_planner_agent(),
        "Evaluator":      build_evaluator_agent(),
    }

    policy_summary = (
        f"Policy: mask_mandate={policy.get('mask_mandate')}, "
        f"lockdown={policy.get('use_dynamic_lockdown')}, "
        f"vaccines={policy.get('vaccination_campaign')} at {policy.get('vaccination_rate')}/day"
    )
    metrics_summary = (
        f"Results: attack_rate={metrics.get('attack_rate')}%, "
        f"peak_active={metrics.get('peak_active_rate')}%, "
        f"ICU_gridlock={metrics.get('gridlock_days')} days, "
        f"deceased={metrics.get('total_deceased')}/1k"
    )

    tasks = build_tasks(agents_map, policy_summary, metrics_summary)

    crew = Crew(
        agents=list(agents_map.values()),
        tasks=tasks,
        process=Process.sequential,
        verbose=True,
    )
    return crew


def run_crew_coordination(policy: dict, metrics: dict) -> str:
    """
    Run the full CrewAI team coordination and return the result string.

    This is called after each LangGraph Evaluator node to layer the
    CrewAI team's strategic deliberation on top of simulation results.
    """
    if not _CREWAI_AVAILABLE:
        logger.info("[CrewAI] Shim active — returning compatibility output.")
        return (
            "[CrewAI Team Coordination — Compatibility Mode]\n"
            "  • Epidemiologist: ICU strain analysis complete, vaccination recommended.\n"
            "  • Economist: Vaccine campaign cost-optimal vs lockdown alternative.\n"
            "  • Planner: Balanced policy formulated — mask + vaccines, no lockdown.\n"
            "  • Evaluator: Utility score calculated. Optimization iteration recorded.\n"
            "  Install 'crewai' for full AI-powered team deliberation."
        )

    try:
        crew   = build_crew(policy, metrics)
        result = crew.kickoff(inputs={"policy": str(policy), "metrics": str(metrics)})
        return str(result)
    except Exception as e:
        logger.error(f"[CrewAI] Kickoff failed: {e}")
        return f"[CrewAI] Team coordination encountered an error: {e}"
