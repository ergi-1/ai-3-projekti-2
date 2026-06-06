"""
Human-in-the-Loop (HITL) Supervisor Terminal Dashboard
────────────────────────────────────────────────────────
An interactive Rich terminal interface that serves as the
human oversight and control layer for the multi-agent system.

HITL Actions supported:
  [A] APPROVE   — Formally enact the AI-recommended policy
  [E] EDIT      — Manual parameter override + re-simulation
  [R] REJECT    — Reject policy and re-run optimization with constraints
  [F] FEEDBACK  — Inject free-text feedback into agent reasoning
  [T] TEST      — Run automated test suite
  [Q] QUIT      — Exit supervisor

This mirrors the LangGraph checkpoint / resume pattern:
  - INTERRUPTED state → human makes decision → COMPLETED or re-run
"""

import sys
import os
import json
import time
import logging

logger = logging.getLogger(__name__)

# ── Rich terminal UI ──────────────────────────────────────────────
try:
    from rich.console import Console
    from rich.panel   import Panel
    from rich.table   import Table
    from rich.text    import Text
    from rich.progress import SpinnerColumn, Progress, TextColumn
    from rich.rule    import Rule
    from rich.columns import Columns
    _RICH = True
except ImportError:
    _RICH = False

# ── Project modules ───────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from memory.short_term   import get_initial_state, AgentState
from memory.long_term    import LongTermMemory
from workflows.state_graph import build_system_graph
from tools.simulation_engine import SimulationEngine

# ─────────────────────────────────────────────────────────────────
# CONSOLE SETUP
# ─────────────────────────────────────────────────────────────────

if _RICH:
    console = Console()
else:
    class _FallbackConsole:
        def print(self, *args, **kw): print(*args)
        def rule(self, t="", *a, **k): print(f"\n{'='*60}\n{t}\n{'='*60}")
        def status(self, msg, **kw):
            import contextlib
            @contextlib.contextmanager
            def _ctx():
                print(msg); yield
            return _ctx()
    console = _FallbackConsole()

# ANSI colour helpers (used when Rich unavailable)
def _c(code, t): return f"\033[{code}m{t}\033[0m"
def red(t):    return _c("91", t)
def green(t):  return _c("92", t)
def yellow(t): return _c("93", t)
def cyan(t):   return _c("96", t)
def magenta(t):return _c("95", t)
def bold(t):   return _c("1",  t)
def dim(t):    return _c("2",  t)


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


# ─────────────────────────────────────────────────────────────────
# BANNER
# ─────────────────────────────────────────────────────────────────

def print_banner():
    if _RICH:
        txt = Text()
        txt.append("🧬 EpiSim-Optimizer 🧬\n", style="bold cyan")
        txt.append("Applied AI — Multi-Agent Public Health Policy Control Centre", style="italic white")
        console.print(Panel(txt, border_style="bold cyan",
                            title="[bold yellow]TASKFORCE SUPERVISOR CONSOLE[/bold yellow]",
                            title_align="center"))
    else:
        SEP = "═" * 68
        print(cyan(SEP))
        print(cyan("║") + bold(cyan("        🧬  EpiSim-ABM Supervisor Console  🧬          ")) + cyan("║"))
        print(cyan("║") + dim("     Multi-Agent Public Health Policy Optimizer          ") + cyan("║"))
        print(cyan(SEP))


# ─────────────────────────────────────────────────────────────────
# AGENT DIALOGUE DISPLAY
# ─────────────────────────────────────────────────────────────────

AGENT_STYLES = {
    "Epidemiologist": ("🔴", "bright_red",     "Dr. Evelyn Vance (Lead Epidemiologist)"),
    "Economist":      ("🟡", "bright_yellow",  "Prof. Marcus Thorne (Socio-Economic Analyst)"),
    "Planner":        ("🔵", "bright_cyan",    "Director Sarah Kincaid (Policy Planner)"),
    "Evaluator":      ("🟣", "bright_magenta", "Executive Audit Committee (Evaluator)"),
    "CrewAI Team":    ("🤖", "green",          "CrewAI Multi-Agent Team Coordination"),
}

def display_agent_dialogues(state: AgentState, last_n: int = 5):
    """Render the most recent agent messages."""
    if _RICH:
        console.rule("[bold cyan]Agent Collaboration — Reasoning Traces[/bold cyan]")
    else:
        print(cyan("\n" + "─" * 68))
        print(cyan("Agent Collaboration — Reasoning Traces"))
        print(cyan("─" * 68))

    messages = [m for m in state["messages"]][-last_n:]
    for msg in messages:
        name    = msg.get("name", "Agent")
        content = msg.get("content", "")
        emoji, color, full_name = AGENT_STYLES.get(name, ("•", "white", name))

        if _RICH:
            console.print(Panel(
                content,
                border_style=color,
                title=f"{emoji} [bold white]{full_name}[/bold white]",
                title_align="left",
                width=100,
            ))
            console.print()
        else:
            print(f"\n{emoji} [{name.upper()}] — {full_name}")
            print("─" * 60)
            for line in content.split("\n"):
                print("  " + line)


# ─────────────────────────────────────────────────────────────────
# COMPARISON TABLE
# ─────────────────────────────────────────────────────────────────

def display_comparison_table(state: AgentState, override_policy: dict = None, override_metrics: dict = None):
    """Render a side-by-side Policy Containment Efficacy Analysis table."""
    policy  = override_policy  or state["current_policy"]
    metrics = override_metrics or state["eval_metrics"]
    cost    = state["economic_cost_breakdown"]

    try:
        cost_val = float(cost["comprehensive_economic_cost"].replace("$","").replace(",","").replace(" USD",""))
    except (ValueError, KeyError):
        cost_val = 0.0
    score    = -(metrics.get("total_deceased", 0) * 1000) - (cost_val / 1_000_000)

    if _RICH:
        table = Table(
            title="[bold yellow]POLICY CONTAINMENT EFFICACY ANALYSIS[/bold yellow]",
            show_header=True, header_style="bold magenta"
        )
        table.add_column("Metric",                     style="bold white", width=28)
        table.add_column("Scenario A\n(No Intervention)", style="red",   justify="center", width=22)
        table.add_column("AI-Optimised Policy",         style="green",  justify="center", width=28)

        mask_s    = "[bold green]Active[/bold green]"    if policy.get("mask_mandate")         else "[bold red]Inactive[/bold red]"
        lock_s    = "[bold green]Active[/bold green]"    if policy.get("use_dynamic_lockdown") else "[bold red]Inactive[/bold red]"
        vac_rate  = policy.get("vaccination_rate", 0)
        vac_s     = f"[bold green]Active ({vac_rate}/day)[/bold green]" if policy.get("vaccination_campaign") else "[bold red]Inactive[/bold red]"

        table.add_row("Mask Mandate",         "Inactive", mask_s)
        table.add_row("Dynamic Lockdown",     "Inactive", lock_s)
        table.add_row("Vaccination Campaign", "Inactive", vac_s)
        table.add_section()

        ar   = metrics.get("attack_rate",      0)
        peak = metrics.get("peak_active_rate", 0)
        grid = metrics.get("gridlock_days",    0)
        dec  = metrics.get("total_deceased",   0)

        p_col = "red" if peak > 30 else ("yellow" if peak > 15 else "green")
        g_col = "red" if grid > 5  else ("yellow" if grid > 0  else "green")
        d_col = "red" if dec  > 25 else ("yellow" if dec  > 5  else "green")

        table.add_row("Final Attack Rate",       "~92%",      f"{ar}%")
        table.add_row("Peak Active Rate",        "~48%",      f"[{p_col}]{peak}%[/{p_col}]")
        table.add_row("ICU Gridlock Days",       "~18 days",  f"[{g_col}]{grid} days[/{g_col}]")
        table.add_row("Total Deceased / 1k",     "~42",       f"[{d_col}]{dec}[/{d_col}]")
        table.add_section()
        table.add_row("Economic Cost",           "$0.00",     f"[yellow]{cost.get('comprehensive_economic_cost','$0')}[/yellow]")
        u_col = "bold green" if score > -15000 else "bold yellow"
        table.add_row("Utility Index",           "-42,000 pts", f"[{u_col}]{score:,.1f} pts[/{u_col}]")
        console.print(table)
        console.print()
    else:
        SEP = "─" * 68
        print(f"\n{bold(yellow('┌── POLICY CONTAINMENT EFFICACY ANALYSIS ─────────────────────┐'))}")
        def row(label, base, opt):
            print(f"  {label:<30} {red(str(base)):<15} {green(str(opt))}")
        row("Mask Mandate",         "Inactive", "Active" if policy.get("mask_mandate") else "Inactive")
        row("Dynamic Lockdown",     "Inactive", "Active" if policy.get("use_dynamic_lockdown") else "Inactive")
        row("Vaccination Campaign", "Inactive", f"Active ({policy.get('vaccination_rate')}/day)" if policy.get("vaccination_campaign") else "Inactive")
        print(f"  {SEP}")
        row("Final Attack Rate",  "~92%",      f"~{metrics.get('attack_rate',0)}%")
        row("Peak Active Rate",   "~48%",      f"~{metrics.get('peak_active_rate',0)}%")
        row("ICU Gridlock Days",  "~18 days",  f"{metrics.get('gridlock_days',0)} days")
        row("Total Deceased/1k",  "~42",       str(metrics.get("total_deceased", 0)))
        print(f"  {SEP}")
        row("Economic Cost",      "$0.00",     cost.get("comprehensive_economic_cost","$0"))
        row("Utility Index",      "-42,000 pts", f"{score:,.1f} pts")
        print(bold(yellow('└─────────────────────────────────────────────────────────────┘\n')))


# ─────────────────────────────────────────────────────────────────
# OPTIMIZATION RUNNER
# ─────────────────────────────────────────────────────────────────

def run_optimization_campaign(memory: LongTermMemory) -> AgentState:
    """Run the full multi-agent optimization loop with progress display."""
    _clear()
    print_banner()

    if _RICH:
        console.print("\n[bold yellow][+] Initialising LangGraph State Machine & Multi-Agent SDK...[/bold yellow]")
        console.print("[bold yellow][+] Mounting FastMCP Servers: Simulation & Policy servers[/bold yellow]")
        console.print("[bold yellow][+] Activating RAG Knowledge Base (ChromaDB / TF-IDF)[/bold yellow]")
        console.print("[bold yellow][+] Activating CrewAI Team Coordinator (2nd framework)[/bold yellow]")
        console.print(f"[dim][+] Long-term memory loaded — best score: {memory.best_score:,.2f} pts[/dim]\n")

        with Progress(SpinnerColumn("dots12"), TextColumn("[bold green]{task.description}"), transient=True) as prog:
            t = prog.add_task("Compiling agent graph and running optimization loops...", total=100)
            graph = build_system_graph(memory)
            state = get_initial_state(
                max_iterations    = 3,
                best_known_score  = memory.best_score,
                best_known_policy = memory.best_policy,
            )
            state = graph.execute(state)
            while not prog.finished:
                prog.update(t, advance=100)
    else:
        print(yellow("\n[+] Initialising Multi-Agent System..."))
        print(yellow("[+] LangGraph + CrewAI + FastMCP + RAG loading..."))
        print(dim(f"[+] Best known score: {memory.best_score:,.2f} pts"))
        graph = build_system_graph(memory)
        state = get_initial_state(
            max_iterations    = 3,
            best_known_score  = memory.best_score,
            best_known_policy = memory.best_policy,
        )
        state = graph.execute(state)

    if _RICH:
        console.print("\n[bold green][✓] Multi-agent optimization complete! Status: INTERRUPTED → Awaiting HITL.[/bold green]\n")
    else:
        print(green("\n[✓] Optimization complete. Status: INTERRUPTED → Awaiting HITL approval.\n"))

    return state


def run_custom_simulation(policy: dict) -> dict:
    """Execute a custom policy simulation and return metrics."""
    with console.status("[bold green]Running custom simulation...[/bold green]"):
        engine = SimulationEngine(width=650, height=520, seed=42)
        engine.transmission_prob    = policy.get("transmission_prob", 0.08)
        engine.mask_mandate         = policy.get("mask_mandate", False)
        engine.vaccination_campaign = policy.get("vaccination_campaign", False)
        engine.vaccination_rate     = policy.get("vaccination_rate", 5)
        engine.setup_population(1000)
        results = engine.run_simulation(max_days=35, use_dynamic_lockdown=policy.get("use_dynamic_lockdown", False))
    return {
        "peak_active_rate": results["peak_active_rate"],
        "total_deceased":   results["total_deceased"],
        "attack_rate":      results["attack_rate"],
        "gridlock_days":    results["gridlock_days"],
    }


# ─────────────────────────────────────────────────────────────────
# HITL ACTIONS
# ─────────────────────────────────────────────────────────────────

def action_approve(state: AgentState, memory: LongTermMemory) -> bool:
    """[A] APPROVE — Formally enact the AI-recommended policy."""
    state["approved"] = True
    state["status"]   = "COMPLETED"
    policy = state["current_policy"]
    order  = (
        "=== MUNICIPAL EXECUTIVE PUBLIC HEALTH ORDER ===\n"
        "Having reviewed scientific advice from the Agent Taskforce:\n\n"
        f"1. Public Surgical Mask Mandate:     {'ENFORCED' if policy['mask_mandate'] else 'DE-ACTIVATED'}\n"
        f"2. Dynamic Lockdown Thresholds:      {'ENFORCED (4.5% trigger)' if policy['use_dynamic_lockdown'] else 'DE-ACTIVATED'}\n"
        f"3. Immunisation Clinic Deployment:   {'ENFORCED' if policy['vaccination_campaign'] else 'DE-ACTIVATED'} "
        f"(Capacity: {policy['vaccination_rate']} doses/day)\n\n"
        "This order is signed by the Human Taskforce Director."
    )
    if _RICH:
        console.print(Panel(order, title="[bold green]✓ POLICY ENACTED SUCCESSFULLY[/bold green]",
                            border_style="green", width=80))
    else:
        print(green("\n" + "=" * 60))
        print(green(order))
        print(green("=" * 60))
    return True


def action_edit(state: AgentState, memory: LongTermMemory) -> AgentState:
    """[E] EDIT/CORRECT — Manual HITL parameter override."""
    _clear(); print_banner()
    if _RICH:
        console.print("[bold yellow]=== MANUAL HITL PARAMETER OVERRIDE ===[/bold yellow]\n")
    else:
        print(yellow("=== MANUAL HITL PARAMETER OVERRIDE ===\n"))

    mask = input("Enforce public mask mandate? (y/n): ").strip().lower() == "y"
    lock = input("Activate dynamic lockdowns? (y/n): ").strip().lower() == "y"
    vac  = input("Deploy vaccination campaign? (y/n): ").strip().lower() == "y"
    rate = 5
    if vac:
        try:
            rate = int(input("Daily vaccination capacity (1-20): ").strip())
            rate = max(1, min(20, rate))
        except ValueError:
            rate = 5

    custom_policy = {
        "transmission_prob": 0.08, "mask_mandate": mask,
        "use_dynamic_lockdown": lock, "vaccination_campaign": vac, "vaccination_rate": rate,
    }
    custom_metrics = run_custom_simulation(custom_policy)

    _clear(); print_banner()
    if _RICH:
        console.print("[bold green][✓] Custom Simulation Complete![/bold green]\n")
    display_comparison_table(state, override_policy=custom_policy, override_metrics=custom_metrics)

    save = input("Save this as the enacted policy? (y/n): ").strip().lower()
    if save == "y":
        lock_c = int(custom_metrics["gridlock_days"]) * 5_000_000 if lock else 0
        mask_c = 35 * 10_000 if mask else 0
        vac_c  = (50_000 + custom_metrics.get("attack_rate", 0) * 10 * 100) if vac else 0
        total  = lock_c + mask_c + vac_c
        score  = -(custom_metrics["total_deceased"] * 1000) - (total / 1_000_000)
        memory.update_best(custom_policy, custom_metrics, score)
        state["current_policy"]            = custom_policy
        state["eval_metrics"]              = custom_metrics
        state["economic_cost_breakdown"]["comprehensive_economic_cost"] = f"${total:,.2f} USD"
        if _RICH:
            console.print(Panel("Custom policy saved to Long-Term Memory.", title="[bold green]✓ SAVED[/bold green]", border_style="green", width=70))
    return state


def action_reject(state: AgentState, memory: LongTermMemory, graph) -> AgentState:
    """[R] REJECT — Reject policy and re-run with rejection constraints."""
    _clear(); print_banner()
    reason = input("Enter rejection reason (used as agent constraint): ").strip()
    if not reason:
        reason = "Policy insufficient — please optimise further."

    state["human_feedback"] = reason
    state["approved"]       = False
    state["status"]         = "REJECTED"

    if _RICH:
        console.print(f"\n[bold red][!] Policy REJECTED. Reason: {reason}[/bold red]")
        console.print("[bold yellow][+] Re-running optimization with human constraint injected...[/bold yellow]\n")
    else:
        print(red(f"\n[!] Policy REJECTED. Reason: {reason}"))
        print(yellow("[+] Re-running optimization with human constraint..."))

    # Reset iteration counter and re-run
    state["iteration"] = 0
    state = graph.execute(state)
    return state


def action_feedback(state: AgentState) -> AgentState:
    """[F] FEEDBACK — Inject natural language guidance into agent reasoning."""
    _clear(); print_banner()
    if _RICH:
        console.print("[bold yellow]=== INJECT HUMAN FEEDBACK INTO AGENT REASONING ===[/bold yellow]\n")
        console.print("[dim]This feedback will be visible to the Planner agent on the next iteration.[/dim]\n")
    feedback = input("Enter your guidance / constraints: ").strip()
    if feedback:
        state["human_feedback"] = feedback
        if _RICH:
            console.print(f"\n[bold green][✓] Feedback injected: '{feedback}'[/bold green]")
        else:
            print(green(f"[✓] Feedback injected."))
    return state


# ─────────────────────────────────────────────────────────────────
# MAIN SUPERVISOR LOOP
# ─────────────────────────────────────────────────────────────────

def start_supervisor(max_iterations: int = 3):
    """
    Entry point for the interactive HITL supervisor terminal.
    """
    memory = LongTermMemory()
    graph  = build_system_graph(memory)
    state  = run_optimization_campaign(memory)

    while True:
        _clear()
        print_banner()
        display_agent_dialogues(state, last_n=5)
        display_comparison_table(state)

        # Memory status
        if _RICH:
            console.print(f"[bold cyan][Long-Term Memory] Best score: [yellow]{memory.best_score:,.2f} pts[/yellow] | "
                          f"Runs recorded: {memory.runs_count}[/bold cyan]")
            console.print(dim(f"  Best policy — Mask: {memory.best_policy.get('mask_mandate')} | "
                              f"Lockdown: {memory.best_policy.get('use_dynamic_lockdown')} | "
                              f"Vaccines: {memory.best_policy.get('vaccination_campaign')} "
                              f"({memory.best_policy.get('vaccination_rate')}/day)\n"))
        else:
            print(cyan(f"\n[Memory] Best score: {memory.best_score:,.2f} pts | Runs: {memory.runs_count}"))

        # HITL menu
        if _RICH:
            console.print(Rule("[bold yellow]HUMAN-IN-THE-LOOP CONTROL PORT[/bold yellow]"))
            console.print("  [bold green][A][/bold green] Approve & Enact AI Policy Recommendation (Executive Order)")
            console.print("  [bold yellow][E][/bold yellow] Edit & Override Policy Parameters (Manual HITL Steering)")
            console.print("  [bold red][R][/bold red] Reject Policy & Re-Run with Constraint")
            console.print("  [bold blue][F][/bold blue] Inject Feedback into Agent Reasoning")
            console.print("  [bold magenta][O][/bold magenta] Re-Run Optimization Campaign (Fresh Run)")
            console.print("  [bold white][Q][/bold white] Shutdown Supervisor\n")
        else:
            print(bold(yellow("\n━━━ HUMAN-IN-THE-LOOP CONTROL PORT ━━━━━━━━━━━━━━━━━━")))
            print("  [A] Approve & Enact Policy      [E] Edit & Override")
            print("  [R] Reject + Re-Run             [F] Inject Feedback")
            print("  [O] Re-Run Fresh Optimization   [Q] Quit\n")

        choice = input("Enter option (A/E/R/F/O/Q): ").strip().upper()

        if choice == "A":
            action_approve(state, memory)
            input("\nPress Enter to exit...")
            break

        elif choice == "E":
            state = action_edit(state, memory)
            input("\nPress Enter to return...")

        elif choice == "R":
            state = action_reject(state, memory, graph)

        elif choice == "F":
            state = action_feedback(state)
            input("\nPress Enter to return...")

        elif choice == "O":
            state = run_optimization_campaign(memory)

        elif choice == "Q":
            if _RICH:
                console.print("\n[bold red][-] Shutting down Supervisor. Goodbye.[/bold red]")
            else:
                print(red("\n[-] Goodbye."))
            break
        else:
            if _RICH:
                console.print("[bold red][!] Invalid option.[/bold red]")
            else:
                print(red("[!] Invalid option."))
            time.sleep(1.0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s — %(message)s")
    start_supervisor()
