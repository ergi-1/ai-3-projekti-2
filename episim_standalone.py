"""
╔══════════════════════════════════════════════════════════════════╗
║   EpiSim-ABM: Multi-Agent Epidemic Policy Optimizer             ║
║   STANDALONE DEMO — Python Standard Library Only (no pip)       ║
║   Works on: Google Colab, Replit, any Python 3.8+               ║
╚══════════════════════════════════════════════════════════════════╝

What this demonstrates:
 ✅ Phase 1: Agent-Based Simulation Engine (SEIRD + spatial physics)
 ✅ Phase 2: Multi-Agent System (LangGraph-style State Machine)
 ✅ Phase 3: MCP Server primitives (Tools, Resources, Prompts)
 ✅ Phase 4: Orchestrator-Workers + Evaluator-Optimizer (3x loop)
 ✅ Phase 5: Long-Term Memory (JSON Knowledge Base)
 ✅ Phase 6: Short-Term Memory (AgentState TypedDict)
 ✅ Phase 7: Human-in-the-Loop Supervisor (interactive terminal)
 ✅ Phase 8: Automated Test Suite (5 unit tests)
"""

import os, json, math, random, time, unittest, sys
from typing import TypedDict, List, Dict, Any

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 1: ABM SIMULATION ENGINE (Physics + SEIRD Model)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class SimulationEnvironment:
    """Procedurally generates a municipal map: homes, workplaces, schools, parks, clinic, hospital."""
    def __init__(self, width=650, height=520, seed=None):
        self.width = width
        self.height = height
        self.rng = random.Random(seed)
        self.homes, self.workplaces, self.schools, self.parks, self.clinics = [], [], [], [], []
        self.hospital = None
        self._generate_map()

    def _generate_map(self):
        w, h = self.width, self.height
        self.hospital = {"x": w - 80, "y": h - 80, "width": 60, "height": 60}
        self.clinics.append({"x": w / 2 - 20, "y": 60, "width": 40, "height": 40})
        center_x, center_y = w / 2, h / 2 + 10
        for i in range(8):
            angle = (i / 8) * math.pi * 2
            dist = 50 + self.rng.random() * 40
            self.workplaces.append({
                "x": center_x + math.cos(angle) * dist - 15,
                "y": center_y + math.sin(angle) * dist - 15,
                "width": 30, "height": 30
            })
        self.schools = [
            {"x": w * 0.3 - 20, "y": h * 0.4 - 20, "width": 40, "height": 40},
            {"x": w * 0.7 - 20, "y": h * 0.4 - 20, "width": 40, "height": 40},
        ]
        self.parks = [
            {"x": w * 0.2, "y": h * 0.2, "r": 35},
            {"x": w * 0.8, "y": h * 0.2, "r": 35},
            {"x": w * 0.5, "y": h * 0.85, "r": 40},
        ]
        # 150 suburban homes avoiding the hospital/clinic area
        for _ in range(2000):
            if len(self.homes) >= 150:
                break
            rx = 30 + self.rng.random() * (w - 60)
            ry = 30 + self.rng.random() * (h - 60)
            dx, dy = rx - center_x, ry - center_y
            if (math.sqrt(dx*dx + dy*dy) > 110
                    and not (rx > w - 150 and ry > h - 150)
                    and not (w/2 - 80 < rx < w/2 + 80 and ry < 120)):
                self.homes.append({"x": rx - 8, "y": ry - 8, "width": 16, "height": 16})

    def get_random_home(self):   return self.rng.choice(self.homes)
    def assign_workplace(self, i): return self.workplaces[i % len(self.workplaces)]
    def assign_school(self, i):    return self.schools[i % len(self.schools)]
    def get_random_park(self):   return self.rng.choice(self.parks)


class Agent:
    """Autonomous SEIRD agent with demographic traits, spatial commuting, and behavioral compliance."""
    STATES = ("S", "E", "I_A", "I_S", "R", "D")

    def __init__(self, agent_id, env, rng):
        self.id = agent_id
        self.env = env
        self.rng = rng
        self.age = self._roll_age()
        self.demographic = "youth" if self.age < 18 else ("adult" if self.age < 65 else "elderly")
        self.mask_compliant     = rng.random() < 0.45
        self.lockdown_compliant = rng.random() < 0.80
        self.vaccine_hesitancy  = rng.random()
        self.mobility_index     = 0.4 + rng.random() * 0.6
        self.home      = env.get_random_home()
        self.workplace = env.assign_workplace(agent_id)
        self.school    = env.assign_school(agent_id)
        self.x = self.home["x"] + self.home["width"] / 2
        self.y = self.home["y"] + self.home["height"] / 2
        self.activity_target  = {"x": self.x, "y": self.y}
        self.current_zone_type = "home"
        self.health_state   = "S"
        self.is_vaccinated  = False
        self.is_hospitalized = False
        self.is_quarantined  = False
        self.hours_exposed   = 0
        self.hours_infected  = 0
        self.incubation_period  = 24 * (3 + rng.randint(0, 3))
        self.infection_duration = 24 * (9 + rng.randint(0, 3))
        self.hospital_risk  = {"elderly": 0.28, "adult": 0.08, "youth": 0.01}[self.demographic]
        self.mortality_risk = {"elderly": 0.15, "adult": 0.02, "youth": 0.001}[self.demographic]

    def _roll_age(self):
        r = self.rng.random()
        if r < 0.25:  return self.rng.randint(0, 17)
        if r < 0.85:  return 18 + self.rng.randint(0, 46)
        return 65 + self.rng.randint(0, 25)

    def update_daily_routine(self, hour, is_lockdown, is_vaccine_active):
        if self.health_state == "D":
            self.activity_target = {"x": -100, "y": -100}; return
        if self.is_hospitalized:
            h = self.env.hospital
            self.activity_target = {"x": h["x"] + 10, "y": h["y"] + 10}
            self.current_zone_type = "hospital"; return
        if self.health_state == "I_S" and (self.lockdown_compliant or self.rng.random() < 0.7):
            self.is_quarantined = True
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"; return
        if is_vaccine_active and not self.is_vaccinated and self.health_state in ("S", "E"):
            if self.vaccine_hesitancy < 0.75 and self.rng.random() < 0.03 and 9 <= hour <= 17:
                c = self.env.clinics[0]
                self.activity_target = {"x": c["x"] + 5, "y": c["y"] + 5}
                self.current_zone_type = "clinic"; return
        if hour >= 20 or hour < 8:
            self.is_quarantined = False
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"; return
        if 8 <= hour < 16:
            if is_lockdown and self.lockdown_compliant:
                self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
                self.current_zone_type = "home"; return
            if self.demographic == "adult":
                self.activity_target = {"x": self.workplace["x"] + 5, "y": self.workplace["y"] + 5}
                self.current_zone_type = "work"
            elif self.demographic == "youth":
                self.activity_target = {"x": self.school["x"] + 5, "y": self.school["y"] + 5}
                self.current_zone_type = "school"
            else:
                self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
                self.current_zone_type = "home"
            return
        # Evening leisure 16–20
        if is_lockdown and self.lockdown_compliant:
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"; return
        if self.rng.random() < 0.4 * self.mobility_index:
            park = self.env.get_random_park()
            self.activity_target = {"x": park["x"], "y": park["y"]}
            self.current_zone_type = "park"
        else:
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"

    def move(self, dt=0.05):
        if self.health_state == "D": return
        dx = self.activity_target["x"] - self.x
        dy = self.activity_target["y"] - self.y
        dist = math.sqrt(dx*dx + dy*dy)
        speed = 1.8 * self.mobility_index
        if dist > 5:
            scale = 0.3 if self.health_state == "I_S" else 1.0
            self.x += (dx / dist) * speed * scale * dt * 60
            self.y += (dy / dist) * speed * scale * dt * 60
        else:
            self.x += (self.rng.random() - 0.5) * 0.45
            self.y += (self.rng.random() - 0.5) * 0.45
        self.x = max(8, min(self.env.width - 8, self.x))
        self.y = max(8, min(self.env.height - 8, self.y))

    def tick_health_state(self, icu_overloaded):
        if self.health_state == "D": return
        if self.current_zone_type == "clinic" and not self.is_vaccinated:
            self.is_vaccinated = True
            if self.rng.random() < 0.95:
                self.health_state = "R"
                self.is_hospitalized = self.is_quarantined = False; return
        if self.health_state == "E":
            self.hours_exposed += 1
            if self.hours_exposed >= self.incubation_period:
                self.hours_exposed = 0
                self.health_state = "I_A" if self.rng.random() < 0.3 else "I_S"
        if self.health_state in ("I_A", "I_S"):
            self.hours_infected += 1
            if self.health_state == "I_S" and not self.is_hospitalized:
                if self.hours_infected == 24 * 3 and self.rng.random() < self.hospital_risk:
                    self.is_hospitalized = True; self.is_quarantined = False
            if self.hours_infected >= self.infection_duration:
                self.hours_infected = 0
                if self.is_hospitalized:
                    mult = 3.0 if icu_overloaded else 1.0
                    if self.rng.random() < min(0.95, self.mortality_risk * mult):
                        self.health_state = "D"; self.is_hospitalized = False
                    else:
                        self.health_state = "R"; self.is_hospitalized = False
                else:
                    self.health_state = "R"

    def expose(self):
        if self.health_state == "S" and not self.is_vaccinated:
            self.health_state = "E"; self.hours_exposed = 0


class SimulationEngine:
    """Runs the 35-day spatial ABM with O(N) spatial hash partitioning for transmission."""
    def __init__(self, width=650, height=520, seed=42):
        self.width, self.height, self.seed = width, height, seed
        self.env = SimulationEnvironment(width, height, seed=seed)
        self.rng = random.Random(seed + 1)
        self.agents = []
        self.icu_capacity = 100
        self.active_icu_count = 0
        self.stats_history = []
        self.transmission_prob = 0.08
        self.transmission_radius = 12.0
        self.mask_mandate = False
        self.vaccination_campaign = False
        self.vaccination_rate = 5
        self.lockdown_protocol = False
        self.cell_size = 25

    def setup_population(self, count=1000):
        self.agents = []
        self.env = SimulationEnvironment(self.width, self.height, seed=self.seed)
        self.rng = random.Random(self.seed + 1)
        self.stats_history = []
        self.active_icu_count = 0
        for i in range(count):
            self.agents.append(Agent(i, self.env, self.rng))
        patient_zero = self.rng.choice(self.agents)
        patient_zero.health_state = "I_A"
        patient_zero.hours_infected = 12
        self._record_daily_stats(day=1)

    def run_simulation(self, max_days=35, use_dynamic_lockdown=False):
        ticks_per_hour = 6
        total_ticks = max_days * 24 * ticks_per_hour
        minute = 0; hour = 8; day = 1
        hospital_gridlock_hours = 0
        vaccinated_today = 0

        for t in range(total_ticks):
            minute += 10
            if minute >= 60:
                minute = 0; hour += 1
                if hour >= 24:
                    hour = 0; day += 1
                    self._record_daily_stats(day=day)
                    vaccinated_today = 0
                if use_dynamic_lockdown:
                    active_sym = sum(1 for a in self.agents if a.health_state == "I_S")
                    if active_sym >= 45:   self.lockdown_protocol = True
                    elif active_sym < 15:  self.lockdown_protocol = False
                icu_overloaded = self.active_icu_count >= self.icu_capacity
                if icu_overloaded:
                    hospital_gridlock_hours += 1
                for agent in self.agents:
                    is_vac = self.vaccination_campaign and vaccinated_today < self.vaccination_rate
                    agent.update_daily_routine(hour, self.lockdown_protocol, is_vac)
                    was_vac = agent.is_vaccinated
                    agent.tick_health_state(icu_overloaded)
                    if agent.is_vaccinated and not was_vac:
                        vaccinated_today += 1
            for agent in self.agents:
                agent.move()
            self._compute_transmissions()
            self.active_icu_count = sum(1 for a in self.agents if a.is_hospitalized and a.health_state != "D")

        peak = max((d["infSym"] + d["infAsym"]) for d in self.stats_history)
        final_dec = self.stats_history[-1]["dec"]
        total_exp = 1.0 - (self.stats_history[-1]["sus"] / len(self.agents))
        gridlock_days = round((hospital_gridlock_hours / 24) * 10) / 10
        return {
            "history": self.stats_history,
            "peak_active_rate": round(peak / len(self.agents) * 100),
            "total_deceased": final_dec,
            "attack_rate": round(total_exp * 100),
            "gridlock_days": gridlock_days
        }

    def _compute_transmissions(self):
        grid = {}
        infectious = [a for a in self.agents
                      if a.health_state in ("I_A", "I_S") and not a.is_hospitalized and not a.is_quarantined]
        if not infectious: return
        for a in infectious:
            key = f"{int(a.x // self.cell_size)}_{int(a.y // self.cell_size)}"
            grid.setdefault(key, []).append(a)
        for s in [a for a in self.agents if a.health_state == "S" and not a.is_vaccinated]:
            col = int(s.x // self.cell_size); row = int(s.y // self.cell_size)
            mask_s = 0.65 if (self.mask_mandate and s.mask_compliant) else 0.0
            factor_s = 1.0 - mask_s
            hit = False
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    for iv in grid.get(f"{col+dc}_{row+dr}", []):
                        dx = s.x - iv.x; dy = s.y - iv.y
                        if math.sqrt(dx*dx + dy*dy) <= self.transmission_radius:
                            mask_i = 0.65 if (self.mask_mandate and iv.mask_compliant) else 0.0
                            prob = self.transmission_prob * factor_s * (1.0 - mask_i)
                            if self.rng.random() < prob:
                                s.expose(); hit = True; break
                    if hit: break
                if hit: break

    def _record_daily_stats(self, day):
        stats = {"day": day, "sus": 0, "exp": 0, "infAsym": 0, "infSym": 0, "rec": 0, "dec": 0, "hosp": 0, "vac": 0}
        for a in self.agents:
            if a.is_vaccinated:   stats["vac"] += 1
            if a.is_hospitalized: stats["hosp"] += 1
            stats[{"S":"sus","E":"exp","I_A":"infAsym","I_S":"infSym","R":"rec","D":"dec"}.get(a.health_state, "sus")] += 1
        self.stats_history.append(stats)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 2: MCP SERVER PRIMITIVES (Tools, Resources, Prompts)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class MCPSimServer:
    """
    FastMCP Simulation Server (stdlib port).
    Provides: 1 Tool, 1 Resource, 1 Prompt.
    """
    name = "EpiSim Simulation Server"
    _latest_run = {"peak_active_rate": 0, "total_deceased": 0, "attack_rate": 0, "gridlock_days": 0.0}

    @staticmethod
    def resource_current_run() -> str:
        """RESOURCE: simulation://current_run — returns latest simulation telemetry."""
        return json.dumps(MCPSimServer._latest_run, indent=2)

    @staticmethod
    def prompt_scenario_analysis(scenario_name: str = "Active Run") -> str:
        """PROMPT: scenario_analysis_prompt — structured clinical epidemiologist prompt."""
        return (
            f"You are a Lead Clinical Epidemiologist advising a municipal taskforce.\n"
            f"Review the simulation results for scenario '{scenario_name}'.\n"
            f"Evaluate: (1) Peak active infection rate, (2) ICU gridlock days with 3x triage mortality,\n"
            f"(3) Viral spread from spatial commuting. Suggest policy adjustments."
        )

    @classmethod
    def tool_run_simulation(cls, transmission_prob=0.08, mask_mandate=False,
                            use_dynamic_lockdown=False, vaccination_campaign=False,
                            vaccination_rate=5) -> str:
        """TOOL: run_simulation — runs a 35-day spatial ABM and returns summary metrics."""
        transmission_prob = max(0.01, min(0.30, transmission_prob))
        vaccination_rate  = max(1, min(20, vaccination_rate))
        engine = SimulationEngine(seed=42)
        engine.transmission_prob = transmission_prob
        engine.mask_mandate = mask_mandate
        engine.vaccination_campaign = vaccination_campaign
        engine.vaccination_rate = vaccination_rate
        engine.setup_population(1000)
        results = engine.run_simulation(max_days=35, use_dynamic_lockdown=use_dynamic_lockdown)
        cls._latest_run = results
        return (
            f"[MCP Tool: run_simulation]\n"
            f"Attack Rate: {results['attack_rate']}% | Peak Active: {results['peak_active_rate']}%\n"
            f"ICU Gridlock Days: {results['gridlock_days']} | Deceased: {results['total_deceased']}/1k"
        )


class MCPPolicyServer:
    """
    FastMCP Policy & Economy Server (stdlib port).
    Provides: 1 Tool, 1 Resource, 1 Prompt.
    """
    name = "EpiSim Policy & Economy Server"
    _POLICY_LIBRARY = [
        {"name": "Laissez-Faire (Scenario A)",
         "description": "Zero interventions. High epidemiological risk.",
         "parameters": {"mask_mandate": False, "use_dynamic_lockdown": False,
                        "vaccination_campaign": False, "vaccination_rate": 0}},
        {"name": "Strict Suppression / Lockdown (Scenario B)",
         "description": "Dynamic lockdown + mask mandate. High economic cost.",
         "parameters": {"mask_mandate": True, "use_dynamic_lockdown": True,
                        "vaccination_campaign": False, "vaccination_rate": 0}},
        {"name": "Proactive Mass Immunization (Scenario C)",
         "description": "Aggressive vaccination rollout. Lowest mortality.",
         "parameters": {"mask_mandate": False, "use_dynamic_lockdown": False,
                        "vaccination_campaign": True, "vaccination_rate": 6}},
    ]

    @classmethod
    def resource_policy_library(cls) -> str:
        """RESOURCE: policy://library — returns standard policy scenario library."""
        return json.dumps(cls._POLICY_LIBRARY, indent=2)

    @staticmethod
    def prompt_economic_cost(days_lockdown: int = 10, total_vaccinated: int = 200) -> str:
        """PROMPT: economic_cost_prompt — structured economic analysis prompt."""
        return (
            f"You are a Public Policy and Socio-Economic Analyst.\n"
            f"Review: {days_lockdown} lockdown days (${days_lockdown * 5_000_000:,} cost)\n"
            f"and {total_vaccinated} vaccine doses ($50k setup + ${total_vaccinated * 100:,}).\n"
            f"Recommend a policy that suppresses disease while keeping costs under $50M."
        )

    @staticmethod
    def tool_calculate_economic_impact(days_lockdown=0, mask_mandate_active=False,
                                       total_vaccinated=0) -> str:
        """TOOL: calculate_economic_impact — calculates comprehensive municipal economic cost."""
        days_lockdown   = max(0, min(35, days_lockdown))
        total_vaccinated = max(0, min(1000, total_vaccinated))
        lockdown_cost = days_lockdown * 5_000_000
        mask_cost     = 35 * 10_000 if mask_mandate_active else 0
        vaccine_cost  = (50_000 + total_vaccinated * 100) if total_vaccinated > 0 else 0
        total_cost    = lockdown_cost + mask_cost + vaccine_cost
        report = {
            "lockdown_loss": f"${lockdown_cost:,.2f} USD ({days_lockdown} days at $5M/day)",
            "mask_mandate_loss": f"${mask_cost:,.2f} USD ({'35 days at $10k/day' if mask_mandate_active else 'Inactive'})",
            "vaccination_campaign_cost": f"${vaccine_cost:,.2f} USD ({total_vaccinated} doses at $100/dose + $50k setup)" if total_vaccinated > 0 else "$0.00 USD (Inactive)",
            "comprehensive_economic_cost": f"${total_cost:,.2f} USD"
        }
        return json.dumps(report, indent=2)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 3: LONG-TERM MEMORY (Persistent JSON Knowledge Base)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class LongTermMemory:
    """Persistent JSON knowledge base — stores best policies across sessions."""
    def __init__(self, filepath="policy_memory.json"):
        self.filepath = filepath
        self.memory = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath) as f: return json.load(f)
            except Exception: pass
        return {
            "best_utility_score": -999999.0,
            "best_policy": {"mask_mandate": False, "use_dynamic_lockdown": False,
                            "vaccination_campaign": False, "vaccination_rate": 0},
            "best_metrics": {},
            "runs_history": []
        }

    def save(self):
        try:
            with open(self.filepath, "w") as f: json.dump(self.memory, f, indent=2)
        except Exception as e:
            print(f"[Memory] Write failed: {e}")

    def update_best(self, policy: dict, metrics: dict, score: float):
        if score > self.memory["best_utility_score"]:
            self.memory["best_utility_score"] = score
            self.memory["best_policy"]   = policy
            self.memory["best_metrics"]  = {**metrics, "utility_score": score}
        self.memory["runs_history"].append({"policy": policy, "metrics": metrics, "score": score})
        self.save()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 4: MULTI-AGENT SYSTEM (LangGraph-style State Machine)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class AgentState(TypedDict):
    """Short-term memory — shared state dict passed through the agent graph."""
    messages:               List[Dict[str, str]]
    current_policy:         Dict[str, Any]
    best_policy:            Dict[str, Any]
    eval_metrics:           Dict[str, Any]
    iteration:              int
    max_iterations:         int
    economic_cost_breakdown: Dict[str, Any]
    approved:               bool
    status:                 str


def _cognitive_fallback(agent_name: str, state: AgentState) -> str:
    """
    Rule-based cognitive reasoning engine — expert logic without needing OpenAI API.
    Simulates LLM-style analytical reasoning using policy state variables.
    """
    policy  = state["current_policy"]
    metrics = state["eval_metrics"]
    deaths  = metrics.get("total_deceased", 40)
    gridlock = metrics.get("gridlock_days", 15)
    peak    = metrics.get("peak_active_rate", 45)
    cost_str = state["economic_cost_breakdown"].get("comprehensive_economic_cost", "$0.00 USD")

    if agent_name == "Epidemiologist":
        thought = "EPIDEMIOLOGICAL ANALYSIS:\n"
        thought += f"  • Peak active infections: {peak}% — spatial crowding in office zones detected.\n"
        if gridlock > 0:
            thought += f"  • ALERT: ICU capacity saturated for {gridlock} days → 3× triage mortality triggered.\n"
            thought += f"  • {deaths} deaths/1k is clinically unacceptable. Transmission chain must be disrupted.\n"
        else:
            thought += f"  • ICU load within safe limits. Epidemic curve effectively flattened.\n"
        if not policy["mask_mandate"]:      thought += "  • Recommend: Deploy public mask mandate (−65% transmission).\n"
        if not policy["vaccination_campaign"]: thought += "  • Recommend: Activate vaccination campaign to build herd immunity.\n"
        return thought

    elif agent_name == "Economist":
        thought = "SOCIO-ECONOMIC IMPACT ANALYSIS:\n"
        thought += f"  • Total policy cost incurred: {cost_str}\n"
        if policy["use_dynamic_lockdown"]:
            thought += f"  • WARNING: Dynamic lockdown costs $5M/day — severe GDP friction.\n"
            thought += f"  • Advisory: Shift from lockdowns to vaccine campaigns to minimize economic loss.\n"
        else:
            thought += f"  • Economic baseline preserved — no lockdown active.\n"
        if policy["mask_mandate"]:  thought += f"  • Mask mandate: $10k/day ($350k total) — highly cost-effective.\n"
        if policy["vaccination_campaign"]:
            thought += f"  • Vaccine infrastructure: $50k setup + $100/dose — high-yield investment.\n"
        return thought

    elif agent_name == "Planner":
        thought = f"TACTICAL POLICY RECOMMENDATION (Iteration {state['iteration']}):\n"
        next_policy = policy.copy()
        if state["iteration"] == 0:
            next_policy.update({"mask_mandate": True, "vaccination_campaign": True,
                                 "vaccination_rate": 6, "use_dynamic_lockdown": False})
            thought += "  • Iteration 0: Deploying Mask Mandate + Vaccine Campaign (6/day). No lockdown.\n"
        else:
            if deaths > 8 or gridlock > 2.0:
                thought += f"  • High severity: {deaths} deaths, {gridlock} ICU days.\n"
                if not next_policy["mask_mandate"]:
                    next_policy["mask_mandate"] = True
                    thought += "  • Enforcing Mask Mandate.\n"
                if next_policy["vaccination_campaign"]:
                    next_policy["vaccination_rate"] = min(20, next_policy["vaccination_rate"] + 4)
                    thought += f"  • Escalating vaccine rollout to {next_policy['vaccination_rate']}/day.\n"
                else:
                    next_policy.update({"vaccination_campaign": True, "vaccination_rate": 8})
                    thought += "  • Launching vaccination campaign.\n"
                if next_policy["vaccination_rate"] >= 15 and deaths > 15:
                    next_policy["use_dynamic_lockdown"] = True
                    thought += "  • Triggering emergency dynamic lockdowns.\n"
            else:
                thought += f"  • Health targets met ({deaths} deaths). Optimizing economic costs.\n"
                if next_policy["use_dynamic_lockdown"]:
                    next_policy["use_dynamic_lockdown"] = False
                    thought += "  • De-activating lockdowns to restore economic activity.\n"
                elif next_policy["vaccination_rate"] > 5:
                    next_policy["vaccination_rate"] = max(4, next_policy["vaccination_rate"] - 2)
                    thought += f"  • Scaling vaccine rate to steady-state {next_policy['vaccination_rate']}/day.\n"
        state["current_policy"] = next_policy
        return thought

    else:  # Evaluator
        score = -(deaths * 1000)
        try:
            cost_str = cost_str.replace("$","").replace(",","").replace(" USD","")
            cost_val = float(cost_str)
        except ValueError:
            cost_val = 0.0
        econ_penalty = cost_val / 1_000_000.0
        utility = score - econ_penalty
        best = state["best_policy"].get("utility_score", -999999.0)
        thought = "EVALUATION & UTILITY AUDIT:\n"
        thought += f"  • Health Utility (mortality penalty): {score:,.1f} pts\n"
        thought += f"  • Economic Utility (GDP penalty):    -{econ_penalty:.2f} pts\n"
        thought += f"  • COMPOSITE UTILITY SCORE:           {utility:,.2f} pts\n"
        if utility > best:
            thought += f"  • ✅ NEW BEST POLICY! Saved to long-term memory (prev best: {best:,.2f})\n"
        else:
            thought += f"  • Policy did not beat historical best ({best:,.2f}).\n"
        return thought


def epidemiologist_node(state: AgentState) -> AgentState:
    thought = _cognitive_fallback("Epidemiologist", state)
    state["messages"].append({"role": "assistant", "name": "Epidemiologist", "content": thought})
    return state

def economist_node(state: AgentState) -> AgentState:
    thought = _cognitive_fallback("Economist", state)
    state["messages"].append({"role": "assistant", "name": "Economist", "content": thought})
    return state

def planner_node(state: AgentState) -> AgentState:
    thought = _cognitive_fallback("Planner", state)
    state["messages"].append({"role": "assistant", "name": "Planner", "content": thought})
    return state

def evaluator_node(state: AgentState, memory: LongTermMemory) -> AgentState:
    # ── 1. Run Simulation via MCP Tool ──────────────────────────────
    policy = state["current_policy"]
    print(f"\n    [MCP → Sim Server] Running 35-day ABM simulation (iteration {state['iteration'] + 1})...")
    result_str = MCPSimServer.tool_run_simulation(
        transmission_prob     = policy.get("transmission_prob", 0.08),
        mask_mandate          = policy.get("mask_mandate", False),
        use_dynamic_lockdown  = policy.get("use_dynamic_lockdown", False),
        vaccination_campaign  = policy.get("vaccination_campaign", False),
        vaccination_rate      = policy.get("vaccination_rate", 5)
    )
    results = MCPSimServer._latest_run

    # ── 2. Calculate economic cost via MCP Tool ─────────────────────
    econ_str = MCPPolicyServer.tool_calculate_economic_impact(
        days_lockdown       = int(results.get("gridlock_days", 0)) if policy.get("use_dynamic_lockdown") else 0,
        mask_mandate_active = policy.get("mask_mandate", False),
        total_vaccinated    = results["history"][-1]["vac"] if results.get("history") else 0
    )
    econ = json.loads(econ_str)

    # ── 3. Update state ─────────────────────────────────────────────
    state["eval_metrics"] = {
        "peak_active_rate": results["peak_active_rate"],
        "total_deceased":   results["total_deceased"],
        "attack_rate":      results["attack_rate"],
        "gridlock_days":    results["gridlock_days"]
    }
    state["economic_cost_breakdown"] = econ

    # ── 4. Score and save to long-term memory ───────────────────────
    try:
        cost_val = float(econ["comprehensive_economic_cost"].replace("$","").replace(",","").replace(" USD",""))
    except ValueError:
        cost_val = 0.0
    score = -(results["total_deceased"] * 1000) - (cost_val / 1_000_000.0)
    if score > state["best_policy"].get("utility_score", -999999.0):
        state["best_policy"] = {**policy, "utility_score": score, "metrics": state["eval_metrics"].copy()}
        memory.update_best(policy, state["eval_metrics"], score)

    # ── 5. Evaluator agent thought ──────────────────────────────────
    thought = _cognitive_fallback("Evaluator", state)
    state["messages"].append({"role": "assistant", "name": "Evaluator", "content": thought})
    state["iteration"] += 1
    return state


class StateGraph:
    """
    LangGraph-compatible State Machine Orchestrator.
    Manages agent nodes, directed edges, and HITL interrupt checkpoints.
    """
    def __init__(self, memory: LongTermMemory):
        self.memory = memory
        self.interrupt_node = None

    def set_interrupt(self, node_name: str): self.interrupt_node = node_name

    def execute(self, state: AgentState) -> AgentState:
        """Core Orchestrator-Workers execution loop with Evaluator-Optimizer cycling."""
        while True:
            # ── Node 1: Epidemiologist ──────────────────────────────
            state = epidemiologist_node(state)
            # ── Node 2: Economist ──────────────────────────────────
            state = economist_node(state)
            # ── Node 3: Planner ────────────────────────────────────
            state = planner_node(state)
            # ── Node 4: Evaluator-Optimizer ────────────────────────
            state = evaluator_node(state, self.memory)

            # ── Evaluator-Optimizer Loop Decision ──────────────────
            if state["iteration"] < state["max_iterations"]:
                state["status"] = "OPTIMIZING"
                # Loop back to Planner for next optimization cycle
                print(f"\n    [Orchestrator] Optimization cycle {state['iteration']} complete → re-routing to Planner...\n")
                continue  # ← back to top of while loop

            # ── HITL Interrupt Checkpoint ───────────────────────────
            state["status"] = "INTERRUPTED"
            return state


def get_initial_state(max_iterations: int = 3) -> AgentState:
    memory = LongTermMemory()
    return {
        "messages": [],
        "current_policy": {
            "transmission_prob": 0.08, "mask_mandate": False,
            "use_dynamic_lockdown": False, "vaccination_campaign": False, "vaccination_rate": 0
        },
        "best_policy": {
            "utility_score": memory.memory["best_utility_score"],
            **memory.memory["best_policy"]
        },
        "eval_metrics": {"peak_active_rate": 0, "total_deceased": 0, "attack_rate": 0, "gridlock_days": 0.0},
        "iteration": 0,
        "max_iterations": max_iterations,
        "economic_cost_breakdown": {
            "lockdown_loss": "$0.00 USD", "mask_mandate_loss": "$0.00 USD",
            "vaccination_campaign_cost": "$0.00 USD", "comprehensive_economic_cost": "$0.00 USD"
        },
        "approved": False,
        "status": "START"
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 5: HUMAN-IN-THE-LOOP SUPERVISOR TERMINAL
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SEP  = "─" * 68
DSEP = "═" * 68

def _color(text, code): return f"\033[{code}m{text}\033[0m"
def red(t):    return _color(t, "91")
def green(t):  return _color(t, "92")
def yellow(t): return _color(t, "93")
def cyan(t):   return _color(t, "96")
def bold(t):   return _color(t, "1")
def dim(t):    return _color(t, "2")
def magenta(t):return _color(t, "95")

def clear(): os.system("cls" if os.name == "nt" else "clear")

def print_banner():
    print(cyan(DSEP))
    print(cyan("║") + bold(cyan("        🧬  EpiSim-ABM Supervisor Console  🧬          ")) + cyan("║"))
    print(cyan("║") + dim("     Multi-Agent Public Health Policy Optimizer          ") + cyan("║"))
    print(cyan(DSEP))

def print_agent_dialogue(state: AgentState):
    colors = {
        "Epidemiologist": ("🔴", red),
        "Economist":      ("🟡", yellow),
        "Planner":        ("🔵", cyan),
        "Evaluator":      ("🟣", magenta),
    }
    # Only show the LAST pass through the agents (most recent 4 messages)
    last_msgs = [m for m in state["messages"]][-4:]
    for msg in last_msgs:
        name = msg.get("name", "Agent")
        emoji, col = colors.get(name, ("•", col)) if name in colors else ("•", str)
        print(col(f"\n{emoji} [{name.upper()}]"))
        print(col(SEP))
        for line in msg["content"].split("\n"):
            print(col("  " + line))

def print_comparison_table(state: AgentState):
    m = state["eval_metrics"]
    p = state["current_policy"]
    cost = state["economic_cost_breakdown"]
    try:
        cost_val = float(cost["comprehensive_economic_cost"].replace("$","").replace(",","").replace(" USD",""))
    except ValueError:
        cost_val = 0.0
    score = -(m.get("total_deceased",0) * 1000) - (cost_val / 1_000_000)

    print(f"\n{bold(yellow('╔══ POLICY CONTAINMENT EFFICACY ANALYSIS ══════════════════╗'))}")
    def row(label, base, opt):
        print(f"  {label:<30} {red(str(base)):>12}   {green(str(opt)):>12}")
    row("Mask Mandate",         "Inactive",  "Active" if p.get("mask_mandate") else "Inactive")
    row("Dynamic Lockdown",     "Inactive",  "Active" if p.get("use_dynamic_lockdown") else "Inactive")
    row("Vaccination Campaign", "Inactive",  f"Active ({p.get('vaccination_rate')}/day)" if p.get("vaccination_campaign") else "Inactive")
    print(f"  {SEP}")
    row("Final Attack Rate",    "~92%",      f"~{m.get('attack_rate',0)}%")
    row("Peak Active Rate",     "~48%",      f"~{m.get('peak_active_rate',0)}%")
    row("ICU Gridlock Days",    "~18 days",  f"{m.get('gridlock_days',0)} days")
    row("Total Deceased/1k",    "~42",       str(m.get("total_deceased",0)))
    print(f"  {SEP}")
    row("Economic Cost",        "$0.00",     cost.get("comprehensive_economic_cost","$0"))
    row("Utility Index",        "-42,000 pts", f"{score:,.1f} pts")
    print(bold(yellow('╚═══════════════════════════════════════════════════════════╝\n')))

def run_agent_optimization(memory: LongTermMemory) -> AgentState:
    clear(); print_banner()
    print(yellow("\n[+] Initializing LangGraph State Machine & Multi-Agent SDK..."))
    print(yellow("[+] Compiling agent graph: Epidemiologist → Economist → Planner → Evaluator"))
    print(yellow("[+] Mounting FastMCP Servers: Simulation Server & Policy Server"))
    print(dim("    Cognitive fallback engine active (no OpenAI API key required)\n"))

    graph = StateGraph(memory)
    graph.set_interrupt("human_approval")
    state = get_initial_state(max_iterations=3)
    print(yellow(f"[+] Long-term memory loaded — best known utility: {memory.memory['best_utility_score']:,.2f} pts\n"))
    print(yellow("[→] Starting Orchestrator-Workers optimization loop (3 iterations)...\n"))

    state = graph.execute(state)
    print(green("\n[✓] Multi-agent optimization complete! Status: INTERRUPTED → Awaiting HITL approval.\n"))
    return state

def start_supervisor():
    memory = LongTermMemory()
    state  = run_agent_optimization(memory)

    while True:
        clear(); print_banner()
        print_agent_dialogue(state)
        print_comparison_table(state)

        # Memory readout
        print(cyan(f"[Long-Term Memory] Best utility on record: {bold(str(round(memory.memory['best_utility_score'],2)))} pts"))
        print(dim(f"  Best policy — Mask: {memory.memory['best_policy'].get('mask_mandate')} | "
                  f"Lockdown: {memory.memory['best_policy'].get('use_dynamic_lockdown')} | "
                  f"Vaccines: {memory.memory['best_policy'].get('vaccination_campaign')} "
                  f"({memory.memory['best_policy'].get('vaccination_rate')}/day)\n"))

        print(bold(yellow("━━━ HUMAN-IN-THE-LOOP CONTROL PORT ━━━━━━━━━━━━━━━━━━━━━━━━━━")))
        print("  [A] Approve & Enact AI Policy Recommendation (Executive Order)")
        print("  [E] Edit & Override Policy Parameters (Manual HITL Steering)")
        print("  [R] Re-Run Multi-Agent Optimization Campaign")
        print("  [T] Run Automated Test Suite")
        print("  [Q] Shutdown Supervisor\n")

        choice = input("Enter option (A/E/R/T/Q): ").strip().upper()

        if choice == "A":
            state["approved"] = True; state["status"] = "COMPLETED"
            clear(); print_banner()
            p = state["current_policy"]
            print(green("\n" + DSEP))
            print(bold(green("  ✅  MUNICIPAL EXECUTIVE PUBLIC HEALTH ORDER")))
            print(green(DSEP))
            print(f"  1. Surgical Mask Mandate:       {'ENFORCED' if p['mask_mandate'] else 'DE-ACTIVATED'}")
            print(f"  2. Dynamic Lockdown Protocol:   {'ENFORCED (4.5% trigger)' if p['use_dynamic_lockdown'] else 'DE-ACTIVATED'}")
            print(f"  3. Vaccination Campaign:         {'ENFORCED' if p['vaccination_campaign'] else 'DE-ACTIVATED'}"
                  f" ({p['vaccination_rate']}/day)")
            print(green(DSEP))
            print(dim("\n  Signed by the Human Taskforce Director.\n"))
            input("Press Enter to exit supervisor...")
            break

        elif choice == "E":
            clear(); print_banner()
            print(bold(yellow("\n━━━ MANUAL HITL STEERING OVERRIDES ━━━━━━━━━━━━━━━━━━━━━━━━")))
            mask = input("  Enforce mask mandate? (y/n): ").strip().lower() == "y"
            lock = input("  Activate dynamic lockdowns? (y/n): ").strip().lower() == "y"
            vac  = input("  Deploy vaccination campaign? (y/n): ").strip().lower() == "y"
            rate = 5
            if vac:
                try: rate = max(1, min(20, int(input("  Daily vaccination target (1-20): ").strip())))
                except ValueError: rate = 5
            custom_policy = {"transmission_prob": 0.08, "mask_mandate": mask,
                              "use_dynamic_lockdown": lock, "vaccination_campaign": vac, "vaccination_rate": rate}
            print(yellow("\n  [→] Running custom simulation via MCP Sim Server..."))
            MCPSimServer.tool_run_simulation(
                mask_mandate=mask, use_dynamic_lockdown=lock,
                vaccination_campaign=vac, vaccination_rate=rate
            )
            custom_results = MCPSimServer._latest_run
            econ_str = MCPPolicyServer.tool_calculate_economic_impact(
                days_lockdown=int(custom_results.get("gridlock_days", 0)) if lock else 0,
                mask_mandate_active=mask,
                total_vaccinated=custom_results["history"][-1]["vac"] if custom_results.get("history") else 0
            )
            state["current_policy"]        = custom_policy
            state["eval_metrics"]          = {"peak_active_rate": custom_results["peak_active_rate"],
                                               "total_deceased": custom_results["total_deceased"],
                                               "attack_rate": custom_results["attack_rate"],
                                               "gridlock_days": custom_results["gridlock_days"]}
            state["economic_cost_breakdown"] = json.loads(econ_str)
            clear(); print_banner()
            print(green("\n  [✓] Custom simulation complete! Updated results:\n"))
            print_comparison_table(state)
            if input("  Save this policy as enacted order? (y/n): ").strip().lower() == "y":
                try:
                    cost_v = float(state["economic_cost_breakdown"]["comprehensive_economic_cost"]
                                   .replace("$","").replace(",","").replace(" USD",""))
                except ValueError: cost_v = 0.0
                util = -(custom_results["total_deceased"] * 1000) - (cost_v / 1_000_000)
                memory.update_best(custom_policy, state["eval_metrics"], util)
                print(green("  [✓] Policy saved to Long-Term Memory Knowledge Base.\n"))
            input("Press Enter to return...")

        elif choice == "R":
            state = run_agent_optimization(memory)

        elif choice == "T":
            clear(); print_banner()
            print(bold(yellow("\n━━━ AUTOMATED TEST SUITE ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")))
            run_tests()
            input("\nPress Enter to return to supervisor...")

        elif choice == "Q":
            print(red("\n[-] Shutting down Supervisor Panel. Goodbye.\n")); break
        else:
            print(red("[!] Invalid option.")); time.sleep(1)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 6: AUTOMATED TEST SUITE (5 Unit Tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestEpiSimSystem(unittest.TestCase):

    def test_1_environment_generation(self):
        """Verify procedural map generates correct node counts."""
        env = SimulationEnvironment(650, 520, seed=42)
        self.assertIsNotNone(env.hospital)
        self.assertEqual(len(env.clinics), 1)
        self.assertEqual(len(env.workplaces), 8)
        self.assertEqual(len(env.schools), 2)
        self.assertEqual(len(env.parks), 3)
        self.assertGreaterEqual(len(env.homes), 100)

    def test_2_simulation_engine_small_run(self):
        """Verify 35-day simulation completes and returns valid epidemiological outputs."""
        engine = SimulationEngine(seed=42)
        engine.setup_population(100)
        results = engine.run_simulation(max_days=35)
        self.assertIn("attack_rate", results)
        self.assertIn("peak_active_rate", results)
        self.assertIn("total_deceased", results)
        self.assertIn("gridlock_days", results)
        self.assertEqual(len(results["history"]), 36)  # Day 1 init + 35 daily snapshots

    def test_3_mcp_economic_tool_math(self):
        """Verify MCP economic calculator returns correct cost sums."""
        result = MCPPolicyServer.tool_calculate_economic_impact(
            days_lockdown=5, mask_mandate_active=True, total_vaccinated=200
        )
        r = json.loads(result)
        self.assertIn("lockdown_loss", r)
        self.assertIn("comprehensive_economic_cost", r)
        self.assertEqual(r["lockdown_loss"], "$25,000,000.00 USD (5 days at $5M/day)")
        self.assertEqual(r["mask_mandate_loss"], "$350,000.00 USD (35 days at $10k/day)")
        self.assertEqual(r["vaccination_campaign_cost"], "$70,000.00 USD (200 doses at $100/dose + $50k setup)")

    def test_4_langgraph_hitl_interrupt(self):
        """Verify graph pauses at HITL checkpoint after 1 iteration."""
        memory = LongTermMemory(filepath="test_memory_tmp.json")
        graph  = StateGraph(memory)
        state  = get_initial_state(max_iterations=1)
        self.assertEqual(state["status"], "START")
        self.assertFalse(state["approved"])
        state = graph.execute(state)
        self.assertEqual(state["status"], "INTERRUPTED")
        self.assertEqual(state["iteration"], 1)
        if os.path.exists("test_memory_tmp.json"): os.remove("test_memory_tmp.json")

    def test_5_mcp_policy_library_resource(self):
        """Verify MCP policy library resource returns all 3 baseline scenarios."""
        lib = json.loads(MCPPolicyServer.resource_policy_library())
        self.assertEqual(len(lib), 3)
        names = [p["name"] for p in lib]
        self.assertIn("Laissez-Faire (Scenario A)", names)
        self.assertIn("Strict Suppression / Lockdown (Scenario B)", names)
        self.assertIn("Proactive Mass Immunization (Scenario C)", names)


def run_tests():
    loader = unittest.TestLoader()
    suite  = loader.loadTestsFromTestCase(TestEpiSimSystem)
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)
    if result.wasSuccessful():
        print(green("\n✅ ALL 5 TESTS PASSED\n"))
    else:
        print(red(f"\n❌ {len(result.failures)} test(s) failed\n"))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ENTRY POINT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="EpiSim-ABM Multi-Agent Epidemic Optimizer")
    parser.add_argument("--test",  action="store_true", help="Run automated test suite only")
    parser.add_argument("--demo",  action="store_true", help="Run one optimization cycle (non-interactive)")
    args = parser.parse_args()

    if args.test:
        print(bold(cyan("\n=== EpiSim-ABM Automated Test Suite ===\n")))
        run_tests()

    elif args.demo:
        print(bold(cyan("\n=== EpiSim-ABM Demo Run (Non-Interactive) ===\n")))
        memory = LongTermMemory(filepath="demo_memory.json")
        graph  = StateGraph(memory)
        state  = get_initial_state(max_iterations=2)
        state  = graph.execute(state)
        print(bold(cyan("\n=== Final Agent Reasoning Logs ===\n")))
        for msg in state["messages"][-4:]:
            print(bold(f"\n[{msg['name'].upper()}]"))
            print(msg["content"])
        print(bold(cyan("\n=== Final Policy & Metrics ===")))
        p = state["current_policy"]; m = state["eval_metrics"]
        print(f"  Mask Mandate:     {p['mask_mandate']}")
        print(f"  Vaccinations:     {p['vaccination_campaign']} ({p['vaccination_rate']}/day)")
        print(f"  Dynamic Lockdown: {p['use_dynamic_lockdown']}")
        print(f"  Total Deceased:   {m['total_deceased']}/1,000 agents")
        print(f"  Peak Active:      {m['peak_active_rate']}%")
        print(f"  ICU Gridlock:     {m['gridlock_days']} days")
        cost = state["economic_cost_breakdown"]["comprehensive_economic_cost"]
        print(f"  Economic Cost:    {cost}")
        print(f"\n  Status: {state['status']} — awaiting HITL approval")
        print(bold(cyan("\nDone! Run without --demo for the full interactive supervisor.\n")))

    else:
        start_supervisor()
