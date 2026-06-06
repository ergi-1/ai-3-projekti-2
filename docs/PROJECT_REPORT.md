# EpiSim-ABM: Multi-Agent Epidemic Policy Optimizer
## Academic Project Report — Applied AI Course

**System Name:** EpiSim-ABM — Agent-Based Epidemic & Policy Simulator  
**Problem Domain:** Infectious Disease Public Health Policy Optimization  
**Frameworks:** LangGraph (State Graph Orchestrator) + CrewAI (Multi-Agent Team Coordinator)  
**Agentic Patterns:** Orchestrator-Workers + Evaluator-Optimizer Loop  
**Human-in-the-Loop:** Interactive Supervisor Dashboard with Approve, Edit, Reject, and Feedback actions
**RAG Ingestion:** ChromaDB Vector Database (with TF-IDF keyword fallback)

---

## 1. Problem Statement

Epidemic containment is a high-stakes, multi-dimensional optimization challenge. Municipal health authorities must balance two competing objectives simultaneously:

1. **Epidemiological containment** — minimizing infections, ICU overflow, and deaths
2. **Socio-economic preservation** — minimizing GDP losses from lockdowns and mandates

Traditional differential equation (SIR/SEIR) models assume homogeneous population mixing and offer no way to simulate individual behavioral compliance, spatial commuting, or demographic-specific risks. This makes them weak tools for real-world policy planning.

**EpiSim-ABM** solves this by combining:
- A high-fidelity spatial **Agent-Based Simulation** of 1,000 autonomous agents
- A **Multi-Agent AI Collaboration System** using CrewAI to coordinate specialized experts
- A stateful **LangGraph orchestrator** managing cycles and checkpoints
- A **ChromaDB RAG system** injecting guidelines from WHO, CDC, and economic research
- **FastMCP Servers** providing agents with structured access to data, tools, and prompts
- **Human-in-the-Loop checkpoints** for executive oversight, overrides, and feedback steering

---

## 2. System Architecture

### 2.1 Framework Selection & Synergy

Our architecture combines two complementary agentic frameworks:

- **LangGraph** (StateGraph pattern) governs the state transitions, cyclic optimization loops, and the Human-in-the-Loop interrupt checkpoints.
- **CrewAI** coordinates the sequential task execution of a structured team of AI agents. Inside the Evaluator node, the current policy and metrics are kicked off to the CrewAI team for detailed expert deliberation.

| Layer | Framework | Justification |
|---|---|---|
| State Orchestration | **LangGraph** | Robust state-machine routing, TypedDict short-term memory, and pause/resume interrupt checkpoints. |
| Role Collaboration | **CrewAI** | Structured role, goal, and backstory settings for specialist collaboration. |
| Vector Store | **ChromaDB** | Semantic vector search for WHO guidelines, CDC priority schedules, and economic models. |
| MCP Integration | **FastMCP** | Standalone server hosting for Tools, Resources, and Prompts. |
| Simulation Engine | **Custom Python ABM** | Spatial SEIRD physics with O(N) spatial partitioning. |
| HITL Dashboard | **Rich Terminal Console** | Command-Line control panel with table comparisons, colors, and live logs. |

### 2.2 Specialist Agent Personas

- **Lead Epidemiologist (Dr. Evelyn Vance):** Evaluates curves, transmission rates, and ICU overflow levels. Complains about the 3× triage mortality penalty.
- **Socio-Economic Analyst (Prof. Marcus Thorne):** Measures fiscal expenditures ($5M/day lockdowns, $10k/day masks, vaccine clinics).
- **Public Health Planner (Director Sarah Kincaid):** Harmonizes science and economy, adjust policy parameters.
- **Policy Evaluator (Executive Audit Committee):** Computes composite utility, manages memories, directs iterations.

### 2.3 Agentic Patterns

#### Pattern 1: Orchestrator-Workers
The orchestrator guides the workflow step-by-step:
```
RAG Context Injection → Epidemiologist → Economist → Planner → Evaluator (CrewAI kickoff)
```
Each node accesses and modifies the shared `AgentState` before passing control.

#### Pattern 2: Evaluator-Optimizer
The Evaluator triggers up to **3 iterations**:
1. Run ABM simulation with the Planner's parameters.
2. Ingest costs and score utility: `U = -(deaths × 1000) - (cost / 1M)`.
3. Save the champion policy in Long-Term Memory.
4. Route back to the Planner for parameter tuning.

---

## 3. RAG Knowledge Base

The RAG store is handled in `rag/document_store.py` using **ChromaDB**. When the simulation starts, three markdown files in `data/knowledge_base/` are chunked (500 chars, 100 overlap) and ingested:

1. **WHO Pandemic Response Framework:** Outlines proportionality and ICU triggers.
2. **CDC Vaccination Policy Framework:** Specifies priority tiers (elderly first) and vaccine setup costs.
3. **Economic Impact of Lockdowns:** Compares cost of a 30-day lockdown ($150M) to a vaccination campaign ($3M).

Before the Epidemiologist runs, `rag/retriever.py` searches the collection using terms from the current policy and metrics, injecting a snippet with citations into `AgentState["rag_context"]` to inform agent recommendations.

---

## 4. MCP Servers

The project utilizes two separate FastMCP servers located in `mcp_servers/`:

### 4.1 Simulation Server (`simulation_server.py`)
- **Tool:** `run_simulation(transmission_prob, mask_mandate, use_dynamic_lockdown, vaccination_campaign, vaccination_rate)` runs 35-day spatial ABM and returns results.
- **Tool:** `search_policy_documents(query)` exposes semantic search over the knowledge base.
- **Resource:** `simulation://current_run` exposes the JSON data of the last simulation.
- **Resource:** `knowledge://documents` exposes metadata of loaded documents.
- **Prompt:** `scenario_analysis_prompt` helps model clinical analyses.

### 4.2 Policy & Economy Server (`policy_server.py`)
- **Tool:** `calculate_economic_impact(days_lockdown, mask_mandate_active, total_vaccinated)` outputs JSON cost breakdown.
- **Resource:** `policy://library` lists baseline scenarios (Scenario A: Free spread, Scenario B: Lockdown, Scenario C: Vaccines).
- **Prompt:** `economic_cost_prompt` frames financial policy choices.

---

## 5. Human-in-the-Loop (HITL) Dashboard

At `state["status"] == "INTERRUPTED"`, the graph pauses. The supervisor CLI displays:
1. **Approve (A):** Issues a signed Executive Order enacting the policy.
2. **Edit (E):** Lets the supervisor input parameters, runs custom ABM, and updates memory.
3. **Reject (R):** Requests feedback, resets iterations, and restarts optimization with injected constraints.
4. **Feedback (F):** Injects natural language notes to guide the Planner.

---

## 6. Simulation Efficacy Findings

Scenarios run for 35 days with 1,000 agents:

| Metric | Laissez-Faire (Scenario A) | Strictly Lockdown (Scenario B) | Mass Immunisation (Scenario C) |
|---|---|---|---|
| Attack Rate | ~92% | ~55% | ~18% |
| Peak Active Rate | ~48% | ~22% | ~8% |
| ICU Gridlock | ~18 days | ~2 days | 0 days |
| Deceased | ~42 / 1k | ~12 / 1k | ~2 / 1k |
| Economic Cost | $0 | ~$35,000,000 | ~$1,200,000 |
| **Utility Score** | **-42,000** | **-12,035** | **-3,200** ✅ |

**Conclusion:** Vaccination combined with mask mandates yields the highest utility. The AI agents quickly discover this and drop dynamic lockdowns to optimize the composite score.
