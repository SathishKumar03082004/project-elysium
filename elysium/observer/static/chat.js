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
let searchQuery = "";
let activeReportTabs = {}; // msgIdx -> "summary" | role name

const FALLBACK_WORKERS = [
  { citizen_id: "CIT-0001", name: "Arin", occupation: "Software Architect", location: "research_lab", current_activity: "idle", life_state: "healthy", current_goal: "Design scalable systems", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0002", name: "Mira", occupation: "Software Developer", location: "workshop", current_activity: "work", life_state: "healthy", current_goal: "Build clean modules", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0003", name: "Kiran", occupation: "QA Tester", location: "clinic", current_activity: "work", life_state: "healthy", current_goal: "Verify edge cases", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0004", name: "Elena", occupation: "Requirements Analyst", location: "school", current_activity: "idle", life_state: "healthy", current_goal: "Clarify specs", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0005", name: "Noah", occupation: "DevOps Engineer", location: "construction_site", current_activity: "work", life_state: "healthy", current_goal: "Automate pipelines", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0006", name: "Sara", occupation: "Cybersecurity Engineer", location: "observatory", current_activity: "work", life_state: "healthy", current_goal: "Harden defenses", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0007", name: "Dev", occupation: "Game Developer", location: "studio", current_activity: "idle", life_state: "healthy", current_goal: "Polish gameplay loop", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0008", name: "Lina", occupation: "AI/ML Engineer", location: "research_lab", current_activity: "work", life_state: "healthy", current_goal: "Optimize policies", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0009", name: "Omar", occupation: "Backend Engineer", location: "market", current_activity: "work", life_state: "healthy", current_goal: "Scale APIs & SQL", learning: { domain_progress: { mastery_pct: 100 } } },
  { citizen_id: "CIT-0010", name: "Riya", occupation: "Frontend Developer", location: "library", current_activity: "work", life_state: "healthy", current_goal: "Craft accessible UI", learning: { domain_progress: { mastery_pct: 100 } } },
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
    pill.textContent = "⚡ DEVELOPMENT TASK → Will mobilize ALL 10 AI agents in SDLC order";
  } else if (kind === "direct") {
    pill.className = "nx-route-pill direct";
    pill.textContent = "👑 NON-DEV TASK → Executed directly by NEXUS Master Controller (workers standby)";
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
  showToast._t = setTimeout(() => el.classList.add("hidden"), 3000);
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
  const isDirect = !isAll10 && (del?.controller_mode === "master_direct" || (lastMsg && String(lastMsg.source || "").startsWith("master-")));

  wrap?.classList.toggle("mode-all", isAll10);
  wrap?.classList.toggle("mode-direct", isDirect);
  wrap?.classList.toggle("is-running", isDispatching);
  orb?.classList.toggle("is-running", isDispatching);

  if (label && badge) {
    if (isDispatching) {
      label.textContent = "DISPATCHING COMMAND THROUGH NEXUS CORE...";
      badge.textContent = "ACTIVE";
      badge.className = "nx-mode-badge active";
    } else if (isAll10) {
      label.textContent = "LAST RUN: ALL 10 SPECIALIST AGENTS COLLABORATED";
      badge.textContent = "ALL-10 DEV";
      badge.className = "nx-mode-badge dev";
    } else if (isDirect) {
      label.textContent = "LAST RUN: EXECUTED DIRECTLY BY NEXUS (WORKERS STANDBY)";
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
      <span class="nx-pipe-name">${escapeHtml(worker?.name || "")}</span>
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
  const sig = `${q}:${citizens.map((c) => `${c.citizen_id}:${c.current_activity}:${c.current_goal}:${Math.round(c.learning?.domain_progress?.mastery_pct ?? 0)}`).join("|")}`;
  if (sig === lastRosterSig) return;
  lastRosterSig = sig;

  const filtered = citizens.filter((c) => {
    if (!q) return true;
    return (
      c.name.toLowerCase().includes(q) ||
      c.occupation.toLowerCase().includes(q) ||
      String(c.location || "").toLowerCase().includes(q)
    );
  });

  el.innerHTML = "";
  if (filtered.length === 0) {
    el.innerHTML = `<div class="muted" style="padding:10px;font-size:0.74rem;">No locked agents match "${escapeHtml(q)}".</div>`;
    return;
  }

  filtered.forEach((c) => {
    const meta = ROLE_META[c.occupation] || { tag: "AGT", icon: "⚙️", color: "#38bdf8" };
    const mastery = Math.round(c.learning?.domain_progress?.mastery_pct ?? 0);
    // Intentionally a non-interactive <div> with aria-disabled="true" — NO click handlers!
    const card = document.createElement("div");
    card.className = "nx-worker-card";
    card.setAttribute("aria-disabled", "true");
    card.setAttribute("title", "Locked — Managed exclusively by NEXUS Master Controller");
    card.innerHTML = `
      <div class="nx-worker-avatar" style="border-color:${meta.color}66; background:${meta.color}1c; color:${meta.color};">
        <span>${meta.icon}</span>
        <span class="nx-state-dot ${activityDotClass(c.current_activity)}"></span>
      </div>
      <div class="nx-card-body">
        <div class="nx-card-top">
          <span class="nx-worker-name">${escapeHtml(c.name)}</span>
          <span class="nx-lock-chip">🔒 ${meta.tag}</span>
        </div>
        <div class="nx-worker-role">${escapeHtml(c.occupation)}</div>
        <div class="nx-worker-goal">${escapeHtml(c.current_activity)} • ${escapeHtml(String(c.location || "").replace("_", " "))}</div>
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
    <h2>NEXUS Master Command Center</h2>
    <p class="nx-hero-sub">The <strong>only interactive AI</strong> in Project Elysium. All 10 specialist agents are locked under NEXUS orchestration.</p>

    <div class="nx-lanes">
      <div class="nx-lane dev">
        <div class="nx-lane-head">⚡ DEVELOPMENT TASKS</div>
        <div class="nx-lane-title">Mobilizes ALL 10 Agents Together</div>
        <p>Apps, websites, games, APIs, SQL schemas, UI, QA plans, security audits, Dockerfiles, AI pipelines &amp; bugs.</p>
        <div class="nx-lane-tags">PRD • ARCH • BE • DEV • FE • GAME • AI • QA • SEC • OPS</div>
      </div>
      <div class="nx-lane direct">
        <div class="nx-lane-head">👑 NON-DEVELOPMENT TASKS</div>
        <div class="nx-lane-title">Handled Directly by NEXUS</div>
        <p>PC/laptop controls, screenshots, live open-web research, URL summaries, team status &amp; general questions.</p>
        <div class="nx-lane-tags">MASTER DIRECT • WORKERS STANDBY</div>
      </div>
    </div>

    <div class="nx-hero-actions">
      <button type="button" class="nx-hero-btn dev js-hero-prompt" data-msg="Build a complete todo web app with REST API and UI">🚀 Build Todo Web App</button>
      <button type="button" class="nx-hero-btn dev js-hero-prompt" data-msg="Write a QA test plan and pytest cases for user login">🧪 Run 10-Agent QA Sprint</button>
      <button type="button" class="nx-hero-btn direct js-hero-prompt" data-msg="Check battery and laptop status">💻 Check Laptop Status</button>
      <button type="button" class="nx-hero-btn direct js-hero-prompt" data-msg="Team status">📊 View Workforce Status</button>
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
  return `
    <div class="nx-report-tabs-wrap">
      <div class="nx-report-tabs">${tabButtons}</div>
      ${panelHtml}
    </div>
  `;
}

function renderMessages() {
  const container = document.getElementById("cw-messages");
  if (!container) return;

  const ma = worldState?.master_agent || {};
  const history = ma.history || [];
  const last = history.length > 0 ? history[history.length - 1] : null;
  const tabsSig = JSON.stringify(activeReportTabs);
  const sig = `${history.length}:${last ? last.timestamp + last.text + (last.agent_action?.status || "") : ""}:${tabsSig}`;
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
          const links = sources
            .slice(0, 4)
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
            <span><strong>NEXUS</strong> ${laneBadge} <span class="cw-mood-inline">${escapeHtml(msg.mood || "ready")}</span></span>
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
      const runId = btn.getAttribute("data-run");
      if (!runId) return;
      try {
        const res = await apiFetch("/api/master/open_folder", {
          method: "POST",
          body: JSON.stringify({ run_id: runId }),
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

function renderTelemetry(citizens) {
  const ma = worldState?.master_agent || {};
  const stats = ma.profile?.stats || {};
  const runs = ma.runs || [];

  const sub = document.getElementById("nx-master-sub");
  if (sub) {
    sub.textContent = runs[0]
      ? `Last build: ${runs[0].project_name} (${runs[0].files_created?.length || 0} files)`
      : "Dev → 10 agents • Other → Direct";
  }

  document.getElementById("nx-stat-builds").textContent = String(stats.projects_built ?? runs.length);
  document.getElementById("nx-stat-sprints").textContent = String(stats.dev_sprints ?? 0);
  document.getElementById("nx-stat-direct").textContent = String(stats.direct_tasks ?? 0);
  document.getElementById("nx-stat-locked").textContent = String(citizens.length);

  const buildsEl = document.getElementById("nx-builds-list");
  if (buildsEl) {
    if (runs.length === 0) {
      buildsEl.innerHTML = `<div class="muted" style="font-size:0.72rem;">No project builds yet. Give NEXUS a dev build prompt!</div>`;
    } else {
      buildsEl.innerHTML = runs
        .slice(0, 5)
        .map(
          (r) => `
            <div class="nx-build-card">
              <div class="nx-build-top">
                <strong>${escapeHtml(r.project_name)}</strong>
                <span class="pill">${escapeHtml(r.run_id)}</span>
              </div>
              <div class="nx-build-meta">${(r.steps || []).length} agents • ${(r.files_created || []).length} files • ${escapeHtml(r.status)}</div>
              ${(r.files_created || []).length > 0 ? `<button type="button" class="btn btn-xs btn-primary js-telemetry-open" data-run="${escapeHtml(r.run_id)}">Open Folder ↗</button>` : ""}
            </div>
          `
        )
        .join("");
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
    matEl.innerHTML = citizens
      .map((c) => {
        const meta = ROLE_META[c.occupation] || { tag: "AGT", icon: "⚙️", color: "#38bdf8" };
        const pct = Math.round(c.learning?.domain_progress?.mastery_pct ?? 0);
        return `
          <div class="nx-matrix-row">
            <span class="nx-matrix-who">${meta.icon} <strong>${escapeHtml(c.name)}</strong> <span class="muted">${meta.tag}</span></span>
            <span class="nx-matrix-act">${escapeHtml(c.current_activity)}</span>
            <span class="nx-matrix-pct" style="color:${meta.color};">${pct}%</span>
          </div>
        `;
      })
      .join("");
  }
}

function renderAll() {
  if (!worldState) return;
  const citizens = worldState.citizens || [];
  document.getElementById("cw-world-time").textContent = worldState.world?.world_time || "";
  const hist = worldState.master_agent?.history || [];
  const lastAi = [...hist].reverse().find((m) => m.role === "assistant");
  renderLockedWorkers(citizens);
  renderPipeline(citizens, lastAi);
  renderMessages();
  renderTelemetry(citizens);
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
        world: { world_time: "Year 01 | Month 01 | Day 01 | 08:00:00" },
        master_agent: { profile: { stats: { projects_built: 0, dev_sprints: 0, direct_tasks: 0 } }, history: [], runs: [] },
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
  if (label) label.textContent = enabled ? "ON • Safe tasks enabled" : "OFF • Paused";
  agentToggle?.closest(".switch-card")?.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_agent", String(Boolean(enabled)));
  if (announce) showToast(enabled ? "Laptop / PC Access turned ON." : "Laptop / PC Access turned OFF.");
}

function setWebEnabled(enabled, announce = false) {
  const webToggle = document.getElementById("cw-allow-web");
  const label = document.getElementById("cw-web-state-label");
  if (webToggle) webToggle.checked = Boolean(enabled);
  if (label) label.textContent = enabled ? "ON • Live web answers" : "OFF • Offline mode";
  webToggle?.closest(".switch-card")?.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_web", String(Boolean(enabled)));
  if (announce) showToast(enabled ? "Internet Access turned ON." : "Internet Access turned OFF.");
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
  const sendBtn = document.getElementById("cw-send");

  if (!isLiveConnected) {
    showToast("Start the observer server (python -m elysium.observer.server) to dispatch tasks to NEXUS.");
    return;
  }

  isDispatching = true;
  sendBtn.disabled = true;
  const predicted = classifyPrompt(text);
  sendBtn.textContent = predicted === "dev" ? "Deploying 10..." : "Executing...";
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
      }),
    });
    if (inputEl) {
      inputEl.value = "";
      inputEl.style.height = "auto";
    }
    const mres = worldState.master_result;
    if (mres?.master_run) {
      showToast(`All ${mres.master_run.steps.length} agents built "${mres.master_run.project_name}" (${mres.master_run.files_created.length} files)!`);
    } else if (mres?.controller_mode === "all_agents") {
      showToast(`All ${(mres.delegated || []).length} AI agents delivered for ${mres.feature || "your dev task"}!`);
    } else {
      showToast("NEXUS Master Controller executed directly!");
    }
    lastMessagesSig = "";
    activeReportTabs = {};
    renderAll();
    updateRoutePreview();
    inputEl?.focus();
  } catch (err) {
    showToast(err.message);
  } finally {
    isDispatching = false;
    sendBtn.disabled = false;
    sendBtn.textContent = "Dispatch";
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
  document.getElementById("cw-allow-agent")?.addEventListener("change", (e) => {
    setAgentEnabled(e.target.checked, true);
  });

  const savedWeb = localStorage.getItem("elysium_allow_web");
  setWebEnabled(savedWeb === null ? true : savedWeb === "true", false);
  document.getElementById("cw-allow-web")?.addEventListener("change", (e) => {
    setWebEnabled(e.target.checked, true);
  });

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
    chip.addEventListener("click", () => {
      sendMessage(chip.getAttribute("data-msg") || chip.textContent);
    });
  });

  document.getElementById("nx-master-card")?.addEventListener("click", () => {
    document.getElementById("cw-input")?.focus();
  });

  document.getElementById("cw-btn-toggle-info")?.addEventListener("click", () => {
    document.getElementById("cw-context")?.classList.toggle("hidden");
  });

  updateRoutePreview();
  pollState();
  setInterval(pollState, 1800);
}

init();
