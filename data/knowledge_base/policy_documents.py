"""
RAG Knowledge Base Documents
─────────────────────────────
Reference documents ingested by the RAG pipeline for context injection.
These are stored as markdown strings and inserted into ChromaDB.
"""

WHO_PANDEMIC_GUIDELINES = """
# WHO Pandemic Response Framework — Key Guidelines

## Source
World Health Organization, "Pandemic Influenza Risk Management" (2017) + COVID-19 adaptations (2021).

## Core Principles

### 1. Proportionality
Public health measures must be proportional to the assessed risk:
- Level 1 (Low): Surveillance, awareness campaigns
- Level 2 (Moderate): Mask mandates in enclosed spaces, testing ramp-up
- Level 3 (High): Social distancing, targeted mobility restrictions
- Level 4 (Severe): Dynamic lockdowns, accelerated vaccine deployment

### 2. Vaccination as Primary Containment Tool
The WHO recommends vaccination as the most cost-effective pandemic containment strategy:
- Priority groups: Healthcare workers → Elderly (65+) → High-risk adults → General population
- Target: 70% population coverage for herd immunity against respiratory pathogens
- Delivery rate: Minimum 2% of population per week for rapid curve suppression

### 3. ICU Capacity as a Key Trigger
Hospitalisation rates are the primary metric for escalating interventions:
- ICU occupancy > 75%: Implement mask mandates and reduce social mixing
- ICU occupancy > 90%: Trigger mobility restrictions
- ICU occupancy > 100% (overflow): Emergency lockdowns, triage protocols
- The 3× mortality multiplier in overflow ICUs is well-documented in literature

### 4. Non-Pharmaceutical Interventions (NPIs)
Effective NPIs ranked by evidence strength:
1. Vaccination (strongest evidence, lowest social cost)
2. Mask mandates (65-80% transmission reduction with surgical masks)
3. Quarantine of symptomatic cases (70-90% compliance assumed)
4. Dynamic lockdowns (last resort — high social and economic cost)

### 5. Economic Considerations
GDP impact of pandemic interventions (OECD estimates):
- Full national lockdown: -2% to -4% GDP per month
- Targeted mobility restrictions: -0.5% to -1% GDP per month
- Mask mandates only: Negligible GDP impact (<0.1%)
- Vaccination campaigns: Positive long-term GDP recovery driver
"""

CDC_VACCINATION_POLICY = """
# CDC Vaccination Policy Framework — Strategic Guidance

## Source
U.S. Centers for Disease Control and Prevention, "Vaccination Program Implementation Guidelines" (2022)

## Priority Tier System

### Tier 1 — Immediate Phase
- Healthcare and essential workers
- Residents of long-term care facilities (elderly)
- Immunocompromised individuals

### Tier 2 — Accelerated Phase  
- Adults aged 65+
- Adults with high-risk medical conditions
- Frontline essential workers

### Tier 3 — Community Phase
- All remaining adults (18-64)
- Adolescents and children (if approved)
- Vaccine-hesitant populations (outreach required)

## Vaccine Efficacy Parameters
- mRNA vaccines: 90-95% efficacy against symptomatic infection
- Protection against severe disease/ICU: 95-99%
- Duration of immunity: 6-12 months without boosters
- Cross-variant protection: 70-85% against variants of concern

## Rollout Rate Benchmarks
- Minimum effective rollout: 1% of population per day
- Optimal suppression rate: 2-3% of population per day  
- Herd immunity threshold (for R0=3): ~70% coverage
- Expected hesitancy rate: 15-25% of general population

## Economic ROI of Vaccination
Studies consistently show vaccination provides 5-10× ROI versus lockdown alternatives:
- Cost per dose: $15-$40 (procurement) + $60 (logistics/admin) = ~$100 total
- QALY saved per vaccination: $50,000-$200,000 in averted healthcare costs
- GDP recovery: Countries with 60%+ vaccination reached pre-pandemic GDP levels 9 months faster

## Supply Chain Logistics
- Cold chain requirements: -80°C to -20°C (mRNA vaccines)
- Setup infrastructure cost: $30,000-$75,000 per vaccination site
- Daily throughput per clinic: 300-1,500 doses depending on staffing
"""

ECONOMIC_IMPACT_LOCKDOWNS = """
# Economic Impact of Lockdown Policies — Research Summary

## Source
IMF Working Paper, "The Economic Effects of Pandemic Lockdowns" (2021)
NBER Research, "Macro and Micro Effects of COVID-19 Lockdowns" (2022)

## Direct Economic Costs

### Full National Lockdown
- GDP reduction: 2.5-5% per month of lockdown
- Employment impact: 10-15% temporary job loss
- Small business closures: 15-25% permanent closure rate after 3+ months
- Municipal tax revenue loss: $2M-$8M per day (city of 1M population)

### Partial/Dynamic Lockdown (Targeted Sectors)
- GDP reduction: 0.8-1.5% per month
- Employment impact: 4-7% temporary job loss
- More recoverable than full lockdown — supply chains remain partially active

### Cost Estimation Formula
Direct economic cost = 
  (Lost commercial productivity × working days affected) +
  (Government support payments × unemployed workers) +
  (Supply chain disruption premium) +
  (Long-term business closure multiplier)

Simplified municipal estimate: $4M-$6M per full lockdown day (city 1M pop.)

## Indirect/Social Costs
- Mental health crisis: 2-3× increase in anxiety/depression cases
- Education loss: 0.5-1.5% lifetime earning reduction per school year missed
- Domestic violence: 30-40% increase during strict lockdown periods
- Healthcare access: 15-20% reduction in non-COVID medical visits

## Lockdown vs. Vaccination Cost Comparison

### 30-Day Full Lockdown
- Direct cost: ~$150M (at $5M/day)
- Indirect cost: ~$50M-$100M
- Total: ~$200-$250M

### Mass Vaccination Campaign (1,000 doses/day × 30 days)
- Doses administered: 30,000
- Direct cost: $50k setup + $3M doses = $3.05M
- Achieves equivalent or better suppression at 1-2% of lockdown cost

## Policy Recommendation from Literature
Economic literature strongly favours vaccination over lockdowns as the primary
suppression strategy. The optimal policy combination is:
1. Mask mandates (near-zero economic cost, meaningful transmission reduction)
2. Aggressive vaccination rollout (high ROI, minimal social disruption)
3. Dynamic lockdowns only as temporary bridge when ICU overflow is imminent
4. Full lockdowns: last resort only, maximum 2-week duration

## Key Finding
Every 1% increase in vaccination coverage reduces lockdown probability by ~3.5%,
providing a clear economic incentive for frontloading vaccine investments.
"""
