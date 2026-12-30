const AVATAR_COLORS = [
  "#38bdf8",
  "#a855f7",
  "#22c55e",
  "#f59e0b",
  "#f43f5e",
  "#14b8a6",
  "#ec4899",
  "#6366f1",
  "#eab308",
  "#fb7185",
];

let worldState = null;
let selectedCitizenId = new URLSearchParams(window.location.search).get("citizen") || null;
let isLiveConnected = false;
let lastMessagesSig = "";
let lastRoleChipsSig = "";
let searchQuery = "";

const FALLBACK_CITIZENS = [
  { citizen_id: "CIT-0001", name: "Arin", age: 25, occupation: "Software Architect", location: "research_lab", current_activity: "idle", life_state: "healthy", status: "alive", current_goal: "Design scalable systems", current_thought: "Start the observer server for live AI conversations.", needs: { energy: 80, hunger: 20, happiness: 75, health: 100, social: 25, comfort: 85 }, learning: { ppo: { updates: 0 }, insights: [], knowledge: [], domain_progress: { domain: "Software Architecture & System Design", mastery_pct: 0 } }, relationships: [], memories: [], chat_history: [] },
  { citizen_id: "CIT-0002", name: "Mira", age: 28, occupation: "Software Developer", location: "workshop", current_activity: "work", life_state: "healthy", status: "alive", current_goal: "Build clean software", current_thought: "Start the observer server for live AI conversations.", needs: { energy: 75, hunger: 25, happiness: 80, health: 100, social: 30, comfort: 80 }, learning: { ppo: { updates: 0 }, insights: [], knowledge: [], domain_progress: { domain: "Software Engineering & Coding", mastery_pct: 0 } }, relationships: [], memories: [], chat_history: [] },
];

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
      const isBulletBlock = lines.every((l) => /^[-•]\s+/.test(l));
      if (isBulletBlock) {
        const items = lines.map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("");
        return `<ul class="rich-list">${items}</ul>`;
      }
      if (lines.length > 1 && lines.slice(1).every((l) => /^[-•]\s+/.test(l))) {
        const head = `<p class="rich-p">${inline(lines[0])}</p>`;
        const items = lines.slice(1).map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("");
        return `${head}<ul class="rich-list">${items}</ul>`;
      }
      return `<p class="rich-p">${lines.map((l) => inline(l)).join("<br />")}</p>`;
    })
    .join("");
  return rendered.replace(/@@CODEBLOCK_(\d+)@@/g, (_, idx) => `<pre class="rich-pre"><code>${codeBlocks[Number(idx)]}</code></pre>`);
}

function escapeHtml(raw) {
  return String(raw ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function needBarColor(name, value) {
  const highIsBad = name === "hunger" || name === "social";
  const goodScore = highIsBad ? 100 - value : value;
  if (goodScore >= 60) return "#22c55e";
  if (goodScore >= 30) return "#f59e0b";
  return "#ef4444";
}

function avatarColor(citizenId, fallbackIdx = 0) {
  const match = String(citizenId || "").match(/(\d+)$/);
  const num = match ? Math.max(0, parseInt(match[1], 10) - 1) : fallbackIdx;
  return AVATAR_COLORS[num % AVATAR_COLORS.length];
}

function showToast(msg) {
  const el = document.getElementById("cw-toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 2800);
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

function isMasterSelected() {
  return selectedCitizenId === "MASTER";
}

function getSelectedCitizen() {
  if (isMasterSelected()) {
    const ma = worldState?.master_agent || {};
    const profile = ma.profile || {
      agent_id: "MASTER",
      name: "NEXUS",
      role: "Master Orchestrator",
      tagline: "Coordinates all 10 specialist AI agents & builds real multi-file projects across your PC",
      deliverables: ["Multi-agent plan", "Real project files", "Runnable app & tests"],
      quick_prompts: [
        { label: "Build Todo Web App", message: "Build a complete todo web app with REST API and UI" },
        { label: "Build Snake Game", message: "Build a playable neon snake game in HTML5 Canvas" },
      ],
    };
    return {
      citizen_id: "MASTER",
      name: profile.name || "NEXUS",
      occupation: profile.role || "Master Orchestrator",
      biography: profile.tagline,
      location: "PC_Workspace",
      current_activity: "orchestrating",
      life_state: "healthy",
      status: "online",
      current_goal: "Build whatever you ask using all 10 AI agents",
      current_thought: "Ready to delegate across Elena, Arin, Omar, Mira, Riya, Kiran, Sara, Noah, Dev & Lina.",
      needs: { energy: 100, hunger: 0, happiness: 100, health: 100, social: 0, comfort: 100 },
      learning: { ppo: { updates: 0 }, insights: ["Multi-agent orchestration"], knowledge: [], domain_progress: { domain: "All 10 Tech Domains", mastery_pct: 100 } },
      relationships: [],
      memories: [],
      chat_history: ma.history || [],
      role_profile: profile,
      active_context: ma.runs?.[0] ? { feature: ma.runs[0].project_name } : null,
      master_runs: ma.runs || [],
    };
  }
  if (!worldState?.citizens?.length) return null;
  let found = worldState.citizens.find((c) => c.citizen_id === selectedCitizenId);
  if (!found) {
    found = worldState.citizens[0];
    selectedCitizenId = found.citizen_id;
  }
  return found;
}

function renderRoster(citizens) {
  const el = document.getElementById("cw-roster");
  if (!el) return;
  el.innerHTML = "";

  // Pin NEXUS Master Orchestrator at the very top!
  const ma = worldState?.master_agent || {};
  const maHist = ma.history || [];
  const maRuns = ma.runs || [];
  const masterBtn = document.createElement("button");
  masterBtn.type = "button";
  masterBtn.className = `cw-roster-item cw-master-item ${isMasterSelected() ? "active" : ""}`;
  masterBtn.innerHTML = `
    <div class="cw-avatar sm cw-master-avatar">★</div>
    <div class="cw-roster-body">
      <div class="cw-roster-top">
        <span class="cw-roster-name">NEXUS</span>
        <span class="cw-master-badge">MASTER</span>
      </div>
      <div class="cw-roster-preview">${escapeHtml(maRuns[0] ? `Built: ${maRuns[0].project_name}` : "Builds apps using all 10 AI agents")}</div>
    </div>
    ${maHist.length > 0 ? `<span class="pill cw-msg-count">${Math.ceil(maHist.length / 2)}</span>` : ""}
  `;
  masterBtn.addEventListener("click", () => {
    selectedCitizenId = "MASTER";
    const url = new URL(window.location.href);
    url.searchParams.set("citizen", "MASTER");
    window.history.replaceState({}, "", url);
    lastMessagesSig = "";
    lastRoleChipsSig = "";
    renderAll();
    document.getElementById("cw-input")?.focus();
  });
  el.appendChild(masterBtn);

  const q = searchQuery.trim().toLowerCase();
  const filtered = citizens.filter((c) => {
    if (!q) return true;
    return (
      c.name.toLowerCase().includes(q) ||
      c.occupation.toLowerCase().includes(q) ||
      c.location.toLowerCase().includes(q)
    );
  });

  if (filtered.length === 0) {
    el.innerHTML = `<div class="muted" style="padding:12px;">No citizens match "${escapeHtml(q)}".</div>`;
    return;
  }

  filtered.forEach((c, idx) => {
    const hist = c.chat_history || [];
    const lastMsg = hist.length > 0 ? hist[hist.length - 1] : null;
    const preview = lastMsg
      ? `${lastMsg.role === "user" ? "You: " : ""}${lastMsg.text}`
      : `${c.current_activity} @ ${c.location.replace("_", " ")}`;
    const item = document.createElement("button");
    item.type = "button";
    item.className = `cw-roster-item ${c.citizen_id === selectedCitizenId ? "active" : ""}`;
    const col = avatarColor(c.citizen_id, idx);
    item.innerHTML = `
      <div class="cw-avatar sm" style="background:${col}28; border-color:${col}; color:${col};">${escapeHtml(c.name[0] || "?")}</div>
      <div class="cw-roster-body">
        <div class="cw-roster-top">
          <span class="cw-roster-name">${escapeHtml(c.name)}</span>
          <span class="cw-roster-role">${escapeHtml(c.occupation)}</span>
        </div>
        <div class="cw-roster-preview">${escapeHtml(preview.slice(0, 48))}</div>
      </div>
      ${hist.length > 0 ? `<span class="pill cw-msg-count">${Math.ceil(hist.length / 2)}</span>` : ""}
    `;
    item.addEventListener("click", () => {
      selectedCitizenId = c.citizen_id;
      const url = new URL(window.location.href);
      url.searchParams.set("citizen", c.citizen_id);
      window.history.replaceState({}, "", url);
      lastMessagesSig = "";
      lastRoleChipsSig = "";
      renderAll();
      document.getElementById("cw-input")?.focus();
    });
    el.appendChild(item);
  });
}

function renderMessages(citizen) {
  const container = document.getElementById("cw-messages");
  if (!container || !citizen) return;

  const history = citizen.chat_history || [];
  const last = history.length > 0 ? history[history.length - 1] : null;
  const sig = `${citizen.citizen_id}:${history.length}:${last ? last.timestamp + last.text + (last.agent_action?.status || "") : ""}`;
  if (sig === lastMessagesSig) return;
  lastMessagesSig = sig;

  container.innerHTML = "";
  const col = avatarColor(citizen.citizen_id);

  if (history.length === 0) {
    const dp = citizen.learning?.domain_progress;
    const domainLabel = dp?.domain || citizen.occupation;
    const empty = document.createElement("div");
    empty.className = "cw-empty";
    empty.innerHTML = `
      <div class="cw-avatar lg" style="background:${col}28; border-color:${col}; color:${col};">${escapeHtml(citizen.name[0] || "?")}</div>
      <h3>Start a conversation with ${escapeHtml(citizen.name)}</h3>
      <p class="muted">${escapeHtml(citizen.occupation)} • Expert in ${escapeHtml(domainLabel)} • Currently ${escapeHtml(citizen.current_activity)} at ${escapeHtml(citizen.location.replace("_", " "))}</p>
      <p class="cw-empty-bio">${escapeHtml(citizen.biography || "")}</p>
    `;
    container.appendChild(empty);
    return;
  }

  history.forEach((msg) => {
    const isUser = msg.role === "user";
    const row = document.createElement("div");
    row.className = `cw-msg-row ${isUser ? "user" : "assistant"}`;
    const timeStr = (msg.timestamp || "").replace("T", " ").slice(11, 16);
    const actionHtml = msg.action_taken
      ? `<div class="chat-action-pill">→ Started ${escapeHtml(msg.action_taken.activity)} at ${escapeHtml(msg.action_taken.location)} (${escapeHtml(msg.action_taken.duration_hours)}h)</div>`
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
             <button type="button" class="btn btn-primary btn-xs js-agent-enable-retry" data-retry="${escapeHtml(aa.instruction || "")}">Turn ON Laptop Agent &amp; Retry</button>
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
      const prefix = lw.newly_learned ? "Learned & saved" : "From memory";
      if (sources.length > 0) {
        const links = sources
          .slice(0, 4)
          .map((s) => `<a class="chat-web-pill" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(s.title || s.url)}">🌐 ${escapeHtml(s.domain || lw.source || "web")} ↗</a>`)
          .join("");
        webHtml = `<div class="chat-sources-row"><span class="chat-sources-label">${prefix}:</span>${links}</div>`;
      } else {
        webHtml = `<div class="chat-web-pill">🌐 ${prefix}: ${escapeHtml(lw.topic)}</div>`;
      }
    }

    if (isUser) {
      row.innerHTML = `
        <div class="cw-bubble user">
          <div class="cw-bubble-meta"><span>${escapeHtml(msg.sender || "You")}</span><span>${escapeHtml(timeStr)}</span></div>
          <div class="cw-bubble-text">${escapeHtml(msg.text)}</div>
        </div>
      `;
    } else {
      const badge = `${msg.mood || "thoughtful"} • ${msg.source || "ai"}`;
      const rd = msg.role_deliverable;
      const roleHtml = rd
        ? `<div class="role-deliverable-bar">
             <span>🛠️ <strong>${escapeHtml(rd.deliverable_type)}</strong> • ${escapeHtml(rd.feature)}</span>
             ${rd.handoff_id ? `<button type="button" class="btn btn-primary btn-xs js-role-handoff" data-target="${escapeHtml(rd.handoff_id)}" data-role="${escapeHtml(rd.handoff_role)}" data-feature="${escapeHtml(rd.feature)}">Hand off to ${escapeHtml(rd.handoff_name)} →</button>` : ""}
           </div>`
        : "";
      const mr = msg.master_run;
      const masterHtml = mr
        ? `<div class="master-run-bar">
             <span>★ <strong>${escapeHtml(mr.run_id)}</strong> • ${mr.agents_count} AI Agents • ${mr.files_count} Files • ${escapeHtml(mr.status)}</span>
             ${mr.files_count > 0 ? `<button type="button" class="btn btn-primary btn-xs js-open-master-folder" data-run="${escapeHtml(mr.run_id)}">Open Folder ↗</button>` : ""}
           </div>`
        : "";
      row.innerHTML = `
        <div class="cw-avatar sm ${isMasterSelected() ? "cw-master-avatar" : ""}" style="${isMasterSelected() ? "" : `background:${col}28; border-color:${col}; color:${col};`}">${isMasterSelected() ? "★" : escapeHtml(citizen.name[0] || "?")}</div>
        <div class="cw-bubble assistant">
          <div class="cw-bubble-meta">
            <span><strong>${escapeHtml(msg.sender || citizen.name)}</strong> <span class="cw-mood-inline">${escapeHtml(badge)}</span></span>
            <span>${escapeHtml(timeStr)}</span>
          </div>
          <div class="cw-bubble-text">${formatRichText(msg.text)}</div>
          ${masterHtml}
          ${roleHtml}
          ${agentHtml}
          ${webHtml}
          ${actionHtml}
        </div>
      `;
    }
    container.appendChild(row);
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
      if (retryMsg) {
        await sendMessage(retryMsg);
      }
    });
  });

  container.querySelectorAll(".js-role-handoff").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const targetId = btn.getAttribute("data-target");
      const targetRole = btn.getAttribute("data-role") || "specialist";
      const feature = btn.getAttribute("data-feature") || "this feature";
      if (!targetId) return;
      selectedCitizenId = targetId;
      const url = new URL(window.location.href);
      url.searchParams.set("citizen", targetId);
      window.history.replaceState({}, "", url);
      lastMessagesSig = "";
      lastRoleChipsSig = "";
      renderAll();
      await sendMessage(`Build the ${targetRole} deliverable for ${feature}`);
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

  container.scrollTop = container.scrollHeight;
}

function renderStageHeader(citizen) {
  if (!citizen) return;
  const col = avatarColor(citizen.citizen_id);
  const avatar = document.getElementById("cw-active-avatar");
  if (avatar) {
    if (isMasterSelected()) {
      avatar.textContent = "★";
      avatar.style.background = "";
      avatar.style.borderColor = "";
      avatar.style.color = "";
      avatar.classList.add("cw-master-avatar");
    } else {
      avatar.classList.remove("cw-master-avatar");
      avatar.textContent = citizen.name[0] || "?";
      avatar.style.background = `${col}28`;
      avatar.style.borderColor = col;
      avatar.style.color = col;
    }
  }
  const dirWrap = document.getElementById("cw-master-dir-wrap");
  if (dirWrap) dirWrap.classList.toggle("hidden", !isMasterSelected());
  document.getElementById("cw-active-name").textContent = citizen.name;
  const lifeEl = document.getElementById("cw-active-life");
  lifeEl.textContent = citizen.life_state;
  lifeEl.className = `badge badge-${citizen.life_state}`;

  const hist = citizen.chat_history || [];
  const lastAi = [...hist].reverse().find((m) => m.role === "assistant");
  document.getElementById("cw-active-mood").textContent = lastAi
    ? `${lastAi.mood || "ready"} • ${lastAi.source || "ai"}`
    : "ready";
  document.getElementById("cw-active-sub").textContent =
    `${citizen.occupation} • ${citizen.current_activity} at ${citizen.location.replace("_", " ")} (${citizen.status})`;

  const rp = citizen.role_profile;
  const roleChipsEl = document.getElementById("cw-role-chips");
  if (roleChipsEl && rp) {
    const sig = `${citizen.citizen_id}:${rp.role}`;
    if (sig !== lastRoleChipsSig) {
      lastRoleChipsSig = sig;
      roleChipsEl.innerHTML = "";
      (rp.quick_prompts || []).forEach((qp) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chat-chip role-chip";
        b.textContent = `🛠️ ${qp.label}`;
        b.addEventListener("click", () => sendMessage(qp.message));
        roleChipsEl.appendChild(b);
      });
    }
  }
  const inputEl = document.getElementById("cw-input");
  if (inputEl && rp) {
    inputEl.placeholder = `Ask ${citizen.name} (${citizen.occupation}): e.g. "${rp.quick_prompts?.[0]?.message || "Build a feature"}"`;
  }
}

function renderContext(citizen) {
  if (!citizen) return;
  document.getElementById("cw-ctx-title").textContent = `${citizen.name} • Mind`;
  document.getElementById("cw-ctx-loc").textContent = `${citizen.citizen_id} • ${citizen.location.replace("_", " ")}`;

  const rp = citizen.role_profile || {};
  const ctxRole = document.getElementById("cw-ctx-role");
  const ctxFeat = document.getElementById("cw-ctx-active-feature");
  const ctxTag = document.getElementById("cw-ctx-tagline");
  const ctxDeliv = document.getElementById("cw-ctx-deliverables");
  const ctxHand = document.getElementById("cw-ctx-handoff");
  if (ctxRole) ctxRole.textContent = (rp.role || citizen.occupation).toUpperCase();
  if (ctxFeat) ctxFeat.textContent = citizen.active_context?.feature || "Ready";
  if (ctxTag) ctxTag.textContent = rp.tagline || "";
  if (ctxDeliv) {
    ctxDeliv.innerHTML = (rp.deliverables || [])
      .map((d) => `<span class="role-deliv-tag">${escapeHtml(d)}</span>`)
      .join("");
  }
  if (ctxHand) {
    ctxHand.textContent = rp.handoff_name
      ? `Next handoff: ${rp.handoff_name} (${rp.handoff_role})`
      : "Next handoff: —";
  }
  document.getElementById("cw-ctx-src").textContent = (citizen.decision_source || "heuristic").toUpperCase();
  document.getElementById("cw-ctx-goal").textContent = citizen.current_goal || "Maintain daily balance";
  document.getElementById("cw-ctx-thought").textContent = `"${citizen.current_thought || "Thinking..."}"`;

  const needsEl = document.getElementById("cw-ctx-needs");
  needsEl.innerHTML = "";
  Object.entries(citizen.needs || {}).forEach(([k, v]) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <div class="bar-label"><span>${k.toUpperCase()}</span><span>${Number(v).toFixed(1)}</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, Math.max(0, v))}%; background:${needBarColor(k, v)};"></div></div>
    `;
    needsEl.appendChild(row);
  });

  const learning = citizen.learning || {};
  const ppo = learning.ppo || {};
  const dp = learning.domain_progress || {};
  document.getElementById("cw-ctx-ppo").textContent = `PPO • ${ppo.updates || 0} upd • H ${(ppo.entropy ?? 0).toFixed(2)}`;
  document.getElementById("cw-ctx-mastery").textContent = `${Math.round(dp.mastery_pct ?? 0)}%`;
  const insights = learning.insights || [];
  document.getElementById("cw-ctx-insights").textContent = insights.length
    ? insights.join(" • ")
    : "Untrained policy";

  const knowEl = document.getElementById("cw-ctx-knowledge");
  knowEl.innerHTML = "";
  const kItems = (learning.knowledge || []).slice(0, 4);
  if (kItems.length === 0) {
    knowEl.innerHTML = `<div class="muted">No learned topics yet.</div>`;
  } else {
    kItems.forEach((k) => {
      const card = document.createElement("div");
      card.className = "memory-item";
      card.innerHTML = `
        <div class="memory-meta"><span>${escapeHtml(k.topic)}</span><span>${escapeHtml(k.source || "web")}</span></div>
        <div class="memory-desc">${escapeHtml(k.summary)}</div>
      `;
      knowEl.appendChild(card);
    });
  }

  const relEl = document.getElementById("cw-ctx-rels");
  relEl.innerHTML = "";
  const rels = citizen.relationships || [];
  if (rels.length === 0) {
    relEl.innerHTML = `<div class="muted">No close bonds formed yet.</div>`;
  } else {
    rels.forEach((r) => {
      const card = document.createElement("div");
      card.className = "memory-item";
      card.innerHTML = `
        <div class="memory-meta"><span>${escapeHtml(r.name)} • ${escapeHtml(r.label)}</span><span>affinity ${r.affinity}</span></div>
        <div class="memory-desc">${escapeHtml(r.last_topic || `${r.interactions} conversations`)}</div>
      `;
      relEl.appendChild(card);
    });
  }

  const memEl = document.getElementById("cw-ctx-memories");
  memEl.innerHTML = "";
  const mems = (citizen.memories || []).slice(0, 5);
  if (mems.length === 0) {
    memEl.innerHTML = `<div class="muted">No memories recorded yet.</div>`;
  } else {
    mems.forEach((m) => {
      const card = document.createElement("div");
      card.className = "memory-item";
      card.innerHTML = `
        <div class="memory-meta"><span>${escapeHtml(m.event_type.toUpperCase())}</span><span>${escapeHtml(m.location)}</span></div>
        <div class="memory-desc">${escapeHtml(m.description)}</div>
      `;
      memEl.appendChild(card);
    });
  }
}

function renderAll() {
  if (!worldState) return;
  document.getElementById("cw-world-time").textContent = worldState.world.world_time;
  renderRoster(worldState.citizens);
  const selected = getSelectedCitizen();
  renderStageHeader(selected);
  renderMessages(selected);
  renderContext(selected);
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
        citizens: structuredClone(FALLBACK_CITIZENS),
      };
      renderAll();
    }
  }
}

function setAgentEnabled(enabled, announce = false) {
  const agentToggle = document.getElementById("cw-allow-agent");
  const label = document.getElementById("cw-agent-state-label");
  if (agentToggle) agentToggle.checked = Boolean(enabled);
  if (label) {
    label.textContent = enabled ? "ON • Safe tasks enabled" : "OFF • Paused";
  }
  const card = agentToggle?.closest(".switch-card");
  if (card) card.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_agent", String(Boolean(enabled)));
  if (announce) {
    showToast(enabled ? "Laptop Agent turned ON (risky tasks still ask approval)." : "Laptop Agent turned OFF.");
  }
}

function setWebEnabled(enabled, announce = false) {
  const webToggle = document.getElementById("cw-allow-web");
  const label = document.getElementById("cw-web-state-label");
  if (webToggle) webToggle.checked = Boolean(enabled);
  if (label) {
    label.textContent = enabled ? "ON • Live web learning" : "OFF • Memory only";
  }
  const card = webToggle?.closest(".switch-card");
  if (card) card.classList.toggle("is-off", !enabled);
  localStorage.setItem("elysium_allow_web", String(Boolean(enabled)));
  if (announce) {
    showToast(enabled ? "Internet Access turned ON." : "Internet Access turned OFF.");
  }
}

async function sendMessage(rawText) {
  const text = String(rawText || "").trim();
  const citizen = getSelectedCitizen();
  if (!text || !citizen) return;

  // Friendly in-chat voice commands to switch Laptop Agent / Internet ON or OFF
  const lowText = text.toLowerCase();
  const inputEl = document.getElementById("cw-input");
  if (/^(turn on|enable|activate|switch on)\s+(?:the\s+)?laptop\s+agent$/.test(lowText)) {
    setAgentEnabled(true, true);
    if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; }
    return;
  }
  if (/^(turn off|disable|deactivate|switch off)\s+(?:the\s+)?laptop\s+agent$/.test(lowText)) {
    setAgentEnabled(false, true);
    if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; }
    return;
  }

  const senderInput = document.getElementById("cw-sender-name");
  const sender = (senderInput?.value || "You").trim() || "You";
  const allowWeb = document.getElementById("cw-allow-web")?.checked ?? true;
  const allowAgent = document.getElementById("cw-allow-agent")?.checked ?? false;
  const sendBtn = document.getElementById("cw-send");

  if (!isLiveConnected) {
    const ts = new Date().toISOString().slice(0, 19);
    citizen.chat_history = citizen.chat_history || [];
    citizen.chat_history.push(
      { role: "user", sender, text, timestamp: ts },
      {
        role: "assistant",
        sender: citizen.name,
        text: `Hi ${sender}! Start the observer server (\`python -m elysium.observer.server\`) for live AI replies saved to memory.`,
        mood: "preview",
        source: "offline",
        timestamp: ts,
      }
    );
    if (inputEl) {
      inputEl.value = "";
      inputEl.style.height = "auto";
    }
    lastMessagesSig = "";
    renderAll();
    return;
  }

  sendBtn.disabled = true;
  sendBtn.textContent = isMasterSelected() ? "Building..." : "Thinking...";
  try {
    if (isMasterSelected()) {
      const outDir = document.getElementById("cw-master-dir")?.value?.trim() || null;
      worldState = await apiFetch("/api/master/build", {
        method: "POST",
        body: JSON.stringify({
          prompt: text,
          output_dir: outDir,
          allow_pc: allowAgent,
          sender,
        }),
      });
      if (inputEl) {
        inputEl.value = "";
        inputEl.style.height = "auto";
      }
      const run = worldState.master_run;
      if (run) {
        showToast(`NEXUS built "${run.project_name}" (${run.files_created.length} files via ${run.steps.length} AI agents)!`);
      }
      lastMessagesSig = "";
      renderAll();
      inputEl?.focus();
      return;
    }
    worldState = await apiFetch("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        citizen_id: citizen.citizen_id,
        message: text,
        sender,
        allow_web: allowWeb,
        allow_agent: allowAgent,
      }),
    });
    if (inputEl) {
      inputEl.value = "";
      inputEl.style.height = "auto";
    }
    const resp = worldState.chat_response;
    if (resp?.learned_web?.newly_learned) {
      showToast(`${resp.citizen_name} learned "${resp.learned_web.topic}" from ${resp.learned_web.source}!`);
    } else if (resp?.action_taken) {
      showToast(`${resp.citizen_name} started ${resp.action_taken.activity} at ${resp.action_taken.location}!`);
    }
    lastMessagesSig = "";
    renderAll();
    inputEl?.focus();
  } catch (err) {
    showToast(err.message);
  } finally {
    sendBtn.disabled = false;
    sendBtn.textContent = "Send";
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
    if (worldState) renderRoster(worldState.citizens);
  });

  const inputEl = document.getElementById("cw-input");
  inputEl?.addEventListener("input", () => {
    inputEl.style.height = "auto";
    inputEl.style.height = `${Math.min(120, inputEl.scrollHeight)}px`;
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

  document.querySelectorAll("#cw-chips .chat-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      sendMessage(chip.getAttribute("data-msg") || chip.textContent);
    });
  });

  document.getElementById("cw-btn-toggle-info")?.addEventListener("click", () => {
    document.getElementById("cw-context")?.classList.toggle("hidden");
  });

  document.getElementById("cw-btn-think")?.addEventListener("click", async () => {
    const citizen = getSelectedCitizen();
    if (!citizen) return;
    if (!isLiveConnected) return showToast("Start observer server to trigger AI thinking.");
    const btn = document.getElementById("cw-btn-think");
    btn.disabled = true;
    btn.textContent = "Thinking...";
    try {
      worldState = await apiFetch("/api/think", {
        method: "POST",
        body: JSON.stringify({ citizen_id: citizen.citizen_id }),
      });
      renderAll();
      showToast(`${citizen.name} updated their plan!`);
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Think Now";
    }
  });

  pollState();
  setInterval(pollState, 1500);
}

init();
