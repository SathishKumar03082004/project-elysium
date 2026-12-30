# Project Elysium

An Autonomous AI Civilization.

## Vision

Project Elysium is a persistent digital world
populated entirely by autonomous AI citizens.

Each citizen has:

- Individual identity
- Personality
- Memory
- Goals
- Decision-making abilities
- Social relationships

Citizens interact with each other and evolve
through their experiences.

## Technology

- Python
- PostgreSQL
- LLMs
- FastAPI
- AI Agent Architecture

## Current Version

0.17.0

## Development Status

Day 17 - Centralized Elysium Master Controller

## AI Agent Roles

| ID | Name | Role | Workplace | Domain |
|---|---|---|---|---|
| `CIT-0001` | Arin | Software Architect | Architecture & AI Lab | Software Architecture & System Design |
| `CIT-0002` | Mira | Software Developer | Coding Studio | Software Engineering & Coding |
| `CIT-0003` | Kiran | QA Tester | QA Testing Lab | Software Testing & QA Automation |
| `CIT-0004` | Elena | Requirements Analyst | Requirements Hub | Requirements Engineering & Product Analysis |
| `CIT-0005` | Noah | DevOps Engineer | DevOps Cloud Center | DevOps, Cloud & Infrastructure |
| `CIT-0006` | Sara | Cybersecurity Engineer | Security Operations | Cybersecurity & Application Security |
| `CIT-0007` | Dev | Game Developer | Game Dev Studio | Game Development & Graphics |
| `CIT-0008` | Lina | AI/ML Engineer | Architecture & AI Lab | Artificial Intelligence & Machine Learning |
| `CIT-0009` | Omar | Backend Engineer | Backend Data Hub | Databases & Distributed Backends |
| `CIT-0010` | Riya | Frontend Developer | UI/UX & Docs Library | Frontend Engineering & UI/UX Design |

## Run Commands (PowerShell)

### 1. Activate Virtual Environment

```powershell
cd D:\project-elysium
.\.venv\Scripts\Activate.ps1
```

*(Without activating the virtual environment, use `.\.venv\Scripts\python.exe` and `.\.venv\Scripts\pytest.exe` instead of `python` and `pytest`.)*

### 2. Run Unit Tests

```powershell
# Run the full test suite
pytest -v

# Run individual test modules
pytest tests/test_world_clock.py -v
pytest tests/test_citizen.py -v
pytest tests/test_needs_system.py -v
pytest tests/test_activity_system.py -v
```

### 3. Run the Simulation

```powershell
# Show all CLI options
python -m elysium.main --help

# Initialize, update once, and save
python -m elysium.main --once

# Start the continuous simulation loop (press Ctrl+C to save and stop)
python -m elysium.main
```

### 4. World Clock Controls

```powershell
# Pause the saved simulation
python -m elysium.main --pause

# Resume and run the simulation
python -m elysium.main --resume

# Set simulation speed (e.g., 1x, 60x, 120x) and run
python -m elysium.main --speed 120
```

### 5. Inspect Citizens, Needs, Locations & Activities

```powershell
# List all citizens (activity, location, life state, status)
python -m elysium.main --citizens

# Inspect a single citizen (profile, location, life state, activity, needs)
python -m elysium.main --citizen CIT-0001

# View the activity table for all citizens
python -m elysium.main --activities

# Inspect a citizen's recent memories
python -m elysium.main --memories CIT-0001 --memory-limit 15

# Trigger autonomous AI decision-making for a citizen (uses OpenAI if .env key is set)
python -m elysium.main --think CIT-0001

# Ask a citizen any question (searches Bing/DDG/HN/arXiv/Wikipedia + reads web pages)
python -m elysium.main --talk CIT-0001 "Search latest James Webb Space Telescope discovery"

# Paste any public website URL for a citizen to read and remember
python -m elysium.main --talk CIT-0002 "Summarize https://science.nasa.gov/mission/webb/"

# Run safe laptop agent tasks via a citizen (put --agent before --talk)
python -m elysium.main --agent --talk CIT-0001 "check battery and laptop status"

# View audit log of laptop agent actions
python -m elysium.main --agent-log

# Launch Claude-style Elysium Studio (3D world removed — Projects, Live Preview, Code Editor, Memory Vault & Multi-Provider LLM)
python -m elysium.observer.server
# Open http://127.0.0.1:8000/ (or /chat) — click "Configure LLM" to connect Gemini, Groq, OpenRouter, OpenAI, or Ollama

# Assign ANY task to Elysium (sole interactive Master Controller)
# Development tasks automatically mobilize ALL 10 AI agents; non-dev tasks run directly inside Elysium
python -m elysium.main --master "Write a QA test plan and pytest cases for user login"
python -m elysium.main --master "Build a complete todo web app with REST API and UI"
python -m elysium.main --master "Build a playable neon snake game" --master-dir Desktop
python -m elysium.main --master "Check battery and laptop status"
python -m elysium.main --master "What is quantum entanglement?"
python -m elysium.main --master "Team status"

# View Elysium build history
python -m elysium.main --master-runs

# Train all 10 citizen AI models with Proximal Policy Optimization (PPO)
python -m elysium.main --train --train-epochs 80 --ppo-epochs 4 --clip-epsilon 0.2

# Teach a citizen a live topic from the internet (Wikipedia / DuckDuckGo)
python -m elysium.main --learn CIT-0001 "Quantum computing"

# Have all citizens learn occupation-relevant topics from the internet
python -m elysium.main --learn-all

# Teach one citizen their complete domain curriculum (e.g. all Engineering topics for Mira)
python -m elysium.main --learn-domain CIT-0002

# Teach all 10 citizens their full domain curricula (add --learn-count 3 to limit per run)
python -m elysium.main --learn-domains

# Show domain knowledge mastery status across all citizens
python -m elysium.main --domain-status
```

### 6. Manually Assign Activities

Valid activities: `idle`, `sleep`, `eat`, `work`, `socialize`, `walk`.

```powershell
# Assign an activity with default duration (1.0 simulation hour) and auto-resolved location
python -m elysium.main --activity CIT-0001 eat

# Assign an activity with a custom duration (in simulation hours)
python -m elysium.main --activity CIT-0001 work --hours 4

# Assign an activity with a custom duration and location override
python -m elysium.main --activity CIT-0001 socialize --hours 2 --location plaza
```

### 7. Launch the 3D City Observer (Three.js)

```powershell
# Start the live 3D City web server at http://127.0.0.1:8000
# Standalone AI Citizen Chat Window: http://127.0.0.1:8000/chat
.\.venv\Scripts\python.exe -m elysium.observer.server
```

### 8. Reset Saved World State

```powershell
Remove-Item data\world_clock.json, data\citizens.json, data\needs_state.json, data\memories.json, data\relationships.json, data\learning_state.json, data\conversations.json -ErrorAction SilentlyContinue
python -m elysium.main --once
```
