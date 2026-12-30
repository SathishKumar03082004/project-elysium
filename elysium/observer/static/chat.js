const ROLE_META = {
  "Requirements Analyst": { tag: "PRD", icon: "📋" },
  "Software Architect": { tag: "ARCH", icon: "🏛️" },
  "Backend Engineer": { tag: "BE", icon: "🗄️" },
  "Software Developer": { tag: "DEV", icon: "💻" },
  "Frontend Developer": { tag: "FE", icon: "🎨" },
  "Game Developer": { tag: "GAME", icon: "🎮" },
  "AI/ML Engineer": { tag: "AI", icon: "🧠" },
  "QA Tester": { tag: "QA", icon: "🧪" },
  "Cybersecurity Engineer": { tag: "SEC", icon: "🛡️" },
  "DevOps Engineer": { tag: "OPS", icon: "🚀" },
};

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

let appState = null;
let isLive = false;
let isBusy = false;
let allowWeb = localStorage.getItem("nexus_allow_web") !== "false";
let allowPc = localStorage.getItem("nexus_allow_pc") !== "false";
let activePane = "preview";
let selectedFilePath = "";
let activeReportTabs = {};
let lastMsgsSig = "";
let lastProjSig = "";
let lastSessSig = "";
let lastMemSig = "";
let lastPreviewKey = "";
let lastLoadedSetupId = "";

function esc(raw) {
  return String(raw ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function toast(msg) {
  const el = document.getElementById("st-toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 3000);
}

async function api(path, options = {}) {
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

function renderMarkdown(raw) {
  const src = String(raw ?? "");
  const codeBlocks = [];
  const withPlaceholders = src.replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
    const idx = codeBlocks.length;
    codeBlocks.push({ lang: lang || "text", code: code.trim() });
    return `@@CB_${idx}@@`;
  });

  const escaped = esc(withPlaceholders);
  const inline = (s) =>
    s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");

  const blocks = escaped.split(/\n{2,}/);
  const html = blocks
    .map((block) => {
      const m = block.trim().match(/^@@CB_(\d+)@@$/);
      if (m) {
        const cb = codeBlocks[Number(m[1])];
        return `<div class="st-code-block"><div class="st-code-head"><span>${esc(cb.lang)}</span><button type="button" class="st-xs-btn js-copy-cb" data-cb="${m[1]}">Copy</button></div><pre><code>${esc(cb.code)}</code></pre></div>`;
      }
      const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
      if (!lines.length) return "";
      if (lines.every((l) => /^[-•]\s+/.test(l))) {
        return `<ul class="st-rich-list">${lines.map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      if (lines.length > 1 && lines.slice(1).every((l) => /^[-•]\s+/.test(l))) {
        return `<p class="st-rich-p">${inline(lines[0])}</p><ul class="st-rich-list">${lines.slice(1).map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      if (lines.every((l) => /^&gt;\s?/.test(l))) {
        return `<div class="st-quote">${lines.map((l) => inline(l.replace(/^&gt;\s?/, ""))).join("<br />")}</div>`;
      }
      return `<p class="st-rich-p">${lines.map((l) => inline(l)).join("<br />")}</p>`;
    })
    .join("");

  return {
    html: html.replace(/@@CB_(\d+)@@/g, (_, idx) => {
      const cb = codeBlocks[Number(idx)];
      return `<div class="st-code-block"><div class="st-code-head"><span>${esc(cb.lang)}</span><button type="button" class="st-xs-btn js-copy-cb" data-cb="${idx}">Copy</button></div><pre><code>${esc(cb.code)}</code></pre></div>`;
    }),
    codeBlocks,
  };
}

function classifyPrompt(raw) {
  const clean = String(raw || "").trim();
  if (!clean) return "idle";
  const low = clean.toLowerCase();
  if (/^(hi|hello|hey|help|thanks|thank you|what can you do|start)[\s!.?]*$/.test(low)) return "direct";
  if (/(team status|agent status|show team|list agents|worker status|all agents)/.test(low)) return "direct";
  if (/https?:\/\//i.test(clean)) return "direct";
  if (PC_HINT_RE.test(clean) && !/\b(build|create|scaffold|implement)\b.*\b(app|game|website|api|system)\b/i.test(clean)) return "direct";
  const padded = ` ${low} `;
  const isQ = NON_DEV_PREFIXES.some((p) => low.startsWith(p));
  const strongVerb = ["build ", "create ", "implement ", "design ", "write ", "code ", "develop ", "refactor ", "fix ", "debug ", "deploy ", "test ", "audit ", "architect ", "scaffold ", "generate "].some((v) => padded.includes(v));
  if (isQ && !strongVerb) return "direct";
  if (DEV_KEYWORDS.some((kw) => padded.includes(kw))) return "dev";
  return "direct";
}

function updateRouteHint() {
  const inp = document.getElementById("st-input");
  const hint = document.getElementById("st-route-hint");
  if (!hint) return;
  const proj = getActiveProject();
  const kind = classifyPrompt(inp?.value || "");
  if (proj && /^(add |update |modify |change |improve |enhance |fix |rename |remove |style |restyle |refactor |upgrade )/i.test((inp?.value || "").trim())) {
    hint.className = "st-route-hint dev";
    hint.textContent = `Edit "${proj.name}" → All 10 agents patch files`;
  } else if (kind === "dev") {
    hint.className = "st-route-hint dev";
    hint.textContent = "Dev task → All 10 agents build into Project";
  } else if (kind === "direct") {
    hint.className = "st-route-hint direct";
    hint.textContent = "Direct → Elysium (LLM + Memory + Web)";
  } else {
    hint.className = "st-route-hint";
    hint.textContent = "Auto: Dev → 10 agents • Other → Elysium";
  }
}

function getActiveProject() {
  const ma = appState?.master_agent || {};
  const pid = ma.active_project_id;
  if (!pid) return null;
  return (ma.projects || []).find((p) => p.project_id === pid) || null;
}

function switchArtifactPane(pane, forceOpen = true) {
  activePane = pane;
  if (forceOpen) document.getElementById("st-shell")?.classList.remove("artifact-closed");
  document.querySelectorAll(".st-art-tab").forEach((t) => {
    t.classList.toggle("active", t.getAttribute("data-pane") === pane);
  });
  document.querySelectorAll(".st-art-body").forEach((b) => {
    b.classList.toggle("hidden", b.getAttribute("data-body") !== pane);
  });
  if (pane === "code") loadProjectFileListAndContent();
  if (pane === "preview") renderPreview(true);
}

/* ---------------- Renderers ---------------- */
function renderLlmPill() {
  const pill = document.getElementById("st-llm-pill");
  const lbl = document.getElementById("st-llm-label");
  if (!pill || !lbl) return;
  const llm = appState?.master_agent?.llm;
  if (!llm) { pill.className = "st-llm-pill offline"; lbl.textContent = "Configure LLM"; return; }
  const st = llm.state || "unconfigured";
  const name = llm.active_provider ? `${llm.active_provider} · ${llm.active_model}` : "";
  if (st === "live") { pill.className = "st-llm-pill live"; lbl.textContent = name || "LLM live"; }
  else if (st === "configured") { pill.className = "st-llm-pill live"; lbl.textContent = `Ready · ${llm.active_provider}`; }
  else if (st === "no_credits") { pill.className = "st-llm-pill warn"; lbl.textContent = "No credits · Switch LLM"; }
  else if (st === "auth_error") { pill.className = "st-llm-pill warn"; lbl.textContent = "Invalid key · Fix LLM"; }
  else if (st === "unreachable") { pill.className = "st-llm-pill warn"; lbl.textContent = "LLM unreachable"; }
  else { pill.className = "st-llm-pill offline"; lbl.textContent = "Configure LLM"; }
}

function renderProjects() {
  const el = document.getElementById("st-projects-list");
  const bcName = document.getElementById("st-active-proj-name");
  const ma = appState?.master_agent || {};
  const projects = ma.projects || [];
  const activeId = ma.active_project_id || "";
  const activeProj = projects.find((p) => p.project_id === activeId);
  if (bcName) bcName.textContent = activeProj ? activeProj.name : "All chats";
  if (!el) return;

  const sig = JSON.stringify([activeId, projects.map((p) => [p.project_id, p.name, p.file_count])]);
  if (sig === lastProjSig) return;
  lastProjSig = sig;

  el.innerHTML = "";
  const allRow = document.createElement("div");
  allRow.className = `st-rail-item ${!activeId ? "active" : ""}`;
  allRow.innerHTML = `<button type="button" class="st-rail-item-btn" data-pid=""><span>💬</span><span class="st-item-text">General (No project)</span></button>`;
  el.appendChild(allRow);

  projects.forEach((p) => {
    const row = document.createElement("div");
    row.className = `st-rail-item ${p.project_id === activeId ? "active" : ""}`;
    row.innerHTML = `
      <button type="button" class="st-rail-item-btn" data-pid="${esc(p.project_id)}" title="${esc(p.target_dir)}">
        <span>📁</span>
        <span class="st-item-text">${esc(p.name)}</span>
        <span class="st-item-badge">${p.file_count || 0}</span>
      </button>
    `;
    el.appendChild(row);
  });

  el.querySelectorAll(".st-rail-item-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pid = btn.getAttribute("data-pid") || null;
      if (!isLive) return;
      try {
        appState = await api("/api/projects/select", {
          method: "POST",
          body: JSON.stringify({ project_id: pid }),
        });
        selectedFilePath = "";
        lastProjSig = "";
        lastPreviewKey = "";
        lastLoadedSetupId = "";
        renderAll();
        if (pid) switchArtifactPane(activePane === "memory" ? "preview" : activePane, true);
      } catch (err) {
        toast(err.message);
      }
    });
  });
}

function renderSessions() {
  const el = document.getElementById("st-sessions-list");
  const countEl = document.getElementById("st-session-count");
  const titleEl = document.getElementById("st-active-chat-title");
  const ma = appState?.master_agent || {};
  const sessions = ma.sessions || [];
  if (countEl) countEl.textContent = String(sessions.length);
  if (titleEl) titleEl.textContent = ma.active_session?.title || "New chat";
  if (!el) return;

  const sig = JSON.stringify(sessions.map((s) => [s.session_id, s.title, s.active, s.message_count]));
  if (sig === lastSessSig) return;
  lastSessSig = sig;

  el.innerHTML = "";
  sessions.forEach((s) => {
    const row = document.createElement("div");
    row.className = `st-rail-item ${s.active ? "active" : ""}`;
    row.innerHTML = `
      <button type="button" class="st-rail-item-btn js-sel-sess" data-id="${esc(s.session_id)}">
        <span class="st-item-text">${esc(s.title || "New chat")}</span>
      </button>
      <div class="st-item-actions">
        <button type="button" class="st-icon-btn js-ren-sess" data-id="${esc(s.session_id)}" data-title="${esc(s.title || "")}" title="Rename">✎</button>
        <button type="button" class="st-icon-btn danger js-del-sess" data-id="${esc(s.session_id)}" title="Delete">✕</button>
      </div>
    `;
    el.appendChild(row);
  });

  el.querySelectorAll(".js-sel-sess").forEach((b) => {
    b.addEventListener("click", async () => {
      try {
        appState = await api("/api/master/sessions/select", {
          method: "POST",
          body: JSON.stringify({ session_id: b.getAttribute("data-id") }),
        });
        activeReportTabs = {};
        lastMsgsSig = "";
        lastSessSig = "";
        renderAll();
      } catch (err) { toast(err.message); }
    });
  });

  el.querySelectorAll(".js-ren-sess").forEach((b) => {
    b.addEventListener("click", async (e) => {
      e.stopPropagation();
      const next = window.prompt("Rename chat:", b.getAttribute("data-title") || "");
      if (!next?.trim()) return;
      try {
        appState = await api("/api/master/sessions/rename", {
          method: "POST",
          body: JSON.stringify({ session_id: b.getAttribute("data-id"), title: next.trim() }),
        });
        lastSessSig = "";
        renderAll();
      } catch (err) { toast(err.message); }
    });
  });

  el.querySelectorAll(".js-del-sess").forEach((b) => {
    b.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        appState = await api("/api/master/sessions/delete", {
          method: "POST",
          body: JSON.stringify({ session_id: b.getAttribute("data-id") }),
        });
        activeReportTabs = {};
        lastMsgsSig = "";
        lastSessSig = "";
        renderAll();
      } catch (err) { toast(err.message); }
    });
  });
}

function renderTeam() {
  const el = document.getElementById("st-team-list");
  if (!el) return;
  const citizens = appState?.citizens || [];
  el.innerHTML = citizens
    .map((c) => {
      const m = ROLE_META[c.occupation] || { tag: "AGT", icon: "⚙" };
      return `<div class="st-team-chip" title="${esc(c.name)} — ${esc(c.occupation)} (Managed by Elysium)">${m.icon} ${esc(c.name)} · ${m.tag}</div>`;
    })
    .join("");
}

function renderWelcome() {
  const proj = getActiveProject();
  const heading = proj ? `Working on ${proj.name}` : "What are we building today?";
  const sub = proj
    ? `${proj.description || "Dedicated project workspace."} Every dev prompt builds directly into this project using all 10 AI agents.`
    : "Create a Project or ask anything. Development tasks mobilize all 10 AI agents; other requests run directly inside Elysium with LLM, memory & live web.";
  const div = document.createElement("div");
  div.className = "st-welcome";
  div.innerHTML = `
    <div class="st-welcome-mark">✦</div>
    <h1>${esc(heading)}</h1>
    <p>${esc(sub)}</p>
    <div class="st-starter-grid">
      <button type="button" class="st-starter js-start" data-msg="Build a complete habit tracker web app with streaks and local storage">
        <strong>Build an interactive web app</strong>
        <span>All 10 agents design, code, test &amp; preview live</span>
      </button>
      <button type="button" class="st-starter js-start" data-msg="Build a playable neon snake game in HTML5 Canvas">
        <strong>Build a playable Snake game</strong>
        <span>Play it immediately inside the Preview pane</span>
      </button>
      <button type="button" class="st-starter js-start" data-msg="Write a QA test plan and pytest cases for user authentication">
        <strong>Run a 10-agent dev sprint</strong>
        <span>PRD, architecture, SQL, code, UI, QA, security &amp; DevOps</span>
      </button>
      <button type="button" class="st-starter js-start" data-msg="Remember that I prefer clean minimalist UI and Python FastAPI">
        <strong>Save a lasting preference</strong>
        <span>Elysium remembers it across every project &amp; chat</span>
      </button>
    </div>
  `;
  div.querySelectorAll(".js-start").forEach((b) => {
    b.addEventListener("click", () => sendMessage(b.getAttribute("data-msg") || ""));
  });
  return div;
}

function renderMessages() {
  const container = document.getElementById("st-messages");
  if (!container) return;
  const ma = appState?.master_agent || {};
  const history = ma.history || [];
  const last = history.length ? history[history.length - 1] : null;
  const sig = JSON.stringify([ma.active_session_id, ma.active_project_id, history.length, last?.timestamp, last?.agent_action?.status, activeReportTabs]);
  if (sig === lastMsgsSig) return;
  lastMsgsSig = sig;

  container.innerHTML = "";
  if (history.length === 0) {
    container.appendChild(renderWelcome());
    return;
  }

  const allCodeBlocks = [];

  history.forEach((msg, msgIdx) => {
    const wrap = document.createElement("div");
    wrap.className = "st-msg-wrap";

    if (msg.role === "user") {
      wrap.innerHTML = `<div class="st-user-bubble">${esc(msg.text)}</div>`;
    } else {
      const isAll10 = msg.delegation?.controller_mode === "all_agents" || (Array.isArray(msg.team_outputs) && msg.team_outputs.length > 0);
      const lm = msg.llm_meta;
      const llmTag = lm?.mode === "live"
        ? `<span>• ${esc(lm.provider)}/${esc(lm.model)}</span>`
        : lm?.mode === "fallback"
        ? `<span title="${esc(lm.error || "")}">• fallback mode</span>`
        : "";
      const tabKey = activeReportTabs[msgIdx] || "summary";
      const hasTabs = Array.isArray(msg.team_outputs) && msg.team_outputs.length > 0;
      const showSummary = !hasTabs || tabKey === "summary";

      const rendered = renderMarkdown(msg.text);
      const baseCbOffset = allCodeBlocks.length;
      rendered.codeBlocks.forEach((cb) => allCodeBlocks.push(cb));
      const adjustedBody = rendered.html.replace(/data-cb="(\d+)"/g, (_, i) => `data-cb="${baseCbOffset + Number(i)}"`);

      let tabsHtml = "";
      if (hasTabs) {
        const btns = [
          `<button type="button" class="st-agent-tab ${tabKey === "summary" ? "active" : ""}" data-msg="${msgIdx}" data-tab="summary">✦ Overview</button>`,
          ...msg.team_outputs.map((o) => {
            const m = ROLE_META[o.role] || { tag: o.short_tag || "AGT", icon: "⚙" };
            return `<button type="button" class="st-agent-tab ${tabKey === o.role ? "active" : ""}" data-msg="${msgIdx}" data-tab="${esc(o.role)}" title="${esc(o.name)} — ${esc(o.role)}">${m.icon} ${esc(m.tag)}${o.is_lead ? "★" : ""}</button>`;
          }),
        ].join("");
        let panel = "";
        if (tabKey !== "summary") {
          const found = msg.team_outputs.find((o) => o.role === tabKey);
          if (found) {
            const pRen = renderMarkdown(found.reply);
            const pOff = allCodeBlocks.length;
            pRen.codeBlocks.forEach((cb) => allCodeBlocks.push(cb));
            const pHtml = pRen.html.replace(/data-cb="(\d+)"/g, (_, i) => `data-cb="${pOff + Number(i)}"`);
            panel = `<div class="st-agent-panel"><div class="st-agent-panel-head"><strong>${esc(found.name)} · ${esc(found.role)}</strong><span class="st-muted-sm">${esc(found.deliverable)}</span></div>${pHtml}</div>`;
          }
        }
        tabsHtml = `<div class="st-agent-tabs-wrap"><div class="st-agent-tabs">${btns}</div>${panel}</div>`;
      }

      let artCardHtml = "";
      if (msg.master_run) {
        const mr = msg.master_run;
        const badgeTxt = mr.repaired
          ? "🔧 Auto-repaired & passed"
          : mr.tests_ok === false
          ? "⚠️ Test warning"
          : mr.syntax_ok === false
          ? "⚠️ Syntax warning"
          : "✓ Verified";
        artCardHtml = `
          <div class="st-artifact-card">
            <div class="st-artifact-card-info">
              <strong>${esc(mr.project_name)}</strong>
              <span>${mr.agents_count} agents • ${mr.files_count} files • ${badgeTxt}</span>
            </div>
            <div style="display:flex;gap:6px;">
              ${mr.project_id ? `<button type="button" class="st-primary-btn st-btn-sm js-open-artifact" data-pid="${esc(mr.project_id)}" data-pane="preview">Live preview →</button>` : ""}
              ${mr.project_id ? `<button type="button" class="st-ghost-btn st-btn-sm js-open-artifact" data-pid="${esc(mr.project_id)}" data-pane="code">&lt;/&gt; Code</button>` : ""}
            </div>
          </div>
        `;
      }

      let nextHtml = "";
      if (Array.isArray(msg.suggested_next) && msg.suggested_next.length > 0 && msgIdx === history.length - 1) {
        nextHtml = `<div class="st-next-chips">${msg.suggested_next.map((q) => `<button type="button" class="st-next-chip js-next-q" data-q="${esc(q)}">↳ ${esc(q)}</button>`).join("")}</div>`;
      }

      let pcHtml = "";
      const aa = msg.agent_action;
      if (aa) {
        const btns = aa.status === "needs_confirmation"
          ? `<div style="display:flex;gap:6px;"><button type="button" class="st-primary-btn st-btn-sm js-pc-confirm" data-id="${esc(aa.action_id)}" data-ok="true">Approve</button><button type="button" class="st-ghost-btn st-btn-sm js-pc-confirm" data-id="${esc(aa.action_id)}" data-ok="false">Cancel</button></div>`
          : "";
        pcHtml = `<div class="st-pc-card"><span>💻 <strong>${esc(aa.tool)}</strong> • ${esc(aa.status.toUpperCase())}</span>${btns}</div>`;
      }

      let sourcesHtml = "";
      const lw = msg.learned_web;
      if (lw?.sources?.length) {
        sourcesHtml = `<div class="st-sources">${lw.sources.slice(0, 4).map((s) => `<a class="st-source-pill" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.domain || "web")} ↗</a>`).join("")}</div>`;
      }

      wrap.innerHTML = `
        <div class="st-ai-row">
          <div class="st-ai-avatar">✦</div>
          <div class="st-ai-content">
            <div class="st-ai-meta">
              <strong>Elysium</strong>
              <span class="st-lane-tag ${isAll10 ? "dev" : "direct"}">${isAll10 ? `All ${msg.team_outputs?.length || 10} agents` : "Direct"}</span>
              ${llmTag}
            </div>
            ${showSummary ? adjustedBody : ""}
            ${tabsHtml}
            ${artCardHtml}
            ${pcHtml}
            ${sourcesHtml}
            ${nextHtml}
          </div>
        </div>
      `;
    }
    container.appendChild(wrap);
  });

  container.querySelectorAll(".js-copy-cb").forEach((b) => {
    b.addEventListener("click", () => {
      const cb = allCodeBlocks[Number(b.getAttribute("data-cb"))];
      if (!cb) return;
      navigator.clipboard?.writeText(cb.code).then(() => toast("Copied code!"));
    });
  });

  container.querySelectorAll(".st-agent-tab").forEach((b) => {
    b.addEventListener("click", () => {
      activeReportTabs[b.getAttribute("data-msg")] = b.getAttribute("data-tab");
      lastMsgsSig = "";
      renderMessages();
    });
  });

  container.querySelectorAll(".js-open-artifact").forEach((b) => {
    b.addEventListener("click", async () => {
      const pid = b.getAttribute("data-pid");
      const pane = b.getAttribute("data-pane") || "preview";
      if (!pid) return;
      appState = await api("/api/projects/select", { method: "POST", body: JSON.stringify({ project_id: pid }) });
      lastProjSig = "";
      lastPreviewKey = "";
      renderProjects();
      switchArtifactPane(pane, true);
    });
  });

  container.querySelectorAll(".js-next-q").forEach((b) => {
    b.addEventListener("click", () => sendMessage(b.getAttribute("data-q") || ""));
  });

  container.querySelectorAll(".js-pc-confirm").forEach((b) => {
    b.addEventListener("click", async () => {
      b.disabled = true;
      try {
        appState = await api("/api/agent/confirm", {
          method: "POST",
          body: JSON.stringify({ action_id: b.getAttribute("data-id"), approved: b.getAttribute("data-ok") === "true" }),
        });
        lastMsgsSig = "";
        renderAll();
      } catch (err) { toast(err.message); }
    });
  });

  if (Object.keys(activeReportTabs).length === 0) {
    container.scrollTop = container.scrollHeight;
  }
}

function renderPreview(force = false) {
  const proj = getActiveProject();
  const empty = document.getElementById("st-preview-empty");
  const frame = document.getElementById("st-preview-frame");
  const label = document.getElementById("st-preview-file-label");
  const openBtn = document.getElementById("st-btn-open-preview");
  if (!proj || !proj.preview_file) {
    empty?.classList.remove("hidden");
    frame?.classList.add("hidden");
    if (label) label.textContent = proj ? `${proj.name} — no HTML preview yet` : "No project preview selected";
    if (openBtn) openBtn.removeAttribute("href");
    return;
  }
  const url = `/api/projects/preview?project_id=${encodeURIComponent(proj.project_id)}&file=${encodeURIComponent(proj.preview_file)}&t=${force ? Date.now() : encodeURIComponent(proj.updated_at || "")}`;
  const key = `${proj.project_id}:${proj.preview_file}:${proj.updated_at}`;
  empty?.classList.add("hidden");
  frame?.classList.remove("hidden");
  if (label) label.textContent = `${proj.name} / ${proj.preview_file}`;
  if (openBtn) openBtn.setAttribute("href", url);
  if (force || key !== lastPreviewKey) {
    lastPreviewKey = key;
    if (frame) frame.src = url;
  }
}

async function loadProjectFileListAndContent() {
  const proj = getActiveProject();
  const sel = document.getElementById("st-file-select");
  const editor = document.getElementById("st-code-editor");
  const statusEl = document.getElementById("st-code-status");
  if (!sel || !editor) return;
  statusEl?.classList.add("hidden");
  if (!proj || !(proj.files || []).length) {
    sel.innerHTML = `<option value="">No files yet</option>`;
    editor.value = "";
    return;
  }
  const files = proj.files;
  if (!selectedFilePath || !files.some((f) => f.path === selectedFilePath)) {
    selectedFilePath = files.find((f) => f.path === "web/index.html")?.path || files[0].path;
  }
  sel.innerHTML = files.map((f) => `<option value="${esc(f.path)}" ${f.path === selectedFilePath ? "selected" : ""}>${esc(f.path)}</option>`).join("");
  try {
    const res = await api(`/api/projects/file?project_id=${encodeURIComponent(proj.project_id)}&path=${encodeURIComponent(selectedFilePath)}`);
    editor.value = res.content || "";
  } catch (err) {
    editor.value = `// Error loading file: ${err.message}`;
  }
}

function renderSetupPane() {
  const proj = getActiveProject();
  const empty = document.getElementById("st-setup-empty");
  const form = document.getElementById("st-setup-form");
  if (!proj) {
    empty?.classList.remove("hidden");
    form?.classList.add("hidden");
    lastLoadedSetupId = "";
    return;
  }
  empty?.classList.add("hidden");
  form?.classList.remove("hidden");
  if (lastLoadedSetupId !== proj.project_id) {
    lastLoadedSetupId = proj.project_id;
    document.getElementById("st-proj-name").value = proj.name || "";
    document.getElementById("st-proj-stack").value = proj.tech_stack || "";
    document.getElementById("st-proj-desc").value = proj.description || "";
    document.getElementById("st-proj-inst").value = proj.instructions || "";
    document.getElementById("st-proj-path").textContent = proj.target_dir || "";
    document.getElementById("st-test-output")?.classList.add("hidden");
  }
}

function renderMemories() {
  const memories = appState?.master_agent?.memories || [];
  const hint = document.getElementById("st-mem-hint");
  if (hint) hint.textContent = `${memories.length} saved memor${memories.length === 1 ? "y" : "ies"}`;
  const el = document.getElementById("st-mem-list");
  if (!el) return;
  const sig = JSON.stringify(memories.map((m) => [m.memory_id, m.content]));
  if (sig === lastMemSig) return;
  lastMemSig = sig;
  if (!memories.length) {
    el.innerHTML = `<p class="st-muted-sm">No memories yet. Tell Elysium "Remember that..." or add one above.</p>`;
    return;
  }
  el.innerHTML = memories.map(
    (m) => `
      <div class="st-mem-item">
        <div class="st-mem-meta"><span class="st-mem-cat">${esc(m.category)}</span><button type="button" class="st-icon-btn danger js-del-mem" data-id="${esc(m.memory_id)}">✕</button></div>
        <div>${esc(m.content)}</div>
      </div>
    `
  ).join("");
  el.querySelectorAll(".js-del-mem").forEach((b) => {
    b.addEventListener("click", async () => {
      appState = await api("/api/memory/delete", { method: "POST", body: JSON.stringify({ memory_id: b.getAttribute("data-id") }) });
      lastMemSig = "";
      renderMemories();
    });
  });
}

function renderAll() {
  if (!appState) return;
  renderLlmPill();
  renderProjects();
  renderSessions();
  renderTeam();
  renderMessages();
  renderMemories();
  renderSetupPane();
  renderPreview(false);
}

/* ---------------- Actions ---------------- */
async function sendMessage(rawText) {
  const text = String(rawText || "").trim();
  if (!text || isBusy) return;
  if (!isLive) { toast("Start the server first."); return; }

  const inp = document.getElementById("st-input");
  const sendBtn = document.getElementById("st-send");
  isBusy = true;
  if (sendBtn) { sendBtn.disabled = true; sendBtn.textContent = "…"; }
  try {
    const ma = appState?.master_agent || {};
    appState = await api("/api/master/task", {
      method: "POST",
      body: JSON.stringify({
        prompt: text,
        allow_web: allowWeb,
        allow_pc: allowPc,
        session_id: ma.active_session_id || null,
        project_id: ma.active_project_id || null,
      }),
    });
    if (inp) { inp.value = ""; inp.style.height = "auto"; updateRouteHint(); }
    const mr = appState.master_result?.master_run;
    lastMsgsSig = "";
    lastSessSig = "";
    lastProjSig = "";
    lastMemSig = "";
    lastPreviewKey = "";
    activeReportTabs = {};
    renderAll();
    if (mr?.project_id) {
      switchArtifactPane("preview", true);
      toast(`Built ${mr.project_name} (${mr.files_count} files) with all ${mr.agents_count} agents!`);
    } else if (appState.master_result?.memories_saved?.length) {
      toast("Saved to Memory Vault!");
    } else if (appState.master_result?.controller_mode === "all_agents") {
      toast("All 10 AI agents responded!");
    }
    inp?.focus();
  } catch (err) {
    toast(err.message);
  } finally {
    isBusy = false;
    if (sendBtn) { sendBtn.disabled = false; sendBtn.textContent = "↑"; }
  }
}

async function createNewChat() {
  if (!isLive) return;
  try {
    appState = await api("/api/master/sessions/new", { method: "POST", body: JSON.stringify({ title: "New chat" }) });
    activeReportTabs = {};
    lastMsgsSig = "";
    lastSessSig = "";
    renderAll();
    document.getElementById("st-input")?.focus();
  } catch (err) { toast(err.message); }
}

/* LLM Modal */
function syncSlotFields() {
  const llm = appState?.master_agent?.llm;
  const slotName = document.getElementById("st-llm-slot")?.value || "gemini";
  const slot = (llm?.providers || []).find((p) => p.name === slotName);
  document.getElementById("st-llm-key-wrap").style.display = slotName === "ollama" ? "none" : "flex";
  document.getElementById("st-llm-key-hint").textContent = slot?.key_preview ? `(saved: ${slot.key_preview})` : "(not set)";
  document.getElementById("st-llm-key").value = "";
  document.getElementById("st-llm-model").value = slot?.model || slot?.default_model || "";
  document.getElementById("st-llm-url").value = slot?.base_url || "";
}

function renderLlmModal() {
  const llm = appState?.master_agent?.llm;
  if (!llm) return;
  document.getElementById("st-llm-provider").value = llm.provider_mode || "auto";
  const diag = document.getElementById("st-llm-diag");
  diag.className = `st-llm-diag state-${llm.state || "unconfigured"}`;
  diag.textContent = llm.state === "live"
    ? `Connected to ${llm.active_provider}/${llm.active_model}`
    : `${String(llm.state || "unconfigured").toUpperCase()}${llm.last_error ? ` — ${llm.last_error}` : ""}`;
  document.getElementById("st-llm-providers-grid").innerHTML = (llm.providers || []).map(
    (p) => `<div class="st-prov-card ${p.configured ? "configured" : ""}"><strong>${esc(p.label)}</strong><span class="st-prov-st">${esc(p.state)}</span><span class="st-muted-sm">${esc(p.model || "—")}</span></div>`
  ).join("");
  syncSlotFields();
}

async function poll() {
  const dot = document.getElementById("st-conn-dot");
  const txt = document.getElementById("st-conn-text");
  try {
    appState = await api("/api/state");
    isLive = true;
    dot?.classList.remove("offline");
    if (txt) txt.textContent = "Elysium Studio · Local";
    renderAll();
  } catch {
    isLive = false;
    dot?.classList.add("offline");
    if (txt) txt.textContent = "Server offline";
  }
}

function init() {
  // Toggles
  const webBtn = document.getElementById("st-toggle-web");
  const pcBtn = document.getElementById("st-toggle-pc");
  webBtn?.classList.toggle("active", allowWeb);
  pcBtn?.classList.toggle("active", allowPc);
  webBtn?.addEventListener("click", () => {
    allowWeb = !allowWeb;
    localStorage.setItem("nexus_allow_web", String(allowWeb));
    webBtn.classList.toggle("active", allowWeb);
  });
  pcBtn?.addEventListener("click", () => {
    allowPc = !allowPc;
    localStorage.setItem("nexus_allow_pc", String(allowPc));
    pcBtn.classList.toggle("active", allowPc);
  });

  // Composer
  const inp = document.getElementById("st-input");
  inp?.addEventListener("input", () => {
    inp.style.height = "auto";
    inp.style.height = `${Math.min(180, inp.scrollHeight)}px`;
    updateRouteHint();
  });
  inp?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(inp.value);
    }
  });
  document.getElementById("st-send")?.addEventListener("click", () => sendMessage(inp?.value || ""));
  document.getElementById("st-btn-new-chat")?.addEventListener("click", createNewChat);

  // Artifact pane toggle & tabs
  document.getElementById("st-btn-toggle-artifact")?.addEventListener("click", () => {
    document.getElementById("st-shell")?.classList.toggle("artifact-closed");
  });
  document.getElementById("st-btn-close-artifact")?.addEventListener("click", () => {
    document.getElementById("st-shell")?.classList.add("artifact-closed");
  });
  document.querySelectorAll(".st-art-tab").forEach((tab) => {
    tab.addEventListener("click", () => switchArtifactPane(tab.getAttribute("data-pane"), true));
  });

  // Preview & Code
  document.getElementById("st-btn-reload-preview")?.addEventListener("click", () => renderPreview(true));
  document.getElementById("st-file-select")?.addEventListener("change", (e) => {
    selectedFilePath = e.target.value;
    loadProjectFileListAndContent();
  });
  document.getElementById("st-btn-copy-file")?.addEventListener("click", () => {
    navigator.clipboard?.writeText(document.getElementById("st-code-editor")?.value || "").then(() => toast("File copied!"));
  });
  document.getElementById("st-btn-save-file")?.addEventListener("click", async () => {
    const proj = getActiveProject();
    if (!proj || !selectedFilePath) return;
    const statusEl = document.getElementById("st-code-status");
    try {
      const res = await api("/api/projects/file", {
        method: "POST",
        body: JSON.stringify({
          project_id: proj.project_id,
          path: selectedFilePath,
          content: document.getElementById("st-code-editor").value,
        }),
      });
      appState = res;
      const saved = res.file_saved;
      statusEl.classList.remove("hidden");
      if (saved?.syntax_ok === false) {
        statusEl.className = "st-code-status err";
        statusEl.textContent = `Syntax error: ${saved.syntax_error}`;
      } else {
        statusEl.className = "st-code-status ok";
        statusEl.textContent = `Saved ${selectedFilePath} (${saved.size} bytes)`;
        if (selectedFilePath.endsWith(".html")) renderPreview(true);
      }
    } catch (err) { toast(err.message); }
  });

  // Create Project Modal
  const openProjModal = () => document.getElementById("st-proj-modal")?.classList.remove("hidden");
  const closeProjModal = () => document.getElementById("st-proj-modal")?.classList.add("hidden");
  document.getElementById("st-btn-new-project")?.addEventListener("click", openProjModal);
  document.getElementById("st-empty-new-proj")?.addEventListener("click", openProjModal);
  document.getElementById("st-setup-new-proj")?.addEventListener("click", openProjModal);
  document.getElementById("st-proj-modal-close")?.addEventListener("click", closeProjModal);
  document.getElementById("st-proj-modal-cancel")?.addEventListener("click", closeProjModal);
  document.getElementById("st-proj-create-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await api("/api/projects/create", {
        method: "POST",
        body: JSON.stringify({
          name: document.getElementById("st-new-proj-name").value,
          tech_stack: document.getElementById("st-new-proj-stack").value,
          description: document.getElementById("st-new-proj-desc").value,
          instructions: document.getElementById("st-new-proj-inst").value,
          target_dir: document.getElementById("st-new-proj-dir").value || null,
        }),
      });
      e.target.reset();
      document.getElementById("st-new-proj-stack").value = "Python + HTML/CSS/JS";
      closeProjModal();
      lastProjSig = "";
      lastMsgsSig = "";
      lastLoadedSetupId = "";
      renderAll();
      switchArtifactPane("setup", true);
      toast(`Created project "${appState.project?.name}"!`);
    } catch (err) { toast(err.message); }
  });

  // Project Setup Actions
  document.getElementById("st-setup-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const proj = getActiveProject();
    if (!proj) return;
    try {
      appState = await api("/api/projects/update", {
        method: "POST",
        body: JSON.stringify({
          project_id: proj.project_id,
          name: document.getElementById("st-proj-name").value,
          tech_stack: document.getElementById("st-proj-stack").value,
          description: document.getElementById("st-proj-desc").value,
          instructions: document.getElementById("st-proj-inst").value,
        }),
      });
      lastProjSig = "";
      renderAll();
      toast("Project updated!");
    } catch (err) { toast(err.message); }
  });
  document.getElementById("st-btn-open-folder")?.addEventListener("click", async () => {
    const proj = getActiveProject();
    if (!proj) return;
    try {
      const res = await api("/api/projects/open_folder", { method: "POST", body: JSON.stringify({ project_id: proj.project_id }) });
      toast(`Opened ${res.path}`);
    } catch (err) { toast(err.message); }
  });
  document.getElementById("st-btn-run-tests")?.addEventListener("click", async () => {
    const proj = getActiveProject();
    if (!proj) return;
    const out = document.getElementById("st-test-output");
    out.classList.remove("hidden");
    out.textContent = "Running pytest...";
    try {
      const res = await api("/api/projects/run_tests", { method: "POST", body: JSON.stringify({ project_id: proj.project_id }) });
      out.textContent = `${res.ok ? "✅ PASSED" : "❌ FAILED"}\n\n${res.output}`;
    } catch (err) { out.textContent = err.message; }
  });
  document.getElementById("st-btn-del-proj")?.addEventListener("click", async () => {
    const proj = getActiveProject();
    if (!proj || !window.confirm(`Remove "${proj.name}" from Studio? (Files stay safe on disk.)`)) return;
    appState = await api("/api/projects/delete", { method: "POST", body: JSON.stringify({ project_id: proj.project_id, delete_files: false }) });
    lastProjSig = "";
    lastLoadedSetupId = "";
    lastPreviewKey = "";
    renderAll();
    toast("Project removed from Studio.");
  });

  // Memory Vault
  document.getElementById("st-mem-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const inp = document.getElementById("st-mem-input");
    if (!inp.value.trim()) return;
    appState = await api("/api/memory/add", {
      method: "POST",
      body: JSON.stringify({ content: inp.value.trim(), category: document.getElementById("st-mem-cat").value, importance: 8 }),
    });
    inp.value = "";
    lastMemSig = "";
    renderMemories();
    toast("Saved to Memory Vault!");
  });
  document.getElementById("st-btn-clear-mem")?.addEventListener("click", async () => {
    if (!window.confirm("Clear all saved memories?")) return;
    appState = await api("/api/memory/clear", { method: "POST", body: "{}" });
    lastMemSig = "";
    renderMemories();
  });

  // LLM Modal
  const openLlm = () => { document.getElementById("st-llm-modal")?.classList.remove("hidden"); renderLlmModal(); };
  const closeLlm = () => document.getElementById("st-llm-modal")?.classList.add("hidden");
  document.getElementById("st-llm-pill")?.addEventListener("click", openLlm);
  document.getElementById("st-llm-close")?.addEventListener("click", closeLlm);
  document.getElementById("st-llm-slot")?.addEventListener("change", syncSlotFields);
  document.getElementById("st-llm-test")?.addEventListener("click", async () => {
    appState = await api("/api/llm/test", { method: "POST", body: "{}" });
    renderLlmPill();
    renderLlmModal();
    toast(appState.llm_status?.ok ? "LLM connected!" : `LLM status: ${appState.llm_status?.state}`);
  });
  document.getElementById("st-llm-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    appState = await api("/api/llm/config", {
      method: "POST",
      body: JSON.stringify({
        provider: document.getElementById("st-llm-provider").value,
        target_provider: document.getElementById("st-llm-slot").value,
        api_key: document.getElementById("st-llm-key").value || "",
        model: document.getElementById("st-llm-model").value || "",
        base_url: document.getElementById("st-llm-url").value || "",
        test: true,
      }),
    });
    renderLlmPill();
    renderLlmModal();
    toast(appState.llm_status?.ok ? `Connected: ${appState.llm_status.active_provider}` : `Saved (${appState.llm_status?.state})`);
  });

  updateRouteHint();
  poll();
  setInterval(poll, 2500);
}

init();
