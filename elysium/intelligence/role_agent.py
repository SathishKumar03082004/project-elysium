"""Role-based AI development playbooks, real starter deliverables, and team handoffs."""

from __future__ import annotations

import re
from typing import Any


TEAM_DIRECTORY: dict[str, tuple[str, str]] = {
    "Software Architect": ("CIT-0001", "Arin"),
    "Software Developer": ("CIT-0002", "Mira"),
    "QA Tester": ("CIT-0003", "Kiran"),
    "Requirements Analyst": ("CIT-0004", "Elena"),
    "DevOps Engineer": ("CIT-0005", "Noah"),
    "Cybersecurity Engineer": ("CIT-0006", "Sara"),
    "Game Developer": ("CIT-0007", "Dev"),
    "AI/ML Engineer": ("CIT-0008", "Lina"),
    "Backend Engineer": ("CIT-0009", "Omar"),
    "Frontend Developer": ("CIT-0010", "Riya"),
}


ROLE_PLAYBOOKS: dict[str, dict[str, Any]] = {
    "Software Architect": {
        "tagline": "System design, microservices boundaries, scaling & ADR trade-offs",
        "deliverables": ["Architecture blueprint", "Component boundaries", "Data flow & scaling", "Trade-offs & ADRs"],
        "handoff_role": "Backend Engineer",
        "greeting": "Ready to architect! Tell me the system or feature you're building and I'll map out components, data flow, scaling trade-offs, and interfaces.",
        "focus": "Produce concrete architecture layers, service boundaries, data flow, reliability/scaling decisions, and ADR trade-offs.",
        "quick_prompts": [
            {"label": "Architect a chat app", "message": "Design the architecture for a real-time chat app"},
            {"label": "Microservices plan", "message": "Design a scalable microservices architecture for ecommerce"},
            {"label": "System trade-offs", "message": "Architect a notification service with high reliability"},
        ],
    },
    "Software Developer": {
        "tagline": "Clean code, feature implementation, refactoring & problem solving",
        "deliverables": ["Working starter code", "Modular structure", "Error handling", "Edge-case checklist"],
        "handoff_role": "QA Tester",
        "greeting": "Let's ship some code! Tell me what feature, function, or module you need and I'll write clean, modular starter code and edge-case handling.",
        "focus": "Write clean, readable, modular Python/JS code with clear function signatures, validation, error handling, and concise rationale.",
        "quick_prompts": [
            {"label": "Build task manager", "message": "Build a Python task manager module with add, complete, and list"},
            {"label": "Write login service", "message": "Write a clean Python user login validator and service"},
            {"label": "Refactor feature", "message": "Implement a clean API client with retries and error handling"},
        ],
    },
    "QA Tester": {
        "tagline": "Automated testing, pytest suites, edge cases & release quality",
        "deliverables": ["Test strategy & matrix", "Happy-path & edge cases", "Negative/security tests", "Starter pytest code"],
        "handoff_role": "DevOps Engineer",
        "greeting": "Time to break things before users do! Share a feature or flow and I'll build a test plan, edge-case matrix, and runnable pytest suite.",
        "focus": "Deliver structured test cases (happy path, boundary, negative, error handling) plus runnable pytest examples and defect criteria.",
        "quick_prompts": [
            {"label": "Test plan for login", "message": "Write a QA test plan and pytest cases for user login"},
            {"label": "API regression tests", "message": "Create integration test cases for a todo REST API"},
            {"label": "Edge cases checklist", "message": "Find edge cases and negative tests for checkout payments"},
        ],
    },
    "Requirements Analyst": {
        "tagline": "PRD specs, user stories, acceptance criteria & stakeholder scope",
        "deliverables": ["Problem & goals", "User stories", "Given/When/Then criteria", "Non-functional reqs & risks"],
        "handoff_role": "Software Architect",
        "greeting": "Let's clarify what we're building before writing a line of code. Tell me your idea and I'll draft user stories, acceptance criteria, and scope.",
        "focus": "Produce clear functional/non-functional requirements, user stories, testable Given/When/Then acceptance criteria, out-of-scope items, and risks.",
        "quick_prompts": [
            {"label": "Analyze chat app", "message": "Analyze requirements and user stories for a team chat app"},
            {"label": "PRD for task app", "message": "Write a requirements spec for a smart todo tracker"},
            {"label": "Acceptance criteria", "message": "Define acceptance criteria for user authentication"},
        ],
    },
    "DevOps Engineer": {
        "tagline": "CI/CD pipelines, Docker, Kubernetes, cloud & observability",
        "deliverables": ["Dockerfile", "CI/CD workflow YAML", "Deploy & rollback plan", "Logs/metrics/SLOs"],
        "handoff_role": "Cybersecurity Engineer",
        "greeting": "Pipelines and uptime are my lane! Ask for a Dockerfile, GitHub Actions CI/CD workflow, cloud deployment setup, or observability plan.",
        "focus": "Provide production-ready Dockerfile, CI/CD YAML, health checks, rollback strategy, secrets handling, and monitoring SLOs.",
        "quick_prompts": [
            {"label": "Docker + CI/CD", "message": "Build a Dockerfile and CI/CD pipeline for a FastAPI app"},
            {"label": "Deploy web service", "message": "Create a deployment and monitoring plan for a backend API"},
            {"label": "Rollback strategy", "message": "Design a blue-green zero-downtime deployment workflow"},
        ],
    },
    "Cybersecurity Engineer": {
        "tagline": "Threat modeling, OWASP hardening, auth security & code audits",
        "deliverables": ["STRIDE threat model", "OWASP mitigations", "Auth/input checklist", "Hardening snippet"],
        "handoff_role": "Software Architect",
        "greeting": "Keeping your stack locked down. Share a feature or endpoint and I'll run a threat model, flag OWASP risks, and give concrete mitigations.",
        "focus": "Identify attack surfaces, STRIDE threats, OWASP Top 10 risks (injection, XSS, broken auth, secrets), and actionable security controls.",
        "quick_prompts": [
            {"label": "Secure login API", "message": "Perform a security review and threat model for user login"},
            {"label": "OWASP API checklist", "message": "Build an OWASP security checklist for a REST API"},
            {"label": "Protect user uploads", "message": "Threat model a file upload and sharing service"},
        ],
    },
    "Game Developer": {
        "tagline": "Gameplay loops, 3D graphics, shaders, physics & interactive worlds",
        "deliverables": ["Core gameplay loop", "Entities & state machine", "Physics/shader approach", "Starter game loop code"],
        "handoff_role": "Frontend Developer",
        "greeting": "Let's make it feel awesome to play! Pitch a game mechanic, 2D/3D scene, or physics system and I'll draft the loop, ECS design, and starter code.",
        "focus": "Design compelling gameplay loops, entity/component structure, frame-rate-independent update logic, shaders/rendering, and starter code.",
        "quick_prompts": [
            {"label": "Design platformer", "message": "Build a 2D platformer game loop with jumping and collision"},
            {"label": "3D city shader", "message": "Design a day-night lighting and shader system for a 3D game"},
            {"label": "RPG combat system", "message": "Create a gameplay architecture for turn-based RPG combat"},
        ],
    },
    "AI/ML Engineer": {
        "tagline": "ML pipelines, PPO reinforcement learning, RAG, evals & AI agents",
        "deliverables": ["Problem framing & data", "Model/agent architecture", "Training & eval metrics", "Starter Python code"],
        "handoff_role": "Backend Engineer",
        "greeting": "Let's build intelligent systems! Describe the prediction, RAG, LLM agent, or RL task and I'll lay out the data pipeline, model, metrics, and code.",
        "focus": "Specify data/features, baseline model vs neural/LLM/RL approach, loss & evaluation metrics, overfitting/hallucination guards, and starter code.",
        "quick_prompts": [
            {"label": "Design RAG pipeline", "message": "Build a RAG pipeline for Q&A over custom documents"},
            {"label": "Train RL agent", "message": "Design a PPO reinforcement learning training loop"},
            {"label": "Evaluate LLM app", "message": "Create an evaluation strategy for an AI chat agent"},
        ],
    },
    "Backend Engineer": {
        "tagline": "REST APIs, PostgreSQL schemas, indexing, queues & caching",
        "deliverables": ["REST API endpoints", "SQL database schema", "Indexes & transactions", "Starter FastAPI/SQL code"],
        "handoff_role": "Frontend Developer",
        "greeting": "Backend online! Give me a feature or domain and I'll design your database schema, REST endpoints, indexes, caching, and starter API code.",
        "focus": "Produce concrete SQL tables with constraints/indexes, REST endpoint contracts (methods, paths, status codes), transactions/caching, and backend code.",
        "quick_prompts": [
            {"label": "Todo REST API + DB", "message": "Build a backend REST API and SQL schema for a todo app"},
            {"label": "Auth backend", "message": "Design a backend API and PostgreSQL schema for user login"},
            {"label": "Orders & payments", "message": "Build an ecommerce orders backend with transactions"},
        ],
    },
    "Frontend Developer": {
        "tagline": "Responsive UI components, CSS/HTML/JS, accessibility & UX flows",
        "deliverables": ["Component hierarchy", "UI states & UX flow", "Accessibility checklist", "Starter HTML/CSS/JS"],
        "handoff_role": "QA Tester",
        "greeting": "Ready to craft crisp interfaces! Tell me what screen or component you need and I'll design the layout, states, accessibility, and starter UI code.",
        "focus": "Provide component tree, loading/empty/error states, responsive layout, keyboard/ARIA accessibility, and clean semantic HTML/CSS/JS starter code.",
        "quick_prompts": [
            {"label": "Build dashboard UI", "message": "Build a responsive analytics dashboard UI component"},
            {"label": "Design login form", "message": "Create an accessible login form in HTML, CSS, and JS"},
            {"label": "Chat UI layout", "message": "Design a modern multi-panel chat UI with dark mode"},
        ],
    },
}


_TASK_TRIGGER_RE = re.compile(
    r"\b("
    r"build|create|make|design|architect|implement|develop|code|write|generate|draft|"
    r"refactor|fix|debug|optimize|review|audit|secure|threat\s+model|test|verify|"
    r"deploy|dockerize|containerize|pipeline|ci/cd|analyze|analyse|specify|spec|"
    r"schema|endpoint|rest\s+api|graphql|database|sql|query|pytest|unit\s+test|"
    r"user\s+stor(?:y|ies)|acceptance\s+criteria|prd|dockerfile|kubernetes|shader|"
    r"gameplay|game\s+loop|rag\s+pipeline|model\s+eval|component|dashboard|navbar|"
    r"login\s+form|api\s+client|task\s+manager"
    r")\b",
    re.IGNORECASE,
)

_NON_DEV_PREFIXES = (
    "what is ",
    "what are ",
    "who is ",
    "who invented ",
    "define ",
    "meaning of ",
    "search ",
    "look up ",
    "google ",
    "latest news",
    "open ",
    "launch ",
    "check battery",
    "take a screenshot",
    "list files",
    "create note ",
    "create folder ",
    "run command ",
    "explain it simpler",
    "tell me more",
    "give me the key points",
)

_FEATURE_STOPWORDS = {
    "build", "create", "make", "design", "architect", "implement", "develop", "code",
    "write", "generate", "draft", "refactor", "fix", "debug", "optimize", "review",
    "audit", "secure", "test", "verify", "deploy", "dockerize", "analyze", "analyse",
    "specify", "perform", "define", "please", "for", "with", "using", "into", "from",
    "that", "this", "the", "and", "our", "your", "some", "clean", "simple", "modern",
    "scalable", "responsive", "accessible", "python", "javascript", "backend", "frontend",
    "software", "system", "code", "app", "service", "feature", "module", "plan",
    "spec", "checklist", "cases", "unit", "integration", "api", "rest", "sql", "schema",
    "database", "postgresql", "dockerfile", "pipeline", "threat", "model", "security",
    "requirements", "user", "stories", "acceptance", "criteria", "prd", "architecture",
    "microservices", "gameplay", "loop", "component", "form", "ui", "qa", "pytest",
    "function", "class", "starter", "real-time", "zero-downtime", "turn-based",
}


def get_role_profile(occupation: str) -> dict[str, Any]:
    """Return full interactive role metadata (with handoff target ID/name) for an agent."""
    base = ROLE_PLAYBOOKS.get(occupation)
    if base is None:
        return {
            "role": occupation,
            "tagline": f"{occupation} specialist in Project Elysium",
            "deliverables": ["Analysis", "Action plan", "Implementation notes"],
            "handoff_role": "Software Architect",
            "handoff_id": "CIT-0001",
            "handoff_name": "Arin",
            "greeting": f"Hey! I'm ready to help with {occupation.lower()} tasks—what are we working on?",
            "focus": f"Think and respond practically as a {occupation}.",
            "quick_prompts": [
                {"label": "Plan next step", "message": "Help me design a clean software feature plan"},
            ],
        }
    handoff_role = base["handoff_role"]
    h_id, h_name = TEAM_DIRECTORY.get(handoff_role, ("CIT-0001", "Arin"))
    return {
        "role": occupation,
        **base,
        "handoff_id": h_id,
        "handoff_name": h_name,
    }


def build_team_roster() -> list[dict[str, str]]:
    return [
        {"citizen_id": cid, "name": name, "role": role}
        for role, (cid, name) in TEAM_DIRECTORY.items()
    ]


def is_role_dev_task(message: str, occupation: str) -> bool:
    """Return True when the user is asking a tech AI agent to do actual role work."""
    if occupation not in ROLE_PLAYBOOKS:
        return False
    low = message.lower().strip()
    if any(low.startswith(prefix) for prefix in _NON_DEV_PREFIXES):
        return False
    if "http://" in low or "https://" in low:
        return False
    return bool(_TASK_TRIGGER_RE.search(low))


def extract_feature_name(message: str) -> tuple[str, str]:
    """Extract a readable feature label and URL/code-safe slug from a dev task prompt."""
    clean = re.sub(r"[^a-zA-Z0-9\s-]", " ", message.lower())
    words = [w for w in clean.split() if len(w) >= 2 and w not in _FEATURE_STOPWORDS]
    if not words:
        return "Application Feature", "items"
    chosen = words[:3]
    label = " ".join(w.capitalize() for w in chosen)
    slug = "_".join(re.sub(r"[^a-z0-9]", "", w) for w in chosen if re.sub(r"[^a-z0-9]", "", w))
    slug = slug or "items"
    return label, slug


def generate_role_deliverable(
    citizen: Any,
    message: str,
    active_context: str | None = None,
) -> dict[str, Any]:
    """Produce a real, role-authentic engineering deliverable tailored to the user's request."""
    role = citizen.occupation
    profile = get_role_profile(role)
    feature_label, slug = extract_feature_name(message)
    if feature_label == "Application Feature" and active_context:
        feature_label = active_context
        slug = re.sub(r"[^a-z0-9]+", "_", active_context.lower()).strip("_") or "items"
    cls_name = "".join(part.capitalize() for part in slug.split("_")) or "Service"
    route = slug.replace("_", "-")
    if not route.endswith("s") and route not in {"auth", "login", "search", "health", "chat"}:
        route_plural = route + "s"
    else:
        route_plural = route

    h_name = profile["handoff_name"]
    h_role = profile["handoff_role"]
    h_id = profile["handoff_id"]

    if role == "Backend Engineer":
        deliv_type = "Backend API & SQL Schema"
        body = (
            f"Got it — putting on my **Backend Engineer** hat for **{feature_label}**. "
            f"Here's the database schema, REST API contract, and starter FastAPI code:\n\n"
            f"**PostgreSQL Schema**\n"
            f"```sql\n"
            f"CREATE TABLE {slug} (\n"
            f"    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n"
            f"    title VARCHAR(160) NOT NULL,\n"
            f"    owner_id UUID NOT NULL,\n"
            f"    status VARCHAR(32) NOT NULL DEFAULT 'active',\n"
            f"    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,\n"
            f"    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),\n"
            f"    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()\n"
            f");\n"
            f"CREATE INDEX idx_{slug}_owner_status ON {slug} (owner_id, status);\n"
            f"```\n\n"
            f"**REST Endpoints**\n"
            f"- `GET /api/{route_plural}` — paginated list (cursor + filter by `status`)\n"
            f"- `POST /api/{route_plural}` — validate payload, insert in a transaction (`201 Created`)\n"
            f"- `GET /api/{route_plural}/{{id}}` — cached lookup with Redis TTL (`60s`)\n"
            f"- `PATCH /api/{route_plural}/{{id}}` — partial update + invalidate cache\n"
            f"- `DELETE /api/{route_plural}/{{id}}` — soft delete (`204 No Content`)\n\n"
            f"**Starter Handler (FastAPI)**\n"
            f"```python\n"
            f"from fastapi import APIRouter, HTTPException\n"
            f"from pydantic import BaseModel, Field\n\n"
            f"router = APIRouter(prefix='/api/{route_plural}', tags=['{slug}'])\n\n"
            f"class {cls_name}Create(BaseModel):\n"
            f"    title: str = Field(min_length=2, max_length=160)\n\n"
            f"@router.post('/', status_code=201)\n"
            f"def create_{slug}(payload: {cls_name}Create):\n"
            f"    return {{'title': payload.title, 'status': 'active'}}\n"
            f"```\n\n"
            f"**Reliability Checklist**\n"
            f"- Use parameterized queries, idempotency keys on writes, and rate limiting on public endpoints."
        )
    elif role == "Software Developer":
        deliv_type = "Code Implementation"
        body = (
            f"On it — building a clean, modular implementation for **{feature_label}**:\n\n"
            f"**Starter Implementation (`{slug}.py`)**\n"
            f"```python\n"
            f"from dataclasses import dataclass, field\n"
            f"from datetime import datetime\n"
            f"from typing import Any\n\n"
            f"@dataclass\n"
            f"class {cls_name}Item:\n"
            f"    item_id: str\n"
            f"    title: str\n"
            f"    done: bool = False\n"
            f"    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())\n\n"
            f"class {cls_name}Service:\n"
            f"    def __init__(self) -> None:\n"
            f"        self._items: dict[str, {cls_name}Item] = {{}}\n\n"
            f"    def add(self, title: str) -> {cls_name}Item:\n"
            f"        clean = title.strip()\n"
            f"        if not clean:\n"
            f"            raise ValueError('Title cannot be empty.')\n"
            f"        item_id = f'{slug[:3].upper()}-{{len(self._items) + 1:04d}}'\n"
            f"        item = {cls_name}Item(item_id=item_id, title=clean)\n"
            f"        self._items[item_id] = item\n"
            f"        return item\n\n"
            f"    def complete(self, item_id: str) -> {cls_name}Item:\n"
            f"        if item_id not in self._items:\n"
            f"            raise KeyError(f'Unknown ID: {{item_id}}')\n"
            f"        self._items[item_id].done = True\n"
            f"        return self._items[item_id]\n\n"
            f"    def list_all(self) -> list[dict[str, Any]]:\n"
            f"        return [vars(i) for i in self._items.values()]\n"
            f"```\n\n"
            f"**Design Notes**\n"
            f"- Explicit input validation (`ValueError` / `KeyError`) keeps bugs loud and testable.\n"
            f"- Swap `_items` for a repository interface later without changing callers."
        )
    elif role == "Software Architect":
        deliv_type = "System Architecture"
        body = (
            f"Here's my **Software Architecture** blueprint for **{feature_label}**:\n\n"
            f"**Component Flow**\n"
            f"```text\n"
            f"[Web/Mobile UI] -> [API Gateway / Auth] -> [{cls_name} Service]\n"
            f"                                               |-> [PostgreSQL Primary]\n"
            f"                                               |-> [Redis Cache]\n"
            f"                                               |-> [Event Bus / Workers]\n"
            f"```\n\n"
            f"**Service Boundaries**\n"
            f"- **API Gateway:** TLS termination, JWT auth, rate limiting, request IDs.\n"
            f"- **{cls_name} Domain Service:** Pure business rules isolated from DB/HTTP frameworks.\n"
            f"- **Async Worker:** Handles notifications, exports, and slow side effects via queue.\n\n"
            f"**Key ADR Trade-offs**\n"
            f"- Start as a **modular monolith** if team size is small; split out `{slug}` service when traffic or deploy cadence diverges.\n"
            f"- Favor **strong consistency** for core writes (PostgreSQL ACID) and **eventual consistency** for feeds/analytics (events + cache)."
        )
    elif role == "QA Tester":
        deliv_type = "QA Test Plan & pytest"
        body = (
            f"Here's my **QA Test Plan & Automated Suite** for **{feature_label}**:\n\n"
            f"**Test Matrix**\n"
            f"- **Happy Path:** Valid creation, retrieval, update, and completion flows succeed.\n"
            f"- **Boundary Cases:** Empty string, max-length input (160 chars), duplicate IDs, pagination limits.\n"
            f"- **Negative/Error Cases:** Missing auth token (`401`), invalid payload (`422`), missing ID (`404`).\n"
            f"- **Non-Functional:** Response p95 < 200ms, idempotent retries, XSS/SQLi input rejection.\n\n"
            f"**Starter Test Suite (`test_{slug}.py`)**\n"
            f"```python\n"
            f"import pytest\n\n"
            f"def test_{slug}_happy_path_and_validation(service):\n"
            f"    item = service.add('Verify {feature_label}')\n"
            f"    assert item.title == 'Verify {feature_label}'\n"
            f"    assert item.done is False\n\n"
            f"    with pytest.raises(ValueError):\n"
            f"        service.add('   ')\n\n"
            f"def test_{slug}_missing_id_raises(service):\n"
            f"    with pytest.raises(KeyError):\n"
            f"        service.complete('MISSING-999')\n"
            f"```"
        )
    elif role == "Requirements Analyst":
        deliv_type = "PRD & User Stories"
        body = (
            f"Here's the **Requirements Specification** for **{feature_label}**:\n\n"
            f"**User Stories**\n"
            f"- As a user, I want to create and manage **{feature_label}** quickly so I stay productive.\n"
            f"- As an admin, I want clear status visibility and audit history for **{feature_label}**.\n\n"
            f"**Acceptance Criteria (Given / When / Then)**\n"
            f"- **Given** valid input, **when** I submit a request, **then** it saves persistently and returns confirmation in < 300ms.\n"
            f"- **Given** empty or invalid fields, **when** I submit, **then** clear inline validation feedback appears with no partial writes.\n"
            f"- **Given** an unauthorized user, **when** they access protected actions, **then** access is denied (`401/403`).\n\n"
            f"**Non-Functional Requirements & Scope**\n"
            f"- Reliability: persistent storage + backups; Accessibility: keyboard + WCAG AA contrast.\n"
            f"- Out of scope for v1: third-party sync & bulk migrations."
        )
    elif role == "DevOps Engineer":
        deliv_type = "Dockerfile & CI/CD Pipeline"
        body = (
            f"Here's a production-ready **DevOps Setup** for **{feature_label}**:\n\n"
            f"**`Dockerfile`**\n"
            f"```dockerfile\n"
            f"FROM python:3.12-slim\n"
            f"WORKDIR /app\n"
            f"COPY requirements.txt .\n"
            f"RUN pip install --no-cache-dir -r requirements.txt\n"
            f"COPY . .\n"
            f"USER 1000\n"
            f"EXPOSE 8000\n"
            f"HEALTHCHECK CMD python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')\"\n"
            f"CMD [\"uvicorn\", \"app.main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]\n"
            f"```\n\n"
            f"**CI/CD Stages (GitHub Actions)**\n"
            f"- `lint & test` -> run `pytest`, type checks, and dependency audit on every PR.\n"
            f"- `build` -> tag immutable container image with git SHA and push to registry.\n"
            f"- `deploy` -> rolling/blue-green deploy with `/health` gate + automatic rollback on error spike.\n"
            f"- `observability` -> structured JSON logs, p95 latency SLO (< 250ms), and error-rate alerts."
        )
    elif role == "Cybersecurity Engineer":
        deliv_type = "Threat Model & Security Checklist"
        body = (
            f"Here's my **Threat Model & OWASP Audit** for **{feature_label}**:\n\n"
            f"**STRIDE Risks**\n"
            f"- **Spoofing:** Enforce signed short-lived tokens (JWT/OAuth2 + MFA for admins).\n"
            f"- **Tampering / Injection:** Parameterized SQL only + strict schema validation (Pydantic).\n"
            f"- **Information Disclosure:** Never return stack traces, passwords, or `.env` values in errors/logs.\n"
            f"- **Elevation of Privilege:** Check resource `owner_id` server-side on every read/write (prevent IDOR).\n\n"
            f"**Hardening Checklist**\n"
            f"- Hash passwords with `argon2id` or `bcrypt`.\n"
            f"- Escape HTML output + enable `Content-Security-Policy` & `Strict-Transport-Security`.\n"
            f"- Add per-IP/user rate limits and audit-log auth & sensitive mutations."
        )
    elif role == "Game Developer":
        deliv_type = "Gameplay Loop & Starter Code"
        body = (
            f"Let's build **{feature_label}**! Here's the **Game Dev Blueprint**:\n\n"
            f"**Core Gameplay Loop**\n"
            f"- `Input -> Physics/State Update (fixed dt) -> Collision/Rules -> Render/Feedback -> Reward`\n"
            f"- Add **juice**: subtle camera shake, coyote time, hit-stop frames, and snappy sound/particle cues.\n\n"
            f"**Starter Loop (JavaScript / Canvas / Three.js ready)**\n"
            f"```javascript\n"
            f"const state = {{ x: 100, y: 240, vx: 0, vy: 0, grounded: true }};\n"
            f"const GRAVITY = 1200;\n\n"
            f"function update(dt, input) {{\n"
            f"  state.vx = (input.right ? 1 : input.left ? -1 : 0) * 260;\n"
            f"  if (input.jump && state.grounded) {{ state.vy = -520; state.grounded = false; }}\n"
            f"  state.vy += GRAVITY * dt;\n"
            f"  state.x += state.vx * dt;\n"
            f"  state.y += state.vy * dt;\n"
            f"  if (state.y >= 240) {{ state.y = 240; state.vy = 0; state.grounded = true; }}\n"
            f"}}\n"
            f"```\n\n"
            f"**Optimization Tips**\n"
            f"- Clamp `dt <= 0.05` so tab-switches never tunnel players through floors.\n"
            f"- Keep entities data-driven (position, velocity, collider, sprite/mesh) for clean scaling."
        )
    elif role == "AI/ML Engineer":
        deliv_type = "ML/AI Pipeline & Code"
        body = (
            f"Here's my **AI/ML Engineering Design** for **{feature_label}**:\n\n"
            f"**Architecture & Workflow**\n"
            f"- **Data / Context:** Collect clean labeled examples (or chunk + embed documents for RAG).\n"
            f"- **Baseline First:** Start with a simple interpretable model or zero-shot prompt before fine-tuning.\n"
            f"- **Evaluation:** Track task accuracy, latency, groundedness/hallucination rate, and regression test set.\n"
            f"- **Feedback Loop:** Log real edge cases to improve prompts, retrieval, or PPO reward shaping.\n\n"
            f"**Starter Pipeline (`{slug}_pipeline.py`)**\n"
            f"```python\n"
            f"def run_{slug}_pipeline(query: str, retriever, model) -> dict:\n"
            f"    docs = retriever.search(query, top_k=4)\n"
            f"    context = '\\n---\\n'.join(d['text'] for d in docs)\n"
            f"    answer = model.generate(question=query, context=context)\n"
            f"    return {{'answer': answer, 'sources': [d['url'] for d in docs]}}\n"
            f"```"
        )
    else:  # Frontend Developer
        deliv_type = "UI Component & Accessibility"
        body = (
            f"Here's a clean **Frontend UI/UX Spec & Starter Component** for **{feature_label}**:\n\n"
            f"**Component Tree & States**\n"
            f"- `{cls_name}Shell` -> Header / FilterBar / ContentGrid / ActionDrawer\n"
            f"- Always handle **Loading** (skeleton), **Empty** (friendly CTA), **Error** (retry button), and **Success** states.\n\n"
            f"**Starter HTML & CSS**\n"
            f"```html\n"
            f"<section class=\"panel\" aria-label=\"{feature_label}\">\n"
            f"  <header class=\"panel-head\"><h2>{feature_label}</h2></header>\n"
            f"  <form id=\"{route}-form\">\n"
            f"    <label for=\"{route}-input\">Title</label>\n"
            f"    <input id=\"{route}-input\" type=\"text\" required />\n"
            f"    <button type=\"submit\">Save</button>\n"
            f"  </form>\n"
            f"</section>\n"
            f"```\n\n"
            f"**UX & Accessibility Checklist**\n"
            f"- Responsive CSS Grid/Flexbox across mobile & desktop, visible focus rings, `aria-live` status feedback, and WCAG AA contrast."
        )

    body += (
        f"\n\n**Next Team Handoff:** Want me to pass **{feature_label}** to "
        f"**{h_name} ({h_role})** next?"
    )

    return {
        "reply": body,
        "mood": "focused",
        "thought": f"Delivered {deliv_type} for {feature_label}."[:135],
        "role_deliverable": {
            "role": role,
            "deliverable_type": deliv_type,
            "feature": feature_label,
            "handoff_id": h_id,
            "handoff_name": h_name,
            "handoff_role": h_role,
        },
    }
