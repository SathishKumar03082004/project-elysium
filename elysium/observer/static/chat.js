const ROLE_META = {
  "Requirements Analyst": { tag: "PRD", icon: "📋", color: "#38bdf8" },
  "Software Architect": { tag: "ARCH", icon: "🏛️", color: "#818cf8" },
  "Backend Engineer": { tag: "BE", icon: "🗄️", color: "#f59e0b" },
  "Software Developer": { tag: "DEV", icon: "💻", color: "#34d399" },
  "Frontend Developer": { tag: "FE", icon: "🎨", color: "#ec4899" },
  "Game Developer": { tag: "GAME", icon: "🎮", color: "#f43f5e" },
  "AI/ML Engineer": { tag: "AI", icon: "🧠", color: "#a855f7" },
  "QA Tester": { tag: "QA", icon: "🧪", color: "#22c55e" },
  "Cybersecurity Engineer": { tag: "SEC", icon: "🛡️", color: "#14b8a6" },
  "DevOps Engineer": { tag: "OPS", icon: "🚀", color: "#fb923c" },
};

const PIPELINE_ORDER = [
  "Requirements Analyst",
  "Software Architect",
  "Backend Engineer",
  "Software Developer",
  "Frontend Developer",
  "Game Developer",
  "AI/ML Engineer",
  "QA Tester",
  "Cybersecurity Engineer",
  "DevOps Engineer",
];

const DEV_KEYWORDS = [
  "build ", "create ", "make ", "generate ", "scaffold ", "implement ", "develop ",
  "refactor ", "debug ", "deploy ", "code", "python", "javascript", "typescript",
  "html", "css", "sql", "postgres", "postgresql", "schema", "database", "rest api",
  "api ", "endpoint", "graphql", "redis", "fastapi", "frontend", "backend", "ui ",
  "ux ", "navbar", "dashboard", "login form", "component", "aria", "qa", "test plan",
  "pytest", "unit test", "testing", "security", "threat model", "owasp", "xss",
  "sql injection", "docker", "dockerfile", "kubernetes", "ci/cd", "pipeline",
  "terraform", "devops", "requirement", "user story", "prd", "architecture",
  "microservices", "system design", "game", "snake", "platformer", "pong", "shader",
  "three.js", "webgl", "rag", "ppo", "llm", "machine learning", "ml pipeline",
  "web app", "webapp", "todo app", "notes app", "website", "application", "project",
  "feature", "script", "algorithm", "function", "class", "module", "bug",
];

const NON_DEV_PREFIXES = [
  "what is ", "what are ", "who is ", "who was ", "when was ", "when is ",
  "where is ", "why is ", "why does ", "how does ", "tell me about ",
  "search ", "look up ", "latest news", "summarize ",
];

const PC_HINT_RE = /\b(battery|cpu|ram|memory usage|disk|screenshot|screen shot|volume|mute|unmute|clipboard|lock screen|open calculator|open notepad|open chrome|open vscode|open explorer|list files|desktop files|run command|check laptop|laptop status|pc status|system info)\b/i;

let worldState = null;
let isLiveConnected = false;
let isDispatching = false;
let lastMessagesSig = "";
let lastRosterSig = "";
let lastSessionsSig = "";
let lastMemSig = "";
let searchQuery = "";
let activeReportTabs = {};

const FALLBACK_WORKERS = [
  { citizen_id: "CIT-0001", name: "Arin", occupation: "Software Architect", location: "research_lab", current_activity: "idle", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0002", name: "Mira", occupation: "Software Developer", location: "workshop", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0003", name: "Kiran", occupation: "QA Tester", location: "clinic", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0004", name: "Elena", occupation: "Requirements Analyst", location: "school", current_activity: "idle", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0005", name: "Noah", occupation: "DevOps Engineer", location: "construction_site", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0006", name: "Sara", occupation: "Cybersecurity Engineer", location: "observatory", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0007", name: "Dev", occupation: "Game Developer", location: "studio", current_activity: "idle", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0008", name: "Lina", occupation: "AI/ML Engineer", location: "research_lab", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0009", name: "Omar", occupation: "Backend Engineer", location: "market", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0010", name: "Riya", occupation: "Frontend Developer", location: "library", current_activity: "work", life_state: "healthy", learning: { domain_progress: { mastery_pct: 100 } } },
];

function escapeHtml(raw) {
  return String(raw ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatRichText(raw) {
  const src = String(raw ?? "");
  const codeBlocks = [];
  const placeholderText = src.replace(/```([\s\S]*?)```/g, (_, code) => {
    const idx = codeBlocks.length;
    codeBlocks.push(escapeHtml(code.trim()));
    return `@@CODEBLOCK_${idx}@@`;
  });

  const escaped = escapeHtml(placeholderText);
  const inline = (s) =>
    s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");

  const blocks = escaped.split(/\n{2,}/);
  const rendered = blocks
    .map((block) => {
      const codeMatch = block.trim().match(/^@@CODEBLOCK_(\d+)@@$/);
      if (codeMatch) {
        return `<pre class="rich-pre"><code>${codeBlocks[Number(codeMatch[1])]}</code></pre>`;
      }
      const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
      if (lines.length === 0) return "";
      if (lines.every((l) => /^[-•]\s+/.test(l))) {
        return `<ul class="rich-list">${lines.map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      if (lines.length > 1 && lines.slice(1).every((l) => /^[-•]\s+/.test(l))) {
        return `<p class="rich-p">${inline(lines[0])}</p><ul class="rich-list">${lines.slice(1).map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      if (lines.every((l) => /^&gt;\s?/.test(l))) {
        return `<div class="nx-quote-note">${lines.map((l) => inline(l.replace(/^&gt;\s?/, ""))).join("<br />")}</div>`;
      }
      return `<p class="rich-p">${lines.map((l) => inline(l)).join("<br />")}</p>`;
    })
    .join("");
  return rendered.replace(/@@CODEBLOCK_(\d+)@@/g, (_, idx) => `<pre class="rich-pre"><code>${codeBlocks[Number(idx)]}</code></pre>`);
}

function classifyPrompt(raw) {
  const clean = String(raw || "").trim();
  const hasDir = Boolean(document.getElementById("cw-master-dir")?.value?.trim());
  if (!clean) return hasDir ? "dev" : "idle";
  if (hasDir) return "dev";
  const low = clean.toLowerCase();
  if (/^(hi|hello|hey|help|thanks|thank you|what can you do|start)[\s!.?]*$/.test(low)) return "direct";
  if (/(team status|agent status|show team|list agents|worker status|all agents)/.test(low)) return "direct";
  if (/https?:\/\//i.test(clean)) return "direct";
  if (PC_HINT_RE.test(clean) && !/\b(build|create|scaffold|implement)\b.*\b(app|game|website|api|system)\b/i.test(clean)) {
    return "direct";
  }
  const padded = ` ${low} `;
  const isQ = NON_DEV_PREFIXES.some((p) => low.startsWith(p));
  const hasStrongVerb = ["build ", "create ", "implement ", "design ", "write ", "code ", "develop ", "refactor ", "fix ", "debug ", "deploy ", "test ", "audit ", "architect ", "scaffold ", "generate ", "threat model"].some((v) => padded.includes(v));
  if (isQ && !hasStrongVerb) return "direct";
  if (DEV_KEYWORDS.some((kw) => padded.includes(kw))) return "dev";
  return "direct";
}

function updateRoutePreview() {
  const input = document.getElementById("cw-input");
  const pill = document.getElementById("nx-route-pill");
  if (!pill) return;
  const kind = classifyPrompt(input?.value || "");
  if (kind === "dev") {
    pill.className = "nx-route-pill dev";
    pill.textContent = "⚡ DEV TASK → ALL 10 AI agents in SDLC order";
  } else if (kind === "direct") {
    pill.className = "nx-route-pill direct";
    pill.textContent = "👑 NON-DEV → NEXUS Direct (LLM + Memory + Context)";
  } else {
    pill.className = "nx-route-pill idle";
    pill.textContent = "Auto-Route: Dev task deploys ALL 10 agents • Non-dev runs inside NEXUS";
  }
}

function showToast(msg) {
  const el = document.getElementById("cw-toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 3200);
}

async function apiFetch(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || "Request failed");
  }
  return res.json();
}

function activityDotClass(activity) {
  const a = String(activity || "idle").toLowerCase();
  if (a === "work") return "dot-work";
  if (a === "sleep") return "dot-sleep";
  if (a === "walk") return "dot-walk";
  if (a === "eat") return "dot-eat";
  if (a === "socialize") return "dot-social";
  return "dot-idle";
}

function renderLlmPill() {
  const pill = document.getElementById("nx-llm-pill");
  const text = document.getElementById("nx-llm-text");
  if (!pill || !text) return;
  const llm = worldState?.master_agent?.llm;
  if (!llm) {
    pill.className = "nx-llm-pill offline";
    text.textContent = "LLM: Preview";
    return;
  }
  const st = llm.state || "unconfigured";
  const label = llm.active_provider ? `${llm.active_provider}/${llm.active_model || ""}` : "Not set";
  if (st === "live") {
    pill.className = "nx-llm-pill live";
    text.textContent = `LLM LIVE • ${label}`;
  } else if (st === "configured") {
    pill.className = "nx-llm-pill ready";
    text.textContent = `LLM READY • ${label}`;
  } else if (st === "no_credits") {
    pill.className = "nx-llm-pill warn";
    text.textContent = `LLM: NO CREDITS (${llm.active_provider || "key"})`;
  } else if (st === "auth_error") {
    pill.className = "nx-llm-pill warn";
    text.textContent = "LLM: INVALID KEY";
  } else if (st === "unreachable") {
    pill.className = "nx-llm-pill warn";
    text.textContent = "LLM: UNREACHABLE";
  } else {
    pill.className = "nx-llm-pill offline";
    text.textContent = "LLM: Setup Required";
  }
}

function renderSessions() {
  const el = document.getElementById("nx-sessions-list");
  const countEl = document.getElementById("nx-session-count");
  const badge = document.getElementById("nx-active-chat-badge");
  const ma = worldState?.master_agent || {};
  const sessions = ma.sessions || [];
  const active = ma.active_session;
  if (countEl) countEl.textContent = String(sessions.length);
  if (badge && active) badge.textContent = active.title || "New Chat";
  if (!el) return;

  const sig = JSON.stringify(sessions.map((s) => [s.session_id, s.title, s.active, s.message_count]));
  if (sig === lastSessionsSig) return;
  lastSessionsSig = sig;

  el.innerHTML = "";
  sessions.forEach((s) => {
    const row = document.createElement("div");
    row.className = `nx-session-item ${s.active ? "active" : ""}`;
    row.innerHTML = `
      <button type="button" class="nx-session-main" data-id="${escapeHtml(s.session_id)}" title="${escapeHtml(s.title)}">
        <span class="nx-session-icon">💬</span>
        <span class="nx-session-info">
          <span class="nx-session-title">${escapeHtml(s.title || "New Chat")}</span>
          <span class="nx-session-meta">${s.message_count || 0} msgs</span>
        </span>
      </button>
      <div class="nx-session-actions">
        <button type="button" class="nx-icon-btn js-rename-sess" data-id="${escapeHtml(s.session_id)}" data-title="${escapeHtml(s.title || "New Chat")}" title="Rename chat">✎</button>
        <button type="button" class="nx-icon-btn danger js-del-sess" data-id="${escapeHtml(s.session_id)}" title="Delete chat">✕</button>
      </div>
    `;
    el.appendChild(row);
  });

  el.querySelectorAll(".nx-session-main").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const sid = btn.getAttribute("data-id");
      if (!sid || !isLiveConnected) return;
      try {
        worldState = await apiFetch("/api/master/sessions/select", {
          method: "POST",
          body: JSON.stringify({ session_id: sid }),
        });
        activeReportTabs = {};
        lastMessagesSig = "";
        lastSessionsSig = "";
        renderAll();
        document.getElementById("cw-input")?.focus();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  el.querySelectorAll(".js-rename-sess").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const sid = btn.getAttribute("data-id");
      const current = btn.getAttribute("data-title") || "";
      const next = window.prompt("Rename chat session:", current);
      if (!next || !next.trim() || next.trim() === current) return;
      try {
        worldState = await apiFetch("/api/master/sessions/rename", {
          method: "POST",
          body: JSON.stringify({ session_id: sid, title: next.trim() }),
        });
        lastSessionsSig = "";
        renderAll();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  el.querySelectorAll(".js-del-sess").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const sid = btn.getAttribute("data-id");
      if (!sid) return;
      try {
        worldState = await apiFetch("/api/master/sessions/delete", {
          method: "POST",
          body: JSON.stringify({ session_id: sid }),
        });
        activeReportTabs = {};
        lastMessagesSig = "";
        lastSessionsSig = "";
        renderAll();
        showToast("Chat session deleted.");
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

async function createNewChat() {
  if (!isLiveConnected) {
    showToast("Start the observer server to create chat sessions.");
    return;
  }
  try {
    worldState = await apiFetch("/api/master/sessions/new", {
      method: "POST",
      body: JSON.stringify({ title: "New Chat" }),
    });
    activeReportTabs = {};
    lastMessagesSig = "";
    lastSessionsSig = "";
    renderAll();
    document.getElementById("cw-input")?.focus();
    showToast("Started a brand new chat!");
  } catch (err) {
    showToast(err.message);
  }
}

function renderPipeline(citizens, lastMsg) {
  const track = document.getElementById("nx-pipeline-track");
  const wrap = document.getElementById("nx-pipeline-wrap");
  const label = document.getElementById("nx-pipe-label");
  const badge = document.getElementById("nx-pipe-mode");
  const orb = document.getElementById("nx-header-orb");
  if (!track) return;

  const del = lastMsg?.delegation;
  const isAll10 = isDispatching
    ? classifyPrompt(document.getElementById("cw-input")?.value || "") === "dev"
    : del?.controller_mode === "all_agents";
  const isDirect = !isAll10 && (del?.controller_mode === "master_direct" || (lastMsg && (String(lastMsg.source || "").startsWith("master-") || String(lastMsg.source || "").startsWith("llm:"))));

  wrap?.classList.toggle("mode-all", isAll10);
  wrap?.classList.toggle("mode-direct", isDirect);
  wrap?.classList.toggle("is-running", isDispatching);
  orb?.classList.toggle("is-running", isDispatching);

  if (label && badge) {
    if (isDispatching) {
      label.textContent = "NEXUS PROCESSING WITH MEMORY & CONTEXT...";
      badge.textContent = "ACTIVE";
      badge.className = "nx-mode-badge active";
    } else if (isAll10) {
      label.textContent = "ALL 10 SPECIALIST AGENTS COLLABORATED";
      badge.textContent = "ALL-10 DEV";
      badge.className = "nx-mode-badge dev";
    } else if (isDirect) {
      label.textContent = "HANDLED DIRECTLY BY NEXUS (WORKERS STANDBY)";
      badge.textContent = "NEXUS DIRECT";
      badge.className = "nx-mode-badge direct";
    } else {
      label.textContent = "ORCHESTRATION MATRIX • 10 LOCKED AGENTS READY";
      badge.textContent = "STANDBY";
      badge.className = "nx-mode-badge";
    }
  }

  const byRole = new Map((citizens || []).map((c) => [c.occupation, c]));
  const activeRoles = new Set((del?.agents || []).map((a) => a.role));
  const leadRole = (del?.agents || []).find((a) => a.is_lead)?.role || null;

  track.innerHTML = "";
  PIPELINE_ORDER.forEach((role, idx) => {
    const meta = ROLE_META[role] || { tag: role.slice(0, 3).toUpperCase(), icon: "⚙️", color: "#38bdf8" };
    const worker = byRole.get(role);
    const engaged = isAll10 && (isDispatching || activeRoles.has(role));
    const node = document.createElement("div");
    node.className = `nx-pipe-node ${engaged ? "engaged" : ""} ${leadRole === role ? "is-lead" : ""}`;
    node.style.setProperty("--node-color", meta.color);
    node.style.setProperty("--node-delay", `${idx * 65}ms`);
    node.title = `${worker?.name || role} — ${role} (LOCKED • Managed by NEXUS)`;
    node.innerHTML = `
      <span class="nx-pipe-icon">${meta.icon}</span>
      <span class="nx-pipe-tag">${meta.tag}</span>
    `;
    track.appendChild(node);
    if (idx < PIPELINE_ORDER.length - 1) {
      const link = document.createElement("span");
      link.className = `nx-pipe-link ${engaged ? "lit" : ""}`;
      track.appendChild(link);
    }
  });
}

function renderLockedWorkers(citizens) {
  const el = document.getElementById("cw-roster");
  const countEl = document.getElementById("nx-worker-count");
  if (!el) return;
  if (countEl) countEl.textContent = String(citizens.length);

  const q = searchQuery.trim().toLowerCase();
  const sig = `${q}:${citizens.map((c) => `${c.citizen_id}:${c.current_activity}:${Math.round(c.learning?.domain_progress?.mastery_pct ?? 0)}`).join("|")}`;
  if (sig === lastRosterSig) return;
  lastRosterSig = sig;

  const filtered = citizens.filter((c) => {
    if (!q) return true;
    return c.name.toLowerCase().includes(q) || c.occupation.toLowerCase().includes(q);
  });

  el.innerHTML = "";
  if (filtered.length === 0) {
    el.innerHTML = `<div class="muted" style="padding:8px;font-size:0.7rem;">No matches.</div>`;
    return;
  }

  filtered.forEach((c) => {
    const meta = ROLE_META[c.occupation] || { tag: "AGT", icon: "⚙️", color: "#38bdf8" };
    const mastery = Math.round(c.learning?.domain_progress?.mastery_pct ?? 0);
    const card = document.createElement("div");
    card.className = "nx-worker-card nx-worker-compact";
    card.setAttribute("aria-disabled", "true");
    card.setAttribute("title", `${c.name} (${c.occupation}) — LOCKED • Managed by NEXUS`);
    card.innerHTML = `
      <div class="nx-worker-avatar sm" style="border-color:${meta.color}66; background:${meta.color}1c; color:${meta.color};">
        <span>${meta.icon}</span>
        <span class="nx-state-dot ${activityDotClass(c.current_activity)}"></span>
      </div>
      <div class="nx-card-body">
        <div class="nx-card-top">
          <span class="nx-worker-name">${escapeHtml(c.name)}</span>
          <span class="nx-lock-chip">🔒 ${meta.tag}</span>
        </div>
        <div class="nx-mini-bar"><div class="nx-mini-fill" style="width:${mastery}%; background:${meta.color};"></div></div>
      </div>
    `;
    el.appendChild(card);
  });
}

function renderWelcomeHero() {
  const hero = document.createElement("div");
  hero.className = "nx-hero";
  hero.innerHTML = `
    <div class="nx-hero-orb">
      <span class="nx-orb-ring lg"></span>
      <span class="nx-orb-core lg">★</span>
    </div>
    <h2>NEXUS AI Command Center</h2>
    <p class="nx-hero-sub">Powered by <strong>multi-provider LLM</strong>, persistent <strong>Memory Vault</strong>, rolling <strong>chat context</strong>, and unlimited <strong>+ New Chats</strong>.</p>

    <div class="nx-lanes">
      <div class="nx-lane dev">
        <div class="nx-lane-head">⚡ DEVELOPMENT TASKS</div>
        <div class="nx-lane-title">Mobilizes ALL 10 Agents</div>
        <p>Apps, games, APIs, SQL, UI, QA, security, Docker, AI pipelines &amp; bug fixes—custom generated with context.</p>
        <div class="nx-lane-tags">PRD • ARCH • BE • DEV • FE • GAME • AI • QA • SEC • OPS</div>
      </div>
      <div class="nx-lane direct">
        <div class="nx-lane-head">👑 NON-DEVELOPMENT TASKS</div>
        <div class="nx-lane-title">Handled Directly by NEXUS</div>
        <p>Natural LLM dialogue, saved memories, web-grounded answers, PC controls &amp; workforce status.</p>
        <div class="nx-lane-tags">LLM + MEMORY + CHAT CONTEXT + WEB</div>
      </div>
    </div>

    <div class="nx-hero-actions">
      <button type="button" class="nx-hero-btn dev js-hero-prompt" data-msg="Build a complete todo web app with REST API and UI">🚀 Build Todo Web App</button>
      <button type="button" class="nx-hero-btn dev js-hero-prompt" data-msg="Write a QA test plan and pytest cases for user login">🧪 10-Agent QA Sprint</button>
      <button type="button" class="nx-hero-btn direct js-hero-prompt" data-msg="Remember that I prefer Python and FastAPI for backend">🧠 Save a Preference</button>
      <button type="button" class="nx-hero-btn direct js-hero-prompt" data-msg="Check battery and laptop status">💻 Check Laptop</button>
    </div>
  `;
  hero.querySelectorAll(".js-hero-prompt").forEach((btn) => {
    btn.addEventListener("click", () => sendMessage(btn.getAttribute("data-msg") || ""));
  });
  return hero;
}

function renderTeamTabsHtml(msgIdx, teamOutputs) {
  if (!Array.isArray(teamOutputs) || teamOutputs.length === 0) return "";
  const selectedTab = activeReportTabs[msgIdx] || "summary";
  const tabButtons = [
    `<button type="button" class="nx-tab-btn ${selectedTab === "summary" ? "active" : ""}" data-msg="${msgIdx}" data-tab="summary">★ Overview</button>`,
    ...teamOutputs.map((o) => {
      const meta = ROLE_META[o.role] || { tag: o.short_tag || "AGT", icon: "⚙️", color: "#38bdf8" };
      const isActive = selectedTab === o.role;
      return `<button type="button" class="nx-tab-btn ${isActive ? "active" : ""} ${o.is_lead ? "lead" : ""}" style="${isActive ? `border-color:${meta.color}; color:${meta.color};` : ""}" data-msg="${msgIdx}" data-tab="${escapeHtml(o.role)}" title="${escapeHtml(o.name)} — ${escapeHtml(o.role)}: ${escapeHtml(o.deliverable)}">${meta.icon} ${escapeHtml(meta.tag)}${o.is_lead ? "★" : ""}</button>`;
    }),
  ].join("");

  let panelHtml = "";
  if (selectedTab !== "summary") {
    const found = teamOutputs.find((o) => o.role === selectedTab);
    if (found) {
      const meta = ROLE_META[found.role] || { icon: "⚙️", color: "#38bdf8" };
      panelHtml = `
        <div class="nx-tab-panel" style="border-left-color:${meta.color};">
          <div class="nx-tab-panel-head">
            <span>${meta.icon} <strong>${escapeHtml(found.name)}</strong> • ${escapeHtml(found.role)} ${found.is_lead ? `<span class="nx-lead-pill">LEAD</span>` : ""}</span>
            <span class="pill">${escapeHtml(found.deliverable)}</span>
          </div>
          <div class="nx-tab-panel-body">${formatRichText(found.reply)}</div>
        </div>
      `;
    }
  }
  return `<div class="nx-report-tabs-wrap"><div class="nx-report-tabs">${tabButtons}</div>${panelHtml}</div>`;
}

function renderMessages() {
  const container = document.getElementById("cw-messages");
  if (!container) return;

  const ma = worldState?.master_agent || {};
  const history = ma.history || [];
  const last = history.length > 0 ? history[history.length - 1] : null;
  const sig = `${ma.active_session_id || ""}:${history.length}:${last ? last.timestamp + last.text + (last.agent_action?.status || "") : ""}:${JSON.stringify(activeReportTabs)}`;
  if (sig === lastMessagesSig) return;
  lastMessagesSig = sig;

  container.innerHTML = "";
  if (history.length === 0) {
    container.appendChild(renderWelcomeHero());
    return;
  }

  history.forEach((msg, msgIdx) => {
    const isUser = msg.role === "user";
    const row = document.createElement("div");
    row.className = `cw-msg-row ${isUser ? "user" : "assistant"}`;
    const timeStr = (msg.timestamp || "").replace("T", " ").slice(11, 16);

    if (isUser) {
      row.innerHTML = `
        <div class="cw-bubble user nx-user-bubble">
          <div class="cw-bubble-meta"><span>${escapeHtml(msg.sender || "You")}</span><span>${escapeHtml(timeStr)}</span></div>
          <div class="cw-bubble-text">${escapeHtml(msg.text)}</div>
        </div>
      `;
    } else {
      const isAll10 = msg.delegation?.controller_mode === "all_agents" || (Array.isArray(msg.team_outputs) && msg.team_outputs.length > 0);
      const laneBadge = isAll10
        ? `<span class="nx-msg-lane dev">⚡ ALL ${msg.team_outputs?.length || msg.delegation?.agents?.length || 10} AGENTS</span>`
        : `<span class="nx-msg-lane direct">👑 NEXUS DIRECT</span>`;
      const lm = msg.llm_meta;
      const llmChip = lm?.mode === "live"
        ? `<span class="nx-llm-chip live">● ${escapeHtml(lm.provider)}/${escapeHtml(lm.model)}</span>`
        : lm?.mode === "fallback"
        ? `<span class="nx-llm-chip fallback" title="${escapeHtml(lm.error || "")}">○ fallback</span>`
        : "";

      const aa = msg.agent_action;
      let agentHtml = "";
      if (aa) {
        const st = escapeHtml(aa.status || "executed");
        const badgeCls = aa.status === "executed" ? "agent-ok" : aa.status === "needs_confirmation" ? "agent-wait" : "agent-block";
        const confirmBtns = aa.status === "needs_confirmation"
          ? `<div class="agent-confirm-row">
               <button type="button" class="btn btn-primary btn-xs js-agent-confirm" data-id="${escapeHtml(aa.action_id)}" data-approve="true">Approve &amp; Run</button>
               <button type="button" class="btn btn-xs js-agent-confirm" data-id="${escapeHtml(aa.action_id)}" data-approve="false">Cancel</button>
             </div>`
          : aa.status === "blocked" && String(aa.summary || "").toLowerCase().includes("turned off")
          ? `<div class="agent-confirm-row">
               <button type="button" class="btn btn-primary btn-xs js-agent-enable-retry" data-retry="${escapeHtml(aa.instruction || "")}">Turn ON PC Access &amp; Retry</button>
             </div>`
          : "";
        agentHtml = `<div class="agent-card ${badgeCls}"><span class="agent-status">💻 ${escapeHtml(aa.tool)} • ${st.toUpperCase()}</span>${confirmBtns}</div>`;
      }

      const lw = msg.learned_web;
      let webHtml = "";
      if (lw) {
        const sources = Array.isArray(lw.sources) && lw.sources.length > 0
          ? lw.sources
          : lw.url
          ? [{ title: lw.topic, url: lw.url, domain: lw.source || "web" }]
          : [];
        if (sources.length > 0) {
          const links = sources.slice(0, 4)
            .map((s) => `<a class="chat-web-pill" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(s.title || s.url)}">🌐 ${escapeHtml(s.domain || lw.source || "web")} ↗</a>`)
            .join("");
          webHtml = `<div class="chat-sources-row"><span class="chat-sources-label">Sources:</span>${links}</div>`;
        }
      }

      const mr = msg.master_run;
      const masterRunHtml = mr
        ? `<div class="master-run-bar">
             <span>★ <strong>${escapeHtml(mr.run_id)}</strong> • ${mr.agents_count} Agents • ${mr.files_count} Files • ${mr.syntax_ok === false ? "⚠️ Check Syntax" : "✓ Verified"}</span>
             ${mr.files_count > 0 ? `<button type="button" class="btn btn-primary btn-xs js-open-master-folder" data-run="${escapeHtml(mr.run_id)}">Open Folder ↗</button>` : ""}
           </div>`
        : "";

      const tabsHtml = renderTeamTabsHtml(msgIdx, msg.team_outputs);
      const showSummaryBody = !tabsHtml || (activeReportTabs[msgIdx] || "summary") === "summary";

      row.innerHTML = `
        <div class="cw-avatar sm cw-master-avatar">★</div>
        <div class="cw-bubble assistant nx-ai-bubble ${isAll10 ? "is-all10" : "is-direct"}">
          <div class="cw-bubble-meta">
            <span><strong>NEXUS</strong> ${laneBadge} ${llmChip}</span>
            <span>${escapeHtml(timeStr)}</span>
          </div>
          ${showSummaryBody ? `<div class="cw-bubble-text">${formatRichText(msg.text)}</div>` : ""}
          ${tabsHtml}
          ${masterRunHtml}
          ${agentHtml}
          ${webHtml}
        </div>
      `;
    }
    container.appendChild(row);
  });

  container.querySelectorAll(".nx-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mIdx = btn.getAttribute("data-msg");
      const tab = btn.getAttribute("data-tab");
      if (mIdx !== null && tab) {
        activeReportTabs[mIdx] = tab;
        lastMessagesSig = "";
        renderMessages();
      }
    });
  });

  container.querySelectorAll(".js-agent-confirm").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const actionId = btn.getAttribute("data-id");
      const approved = btn.getAttribute("data-approve") === "true";
      btn.disabled = true;
      try {
        worldState = await apiFetch("/api/agent/confirm", {
          method: "POST",
          body: JSON.stringify({ action_id: actionId, approved }),
        });
        const res = worldState.agent_result;
        showToast(res ? `${res.status.toUpperCase()}: ${res.summary}` : "Updated action.");
        lastMessagesSig = "";
        renderAll();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  container.querySelectorAll(".js-agent-enable-retry").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const retryMsg = btn.getAttribute("data-retry") || "";
      setAgentEnabled(true, true);
      if (retryMsg) await sendMessage(retryMsg);
    });
  });

  container.querySelectorAll(".js-open-master-folder").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/master/open_folder", {
          method: "POST",
          body: JSON.stringify({ run_id: btn.getAttribute("data-run") }),
        });
        showToast(`Opened ${res.path}`);
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  if (Object.keys(activeReportTabs).length === 0) {
    container.scrollTop = container.scrollHeight;
  }
}

function renderMemories() {
  const ma = worldState?.master_agent || {};
  const memories = ma.memories || [];
  const countEl = document.getElementById("nx-mem-count");
  const ctxPill = document.getElementById("nx-context-pill");
  const listEl = document.getElementById("nx-mem-list");
  if (countEl) countEl.textContent = String(memories.length);
  if (ctxPill) ctxPill.textContent = `🧠 ${memories.length} memories • ${(ma.history || []).length} turns`;
  if (!listEl) return;

  const sig = JSON.stringify(memories.map((m) => [m.memory_id, m.content]));
  if (sig === lastMemSig) return;
  lastMemSig = sig;

  if (memories.length === 0) {
    listEl.innerHTML = `<div class="muted" style="font-size:0.68rem;">No saved memories yet. Say "Remember that I use..." or add one above.</div>`;
    return;
  }
  listEl.innerHTML = memories
    .slice(0, 15)
    .map(
      (m) => `
        <div class="nx-mem-item">
          <div class="nx-mem-meta">
            <span class="nx-mem-cat-pill">${escapeHtml(m.category)}</span>
            <button type="button" class="nx-icon-btn danger js-del-mem" data-id="${escapeHtml(m.memory_id)}" title="Forget">×</button>
          </div>
          <div class="nx-mem-text">${escapeHtml(m.content)}</div>
        </div>
      `
    )
    .join("");

  listEl.querySelectorAll(".js-del-mem").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        worldState = await apiFetch("/api/memory/delete", {
          method: "POST",
          body: JSON.stringify({ memory_id: btn.getAttribute("data-id") }),
        });
        lastMemSig = "";
        renderAll();
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

function renderTelemetry(citizens) {
  const ma = worldState?.master_agent || {};
  const stats = ma.profile?.stats || {};
  const runs = ma.runs || [];
  const active = ma.active_session || {};
  const ctx = active.context || {};

  document.getElementById("nx-stat-builds").textContent = String(stats.projects_built ?? runs.length);
  document.getElementById("nx-stat-sprints").textContent = String(stats.dev_sprints ?? 0);
  document.getElementById("nx-stat-direct").textContent = String(stats.direct_tasks ?? 0);
  document.getElementById("nx-stat-chats").textContent = String(stats.total_sessions ?? (ma.sessions || []).length);

  document.getElementById("nx-ctx-title").textContent = active.title || "New Chat";
  document.getElementById("nx-ctx-topic").textContent = ctx.active_topic || "—";
  document.getElementById("nx-ctx-project").textContent = ctx.last_project || "—";
  document.getElementById("nx-ctx-summary").textContent = active.summary || "Full rolling context window active (last 12 turns).";

  renderMemories();

  const buildsEl = document.getElementById("nx-builds-list");
  if (buildsEl) {
    if (runs.length === 0) {
      buildsEl.innerHTML = `<div class="muted" style="font-size:0.68rem;">No project builds yet.</div>`;
    } else {
      buildsEl.innerHTML = runs.slice(0, 4).map(
        (r) => `
          <div class="nx-build-card">
            <div class="nx-build-top"><strong>${escapeHtml(r.project_name)}</strong><span class="pill">${escapeHtml(r.run_id)}</span></div>
            <div class="nx-build-meta">${(r.steps || []).length} agents • ${(r.files_created || []).length} files</div>
            ${(r.files_created || []).length > 0 ? `<button type="button" class="btn btn-xs btn-primary js-telemetry-open" data-run="${escapeHtml(r.run_id)}">Open Folder ↗</button>` : ""}
          </div>
        `
      ).join("");
      buildsEl.querySelectorAll(".js-telemetry-open").forEach((b) => {
        b.addEventListener("click", async () => {
          try {
            const res = await apiFetch("/api/master/open_folder", {
              method: "POST",
              body: JSON.stringify({ run_id: b.getAttribute("data-run") }),
            });
            showToast(`Opened ${res.path}`);
          } catch (err) {
            showToast(err.message);
          }
        });
      });
    }
  }

  const matEl = document.getElementById("nx-matrix-list");
  if (matEl) {
    matEl.innerHTML = citizens.map((c) => {
      const meta = ROLE_META[c.occupation] || { tag: "AGT", icon: "⚙️", color: "#38bdf8" };
      const pct = Math.round(c.learning?.domain_progress?.mastery_pct ?? 0);
      return `
        <div class="nx-matrix-row">
          <span class="nx-matrix-who">${meta.icon} <strong>${escapeHtml(c.name)}</strong> <span class="muted">${meta.tag}</span></span>
          <span class="nx-matrix-act">${escapeHtml(c.current_activity)}</span>
          <span class="nx-matrix-pct" style="color:${meta.color};">${pct}%</span>
        </div>
      `;
    }).join("");
  }
}

function renderAll() {
  if (!worldState) return;
  const citizens = worldState.citizens || [];
  document.getElementById("cw-world-time").textContent = worldState.world?.world_time || "";
  const hist = worldState.master_agent?.history || [];
  const lastAi = [...hist].reverse().find((m) => m.role === "assistant");
  renderLlmPill();
  renderSessions();
  renderLockedWorkers(citizens);
  renderPipeline(citizens, lastAi);
  renderMessages();
  renderTelemetry(citizens);
}

/* ---------------- LLM Settings Modal ---------------- */
function syncSlotFields() {
  const llm = worldState?.master_agent?.llm;
  const slotName = document.getElementById("nx-llm-slot")?.value || "gemini";
  const slot = (llm?.providers || []).find((p) => p.name === slotName);
  const keyWrap = document.getElementById("nx-llm-key-wrap");
  const keyHint = document.getElementById("nx-llm-key-hint");
  const keyInput = document.getElementById("nx-llm-key");
  const modelInput = document.getElementById("nx-llm-model");
  const urlInput = document.getElementById("nx-llm-url");
  if (keyWrap) keyWrap.style.display = slotName === "ollama" ? "none" : "flex";
  if (keyHint) keyHint.textContent = slot?.key_preview ? `(saved: ${slot.key_preview})` : "(not set)";
  if (keyInput) keyInput.value = "";
  if (modelInput) modelInput.value = slot?.model || slot?.default_model || "";
  if (urlInput) urlInput.value = slot?.base_url || "";
}

function renderLlmModal() {
  const llm = worldState?.master_agent?.llm;
  const diag = document.getElementById("nx-llm-diag");
  const provSel = document.getElementById("nx-llm-provider");
  const grid = document.getElementById("nx-llm-providers-grid");
  if (!llm) return;
  if (provSel) provSel.value = llm.provider_mode || "auto";
  if (diag) {
    diag.className = `nx-llm-diag state-${llm.state || "unconfigured"}`;
    diag.textContent = llm.state === "live"
      ? `✅ LIVE — Connected to ${llm.active_provider}/${llm.active_model}`
      : `⚠️ Status: ${String(llm.state || "unconfigured").toUpperCase()}${llm.last_error ? ` — ${llm.last_error}` : ""}`;
  }
  if (grid) {
    grid.innerHTML = (llm.providers || []).map((p) => `
      <div class="nx-prov-card ${p.configured ? "configured" : ""}">
        <strong>${escapeHtml(p.label)}</strong>
        <span class="nx-prov-st">${escapeHtml(p.state)}</span>
        <span class="muted">${escapeHtml(p.model || p.default_model || "—")}</span>
      </div>
    `).join("");
  }
  syncSlotFields();
}

function openLlmModal() {
  document.getElementById("nx-llm-modal")?.classList.remove("hidden");
  renderLlmModal();
}

function closeLlmModal() {
  document.getElementById("nx-llm-modal")?.classList.add("hidden");
}

async function pollState() {
  const connBadge = document.getElementById("cw-conn-status");
  try {
    const data = await apiFetch("/api/state");
    isLiveConnected = true;
    connBadge.textContent = "LIVE API";
    connBadge.className = "badge badge-live";
    worldState = data;
    renderAll();
  } catch {
    isLiveConnected = false;
    connBadge.textContent = "PREVIEW";
    connBadge.className = "badge badge-offline";
    if (!worldState) {
      worldState = {
        world: { world_time: "Year 01 | Month 01 | Day 01" },
        master_agent: {
          profile: { stats: { projects_built: 0, dev_sprints: 0, direct_tasks: 0, total_sessions: 1 } },
          active_session_id: "CHAT-0001",
          active_session: { session_id: "CHAT-0001", title: "New Chat", summary: "", context: {} },
          sessions: [{ session_id: "CHAT-0001", title: "New Chat", active: true, message_count: 0 }],
          history: [],
          runs: [],
          memories: [],
          llm: null,
        },
        citizens: structuredClone(FALLBACK_WORKERS),
      };
      renderAll();
    }
  }
}

function setAgentEnabled(enabled, announce = false) {
  const agentToggle = document.getElementById("cw-allow-agent");
  const label = document.getElementById("cw-agent-state-label");
  if (agentToggle) agentToggle.checked = Boolean(enabled);
  if (label) label.textContent = enabled ? "ON • Safe tasks" : "OFF • Paused";
  agentToggle?.closest(".switch-card")?.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_agent", String(Boolean(enabled)));
  if (announce) showToast(enabled ? "PC Access turned ON." : "PC Access turned OFF.");
}

function setWebEnabled(enabled, announce = false) {
  const webToggle = document.getElementById("cw-allow-web");
  const label = document.getElementById("cw-web-state-label");
  if (webToggle) webToggle.checked = Boolean(enabled);
  if (label) label.textContent = enabled ? "ON • Grounded" : "OFF • Offline";
  webToggle?.closest(".switch-card")?.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_web", String(Boolean(enabled)));
  if (announce) showToast(enabled ? "Web Search turned ON." : "Web Search turned OFF.");
}

async function sendMessage(rawText) {
  const text = String(rawText || "").trim();
  if (!text) return;

  const lowText = text.toLowerCase();
  const inputEl = document.getElementById("cw-input");
  if (/^(turn on|enable|activate|switch on)\s+(?:the\s+)?(?:laptop\s+agent|pc\s+access)$/.test(lowText)) {
    setAgentEnabled(true, true);
    if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; updateRoutePreview(); }
    return;
  }
  if (/^(turn off|disable|deactivate|switch off)\s+(?:the\s+)?(?:laptop\s+agent|pc\s+access)$/.test(lowText)) {
    setAgentEnabled(false, true);
    if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; updateRoutePreview(); }
    return;
  }

  const sender = (document.getElementById("cw-sender-name")?.value || "You").trim() || "You";
  const allowWeb = document.getElementById("cw-allow-web")?.checked ?? true;
  const allowAgent = document.getElementById("cw-allow-agent")?.checked ?? true;
  const outDir = document.getElementById("cw-master-dir")?.value?.trim() || null;
  const sessionId = worldState?.master_agent?.active_session_id || null;
  const sendBtn = document.getElementById("cw-send");

  if (!isLiveConnected) {
    showToast("Start the observer server (python -m elysium.observer.server) to talk to NEXUS.");
    return;
  }

  isDispatching = true;
  sendBtn.disabled = true;
  sendBtn.textContent = classifyPrompt(text) === "dev" ? "Deploying 10..." : "Thinking...";
  renderPipeline(worldState?.citizens || [], null);

  try {
    worldState = await apiFetch("/api/master/task", {
      method: "POST",
      body: JSON.stringify({
        prompt: text,
        output_dir: outDir,
        allow_pc: allowAgent,
        allow_web: allowWeb,
        sender,
        session_id: sessionId,
      }),
    });
    if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; }
    const mres = worldState.master_result;
    if (mres?.memories_saved?.length) {
      showToast(`🧠 Saved memory: "${mres.memories_saved[0].content}"`);
    } else if (mres?.master_run) {
      showToast(`All ${mres.master_run.steps.length} agents built "${mres.master_run.project_name}"!`);
    } else if (mres?.controller_mode === "all_agents") {
      showToast(`All ${(mres.delegated || []).length} agents completed ${mres.feature || "sprint"}!`);
    } else if (mres?.llm_meta?.mode === "live") {
      showToast(`NEXUS replied via ${mres.llm_meta.provider}/${mres.llm_meta.model}`);
    }
    lastMessagesSig = "";
    lastSessionsSig = "";
    lastMemSig = "";
    activeReportTabs = {};
    renderAll();
    updateRoutePreview();
    inputEl?.focus();
  } catch (err) {
    showToast(err.message);
  } finally {
    isDispatching = false;
    sendBtn.disabled = false;
    sendBtn.textContent = "Send";
    const hist = worldState?.master_agent?.history || [];
    const lastAi = [...hist].reverse().find((m) => m.role === "assistant");
    renderPipeline(worldState?.citizens || [], lastAi);
  }
}

function init() {
  const senderInput = document.getElementById("cw-sender-name");
  const savedSender = localStorage.getItem("elysium_sender_name");
  if (savedSender && senderInput) senderInput.value = savedSender;
  senderInput?.addEventListener("input", () => {
    localStorage.setItem("elysium_sender_name", senderInput.value.trim() || "You");
  });

  const savedAgent = localStorage.getItem("elysium_allow_agent");
  setAgentEnabled(savedAgent === null ? true : savedAgent === "true", false);
  document.getElementById("cw-allow-agent")?.addEventListener("change", (e) => setAgentEnabled(e.target.checked, true));

  const savedWeb = localStorage.getItem("elysium_allow_web");
  setWebEnabled(savedWeb === null ? true : savedWeb === "true", false);
  document.getElementById("cw-allow-web")?.addEventListener("change", (e) => setWebEnabled(e.target.checked, true));

  document.getElementById("nx-btn-new-chat")?.addEventListener("click", createNewChat);
  document.getElementById("nx-header-new-chat")?.addEventListener("click", createNewChat);

  document.getElementById("cw-search")?.addEventListener("input", (e) => {
    searchQuery = e.target.value || "";
    lastRosterSig = "";
    if (worldState) renderLockedWorkers(worldState.citizens || []);
  });

  document.getElementById("cw-master-dir")?.addEventListener("input", updateRoutePreview);

  const inputEl = document.getElementById("cw-input");
  inputEl?.addEventListener("input", () => {
    inputEl.style.height = "auto";
    inputEl.style.height = `${Math.min(120, inputEl.scrollHeight)}px`;
    updateRoutePreview();
  });
  inputEl?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(inputEl.value);
    }
  });

  document.getElementById("cw-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(inputEl?.value || "");
  });

  document.querySelectorAll(".chat-chip").forEach((chip) => {
    chip.addEventListener("click", () => sendMessage(chip.getAttribute("data-msg") || chip.textContent));
  });

  document.getElementById("cw-btn-toggle-info")?.addEventListener("click", () => {
    document.getElementById("cw-context")?.classList.toggle("hidden");
  });

  // Memory Vault controls
  document.getElementById("nx-mem-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const inp = document.getElementById("nx-mem-input");
    const cat = document.getElementById("nx-mem-cat")?.value || "fact";
    const content = (inp?.value || "").trim();
    if (!content) return;
    try {
      worldState = await apiFetch("/api/memory/add", {
        method: "POST",
        body: JSON.stringify({ content, category: cat, importance: 8 }),
      });
      if (inp) inp.value = "";
      lastMemSig = "";
      renderAll();
      showToast("Saved to NEXUS Memory Vault!");
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("nx-btn-clear-mem")?.addEventListener("click", async () => {
    if (!window.confirm("Clear all memories in NEXUS Memory Vault?")) return;
    try {
      worldState = await apiFetch("/api/memory/clear", { method: "POST", body: "{}" });
      lastMemSig = "";
      renderAll();
      showToast("Memory Vault cleared.");
    } catch (err) {
      showToast(err.message);
    }
  });

  // LLM Settings Modal
  document.getElementById("nx-llm-pill")?.addEventListener("click", openLlmModal);
  document.getElementById("cw-btn-open-llm")?.addEventListener("click", openLlmModal);
  document.getElementById("nx-llm-close")?.addEventListener("click", closeLlmModal);
  document.getElementById("nx-llm-modal")?.addEventListener("click", (e) => {
    if (e.target.id === "nx-llm-modal") closeLlmModal();
  });
  document.getElementById("nx-llm-slot")?.addEventListener("change", syncSlotFields);

  document.getElementById("nx-llm-test")?.addEventListener("click", async () => {
    const btn = document.getElementById("nx-llm-test");
    btn.disabled = true;
    btn.textContent = "Testing...";
    try {
      worldState = await apiFetch("/api/llm/test", { method: "POST", body: "{}" });
      renderLlmPill();
      renderLlmModal();
      const st = worldState.llm_status;
      showToast(st?.ok ? `✅ Connected to ${st.active_provider}/${st.active_model}!` : `⚠️ ${st?.last_error || st?.state}`);
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Test Current";
    }
  });

  document.getElementById("nx-llm-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const saveBtn = document.getElementById("nx-llm-save");
    saveBtn.disabled = true;
    saveBtn.textContent = "Saving...";
    try {
      worldState = await apiFetch("/api/llm/config", {
        method: "POST",
        body: JSON.stringify({
          provider: document.getElementById("nx-llm-provider")?.value,
          target_provider: document.getElementById("nx-llm-slot")?.value,
          api_key: document.getElementById("nx-llm-key")?.value || "",
          model: document.getElementById("nx-llm-model")?.value || "",
          base_url: document.getElementById("nx-llm-url")?.value || "",
          test: true,
        }),
      });
      renderLlmPill();
      renderLlmModal();
      const st = worldState.llm_status;
      showToast(st?.ok ? `✅ Saved & LIVE (${st.active_provider}/${st.active_model})!` : `Saved. Status: ${st?.state} ${st?.last_error || ""}`);
    } catch (err) {
      showToast(err.message);
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = "Save & Test Connection";
    }
  });

  updateRoutePreview();
  pollState();
  setInterval(pollState, 2000);
}

init();
