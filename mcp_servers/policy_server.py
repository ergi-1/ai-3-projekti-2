"""
EpiSim-ABM FastMCP Policy & Economy Server
───────────────────────────────────────────
Exposes public health policy management and economic analysis
capabilities to agents via the Model Context Protocol.

Primitives exposed:
  🔧 Tool:     calculate_economic_impact(...) — Municipal cost calculator
  📦 Resource: policy://library               — Standard policy scenario library
  📝 Prompt:   economic_cost_prompt           — Economic analysis system prompt
"""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from mcp.server.fastmcp import FastMCP

# ── Server initialisation ─────────────────────────────────────────
mcp = FastMCP("EpiSim Policy & Economy Server")

# ── Reference Policy Library ──────────────────────────────────────
_POLICY_LIBRARY = [
    {
        "name":         "Laissez-Faire (Scenario A)",
        "description":  "Zero interventions. Complete social mobility, no mask rules, no lockdowns, no vaccines.",
        "economic_cost": "$0 USD",
        "social_impact": "Negligible social stress, but high risk of healthcare collapse.",
        "parameters":   {
            "mask_mandate":         False,
            "use_dynamic_lockdown": False,
            "vaccination_campaign": False,
            "vaccination_rate":     0,
        },
    },
    {
        "name":         "Strict Suppression / Lockdown (Scenario B)",
        "description":  "Dynamic lockdown + surgical mask mandate enforced.",
        "economic_cost": "High ($5M/lockdown day + $10k/mask mandate day)",
        "social_impact": "Extremely high social stress. High isolation rate.",
        "parameters":   {
            "mask_mandate":         True,
            "use_dynamic_lockdown": True,
            "vaccination_campaign": False,
            "vaccination_rate":     0,
        },
    },
    {
        "name":         "Proactive Mass Immunisation (Scenario C)",
        "description":  "Aggressive vaccination rollout. Minor mask rule. No lockdown.",
        "economic_cost": "Moderate ($50k setup + $100/dose)",
        "social_impact": "Minimal social restriction. High long-term community protection.",
        "parameters":   {
            "mask_mandate":         False,
            "use_dynamic_lockdown": False,
            "vaccination_campaign": True,
            "vaccination_rate":     6,
        },
    },
    {
        "name":         "Balanced Optimised (Scenario D — Agent-Recommended)",
        "description":  "Mask mandate + accelerated vaccine campaign. No lockdown unless ICU critical.",
        "economic_cost": "Low-Moderate (~$1.5M total)",
        "social_impact": "Low social disruption. Highest utility score across scenarios.",
        "parameters":   {
            "mask_mandate":         True,
            "use_dynamic_lockdown": False,
            "vaccination_campaign": True,
            "vaccination_rate":     10,
        },
    },
]


# ─────────────────────────────────────────────────────────────────
# RESOURCE PRIMITIVE
# ─────────────────────────────────────────────────────────────────

@mcp.resource("policy://library")
def get_policy_library() -> str:
    """
    Returns the standard public health policy scenario library with
    descriptions, economic costs, social impacts, and parameter sets.
    """
    return json.dumps(_POLICY_LIBRARY, indent=2)


# ─────────────────────────────────────────────────────────────────
# PROMPT PRIMITIVE
# ─────────────────────────────────────────────────────────────────

@mcp.prompt("economic_cost_prompt")
def economic_cost_prompt(days_lockdown: int = 10, total_vaccinated: int = 200) -> str:
    """
    Structured prompt guiding economic agents to evaluate the
    cost-effectiveness of lockdown policies versus vaccination campaigns.
    """
    lockdown_cost = days_lockdown * 5_000_000
    vaccine_cost  = 50_000 + total_vaccinated * 100

    return f"""You are a Public Policy and Socio-Economic Analyst advising a municipal finance committee.

Current containment proposal costs:
  • {days_lockdown} municipal lockdown days     = ${lockdown_cost:,} in lost commercial productivity
  • {total_vaccinated} vaccination doses         = ${vaccine_cost:,} ($50k setup + $100/dose)

Evaluate:
1. Lockdown Costs: Each full lockdown day costs the local economy $5,000,000 in GDP and social disruption.
2. Vaccine ROI: Each vaccination dose costs $100 but averts ~$50,000 in future healthcare costs (5-10× ROI).
3. Comparative Analysis: At what vaccination rollout rate does the vaccine campaign become more cost-effective than continued lockdowns?

Recommend a policy parameter combination that:
  ✅ Suppresses the disease effectively
  ✅ Keeps total costs under $50,000,000
  ✅ Minimises social disruption and economic friction
"""


# ─────────────────────────────────────────────────────────────────
# TOOL PRIMITIVE
# ─────────────────────────────────────────────────────────────────

@mcp.tool()
def calculate_economic_impact(
    days_lockdown:       int  = 0,
    mask_mandate_active: bool = False,
    total_vaccinated:    int  = 0,
) -> str:
    """
    Calculates the comprehensive socio-economic cost of a public health policy.

    Cost model (academically derived):
      • Lockdown:          $5,000,000 per day (GDP loss + social stress)
      • Mask mandate:      $10,000 per day (surgical supply chains)
      • Vaccination setup: $50,000 fixed infrastructure cost
      • Vaccine doses:     $100 per dose administered

    Args:
        days_lockdown:       Number of days the lockdown protocol was active.
        mask_mandate_active: Whether a mask mandate was enforced (full 35 days assumed).
        total_vaccinated:    Cumulative number of agents vaccinated.

    Returns:
        str — JSON economic breakdown report.
    """
    days_lockdown    = max(0, min(35,   days_lockdown))
    total_vaccinated = max(0, min(1000, total_vaccinated))

    lockdown_cost = days_lockdown    * 5_000_000
    mask_cost     = 35 * 10_000 if mask_mandate_active else 0
    vaccine_cost  = (50_000 + total_vaccinated * 100) if total_vaccinated > 0 else 0
    total_cost    = lockdown_cost + mask_cost + vaccine_cost

    report = {
        "lockdown_loss": (
            f"${lockdown_cost:,.2f} USD ({days_lockdown} days at $5M/day)"
        ),
        "mask_mandate_loss": (
            f"${mask_cost:,.2f} USD ({'35 days at $10k/day' if mask_mandate_active else 'Inactive'})"
        ),
        "vaccination_campaign_cost": (
            f"${vaccine_cost:,.2f} USD ({total_vaccinated} doses at $100/dose + $50k setup)"
            if total_vaccinated > 0 else "$0.00 USD (Inactive)"
        ),
        "comprehensive_economic_cost": f"${total_cost:,.2f} USD",
        "cost_per_life_saved_estimate": (
            f"${total_cost / max(1, total_vaccinated) * 100:,.2f} USD"
            if total_vaccinated > 0 else "N/A"
        ),
    }
    return json.dumps(report, indent=2)


if __name__ == "__main__":
    mcp.run()
