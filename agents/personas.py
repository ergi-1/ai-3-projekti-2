"""
Agent Cognitive Reasoning Engine & Persona Definitions
────────────────────────────────────────────────────────
Defines the four specialist agent personas and their rule-based
cognitive fallback engines.

The cognitive fallback simulates expert-level LLM reasoning using
deterministic policy-state logic — guaranteeing 100% execution on
any machine without an OpenAI API key.

If OPENAI_API_KEY is set, agents use GPT-4o-mini for rich dialogue.
"""

import os
import json
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from memory.short_term import AgentState

logger = logging.getLogger(__name__)

try:
    import openai
    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False

# ─────────────────────────────────────────────────────────────────
# AGENT PERSONA DEFINITIONS
# ─────────────────────────────────────────────────────────────────

AGENT_PERSONAS = {
    "Epidemiologist": {
        "full_name": "Dr. Evelyn Vance",
        "role":      "Lead Clinical Epidemiologist & Public Health Scientist",
        "emoji":     "🔴",
        "color":     "bright_red",
        "system_instruction": (
            "You are Dr. Evelyn Vance, a senior WHO epidemiologist. "
            "Analyse SEIRD progression curves, ICU capacity strain, and viral transmission vectors. "
            "Emphasise the 3× triage mortality multiplier when beds exceed 100. "
            "Recommend mask mandates and vaccination rates with clinical precision."
        ),
    },
    "Economist": {
        "full_name": "Prof. Marcus Thorne",
        "role":      "Macroeconomist & Social Stress Modeler",
        "emoji":     "🟡",
        "color":     "bright_yellow",
        "system_instruction": (
            "You are Prof. Marcus Thorne, a public-finance economist. "
            "Evaluate municipal GDP losses from lockdowns ($5M/day), mask mandates ($10k/day), "
            "and vaccine campaigns ($50k setup + $100/dose). "
            "Recommend economically optimal policy combinations."
        ),
    },
    "Planner": {
        "full_name": "Director Sarah Kincaid",
        "role":      "Public Health Policy Planner & Administrative Strategist",
        "emoji":     "🔵",
        "color":     "bright_cyan",
        "system_instruction": (
            "You are Director Sarah Kincaid. Synthesise clinical advice from the Epidemiologist "
            "and economic constraints from the Economist. Propose a balanced, actionable policy "
            "parameter set that minimises both mortality and economic disruption."
        ),
    },
    "Evaluator": {
        "full_name": "Executive Audit Committee",
        "role":      "Policy Evaluator & Optimizer",
        "emoji":     "🟣",
        "color":     "bright_magenta",
        "system_instruction": (
            "You are the Executive Audit Committee. Score each proposed policy using the composite "
            "utility function: U = -(deaths × 1000) - (economic_cost / 1M). "
            "Compare against the historical best and recommend iteration or approval."
        ),
    },
}


# ─────────────────────────────────────────────────────────────────
# COGNITIVE FALLBACK REASONING ENGINE
# ─────────────────────────────────────────────────────────────────

def cognitive_fallback(agent_name: str, state: "AgentState") -> str:
    """
    Deterministic rule-based reasoning engine.

    Simulates expert LLM analytical chains using the current AgentState.
    Activates automatically when no OpenAI API key is present.

    Parameters
    ----------
    agent_name : str   — one of: Epidemiologist, Economist, Planner, Evaluator
    state      : AgentState — shared working memory

    Returns
    -------
    str — formatted reasoning trace
    """
    policy   = state["current_policy"]
    metrics  = state["eval_metrics"]
    deaths   = metrics.get("total_deceased",   40)
    gridlock = metrics.get("gridlock_days",    15)
    peak     = metrics.get("peak_active_rate", 45)
    cost_str = state["economic_cost_breakdown"].get("comprehensive_economic_cost", "$0.00 USD")
    rag_ctx  = state.get("rag_context", "")

    if agent_name == "Epidemiologist":
        thought  = "EPIDEMIOLOGICAL ANALYSIS:\n"
        thought += f"  • Peak active infections: {peak}% — spatial crowding in office towers detected.\n"
        if rag_ctx:
            thought += f"  • Policy reference context: {rag_ctx[:200]}...\n"
        if gridlock > 0:
            thought += f"  • ALERT: ICU capacity saturated for {gridlock} days → 3× triage mortality triggered.\n"
            thought += f"  • {deaths} deaths/1k is clinically unacceptable. Transmission chain must be disrupted.\n"
        else:
            thought += f"  • ICU load within safe limits. Epidemic curve effectively flattened.\n"
        if not policy["mask_mandate"]:
            thought += "  • Recommend: Deploy public mask mandate (−65% transmission efficiency).\n"
        if not policy["vaccination_campaign"]:
            thought += "  • Recommend: Activate vaccination campaign to build herd immunity barriers.\n"
        elif policy["vaccination_rate"] < 10:
            thought += "  • Recommend: Escalate daily vaccine capacity to break active propagation cycles.\n"
        return thought

    elif agent_name == "Economist":
        thought  = "SOCIO-ECONOMIC IMPACT ANALYSIS:\n"
        thought += f"  • Total policy expenditure incurred: {cost_str}\n"
        if policy["use_dynamic_lockdown"]:
            thought += "  • WARNING: Dynamic lockdown costs $5M/day — severe GDP friction and retail collapse.\n"
            thought += "  • Advisory: Transition from lockdowns to vaccine campaigns to minimise economic loss.\n"
        else:
            thought += "  • Economic baseline preserved — no active lockdown policy.\n"
        if policy["mask_mandate"]:
            thought += "  • Mask mandate: $10k/day ($350k total) — highly cost-effective public health tool.\n"
        if policy["vaccination_campaign"]:
            thought += f"  • Vaccine infrastructure: $50k setup + $100/dose — high-yield preventive investment.\n"
        return thought

    elif agent_name == "Planner":
        thought     = f"TACTICAL POLICY RECOMMENDATION (Iteration {state['iteration']}):\n"
        next_policy = dict(policy)

        if state["human_feedback"]:
            thought += f"  • Human supervisor feedback received: '{state['human_feedback']}'\n"
            thought += "  • Adjusting policy parameters in response to HITL direction.\n"

        if state["iteration"] == 0:
            next_policy.update({
                "mask_mandate":         True,
                "vaccination_campaign": True,
                "vaccination_rate":     6,
                "use_dynamic_lockdown": False,
            })
            thought += "  • Iteration 0: Deploying Mask Mandate + Vaccine Campaign (6/day). No lockdown.\n"
        else:
            if deaths > 8 or gridlock > 2.0:
                thought += f"  • High severity: {deaths} deaths, {gridlock} ICU gridlock days.\n"
                if not next_policy["mask_mandate"]:
                    next_policy["mask_mandate"] = True
                    thought += "  • Enforcing Mask Mandate.\n"
                if next_policy["vaccination_campaign"]:
                    next_policy["vaccination_rate"] = min(20, next_policy["vaccination_rate"] + 4)
                    thought += f"  • Escalating vaccine rollout to {next_policy['vaccination_rate']}/day.\n"
                else:
                    next_policy.update({"vaccination_campaign": True, "vaccination_rate": 8})
                    thought += "  • Launching vaccination campaign (8/day).\n"
                if next_policy["vaccination_rate"] >= 15 and deaths > 15:
                    next_policy["use_dynamic_lockdown"] = True
                    thought += "  • Triggering emergency dynamic lockdowns as last-resort safety net.\n"
            else:
                thought += f"  • Health targets met ({deaths} deaths). Optimising economic costs.\n"
                if next_policy["use_dynamic_lockdown"]:
                    next_policy["use_dynamic_lockdown"] = False
                    thought += "  • De-activating lockdowns to restore economic activity.\n"
                elif next_policy["vaccination_rate"] > 5:
                    next_policy["vaccination_rate"] = max(4, next_policy["vaccination_rate"] - 2)
                    thought += f"  • Scaling vaccine rate to economic steady-state {next_policy['vaccination_rate']}/day.\n"

        state["current_policy"] = next_policy
        return thought

    else:  # Evaluator
        try:
            cost_val = float(cost_str.replace("$", "").replace(",", "").replace(" USD", ""))
        except ValueError:
            cost_val = 0.0
        score        = -(deaths * 1000)
        econ_penalty = cost_val / 1_000_000.0
        utility      = score - econ_penalty
        best         = state["best_policy"].get("utility_score", -999_999.0)

        thought  = "EVALUATION & UTILITY AUDIT:\n"
        thought += f"  • Health Utility (mortality penalty):  {score:,.1f} pts\n"
        thought += f"  • Economic Utility (GDP penalty):      -{econ_penalty:.2f} pts\n"
        thought += f"  • COMPOSITE UTILITY SCORE:             {utility:,.2f} pts\n"
        if utility > best:
            thought += f"  • ✅ NEW BEST POLICY! Saved to long-term memory (prev: {best:,.2f} pts)\n"
        else:
            thought += f"  • Policy did not beat historical best ({best:,.2f} pts).\n"
        return thought


# ─────────────────────────────────────────────────────────────────
# OPENAI API INTEGRATION (optional)
# ─────────────────────────────────────────────────────────────────

def generate_thought_with_openai(agent_name: str, state: "AgentState", api_key: str) -> str | None:
    """
    Call GPT-4o-mini to generate rich agent reasoning.
    Returns None if the API call fails (will fall back to cognitive engine).
    """
    if not _OPENAI_AVAILABLE or not api_key:
        return None
    persona = AGENT_PERSONAS.get(agent_name, {})
    try:
        client = openai.OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": persona.get("system_instruction", "")},
                {"role": "user",   "content": f"Current simulation state:\n{json.dumps(state, indent=2)}"},
            ],
            temperature=0.2,
            max_tokens=400,
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.warning(f"[OpenAI] API call failed for {agent_name}: {e}")
        return None


def generate_agent_thought(agent_name: str, state: "AgentState") -> str:
    """
    Primary thought generation dispatcher.
    Tries OpenAI first; falls back to cognitive engine.
    """
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if api_key:
        result = generate_thought_with_openai(agent_name, state, api_key)
        if result:
            return result
    return cognitive_fallback(agent_name, state)
