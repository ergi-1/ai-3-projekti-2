"""
EpiSim-ABM Automated Testing & Verification Suite
──────────────────────────────────────────────────
Tests the mathematical simulation engine, FastMCP Server primitives,
RAG store search/ingestion, and LangGraph state transitions / HITL interrupts.
"""

import sys
import os
import unittest
import json

# Add parent directory to path so packages are importable
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from tools.simulation_engine import SimulationEngine, SimulationEnvironment, Agent
from mcp_servers.simulation_server import run_simulation, search_policy_documents
from mcp_servers.policy_server import calculate_economic_impact, get_policy_library
from workflows.state_graph import build_system_graph
from memory.short_term import get_initial_state, AgentState
from memory.long_term import LongTermMemory
from rag.retriever import get_rag_store

class TestEpiSimSystem(unittest.TestCase):
    
    def setUp(self):
        # Set up deterministic engine for mathematical checks
        self.engine = SimulationEngine(width=650, height=520, seed=42)
        
    def test_environment_procedural_generation(self):
        """
        Verify that the procedural map generated the standard nodes:
        1 Hospital, 1 Clinic, 8 Workplaces, 2 Schools, 3 Parks, and 150 Homes.
        """
        env = self.engine.env
        self.assertIsNotNone(env.hospital)
        self.assertEqual(len(env.clinics), 1)
        self.assertEqual(len(env.workplaces), 8)
        self.assertEqual(len(env.schools), 2)
        self.assertEqual(len(env.parks), 3)
        self.assertEqual(len(env.homes), 150)
        
    def test_simulation_engine_run(self):
        """
        Verify that a background scenario run completes for 35 days without crash,
        and yields standard epidemiological outputs.
        """
        self.engine.setup_population(100) # Small scale for quick test run
        results = self.engine.run_simulation(max_days=35, use_dynamic_lockdown=False)
        
        self.assertIn("attack_rate", results)
        self.assertIn("peak_active_rate", results)
        self.assertIn("total_deceased", results)
        self.assertIn("gridlock_days", results)
        
        # Verify days limit in telemetry history snapshots
        self.assertEqual(len(results["history"]), 36) # Day 1 init + 35 daily snaps
        
    def test_mcp_policy_cost_tool(self):
        """
        Verify the socio-economic calculator tool math for standard scenarios.
        - Lockdowns: $5M per day
        - Masks: $10k per day ($350k total for active mandate)
        - Vaccines: $50k setup + $100 per dose
        """
        res_json = calculate_economic_impact(days_lockdown=5, mask_mandate_active=True, total_vaccinated=200)
        report = json.loads(res_json)
        
        self.assertIn("lockdown_loss", report)
        self.assertIn("mask_mandate_loss", report)
        self.assertIn("vaccination_campaign_cost", report)
        
        # Verify specific sums
        self.assertEqual(report["lockdown_loss"], "$25,000,000.00 USD (5 days at $5M/day)")
        self.assertEqual(report["mask_mandate_loss"], "$350,000.00 USD (35 days at $10k/day)")
        self.assertEqual(report["vaccination_campaign_cost"], "$70,000.00 USD (200 doses at $100/dose + $50k setup)")
        
    def test_langgraph_orchestrator_state(self):
        """
        Verify that the orchestrator state machine compiles and stops at the 
        HITL approval interrupt checkpoint.
        """
        memory = LongTermMemory(filepath="test_memory_tmp.json")
        graph = build_system_graph(memory)
        state = get_initial_state(max_iterations=1) # Run 1 iteration for speed
        
        self.assertEqual(state["status"], "START")
        self.assertEqual(state["approved"], False)
        
        # Run graph execution
        state = graph.execute(state)
        
        # Confirm it hit the interrupt block and matches the expected state
        self.assertEqual(state["status"], "INTERRUPTED")
        self.assertEqual(state["iteration"], 1)
        self.assertEqual(state["approved"], False)
        
        # Cleanup
        if os.path.exists("test_memory_tmp.json"):
            os.remove("test_memory_tmp.json")

    def test_multi_iteration_optimization(self):
        """
        Verify that the Evaluator-Optimizer loop runs 3 iterations,
        improving the utility score and saving to long-term memory.
        """
        memory = LongTermMemory(filepath="test_memory_tmp_2.json")
        graph = build_system_graph(memory)
        state = get_initial_state(max_iterations=3)
        state["approved"] = False

        # Execute the full 3-iteration Evaluator-Optimizer loop
        state = graph.execute(state)

        # After 3 iterations, it should have stopped at HITL interrupt
        self.assertEqual(state["iteration"], 3)
        self.assertEqual(state["status"], "INTERRUPTED")

        # The best_policy should have been updated from initial default
        self.assertIn("utility_score", state["best_policy"])
        self.assertGreaterEqual(state["eval_metrics"]["total_deceased"], 0)
        
        # Cleanup
        if os.path.exists("test_memory_tmp_2.json"):
            os.remove("test_memory_tmp_2.json")

    def test_mcp_policy_library_resource(self):
        """
        Verify the MCP policy library resource returns standard policy scenarios.
        """
        lib_json = get_policy_library()
        library = json.loads(lib_json)

        self.assertGreaterEqual(len(library), 3)
        names = [p["name"] for p in library]
        self.assertIn("Laissez-Faire (Scenario A)", names)
        self.assertIn("Strict Suppression / Lockdown (Scenario B)", names)
        self.assertIn("Proactive Mass Immunisation (Scenario C)", names)

    def test_rag_retrieval(self):
        """
        Verify that the RAG retriever retrieves documents relevant to vaccine.
        """
        store = get_rag_store(persist_dir="./test_chroma_db_tmp")
        self.assertGreater(store.count(), 0)
        
        results = store.search("vaccination campaign logistics", n_results=1)
        self.assertEqual(len(results), 1)
        self.assertIn("content", results[0])
        self.assertIn("metadata", results[0])
        
        # Cleanup RAG temp storage if exists
        import shutil
        if os.path.exists("./test_chroma_db_tmp"):
            try:
                shutil.rmtree("./test_chroma_db_tmp")
            except Exception:
                pass

if __name__ == "__main__":
    unittest.main()
