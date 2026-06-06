# EpiSim-ABM Architecture

This document describes the system architecture and data flow patterns of the Multi-Agent Public Health Policy Optimizer.

---

## 1. System Interaction Map

```mermaid
graph TD
    User([Human Supervisor]) -->|1. Run Launcher| Launch[run_system.bat]
    Launch -->|2. Select Option 2| HITL[hitl_supervisor.py]
    
    subgraph Multi-Agent Optimization Pipeline
        HITL -->|3. Compile Graph| StateGraph[state_graph.py]
        StateGraph -->|4. Retrieve Guidelines| Retriever[rag/retriever.py]
        Retriever -->|Search Query| DB[(ChromaDB / TF-IDF)]
        Retriever -->|5. Context Injected| State[AgentState TypedDict]
        
        StateGraph -->|6. Run Node| Epi[Epidemiologist Agent]
        Epi -->|Clinical Assessment| State
        
        StateGraph -->|7. Run Node| Eco[Economist Agent]
        Eco -->|Economic Assessment| State
        
        StateGraph -->|8. Run Node| Plan[Planner Agent]
        Plan -->|Policy Adjustments| State
        
        StateGraph -->|9. Run Node| Eval[Evaluator Agent]
        Eval -->|10. Deliberate Tasks| Crew[crew_coordinator.py]
        Crew -->|Kickoff Sequential Agents| Crew
        
        Eval -->|11. Run ABM Port| Physics[tools/simulation_engine.py]
        Eval -->|12. Compute Utility| Memory[(policy_memory.json)]
        
        StateGraph -->|13. Check Iteration < Max| Plan
    end
    
    StateGraph -->|14. Interrupt Checkpoint| HITL
    HITL -->|Approve / Reject / Feedback| User
```

---

## 2. Component Layout & Responsibilities

- **`tools/simulation_engine.py`**: A spatial agent-based simulator implementing the SEIRD (Susceptible, Exposed, Infectious-Asymptomatic, Infectious-Symptomatic, Recovered, Deceased) health model. Commutes agents between home, work, school, and parks. Compiles histories of infections, hospitalizations, deaths, and vaccinations.
- **`memory/short_term.py` & `workflows/state_schema.py`**: Manage the TypedDict `AgentState` flowing between node execution passes.
- **`memory/long_term.py`**: A cross-session persistent JSON database storing the best-known policies (the "champion policies") to seed subsequent optimization runs.
- **`rag/document_store.py`**: Controls the ChromaDB vector collections (with fallback to TF-IDF keyword indexing if chromadb library is unavailable).
- **`agents/personas.py`**: Contains specialist agent behaviors, instructions, and the cognitive reasoning fallback engine.
- **`mcp_servers/`**: Runs FastMCP protocol hooks providing execution endpoints for tools (simulations, economics, searches), resources (metadata, current telemetry logs), and prompt structures.
- **`workflows/hitl_supervisor.py`**: Interactive user-in-the-loop dashboard.
