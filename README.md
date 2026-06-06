# Multi-Agent AI Public Health Policy Optimizer

This is a production-grade, state-of-the-art **Multi-Agent AI Public Health Policy Optimizer** that models pathogen propagation inside a spatial municipal grid and uses a team of specialized AI agents to discover, score, and refine optimal public health intervention packages.

The project implements a complete **Orchestrator-Workers** + **Evaluator-Optimizer** multi-agent cognitive architecture, integrating **CrewAI** for role-based strategic deliberation, **LangGraph** patterns for stateful workflow execution, **Model Context Protocol (MCP)** servers for simulation tools, **ChromaDB RAG** for guideline injection, and a rich **Human-in-the-Loop (HITL)** supervisor dashboard.

---

## 🎯 Architecture Diagram

```mermaid
graph TD
    User([Human Supervisor]) -->|HITL Actions| HITL[hitl_supervisor.py]
    HITL -->|Configure & Start| Graph[state_graph.py]
    
    subgraph Multi-Agent State Machine (LangGraph-style)
        Graph -->|1. Inject RAG Context| RAG_Inject[rag/retriever.py]
        RAG_Inject -->|2. Analysis| Epi[Epidemiologist Agent]
        Epi -->|3. Fiscal Audit| Eco[Economist Agent]
        Eco -->|4. Strategic Plan| Plan[Planner Agent]
        Plan -->|5. Utility Evaluation| Eval[Evaluator Agent]
        Eval -->|6. Multi-Agent CrewAI Collaboration| Crew[crew_coordinator.py]
        Crew -->|Iterate / Optimize| Plan
    end

    subgraph Memory Layers
        State[AgentState TypedDict] <-->|Short-Term Working Memory| Graph
        JSON[policy_memory.json] <-->|Long-Term Champion Memory| Eval
        Chroma[ChromaDB Vector Store] <-->|RAG Reference Documents| RAG_Inject
    end

    subgraph FastMCP Servers
        SimServer[simulation_server.py] <-->|run_simulation Tool| Eval
        PolServer[policy_server.py] <-->|calculate_economic_impact Tool| Eval
    end

    Eval -->|Interrupt Checkpoint| HITL
```

---

## 💎 Features

- **Framework Synergy:** Integrates **LangGraph** (StateGraph pattern, interrupt checkpoints, cyclic edges, and TypedDict state) with **CrewAI** (role-based collaboration between Lead Epidemiologist, Socio-Economic Analyst, Policy Planner, and Evaluator).
- **RAG Integration (ChromaDB):** Ingests WHO pandemic response rules, CDC vaccine tier schedules, and lockdown IMF reports, using semantic search to inject reference context directly into the agent planning state.
- **Double FastMCP Servers:**
  - **Simulation Server:** Exposes 35-day spatial agent-based modeling (ABM) execution (`run_simulation` tool, `simulation://current_run` resource, `scenario_analysis_prompt` prompt).
  - **Policy & Economy Server:** Exposes fiscal impact calculations (`calculate_economic_impact` tool, `policy://library` resource, `economic_cost_prompt` prompt).
- **Interactive HITL Terminal Dashboard:** Beautiful Command Line Supervisor built with `rich` that supports four actions:
  - **Approve (A):** Formally enacts the AI-recommended policy under an Executive Order.
  - **Edit (E):** Overrides parameters manually to perform HITL simulation steering.
  - **Reject (R):** Rejects the policy and re-runs optimization with user constraints.
  - **Feedback (F):** Injects natural language guidance directly into the Planner's cognitive path.
- **Zero-Dependency Fallbacks:** Automatically degrades to standard library equivalents (TF-IDF retriever and cognitive fallback reasoning traces) if dependencies like ChromaDB, CrewAI, or OpenAI are not present.

---

## 📁 Repository Directory Structure

```
projekti 2 ai/
├── agents/
│   ├── __init__.py
│   ├── crew_coordinator.py    # CrewAI integration & sequential team kickoff
│   ├── epidemiologist.py      # Lead Clinical Epidemiologist CrewAgent
│   ├── economist.py           # Socio-Economic Analyst CrewAgent
│   ├── planner.py             # Public Health Policy Planner CrewAgent
│   ├── evaluator.py           # Policy Evaluator & Optimizer CrewAgent
│   └── personas.py            # Agent cognitive fallback engine & instruction prompts
├── workflows/
│   ├── __init__.py
│   ├── state_graph.py         # LangGraph StateGraph orchestrator with routing
│   ├── state_schema.py        # AgentState TypedDict schema definition
│   └── hitl_supervisor.py     # Command Line rich supervisor console
├── mcp_servers/
│   ├── __init__.py
│   ├── simulation_server.py   # FastMCP server for spatial simulation & RAG tools
│   └── policy_server.py       # FastMCP server for economic cost models & policy scenario lib
├── memory/
│   ├── __init__.py
│   ├── short_term.py          # Session context management (AgentState init)
│   └── long_term.py           # Cross-session JSON policy memory store
├── rag/
│   ├── __init__.py
│   ├── document_store.py      # ChromaDB Client wrapper with TF-IDF fallback
│   ├── ingestion.py           # WHO/CDC document chunker and vector ingestion
│   └── retriever.py           # Semantic query and context injection coordinator
├── tools/
│   ├── __init__.py
│   └── simulation_engine.py   # High-performance spatial SEIRD simulation physics
├── data/
│   └── knowledge_base/
│       └── policy_documents.py# Bundled WHO, CDC, and NBER markdown source texts
├── ui/                        # Web dashboard assets (HTML5 Canvas UI, curves, slides)
│   ├── index.html
│   ├── css/
│   └── js/
├── docs/                      # Extensive academic and defense documentation
│   ├── PROJECT_REPORT.md      # Full grading report covering design & findings
│   ├── ARCHITECTURE.md        # Detailed diagram mappings
│   └── DEMO_GUIDE.md          # 5-minute defense script & Q&A prep
├── tests/
│   ├── __init__.py
│   └── test_system.py         # 6-case automated test suite (Graph, MCP, RAG, Sim)
├── Dockerfile                 # Docker container specification
├── docker-compose.yml         # Containerized cluster orchestrator
├── run_system.bat             # Windows user launcher menu
├── requirements.txt           # Package dependencies list
└── .env.example               # Environmental configuration template
```

---

## 🚀 Getting Started

### 1. Requirements

Ensure you have **Python 3.8+** installed. Create a virtual environment and run the launcher:

```bash
run_system.bat
```

Select option `[2]` from the launcher to start the interactive supervisor.

### 2. Manual Installation

If you prefer installing dependencies manually:

```bash
pip install -r requirements.txt
```

### 3. Usage Commands

- **Start Interactive Supervisor:**
  ```bash
  python -m workflows.hitl_supervisor
  ```
- **Run Automated Test Suite:**
  ```bash
  python -m unittest tests/test_system.py
  ```
- **Start Simulation MCP Server:**
  ```bash
  python -m mcp_servers.simulation_server
  ```
- **Start Policy MCP Server:**
  ```bash
  python -m mcp_servers.policy_server
  ```
- **Run Standalone Zero-Dependency Demo:**
  ```bash
  python episim_standalone.py --demo
  ```

---

## 🐳 Running with Docker

You can run the full multi-agent cluster inside a Dockerized stack. Start the servers and launch the supervisor in interactive terminal mode:

```bash
docker-compose up --build
```
