"""
AgentState Schema Definition
────────────────────────────
Defines the AgentState TypedDict schema representing the shared context
and short-term memory that flows between agents in the LangGraph state machine.
"""

from typing import TypedDict, List, Dict, Any


class AgentState(TypedDict):
    """
    Shared working-memory passed through the agent state graph.

    Fields
    ------
    messages:                Accumulated agent conversation history
    current_policy:          Active policy configuration being evaluated
    best_policy:             Highest-scoring policy found in this session
    eval_metrics:            Latest simulation epidemiological results
    economic_cost_breakdown: Itemised municipal cost breakdown
    rag_context:             Retrieved policy documents injected as context
    iteration:               Current Evaluator-Optimizer cycle index
    max_iterations:          Maximum number of optimization cycles
    human_feedback:          Optional free-text feedback from HITL supervisor
    approved:                Whether human has approved the final policy
    status:                  Graph execution status string
    """
    messages:                 List[Dict[str, str]]
    current_policy:           Dict[str, Any]
    best_policy:              Dict[str, Any]
    eval_metrics:             Dict[str, Any]
    economic_cost_breakdown:  Dict[str, Any]
    rag_context:              str
    iteration:                int
    max_iterations:           int
    human_feedback:           str
    approved:                 bool
    status:                   str
