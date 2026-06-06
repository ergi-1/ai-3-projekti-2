"""
EpiSim-ABM: High-Performance Python Agent-Based Simulation Engine
─────────────────────────────────────────────────────────────────
Replicates a spatial municipal coordinate grid, SEIRD biological state
loops, diurnal commute schedules, O(N) spatial-hash-partition transmission
dynamics, and triage ICU overflow mortality scaling.

Used by all agents via MCP tool calls and the evaluator optimizer loop.
"""

import math
import random
import logging

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# 1. SIMULATION ENVIRONMENT  (procedural municipal map)
# ─────────────────────────────────────────────────────────────────

class SimulationEnvironment:
    """
    Procedurally generates a 650×520 municipal grid containing:
      • 150 residential homes   • 8 downtown office towers
      • 2 academic schools      • 4 recreational parks
      • 1 public health clinic  • 1 hospital ICU (100 beds)
    """
    def __init__(self, width: int = 650, height: int = 520, seed: int = None):
        self.width = width
        self.height = height
        self.rng = random.Random(seed)
        self.homes, self.workplaces, self.schools, self.parks, self.clinics = [], [], [], [], []
        self.hospital = None
        self._generate_map()

    def _generate_map(self):
        w, h = self.width, self.height
        # Hospital ICU — bottom-right corner
        self.hospital = {"x": w - 80, "y": h - 80, "width": 60, "height": 60, "name": "City Medical Center ICU"}
        # Vaccination clinic — top-centre
        self.clinics.append({"x": w / 2 - 20, "y": 60, "width": 40, "height": 40, "name": "Public Health Clinic"})
        # Downtown office towers — radially clustered
        cx, cy = w / 2, h / 2 + 10
        for i in range(8):
            angle = (i / 8) * math.pi * 2
            dist = 50 + self.rng.random() * 40
            self.workplaces.append({
                "x": cx + math.cos(angle) * dist - 15,
                "y": cy + math.sin(angle) * dist - 15,
                "width": 30, "height": 30,
                "name": f"Office Tower {i + 1}"
            })
        # Schools flanking downtown
        self.schools = [
            {"x": w * 0.3 - 20, "y": h * 0.4 - 20, "width": 40, "height": 40, "name": "West District Academy"},
            {"x": w * 0.7 - 20, "y": h * 0.4 - 20, "width": 40, "height": 40, "name": "East District High"},
        ]
        # Recreational parks
        self.parks = [
            {"x": w * 0.2, "y": h * 0.2,  "r": 35, "name": "Sunset Meadows Park"},
            {"x": w * 0.8, "y": h * 0.2,  "r": 35, "name": "Lakeside Reserve"},
            {"x": w * 0.2, "y": h * 0.75, "r": 35, "name": "Greenwood Forest"},
            {"x": w * 0.5, "y": h * 0.85, "r": 40, "name": "Central Civic Plaza"},
        ]
        # 150 suburban homes (avoid hospital + clinic zones)
        for _ in range(2000):
            if len(self.homes) >= 150:
                break
            rx = 30 + self.rng.random() * (w - 60)
            ry = 30 + self.rng.random() * (h - 60)
            dx, dy = rx - cx, ry - cy
            in_hospital = rx > w - 150 and ry > h - 150
            in_clinic   = w / 2 - 80 < rx < w / 2 + 80 and ry < 120
            if math.sqrt(dx * dx + dy * dy) > 110 and not in_hospital and not in_clinic:
                self.homes.append({"x": rx - 8, "y": ry - 8, "width": 16, "height": 16, "id": len(self.homes)})

    def get_random_home(self):       return self.rng.choice(self.homes)
    def assign_workplace(self, idx): return self.workplaces[idx % len(self.workplaces)]
    def assign_school(self, idx):    return self.schools[idx % len(self.schools)]
    def get_random_park(self):       return self.rng.choice(self.parks)


# ─────────────────────────────────────────────────────────────────
# 2. AUTONOMOUS AGENT  (SEIRD + demographics + spatial movement)
# ─────────────────────────────────────────────────────────────────

class Agent:
    """
    Individual autonomous agent with:
      • Demographic profile (age, group, compliance, hesitancy)
      • Diurnal routine (home → work/school → leisure → home)
      • SEIRD biological state machine
      • O(N) spatial hash participation for transmission
    """
    STATES = ("S", "E", "I_A", "I_S", "R", "D")

    def __init__(self, agent_id: int, env: SimulationEnvironment, rng: random.Random):
        self.id  = agent_id
        self.env = env
        self.rng = rng

        # Demographics
        self.age         = self._roll_age()
        self.demographic = "youth" if self.age < 18 else ("adult" if self.age < 65 else "elderly")

        # Behavioral traits
        self.mask_compliant     = rng.random() < 0.45
        self.lockdown_compliant = rng.random() < 0.80
        self.vaccine_hesitancy  = rng.random()
        self.mobility_index     = 0.4 + rng.random() * 0.6

        # Location assignments
        self.home      = env.get_random_home()
        self.workplace = env.assign_workplace(agent_id)
        self.school    = env.assign_school(agent_id)

        # Spatial coordinates
        self.x = self.home["x"] + self.home["width"]  / 2 + (rng.random() - 0.5) * 5
        self.y = self.home["y"] + self.home["height"] / 2 + (rng.random() - 0.5) * 5
        self.activity_target   = {"x": self.x, "y": self.y}
        self.current_zone_type = "home"

        # Health state
        self.health_state    = "S"
        self.is_vaccinated   = False
        self.is_hospitalized = False
        self.is_quarantined  = False
        self.hours_exposed   = 0
        self.hours_infected  = 0
        self.incubation_period  = 24 * (3 + rng.randint(0, 3))   # 3–6 days
        self.infection_duration = 24 * (9 + rng.randint(0, 3))   # 9–12 days

        # Risk stratification by demographic
        _risk = {"elderly": (0.28, 0.15), "adult": (0.08, 0.02), "youth": (0.01, 0.001)}
        self.hospital_risk, self.mortality_risk = _risk[self.demographic]

    # ── Age roll ─────────────────────────────────────────────────
    def _roll_age(self) -> int:
        r = self.rng.random()
        if r < 0.25: return self.rng.randint(0, 17)
        if r < 0.85: return 18 + self.rng.randint(0, 46)
        return 65 + self.rng.randint(0, 25)

    # ── Diurnal routine scheduler ─────────────────────────────────
    def update_daily_routine(self, hour: int, is_lockdown: bool, is_vaccine_active: bool):
        if self.health_state == "D":
            self.activity_target = {"x": -100, "y": -100}
            return
        if self.is_hospitalized:
            h = self.env.hospital
            self.activity_target = {"x": h["x"] + 10 + self.rng.random() * (h["width"] - 20),
                                    "y": h["y"] + 10 + self.rng.random() * (h["height"] - 20)}
            self.current_zone_type = "hospital"
            return
        # Symptomatic self-isolation
        if self.health_state == "I_S" and (self.lockdown_compliant or self.rng.random() < 0.7):
            self.is_quarantined = True
            self.activity_target = {"x": self.home["x"] + 4 + self.rng.random() * (self.home["width"] - 8),
                                    "y": self.home["y"] + 4 + self.rng.random() * (self.home["height"] - 8)}
            self.current_zone_type = "home"
            return
        # Vaccine clinic visit
        if is_vaccine_active and not self.is_vaccinated and self.health_state in ("S", "E"):
            if self.vaccine_hesitancy < 0.75 and self.rng.random() < 0.03 and 9 <= hour <= 17:
                c = self.env.clinics[0]
                self.activity_target = {"x": c["x"] + 5 + self.rng.random() * (c["width"] - 10),
                                        "y": c["y"] + 5 + self.rng.random() * (c["height"] - 10)}
                self.current_zone_type = "clinic"
                return
        # Night (20:00–08:00) → home
        if hour >= 20 or hour < 8:
            self.is_quarantined = False
            self.activity_target = {"x": self.home["x"] + 4 + self.rng.random() * (self.home["width"] - 8),
                                    "y": self.home["y"] + 4 + self.rng.random() * (self.home["height"] - 8)}
            self.current_zone_type = "home"
            return
        # Day (08:00–16:00) → work / school / home
        if 8 <= hour < 16:
            if is_lockdown and self.lockdown_compliant:
                self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
                self.current_zone_type = "home"
                return
            if self.demographic == "adult":
                self.activity_target = {"x": self.workplace["x"] + 5 + self.rng.random() * (self.workplace["width"] - 10),
                                        "y": self.workplace["y"] + 5 + self.rng.random() * (self.workplace["height"] - 10)}
                self.current_zone_type = "work"
            elif self.demographic == "youth":
                self.activity_target = {"x": self.school["x"] + 5 + self.rng.random() * (self.school["width"] - 10),
                                        "y": self.school["y"] + 5 + self.rng.random() * (self.school["height"] - 10)}
                self.current_zone_type = "school"
            else:
                self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
                self.current_zone_type = "home"
            return
        # Evening (16:00–20:00) → park or home
        if is_lockdown and self.lockdown_compliant:
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"
            return
        if self.rng.random() < 0.4 * self.mobility_index:
            park = self.env.get_random_park()
            angle = self.rng.random() * math.pi * 2
            dist  = self.rng.random() * park["r"]
            self.activity_target = {"x": park["x"] + math.cos(angle) * dist,
                                    "y": park["y"] + math.sin(angle) * dist}
            self.current_zone_type = "park"
        else:
            self.activity_target = {"x": self.home["x"] + 4, "y": self.home["y"] + 4}
            self.current_zone_type = "home"

    # ── Spatial movement ─────────────────────────────────────────
    def move(self, dt: float = 0.05):
        if self.health_state == "D":
            return
        dx = self.activity_target["x"] - self.x
        dy = self.activity_target["y"] - self.y
        dist = math.sqrt(dx * dx + dy * dy)
        speed = 1.8 * self.mobility_index
        if dist > 5:
            scale = 0.3 if self.health_state == "I_S" else 1.0
            self.x += (dx / dist) * speed * scale * dt * 60
            self.y += (dy / dist) * speed * scale * dt * 60
        else:
            self.x += (self.rng.random() - 0.5) * 0.45
            self.y += (self.rng.random() - 0.5) * 0.45
        self.x = max(8, min(self.env.width  - 8, self.x))
        self.y = max(8, min(self.env.height - 8, self.y))

    # ── SEIRD biological state machine ────────────────────────────
    def tick_health_state(self, icu_overloaded: bool):
        if self.health_state == "D":
            return
        # Vaccine absorption at clinic
        if self.current_zone_type == "clinic" and not self.is_vaccinated:
            self.is_vaccinated = True
            if self.rng.random() < 0.95:
                self.health_state = "R"
                self.is_hospitalized = self.is_quarantined = False
                return
        # Exposed → Infectious
        if self.health_state == "E":
            self.hours_exposed += 1
            if self.hours_exposed >= self.incubation_period:
                self.hours_exposed = 0
                self.health_state = "I_A" if self.rng.random() < 0.3 else "I_S"
        # Infectious progression
        if self.health_state in ("I_A", "I_S"):
            self.hours_infected += 1
            if self.health_state == "I_S" and not self.is_hospitalized:
                if self.hours_infected == 24 * 3 and self.rng.random() < self.hospital_risk:
                    self.is_hospitalized = True
                    self.is_quarantined  = False
            if self.hours_infected >= self.infection_duration:
                self.hours_infected = 0
                if self.is_hospitalized:
                    excess_mult = 3.0 if icu_overloaded else 1.0
                    if self.rng.random() < min(0.95, self.mortality_risk * excess_mult):
                        self.health_state = "D"
                        self.is_hospitalized = False
                    else:
                        self.health_state = "R"
                        self.is_hospitalized = False
                else:
                    self.health_state = "R"

    def expose(self):
        """Transition a Susceptible agent to Exposed."""
        if self.health_state == "S" and not self.is_vaccinated:
            self.health_state  = "E"
            self.hours_exposed = 0


# ─────────────────────────────────────────────────────────────────
# 3. SIMULATION ENGINE  (clock loop + transmission sweep)
# ─────────────────────────────────────────────────────────────────

class SimulationEngine:
    """
    Runs the 35-day spatial ABM.

    Key features:
      • Deterministic seeding for reproducible results
      • O(N) spatial hash bucket transmission detection
      • Dynamic lockdown trigger / release thresholds
      • ICU triage overflow mortality multiplier (3×)
      • Configurable public health policy parameters
    """
    def __init__(self, width: int = 650, height: int = 520, seed: int = 42):
        self.width, self.height, self.seed = width, height, seed
        self.env  = SimulationEnvironment(width, height, seed=seed)
        self.rng  = random.Random(seed + 1)
        self.agents: list[Agent] = []

        # Triage capacity
        self.icu_capacity    = 100
        self.active_icu_count = 0
        self.stats_history: list[dict] = []

        # Adjustable policy parameters
        self.transmission_prob   = 0.08
        self.transmission_radius = 12.0
        self.mask_mandate        = False
        self.lockdown_protocol   = False
        self.vaccination_campaign = False
        self.vaccination_rate    = 5
        self.cell_size           = 25

    def setup_population(self, count: int = 1000):
        """Initialise a fresh population and seed Patient Zero."""
        self.agents = []
        self.env    = SimulationEnvironment(self.width, self.height, seed=self.seed)
        self.rng    = random.Random(self.seed + 1)
        self.stats_history   = []
        self.active_icu_count = 0

        for i in range(count):
            self.agents.append(Agent(i, self.env, self.rng))

        patient_zero = self.rng.choice(self.agents)
        patient_zero.health_state   = "I_A"
        patient_zero.hours_infected = 12
        self._record_daily_stats(day=1)
        logger.debug(f"Population of {count} agents initialised, seed={self.seed}")

    def run_simulation(self, max_days: int = 35, use_dynamic_lockdown: bool = False) -> dict:
        """
        Execute the full simulation loop.

        Returns
        -------
        dict with keys: history, peak_active_rate, total_deceased, attack_rate, gridlock_days
        """
        ticks_per_hour       = 6
        total_ticks          = max_days * 24 * ticks_per_hour
        hospital_gridlock_h  = 0
        vaccinated_today     = 0
        minute = 0; hour = 8; day = 1

        for _ in range(total_ticks):
            minute += 10
            if minute >= 60:
                minute = 0; hour += 1
                if hour >= 24:
                    hour = 0; day += 1
                    self._record_daily_stats(day=day)
                    vaccinated_today = 0

                # Dynamic lockdown toggle
                if use_dynamic_lockdown:
                    sym = sum(1 for a in self.agents if a.health_state == "I_S")
                    if   sym >= 45: self.lockdown_protocol = True
                    elif sym < 15:  self.lockdown_protocol = False

                icu_overloaded = self.active_icu_count >= self.icu_capacity
                if icu_overloaded:
                    hospital_gridlock_h += 1

                # Per-agent hourly update
                for agent in self.agents:
                    vac_ok = self.vaccination_campaign and vaccinated_today < self.vaccination_rate
                    agent.update_daily_routine(hour, self.lockdown_protocol, vac_ok)
                    was_vac = agent.is_vaccinated
                    agent.tick_health_state(icu_overloaded)
                    if agent.is_vaccinated and not was_vac:
                        vaccinated_today += 1

            # Movement + transmission
            for agent in self.agents:
                agent.move()
            self._compute_transmissions()
            self.active_icu_count = sum(1 for a in self.agents if a.is_hospitalized and a.health_state != "D")

        # Summarise
        peak_active  = max((d["infSym"] + d["infAsym"]) for d in self.stats_history)
        final_dec    = self.stats_history[-1]["dec"]
        total_exposed = 1.0 - (self.stats_history[-1]["sus"] / len(self.agents))
        gridlock_days = round((hospital_gridlock_h / 24) * 10) / 10

        return {
            "history":          self.stats_history,
            "peak_active_rate": round(peak_active / len(self.agents) * 100),
            "total_deceased":   final_dec,
            "attack_rate":      round(total_exposed * 100),
            "gridlock_days":    gridlock_days,
        }

    def _compute_transmissions(self):
        """O(N) spatial hash bucket transmission sweep."""
        grid = {}
        infectious = [a for a in self.agents
                      if a.health_state in ("I_A", "I_S") and not a.is_hospitalized and not a.is_quarantined]
        if not infectious:
            return
        for a in infectious:
            key = f"{int(a.x // self.cell_size)}_{int(a.y // self.cell_size)}"
            grid.setdefault(key, []).append(a)

        susceptible = [a for a in self.agents if a.health_state == "S" and not a.is_vaccinated]
        for s in susceptible:
            col = int(s.x // self.cell_size)
            row = int(s.y // self.cell_size)
            mask_s = 0.65 if (self.mask_mandate and s.mask_compliant) else 0.0
            factor_s = 1.0 - mask_s
            hit = False
            for dc in (-1, 0, 1):
                if hit: break
                for dr in (-1, 0, 1):
                    if hit: break
                    for iv in grid.get(f"{col + dc}_{row + dr}", []):
                        dx = s.x - iv.x; dy = s.y - iv.y
                        if math.sqrt(dx * dx + dy * dy) <= self.transmission_radius:
                            mask_i = 0.65 if (self.mask_mandate and iv.mask_compliant) else 0.0
                            prob   = self.transmission_prob * factor_s * (1.0 - mask_i)
                            if self.rng.random() < prob:
                                s.expose()
                                hit = True
                                break

    def _record_daily_stats(self, day: int):
        stats = {"day": day, "sus": 0, "exp": 0, "infAsym": 0, "infSym": 0, "rec": 0, "dec": 0, "hosp": 0, "vac": 0}
        _map  = {"S": "sus", "E": "exp", "I_A": "infAsym", "I_S": "infSym", "R": "rec", "D": "dec"}
        for a in self.agents:
            if a.is_vaccinated:   stats["vac"]  += 1
            if a.is_hospitalized: stats["hosp"] += 1
            stats[_map.get(a.health_state, "sus")] += 1
        self.stats_history.append(stats)
