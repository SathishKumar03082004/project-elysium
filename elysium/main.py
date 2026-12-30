
import argparse
import time

from rich.console import Console
from rich.markup import escape as rich_escape
from rich.panel import Panel
from rich.table import Table

from config.settings import ROOT_DIR, load_yaml, settings

from elysium.core.world_clock import WorldClock
from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry

from elysium.simulation.needs_system import NeedsSystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.memory.memory_system import MemorySystem
from elysium.intelligence import ChatEngine, DecisionEngine, LLMClient, LaptopAgent, LearningSystem, MasterOrchestrator
from elysium.social import SocialSystem


console = Console()

# Persistent data paths
WORLD_CLOCK_PATH = ROOT_DIR / "data" / "world_clock.json"
CITIZEN_PATH = ROOT_DIR / "data" / "citizens.json"
NEEDS_STATE_PATH = ROOT_DIR / "data" / "needs_state.json"
MEMORY_PATH = ROOT_DIR / "data" / "memories.json"
RELATIONSHIP_PATH = ROOT_DIR / "data" / "relationships.json"
LEARNING_STATE_PATH = ROOT_DIR / "data" / "learning_state.json"
CHAT_HISTORY_PATH = ROOT_DIR / "data" / "conversations.json"
AGENT_LOG_PATH = ROOT_DIR / "data" / "agent_actions.json"
MASTER_STATE_PATH = ROOT_DIR / "data" / "master_runs.json"


# ---------------------------------------------------------
# DISPLAY FUNCTIONS
# ---------------------------------------------------------

def display_world(clock, config):
    table = Table(title="Project Elysium - World Status")

    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    calendar_config = config["calendar"]
    calendar_status = clock.get_status(
        days_per_month=calendar_config["days_per_month"],
        months_per_year=calendar_config["months_per_year"]
    )

    table.add_row("World", config["world"]["name"])
    table.add_row("Version", config["world"]["version"])
    table.add_row("World Time", calendar_status)
    table.add_row(
        "Simulation Time",
        clock.simulation_time.isoformat()
    )
    table.add_row("Time Scale", f"{clock.time_scale}x")
    table.add_row(
        "Status",
        "Paused" if clock.paused else "Running"
    )

    console.print(table)


def display_citizens(registry):
    table = Table(title="Elysium Citizens")

    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Age")
    table.add_column("Occupation")
    table.add_column("Activity", style="green")
    table.add_column("Location", style="magenta")
    table.add_column("Life State")
    table.add_column("Status")

    for citizen in registry.get_all():
        table.add_row(
            citizen.citizen_id,
            citizen.name,
            str(citizen.age),
            citizen.occupation,
            citizen.current_activity.capitalize(),
            citizen.location,
            citizen.life_state.capitalize(),
            citizen.status
        )

    console.print(table)


def display_needs(citizen):
    needs = citizen.needs

    table = Table(title=f"{citizen.name} - Needs")

    table.add_column("Need", style="cyan")
    table.add_column("Value", justify="right")
    table.add_column("Condition")

    need_data = [
        ("Energy", needs.energy, "High is good"),
        ("Hunger", needs.hunger, "High is bad"),
        ("Happiness", needs.happiness, "High is good"),
        ("Health", needs.health, "High is good"),
        ("Social", needs.social, "High is bad"),
        ("Comfort", needs.comfort, "High is good"),
    ]

    for name, value, description in need_data:
        table.add_row(
            name,
            f"{value:.1f}/100",
            description
        )

    console.print(table)


def display_memories(citizen, memory_system, limit=10):
    memories = memory_system.get_recent_memories(citizen.citizen_id, limit=limit)

    table = Table(title=f"{citizen.name} - Recent Memories ({len(memories)})")
    table.add_column("Time", style="cyan")
    table.add_column("Type", style="yellow")
    table.add_column("Imp", justify="right")
    table.add_column("Location", style="magenta")
    table.add_column("Description")

    if not memories:
        table.add_row("-", "-", "-", "-", "No memories recorded yet.")
    else:
        for memory in memories:
            table.add_row(
                memory.timestamp,
                memory.event_type,
                str(memory.importance),
                memory.location,
                memory.description
            )

    console.print(table)


def display_relationships(citizen, social_system, registry):
    rels = social_system.get_relationships_for(citizen.citizen_id, registry=registry, limit=6)
    table = Table(title=f"{citizen.name} - Relationships ({len(rels)})")
    table.add_column("Citizen", style="cyan")
    table.add_column("Bond", style="green")
    table.add_column("Affinity", justify="right")
    table.add_column("Chats", justify="right")
    table.add_column("Last Topic")

    if not rels:
        table.add_row("-", "-", "-", "-", "No social conversations yet.")
    else:
        for rel in rels:
            table.add_row(
                f"{rel['name']} ({rel['occupation']})",
                rel["label"],
                f"{rel['affinity']:.1f}",
                str(rel["interactions"]),
                rel["last_topic"] or "-"
            )
    console.print(table)


def display_training_summary(report):
    algo = report.get("algorithm", "PPO")
    ppo_epochs = report.get("ppo_epochs", 4)
    table = Table(
        title=f"AI Model Training Summary - {algo} ({report['epochs']} steps, {ppo_epochs} PPO epochs)"
    )
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Episodes", justify="right")
    table.add_column("PPO Upd", justify="right", style="magenta")
    table.add_column("Avg Reward", justify="right", style="green")
    table.add_column("Entropy", justify="right")
    table.add_column("Clip Frac", justify="right")
    table.add_column("V-Loss", justify="right")
    table.add_column("Top Day Action", style="yellow")

    for cid, stats in report["results"].items():
        table.add_row(
            cid,
            stats["name"],
            str(stats["episodes"]),
            str(stats.get("ppo_updates", 0)),
            f"{stats['avg_reward']:+.3f}",
            f"{stats.get('entropy', 0.0):.3f}",
            f"{stats.get('clip_fraction', 0.0):.3f}",
            f"{stats.get('value_loss', 0.0):.3f}",
            stats["top_day_action"].capitalize(),
        )
    console.print(table)


def display_domain_status(registry, learning_system):
    table = Table(title="AI Domain Knowledge Mastery")
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Occupation")
    table.add_column("Domain", style="magenta")
    table.add_column("Mastery", justify="right", style="green")
    table.add_column("Skill", justify="right")
    table.add_column("Next Topic", style="yellow")

    for citizen in registry.get_all():
        prog = learning_system.get_domain_curriculum(citizen)
        table.add_row(
            citizen.citizen_id,
            citizen.name,
            citizen.occupation,
            prog["domain"],
            f"{prog['learned_count']}/{prog['total_topics']} ({prog['mastery_pct']:.0f}%)",
            f"{prog['skill_level']:.1f}",
            prog["next_topic"] or "Mastered",
        )
    console.print(table)


def display_citizen(
    citizen,
    memory_system=None,
    memory_limit=5,
    social_system=None,
    registry=None,
    learning_system=None
):
    planned = ", ".join(citizen.planned_next) if citizen.planned_next else "None"
    console.print(
        Panel(
            f"""
[cyan]ID:[/cyan] {citizen.citizen_id}
[cyan]Name:[/cyan] {citizen.name}
[cyan]Age:[/cyan] {citizen.age}
[cyan]Occupation:[/cyan] {citizen.occupation}
[cyan]Status:[/cyan] {citizen.status}
[cyan]Life State:[/cyan] {citizen.life_state.capitalize()}
[cyan]Location:[/cyan] {citizen.location}

[cyan]Biography:[/cyan]
{citizen.biography}

[cyan]Current Activity:[/cyan]
{citizen.current_activity.capitalize()}

[cyan]Remaining Activity Hours:[/cyan]
{citizen.activity_remaining_hours:.2f}

[cyan]Current Goal ({citizen.decision_source}):[/cyan]
{citizen.current_goal}

[cyan]Thought:[/cyan]
"{citizen.current_thought}"

[cyan]Planned Next:[/cyan]
{planned}
            """,
            title="Citizen Information"
        )
    )

    display_needs(citizen)

    if social_system is not None and registry is not None:
        display_relationships(citizen, social_system, registry)

    if learning_system is not None:
        model_info = learning_system.get_model(citizen.citizen_id).summary(
            occupation=citizen.occupation
        )
        dp = model_info["domain_progress"]
        ppo_info = model_info.get("ppo", {})
        insights = ", ".join(model_info.get("insights", [])) or "Untrained"
        k_lines = "\n".join(
            f"- [{'DOMAIN' if k.get('in_domain') else 'CROSS'}] {k['topic']} ({k.get('source', 'web')}): {k['summary']}"
            for k in model_info["knowledge"][:6]
        ) or "No domain knowledge learned yet."
        console.print(
            Panel(
                f"[cyan]Algorithm:[/cyan] {model_info.get('algorithm', 'PPO')}  "
                f"[cyan]PPO Updates:[/cyan] {ppo_info.get('updates', 0)}  "
                f"[cyan]Entropy:[/cyan] {ppo_info.get('entropy', 0.0):.3f}  "
                f"[cyan]Clip Frac:[/cyan] {ppo_info.get('clip_fraction', 0.0):.3f}  "
                f"[cyan]V-Loss:[/cyan] {ppo_info.get('value_loss', 0.0):.3f}  "
                f"[cyan]Approx KL:[/cyan] {ppo_info.get('approx_kl', 0.0):.5f}\n"
                f"[cyan]Domain:[/cyan] {dp['domain']}  "
                f"[cyan]Mastery:[/cyan] {dp['learned_count']}/{dp['total_topics']} ({dp['mastery_pct']:.0f}%)  "
                f"[cyan]Next Topic:[/cyan] {dp['next_topic'] or 'All mastered!'}\n"
                f"[cyan]Episodes:[/cyan] {model_info['episodes']}  "
                f"[cyan]Avg Reward:[/cyan] {model_info['avg_reward']:+.3f}  "
                f"[cyan]Policy Insights:[/cyan] {insights}\n"
                f"[cyan]Skills:[/cyan] {model_info['skills'] or 'None'}\n\n"
                f"[cyan]Learned Knowledge:[/cyan]\n{k_lines}",
                title=f"{citizen.name} - AI Learning Model"
            )
        )

    if memory_system is not None:
        display_memories(citizen, memory_system, limit=memory_limit)


def display_activities(registry):
    table = Table(title="Citizen Activities")

    table.add_column("Citizen ID", style="cyan")
    table.add_column("Name")
    table.add_column("Occupation")
    table.add_column("Current Activity", style="green")
    table.add_column("Location", style="magenta")
    table.add_column("Life State")
    table.add_column("Remaining Hours", justify="right")

    for citizen in registry.get_all():
        table.add_row(
            citizen.citizen_id,
            citizen.name,
            citizen.occupation,
            citizen.current_activity.capitalize(),
            citizen.location,
            citizen.life_state.capitalize(),
            f"{citizen.activity_remaining_hours:.2f}"
        )

    console.print(table)


# ---------------------------------------------------------
# CITIZEN INITIALIZATION
# ---------------------------------------------------------

def initialize_citizens(clock, config):
    maximum_population = config["population"]["maximum_population"]

    registry = CitizenRegistry(
        maximum_population=maximum_population
    )

    if CITIZEN_PATH.exists():
        registry = CitizenRegistry.load(
            CITIZEN_PATH,
            maximum_population=maximum_population
        )

    if registry.population == 0:
        initial_count = config["population"]["initial_population"]
        calendar_config = config["calendar"]
        world_time = clock.get_status(
            days_per_month=calendar_config["days_per_month"],
            months_per_year=calendar_config["months_per_year"]
        )

        citizens = CitizenFactory.create_initial_population(
            count=initial_count,
            world_time=world_time
        )

        for citizen in citizens:
            registry.register(citizen)

        registry.save(CITIZEN_PATH)

    return registry


# ---------------------------------------------------------
# WORLD ADVANCEMENT
# ---------------------------------------------------------

def advance_world(
    clock,
    registry,
    needs_system,
    activity_system,
    memory_system=None,
    decision_engine=None,
    allow_llm=False,
    social_system=None,
    learning_system=None,
    auto_study=False
):
    """
    Advance the world clock and update all citizen activities.

    The activity system receives elapsed simulation seconds,
    not real-world seconds.
    """

    previous_time = needs_system.last_update_simulation_time

    clock.tick()

    if previous_time is None:
        needs_system.last_update_simulation_time = (
            clock.simulation_time
        )
        return

    elapsed_seconds = (
        clock.simulation_time - previous_time
    ).total_seconds()

    if elapsed_seconds > 0:
        activity_system.advance(
            registry,
            elapsed_seconds,
            needs_system,
            previous_time,
            memory_system=memory_system,
            decision_engine=decision_engine,
            allow_llm=allow_llm,
            social_system=social_system,
            learning_system=learning_system,
            auto_study=auto_study
        )

    needs_system.last_update_simulation_time = (
        clock.simulation_time
    )


# ---------------------------------------------------------
# SAVE WORLD
# ---------------------------------------------------------

def save_world(
    clock,
    registry,
    needs_system,
    activity_system,
    memory_system=None,
    decision_engine=None,
    allow_llm=False,
    social_system=None,
    learning_system=None,
    chat_engine=None
):
    """Update and persist all world systems."""

    advance_world(
        clock,
        registry,
        needs_system,
        activity_system,
        memory_system=memory_system,
        decision_engine=decision_engine,
        allow_llm=allow_llm,
        social_system=social_system,
        learning_system=learning_system
    )

    registry.save(CITIZEN_PATH)

    needs_system.save_state(
        NEEDS_STATE_PATH
    )

    clock.save(
        WORLD_CLOCK_PATH
    )

    if memory_system is not None:
        memory_system.save(MEMORY_PATH)

    if social_system is not None:
        social_system.save(RELATIONSHIP_PATH)

    if learning_system is not None:
        learning_system.save(LEARNING_STATE_PATH)

    if chat_engine is not None:
        chat_engine.save(CHAT_HISTORY_PATH)

    console.print(
        "[dim]World state saved.[/dim]"
    )


# ---------------------------------------------------------
# INITIALIZE ELYSIUM
# ---------------------------------------------------------

def initialize_elysium():
    config = load_yaml("simulation.yaml")
    defaults = load_yaml("citizen_defaults.yaml")
    memory_cfg = defaults.get("citizen_defaults", {}).get("memory", {})
    autonomy_cfg = defaults.get("citizen_defaults", {}).get("autonomy", {})
    memory_enabled = (
        config.get("citizens", {}).get("memory_enabled", True)
        and memory_cfg.get("enabled", True)
    )
    autonomous_enabled = (
        config.get("citizens", {}).get("autonomous", True)
        and autonomy_cfg.get("enabled", True)
    )
    social_enabled = config.get("citizens", {}).get("social_interaction", True)

    clock = WorldClock.from_config(
        config,
        WORLD_CLOCK_PATH
    )

    registry = initialize_citizens(
        clock,
        config
    )

    needs_system = NeedsSystem()
    activity_system = ActivitySystem()
    memory_system = MemorySystem.load(
        MEMORY_PATH,
        enabled=memory_enabled,
        short_term_limit=int(memory_cfg.get("short_term_limit", 20)),
        reflection_enabled=bool(memory_cfg.get("reflection_enabled", False)),
    )
    social_system = SocialSystem.load(
        RELATIONSHIP_PATH,
        enabled=social_enabled,
    )
    learning_system = LearningSystem.load(LEARNING_STATE_PATH)
    llm_client = LLMClient(
        api_key=settings.OPENAI_API_KEY,
        model=settings.OPENAI_MODEL,
    )
    decision_engine = DecisionEngine(
        llm_client=llm_client,
        autonomous=autonomous_enabled,
        use_llm=settings.LLM_ENABLED,
    )
    chat_engine = ChatEngine.load(CHAT_HISTORY_PATH, llm_client=llm_client)
    laptop_agent = LaptopAgent(log_path=AGENT_LOG_PATH)
    master_agent = MasterOrchestrator(state_path=MASTER_STATE_PATH)

    for citizen in registry.get_all():
        memory_system.ensure_arrival_memory(citizen, clock.simulation_time)

    # Restore the previous needs update timestamp.
    needs_system.load_state(
        NEEDS_STATE_PATH,
        clock.simulation_time
    )

    # Catch up activities during offline simulation time (deterministic for speed).
    previous_time = needs_system.last_update_simulation_time

    if previous_time is not None:
        elapsed_seconds = (
            clock.simulation_time - previous_time
        ).total_seconds()

        if elapsed_seconds > 0:
            activity_system.advance(
                registry,
                elapsed_seconds,
                needs_system,
                previous_time,
                memory_system=memory_system,
                decision_engine=decision_engine,
                allow_llm=False,
                social_system=social_system,
                learning_system=learning_system
            )

    needs_system.last_update_simulation_time = (
        clock.simulation_time
    )

    console.print(
        Panel(
            "[bold green]PROJECT ELYSIUM[/bold green]\n"
            "Autonomous AI Civilization\n"
            "Day 16 - NEXUS Master AI Orchestrator",
            title="Initialization"
        )
    )

    display_world(clock, config)
    display_citizens(registry)

    return (
        config,
        clock,
        registry,
        needs_system,
        activity_system,
        memory_system,
        decision_engine,
        social_system,
        learning_system,
        chat_engine,
        laptop_agent,
        master_agent
    )


# ---------------------------------------------------------
# MAIN SIMULATION
# ---------------------------------------------------------

def run_simulation():

    parser = argparse.ArgumentParser(
        description="Project Elysium - AI Civilization"
    )

    # World controls
    parser.add_argument(
        "--once",
        action="store_true",
        help="Initialize, update and save once"
    )

    parser.add_argument(
        "--pause",
        action="store_true",
        help="Pause the saved simulation"
    )

    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume the simulation"
    )

    parser.add_argument(
        "--speed",
        type=float,
        help="Set simulation speed"
    )

    # Citizen inspection
    parser.add_argument(
        "--citizens",
        action="store_true",
        help="Display all citizens"
    )

    parser.add_argument(
        "--citizen",
        type=str,
        help="Inspect a citizen by ID"
    )

    # Activity inspection
    parser.add_argument(
        "--activities",
        action="store_true",
        help="Display all citizen activities"
    )

    # Manual activity assignment
    parser.add_argument(
        "--activity",
        nargs=2,
        metavar=("CITIZEN_ID", "ACTIVITY"),
        help="Assign an activity to a citizen"
    )

    parser.add_argument(
        "--hours",
        type=float,
        default=1.0,
        help="Activity duration in simulation hours"
    )

    parser.add_argument(
        "--location",
        type=str,
        default=None,
        help="Optional location override for manual activity assignment"
    )

    # Memory inspection
    parser.add_argument(
        "--memories",
        type=str,
        help="Inspect recorded memories for a citizen by ID"
    )

    parser.add_argument(
        "--memory-limit",
        type=int,
        default=10,
        help="Number of recent memories to display (default: 10)"
    )

    parser.add_argument(
        "--think",
        type=str,
        help="Have a citizen autonomously decide their next action (uses OpenAI if configured)"
    )

    # Interactive citizen conversations
    parser.add_argument(
        "--talk",
        nargs="+",
        metavar=("CITIZEN_ID", "MESSAGE"),
        help="Send a message to a citizen (e.g. --talk CIT-0001 'Hello Arin, what did you learn?')"
    )

    parser.add_argument(
        "--chat",
        type=str,
        metavar="CITIZEN_ID",
        help="Start an interactive multi-turn chat session with a citizen in the terminal"
    )

    parser.add_argument(
        "--agent",
        action="store_true",
        help="Allow --talk/--chat AI citizens to perform safe laptop agent tasks"
    )

    parser.add_argument(
        "--agent-log",
        action="store_true",
        help="Display recent laptop tasks performed by AI agents"
    )

    parser.add_argument(
        "--master",
        nargs="+",
        metavar="PROMPT",
        help="Have NEXUS Master Agent orchestrate all 10 AI agents to build a project on your PC"
    )

    parser.add_argument(
        "--master-dir",
        type=str,
        default=None,
        help="Optional target folder on your PC for --master (e.g. Desktop or D:\\MyApps\\todo)"
    )

    parser.add_argument(
        "--master-runs",
        action="store_true",
        help="Display previous NEXUS Master Agent project builds"
    )

    # Learning & Internet Knowledge
    parser.add_argument(
        "--train",
        action="store_true",
        help="Train all citizen AI models using Proximal Policy Optimization (PPO)"
    )

    parser.add_argument(
        "--train-epochs",
        type=int,
        default=40,
        help="Number of rollout steps per citizen (default: 40)"
    )

    parser.add_argument(
        "--ppo-epochs",
        type=int,
        default=4,
        help="Number of PPO optimization epochs per rollout batch (default: 4)"
    )

    parser.add_argument(
        "--clip-epsilon",
        type=float,
        default=0.2,
        help="PPO policy ratio clipping range epsilon in (0, 1) (default: 0.2)"
    )

    parser.add_argument(
        "--learn",
        nargs="+",
        metavar=("CITIZEN_ID", "TOPIC"),
        help="Teach a citizen a topic from the internet (e.g. --learn CIT-0001 'Quantum computing')"
    )

    parser.add_argument(
        "--learn-all",
        action="store_true",
        help="Have every citizen learn their next occupation-domain topic (web with curriculum fallback)"
    )

    parser.add_argument(
        "--learn-domain",
        type=str,
        metavar="CITIZEN_ID",
        help="Teach a citizen all remaining (or --learn-count) topics in their occupation domain"
    )

    parser.add_argument(
        "--learn-domains",
        action="store_true",
        help="Teach all citizens their occupation-domain curricula (web with curriculum fallback)"
    )

    parser.add_argument(
        "--learn-count",
        type=int,
        default=None,
        help="Optional maximum number of domain topics to learn per citizen"
    )

    parser.add_argument(
        "--domain-status",
        action="store_true",
        help="Display domain knowledge mastery status for all citizens"
    )

    args = parser.parse_args()

    if args.learn_count is not None and args.learn_count <= 0:
        parser.error("--learn-count must be greater than zero.")

    if args.pause and args.resume:
        parser.error(
            "--pause and --resume cannot be used together."
        )

    if args.hours <= 0:
        parser.error("--hours must be greater than zero.")

    if args.speed is not None and args.speed <= 0:
        parser.error("--speed must be greater than zero.")

    if args.memory_limit <= 0:
        parser.error("--memory-limit must be greater than zero.")

    if args.train_epochs <= 0:
        parser.error("--train-epochs must be greater than zero.")

    if args.ppo_epochs <= 0:
        parser.error("--ppo-epochs must be greater than zero.")

    if not (0.0 < args.clip_epsilon < 1.0):
        parser.error("--clip-epsilon must be between 0 and 1.")

    # Initialize all ten components.
    (
        config,
        clock,
        registry,
        needs_system,
        activity_system,
        memory_system,
        decision_engine,
        social_system,
        learning_system,
        chat_engine,
        laptop_agent,
        master_agent
    ) = initialize_elysium()

    # -----------------------------------------------------
    # PAUSE
    # -----------------------------------------------------

    if args.pause:
        clock.pause()

        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine
        )

        console.print(
            "[yellow]World paused.[/yellow]"
        )
        return

    # -----------------------------------------------------
    # RESUME
    # -----------------------------------------------------

    if args.resume:
        clock.resume()

        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine
        )

        console.print(
            "[green]World resumed.[/green]"
        )

    # -----------------------------------------------------
    # SPEED
    # -----------------------------------------------------

    if args.speed is not None:
        clock.set_speed(args.speed)

        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine
        )

        console.print(
            f"[green]Simulation speed set to "
            f"{args.speed}x.[/green]"
        )

    # -----------------------------------------------------
    # TRAIN ALL AI MODELS
    # -----------------------------------------------------

    if args.train:
        report = learning_system.train_all(
            registry=registry,
            needs_system=needs_system,
            activity_system=activity_system,
            epochs=args.train_epochs,
            memory_system=memory_system,
            world_time=clock.simulation_time,
            ppo_epochs=args.ppo_epochs,
            clip_epsilon=args.clip_epsilon,
        )
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        display_training_summary(report)
        return

    # -----------------------------------------------------
    # INTERNET LEARNING
    # -----------------------------------------------------

    if args.domain_status:
        display_domain_status(registry, learning_system)
        return

    if args.learn_domain:
        citizen = registry.get(args.learn_domain)
        if citizen is None:
            console.print(f"[red]Citizen {args.learn_domain} not found.[/red]")
            return
        items = learning_system.learn_domain_curriculum(
            citizen=citizen,
            count=args.learn_count,
            world_time=clock.simulation_time,
            memory_system=memory_system,
            llm_client=None,
            allow_curriculum_fallback=True,
        )
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        console.print(
            f"[green]{citizen.name} learned {len(items)} domain topic(s).[/green]"
        )
        display_citizen(citizen, memory_system, args.memory_limit, social_system, registry, learning_system)
        return

    if args.learn_domains:
        total_learned = 0
        for citizen in registry.get_all():
            if citizen.status != "alive":
                continue
            items = learning_system.learn_domain_curriculum(
                citizen=citizen,
                count=args.learn_count,
                world_time=clock.simulation_time,
                memory_system=memory_system,
                llm_client=None,
                allow_curriculum_fallback=True,
            )
            total_learned += len(items)
            prog = learning_system.get_domain_curriculum(citizen)
            console.print(
                f"[green]{citizen.name}[/green] ({prog['domain']}): "
                f"+{len(items)} topic(s) -> {prog['learned_count']}/{prog['total_topics']} ({prog['mastery_pct']:.0f}%)"
            )
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        console.print(
            f"[green]Domain study complete:[/green] "
            f"{total_learned} topic(s) learned across {registry.population} citizen(s)."
        )
        display_domain_status(registry, learning_system)
        return

    if args.learn:
        citizen_id = args.learn[0]
        topic = " ".join(args.learn[1:]) if len(args.learn) > 1 else None
        citizen = registry.get(citizen_id)
        if citizen is None:
            console.print(f"[red]Citizen {citizen_id} not found.[/red]")
            return
        try:
            item = learning_system.learn_from_internet(
                citizen=citizen,
                topic=topic,
                world_time=clock.simulation_time,
                memory_system=memory_system,
                llm_client=decision_engine.llm_client,
                allow_curriculum_fallback=True,
            )
            save_world(
                clock,
                registry,
                needs_system,
                activity_system,
                memory_system,
                decision_engine,
                social_system=social_system,
                learning_system=learning_system
            )
            console.print(
                f"[green]{citizen.name} learned '{item['topic']}' "
                f"({item['domain']}, {item['source']}):[/green] {item['summary']}"
            )
            display_citizen(citizen, memory_system, args.memory_limit, social_system, registry, learning_system)
        except ConnectionError as err:
            console.print(f"[red]{err}[/red]")
        return

    if args.learn_all:
        for citizen in registry.get_all():
            if citizen.status != "alive":
                continue
            try:
                item = learning_system.learn_from_internet(
                    citizen=citizen,
                    world_time=clock.simulation_time,
                    memory_system=memory_system,
                    llm_client=decision_engine.llm_client,
                    allow_curriculum_fallback=True,
                )
                console.print(
                    f"[green]{citizen.name}[/green] learned "
                    f"[cyan]{item['topic']}[/cyan] ({item['source']}): {item['summary']}"
                )
            except ConnectionError as err:
                console.print(f"[yellow]{citizen.name}: {err}[/yellow]")
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        display_domain_status(registry, learning_system)
        return

    # -----------------------------------------------------
    # NEXUS MASTER ORCHESTRATOR (--master / --master-runs)
    # -----------------------------------------------------

    if args.master_runs:
        table = Table(title="NEXUS Master Agent Build History")
        table.add_column("Run ID", style="cyan")
        table.add_column("Project", style="green")
        table.add_column("Agents", justify="right")
        table.add_column("Files", justify="right")
        table.add_column("Status")
        table.add_column("Folder")
        for r in master_agent.get_runs(limit=15):
            table.add_row(
                r["run_id"],
                r["project_name"],
                str(len(r["steps"])),
                str(len(r["files_created"])),
                r["status"],
                r["target_dir"],
            )
        console.print(table)
        return

    if args.master:
        build_prompt = " ".join(args.master).strip()
        try:
            run = master_agent.build_project(
                prompt=build_prompt,
                registry=registry,
                world_time=clock.simulation_time,
                memory_system=memory_system,
                chat_engine=chat_engine,
                laptop_agent=laptop_agent,
                output_dir=args.master_dir,
                allow_pc=True,
            )
            save_world(
                clock,
                registry,
                needs_system,
                activity_system,
                memory_system,
                decision_engine,
                social_system=social_system,
                learning_system=learning_system,
                chat_engine=chat_engine,
            )
            console.print(
                Panel(
                    rich_escape(run["reply"]),
                    title=f"NEXUS Master Build — {run['run_id']} ({run['project_name']})",
                )
            )
        except (PermissionError, ValueError) as err:
            console.print(f"[red]{err}[/red]")
        return

    # -----------------------------------------------------
    # LAPTOP AGENT LOG
    # -----------------------------------------------------

    if args.agent_log:
        table = Table(title="AI Laptop Agent Action Log")
        table.add_column("ID", style="cyan")
        table.add_column("Citizen")
        table.add_column("Tool", style="magenta")
        table.add_column("Status", style="green")
        table.add_column("Summary")
        for item in laptop_agent.get_history(limit=20):
            table.add_row(
                item["action_id"],
                item["citizen_name"],
                item["tool"],
                item["status"],
                item["summary"],
            )
        console.print(table)
        return

    # -----------------------------------------------------
    # INTERACTIVE CONVERSATION (--talk / --chat)
    # -----------------------------------------------------

    if args.talk:
        citizen_id = args.talk[0]
        message = " ".join(args.talk[1:]).strip()
        if not message:
            parser.error("--talk requires a message after CITIZEN_ID.")
        citizen = registry.get(citizen_id)
        if citizen is None:
            console.print(f"[red]Citizen {citizen_id} not found.[/red]")
            return
        try:
            res = chat_engine.talk(
                citizen=citizen,
                message=message,
                world_time=clock.simulation_time,
                activity_system=activity_system,
                memory_system=memory_system,
                social_system=social_system,
                learning_system=learning_system,
                world_context=activity_system.build_world_context(registry),
                allow_llm=settings.LLM_ENABLED,
                laptop_agent=laptop_agent,
                allow_agent=args.agent,
            )
            save_world(
                clock,
                registry,
                needs_system,
                activity_system,
                memory_system,
                decision_engine,
                social_system=social_system,
                learning_system=learning_system,
                chat_engine=chat_engine,
            )
            action_note = (
                f"\n[yellow]Action taken:[/yellow] {res['action_taken']['activity']} at {res['action_taken']['location']} ({res['action_taken']['duration_hours']}h)"
                if res["action_taken"]
                else ""
            )
            web_note = ""
            if res.get("learned_web"):
                lw = res["learned_web"]
                status_lbl = "Learned from internet & saved" if lw.get("newly_learned") else "Recalled from memory"
                sources = lw.get("sources") or []
                if sources:
                    src_lines = "\n".join(
                        f"  - {s.get('domain', 'web')}: {s.get('url', '')}"
                        for s in sources[:4]
                        if s.get("url")
                    )
                    web_note = f"\n[magenta]{status_lbl}:[/magenta] {lw['topic']}\n{src_lines}"
                else:
                    url_part = f" — {lw['url']}" if lw.get("url") else ""
                    web_note = f"\n[magenta]{status_lbl} ({lw.get('source', 'web')}):[/magenta] {lw['topic']}{url_part}"
            console.print(
                Panel(
                    f"[cyan]You:[/cyan] {rich_escape(res['message'])}\n\n"
                    f"[green]{citizen.name}[/green] [dim]({res['mood']} • {res['source']})[/dim]: "
                    f"{rich_escape(res['reply'])}{web_note}{action_note}",
                    title=f"Conversation with {citizen.name} ({citizen.occupation})"
                )
            )
        except ValueError as err:
            console.print(f"[red]{err}[/red]")
        return

    if args.chat:
        citizen = registry.get(args.chat)
        if citizen is None:
            console.print(f"[red]Citizen {args.chat} not found.[/red]")
            return
        if citizen.status != "alive":
            console.print(f"[red]{citizen.name} is no longer alive and cannot chat.[/red]")
            return
        console.print(
            Panel(
                f"Chatting with [bold green]{citizen.name}[/bold green] ({citizen.occupation} @ {citizen.location}).\n"
                "Type your message and press Enter. Type [yellow]exit[/yellow] or [yellow]quit[/yellow] to end.",
                title="Project Elysium - Live Citizen Chat"
            )
        )
        try:
            while True:
                user_text = input("You > ").strip()
                if not user_text:
                    continue
                if user_text.lower() in {"exit", "quit", "bye"}:
                    console.print(f"[dim]Ended conversation with {citizen.name}.[/dim]")
                    break
                res = chat_engine.talk(
                    citizen=citizen,
                    message=user_text,
                    world_time=clock.simulation_time,
                    activity_system=activity_system,
                    memory_system=memory_system,
                    social_system=social_system,
                    learning_system=learning_system,
                    world_context=activity_system.build_world_context(registry),
                    allow_llm=settings.LLM_ENABLED,
                    laptop_agent=laptop_agent,
                    allow_agent=args.agent,
                )
                save_world(
                    clock,
                    registry,
                    needs_system,
                    activity_system,
                    memory_system,
                    decision_engine,
                    social_system=social_system,
                    learning_system=learning_system,
                    chat_engine=chat_engine,
                )
                console.print(
                    f"[green]{citizen.name}[/green] [dim]({res['mood']} • {res['source']})[/dim] > {res['reply']}"
                )
                aa = res.get("agent_action")
                if aa and aa.get("status") == "needs_confirmation":
                    ans = input(f"Approve '{aa['summary']}'? [y/N] > ").strip().lower()
                    outcome = laptop_agent.execute_pending(aa["action_id"], approved=(ans in {"y", "yes"}))
                    console.print(f"[cyan]Agent ({outcome['status']}):[/cyan] {outcome['summary']}")
                    if outcome.get("output"):
                        console.print(outcome["output"])
                if res.get("learned_web"):
                    lw = res["learned_web"]
                    tag = "Learned & saved" if lw.get("newly_learned") else "From memory"
                    console.print(
                        f"[magenta]  [{tag} · {lw.get('source', 'web')}][/magenta] {lw['topic']} {lw.get('url', '')}"
                    )
                if res["action_taken"]:
                    console.print(
                        f"[yellow]  → Started {res['action_taken']['activity']} at {res['action_taken']['location']}[/yellow]"
                    )
        except (EOFError, KeyboardInterrupt):
            console.print(f"\n[dim]Conversation with {citizen.name} saved.[/dim]")
        return

    # -----------------------------------------------------
    # AUTONOMOUS THINK TRIGGER
    # -----------------------------------------------------

    if args.think:
        citizen = registry.get(args.think)

        if citizen is None:
            console.print(
                f"[red]Citizen {args.think} not found.[/red]"
            )
            return

        decision = decision_engine.decide(
            citizen=citizen,
            world_time=clock.simulation_time,
            activity_system=activity_system,
            memory_system=memory_system,
            allow_llm=True,
            world_context=activity_system.build_world_context(registry),
            social_system=social_system,
            learning_system=learning_system,
        )
        duration = activity_system.get_activity_duration(
            decision.activity,
            clock.simulation_time,
            preferred_hours=decision.duration_hours,
        )
        activity_system.start_activity(
            citizen,
            decision.activity,
            duration,
            location=decision.location,
            thought=decision.thought,
            goal=decision.goal,
            decision_source=decision.source,
            planned_next=decision.planned_next,
        )
        memory_system.record_event(
            citizen=citizen,
            event_type="thought",
            description=f"Decided ({decision.source}): {decision.thought}",
            world_time=clock.simulation_time,
            importance=5,
            tags=["autonomous", decision.activity, decision.source]
        )
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        display_citizen(citizen, memory_system, args.memory_limit, social_system, registry, learning_system)
        return

    # -----------------------------------------------------
    # MANUAL ACTIVITY
    # -----------------------------------------------------

    if args.activity:
        citizen_id, activity = args.activity

        citizen = registry.get(citizen_id)

        if citizen is None:
            console.print(
                f"[red]Citizen {citizen_id} not found.[/red]"
            )
            return

        try:
            activity_system.start_activity(
                citizen,
                activity,
                args.hours,
                location=args.location
            )

            memory_system.record_event(
                citizen=citizen,
                event_type="activity",
                description=(
                    f"Manually assigned to {activity} at "
                    f"{citizen.location} ({args.hours:.1f}h)."
                ),
                world_time=clock.simulation_time,
                importance=6,
                tags=["manual", activity, citizen.location],
            )

            save_world(
                clock,
                registry,
                needs_system,
                activity_system,
                memory_system,
                decision_engine
            )

            console.print(
                f"[green]{citizen.name} started "
                f"{activity} at {citizen.location} for {args.hours} "
                f"simulation hours.[/green]"
            )

            display_citizen(citizen, memory_system, args.memory_limit)

        except ValueError as error:
            console.print(
                f"[red]{error}[/red]"
            )

        return

    # -----------------------------------------------------
    # DISPLAY CITIZENS
    # -----------------------------------------------------

    if args.citizens:
        display_citizens(registry)
        return

    # -----------------------------------------------------
    # DISPLAY ONE CITIZEN
    # -----------------------------------------------------

    if args.citizen:
        citizen = registry.get(args.citizen)

        if citizen is None:
            console.print(
                "[red]Citizen not found.[/red]"
            )
            return

        display_citizen(citizen, memory_system, args.memory_limit, social_system, registry, learning_system)
        return

    # -----------------------------------------------------
    # DISPLAY CITIZEN MEMORIES
    # -----------------------------------------------------

    if args.memories:
        citizen = registry.get(args.memories)

        if citizen is None:
            console.print(
                "[red]Citizen not found.[/red]"
            )
            return

        display_memories(citizen, memory_system, limit=args.memory_limit)
        return

    # -----------------------------------------------------
    # DISPLAY ACTIVITIES
    # -----------------------------------------------------

    if args.activities:
        display_activities(registry)
        return

    # -----------------------------------------------------
    # RUN ONCE
    # -----------------------------------------------------

    if args.once:
        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )
        return

    # -----------------------------------------------------
    # CONTINUOUS SIMULATION
    # -----------------------------------------------------

    autosave_enabled = config.get("system", {}).get(
        "autosave_enabled",
        True
    )

    autosave_interval = config["simulation"].get(
        "autosave_interval_seconds",
        10
    )

    last_autosave = time.monotonic()

    console.print(
        "[bold green]Elysium simulation started.[/bold green]"
    )

    console.print(
        "[dim]Press Ctrl+C to save and stop.[/dim]"
    )

    try:
        while True:

            # Advance clock and all citizen activities.
            advance_world(
                clock,
                registry,
                needs_system,
                activity_system,
                memory_system,
                decision_engine,
                allow_llm=True,
                social_system=social_system,
                learning_system=learning_system,
                auto_study=True
            )

            # Periodic autosave.
            if (
                autosave_enabled
                and time.monotonic() - last_autosave
                >= autosave_interval
            ):

                save_world(
                    clock,
                    registry,
                    needs_system,
                    activity_system,
                    memory_system,
                    decision_engine,
                    social_system=social_system,
                    learning_system=learning_system
                )

                last_autosave = time.monotonic()

            time.sleep(0.1)

    except KeyboardInterrupt:

        console.print(
            "\n[yellow]Saving civilization...[/yellow]"
        )

        save_world(
            clock,
            registry,
            needs_system,
            activity_system,
            memory_system,
            decision_engine,
            social_system=social_system,
            learning_system=learning_system
        )

        console.print(
            "[bold green]Project Elysium saved successfully.[/bold green]"
        )


# ---------------------------------------------------------
# APPLICATION ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":
    run_simulation()
