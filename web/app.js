/* MemMesh Control Plane Frontend: supports both live FastAPI backend and static GitHub Pages snapshot.json */

let LIVE_BACKEND = false;

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function loadData() {
  const badge = document.getElementById("runtime-badge");
  try {
    const resp = await fetch("/api/overview");
    if (resp.ok) {
      const data = await resp.json();
      LIVE_BACKEND = Boolean(data.live_backend);
      badge.textContent = LIVE_BACKEND
        ? `Live Connected · ${data.mode || "Meko + Postgres"}`
        : "Snapshot Mode";
      badge.className = "badge badge-ok";
      renderAll(data);
      return;
    }
  } catch (_) {
    // Fallback to static snapshot for GitHub Pages / Vercel Live Demo Link
  }

  try {
    const snapResp = await fetch("snapshot.json");
    const snap = await snapResp.json();
    LIVE_BACKEND = false;
    badge.textContent = `Verified Run Snapshot · ${snap.benchmark?.run_id || ""}`;
    badge.className = "badge badge-ok";
    document.getElementById("btn-run-live").disabled = true;
    document.getElementById("btn-run-live").textContent = "Static Snapshot Demo (Run local CLI for live trigger)";
    renderAll(snap);
  } catch (err) {
    badge.textContent = `Load error: ${err}`;
    badge.className = "badge badge-danger";
  }
}

function renderAll(data) {
  const bench = data.benchmark || {};
  const s = bench.summary || {};
  const dp = data.datapack || {};
  const ledger = data.ledger || {};

  // KPI cards
  document.getElementById("kpi-token-pct").textContent = s.token_reduction_pct != null ? `-${s.token_reduction_pct}%` : "--";
  document.getElementById("kpi-token-sub").textContent = s.baseline_total_input_tokens
    ? `${s.baseline_total_input_tokens.toLocaleString()} → ${s.memmesh_total_input_tokens.toLocaleString()} input tokens (${s.tokens_saved_total.toLocaleString()} saved)`
    : "Baseline vs MemMesh";

  document.getElementById("kpi-viol-pct").textContent = s.violation_reduction_pct != null ? `-${s.violation_reduction_pct}%` : "--";
  document.getElementById("kpi-viol-sub").textContent = s.baseline_violations != null
    ? `${s.baseline_violations} baseline violations → ${s.memmesh_violations} with MemMesh (rework ${s.baseline_rework_rounds} → ${s.memmesh_rework_rounds})`
    : "";

  document.getElementById("kpi-recall").textContent = s.recall_hit_rate_pct != null ? `${s.recall_hit_rate_pct}%` : "--";
  document.getElementById("kpi-latency").textContent = s.avg_meko_search_latency_ms != null
    ? `Avg Meko hybrid search: ${s.avg_meko_search_latency_ms} ms`
    : "";

  const dpName = dp.datapack_name || dp.name;
  document.getElementById("kpi-datapack").textContent = dpName
    ? `Datapack: ${dpName} · ${dp.memory_count ?? 0} memories (${dp.collective_memory_count ?? 0} collective) · ${dp.knowledge_chunk_count ?? 0} KB chunks`
    : "6 Meko Primitives + Postgres";

  // Dual-plane pills
  const mekoPills = [
    data.meko_cloud ? "Meko Cloud Linked ✓" : "Local Meko",
    `Memories: ${dp.memory_count ?? "--"}`,
    `Collective Promoted: ${dp.collective_memory_count ?? "--"}`,
    `KB Chunks: ${dp.knowledge_chunk_count ?? "--"}`,
    `Token Reduction: -${s.token_reduction_pct ?? "--"}%`,
  ];
  document.getElementById("meko-stats-pills").innerHTML = mekoPills.map((p) => `<span class="pill">${escapeHtml(p)}</span>`).join("");

  const ampCluster = Array.isArray(data.amp_clusters) && data.amp_clusters.length ? data.amp_clusters[0] : null;
  const pgPills = [
    ampCluster
      ? `AMP Cluster: ${ampCluster.name} (PG ${ampCluster.default_branch?.pg_version ?? 18} · 0.5 vCPU)`
      : "Postgres 16 (AMP Compat)",
    `ADRs Registered: ${(ledger.adrs || []).length}`,
    `Cross-Agent Handoffs: ${(ledger.handoffs || []).length}`,
    `Benchmark Rows: ${(ledger.benchmark_rows || []).length}`,
    `Self-Learning Events: ${(ledger.self_learning || []).length}`,
  ];
  document.getElementById("pg-stats-pills").innerHTML = pgPills.map((p) => `<span class="pill">${escapeHtml(p)}</span>`).join("");

  // Handoff timeline
  const ho = data.handoff || {};
  const recalledHtml = (ho.recalled_sources || [])
    .slice(0, 3)
    .map((r) => `<li><code>[${escapeHtml(r.source)} · score=${r.score}]</code> ${escapeHtml(r.snippet)}</li>`)
    .join("");
  document.getElementById("handoff-timeline").innerHTML = `
    <div class="step">
      <div class="step-meta">STEP 1 · AGENT 1 (codex-cli) · memory_add + conversation_add_message</div>
      <div class="step-title">Discovers Klarna &gt;3500ms timeout root cause &amp; writes decision trace</div>
      <p class="step-desc">Saved <code>KLARNA_FALLBACK_MANUAL_REVIEW</code> + <code>outbox_events</code> rule into Meko Datapack (memory_id: <code>${escapeHtml((ho.memory_id || "").slice(0, 12))}…</code>).</p>
    </div>
    <div class="step promoted">
      <div class="step-meta">STEP 2 · REVIEW AGENT (memmesh-reviewer) · memory_promote + artifact_put</div>
      <div class="step-title">Audits learning &amp; promotes to Collective Team Memory (${ho.promoted ? "PROMOTED" : "RECORDED"})</div>
      <p class="step-desc">Verified against STD-005 &amp; STD-007, promoted for all connected agents, and persisted audit report artifact.</p>
    </div>
    <div class="step verified">
      <div class="step-meta">STEP 3 · AGENT 2 (opencode-cli) · context_search (Zero Re-Prompt)</div>
      <div class="step-title">Recalls ${ho.recalled_count ?? 0} shared context items in ${ho.search_latency_ms ?? "--"} ms → 0 violations</div>
      <ul style="margin:6px 0 0 16px;padding:0;font-size:12px;color:#cbd5e1;">${recalledHtml}</ul>
    </div>
  `;

  // Self-learning events
  const slEvents = data.self_learning?.events || ledger.self_learning || [];
  document.getElementById("self-learning-list").innerHTML = slEvents
    .map((ev) => {
      const pct = Math.min(100, Math.round((Number(ev.score_after || 0) / 1.0) * 100));
      return `
        <div class="sl-item">
          <div class="step-meta">${escapeHtml(ev.event_id)} · ${escapeHtml(ev.outcome)}</div>
          <div class="step-title">${escapeHtml(ev.query)}</div>
          <div class="sl-scores">
            <span>Before: <strong>${Number(ev.score_before).toFixed(3)}</strong></span>
            <div class="score-bar"><div class="score-fill" style="width:${pct}%"></div></div>
            <span>After: <strong class="accent-green">${Number(ev.score_after).toFixed(3)}</strong></span>
          </div>
        </div>
      `;
    })
    .join("");

  // 12-Task benchmark table
  document.getElementById("bench-run-id").textContent = bench.run_id || "Latest Run";
  const tasks = bench.tasks || [];
  const maxTok = Math.max(1, ...tasks.map((t) => t.baseline_tokens || 1));
  document.getElementById("bench-tbody").innerHTML = tasks
    .map((t) => {
      const bw = Math.round((t.baseline_tokens / maxTok) * 100);
      const mw = Math.max(4, Math.round((t.memmesh_tokens / maxTok) * 100));
      return `
        <tr>
          <td><strong>${escapeHtml(t.task_id)}</strong> · ${escapeHtml(t.title)}</td>
          <td><code>${escapeHtml(t.agent_id)}</code></td>
          <td>
            <div class="bar-pair">
              <div class="bar-line"><span style="width:48px">${t.baseline_tokens}</span><div class="bar-track"><div class="bar-base" style="width:${bw}%"></div></div></div>
              <div class="bar-line"><span style="width:48px" class="accent-green">${t.memmesh_tokens}</span><div class="bar-track"><div class="bar-mm" style="width:${mw}%"></div></div></div>
            </div>
          </td>
          <td class="accent-green"><strong>-${t.token_reduction_pct}%</strong></td>
          <td><span style="color:var(--red)">${t.baseline_violations}</span> → <span class="accent-green"><strong>${t.memmesh_violations}</strong></span></td>
          <td>${Number(t.meko_top_score).toFixed(3)} ${t.recalled_hit ? "✓" : "✗"}</td>
          <td>${t.search_latency_ms} ms</td>
        </tr>
      `;
    })
    .join("");

  // ADR Registry table
  const adrs = ledger.adrs || [];
  document.getElementById("adr-tbody").innerHTML = adrs
    .map(
      (a) => `
      <tr>
        <td><strong>${escapeHtml(a.adr_id)}</strong></td>
        <td>${escapeHtml(a.title)}</td>
        <td><code>${escapeHtml(a.applies_to)}</code></td>
        <td><span class="chip chip-green">${escapeHtml(a.status)}</span></td>
        <td>${escapeHtml(a.summary)}</td>
      </tr>
    `
    )
    .join("");
}

document.getElementById("btn-search").addEventListener("click", async () => {
  const q = document.getElementById("search-input").value.trim();
  const out = document.getElementById("search-output");
  if (!q) return;
  if (!LIVE_BACKEND) {
    out.textContent = "Live search requires local/hosted FastAPI backend (`memmesh serve`). Inspect the pre-verified handoff & benchmark traces above.";
    return;
  }
  out.textContent = "Querying Meko MCP context_search…";
  const res = await fetch("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: q, agent_id: "opencode-cli" }),
  });
  out.textContent = JSON.stringify(await res.json(), null, 2);
});

document.getElementById("btn-audit").addEventListener("click", async () => {
  const code = document.getElementById("audit-input").value;
  const out = document.getElementById("audit-output");
  const badge = document.getElementById("audit-badge");
  if (!LIVE_BACKEND) {
    // Client-side lightweight mirror for static GitHub Pages demo
    const hits = [];
    if (/\bamount\s*:\s*float\b/.test(code)) hits.push({ rule_id: "STD-001", severity: "CRITICAL", detail: "Float currency forbidden; use amount_minor: int" });
    if (/f["'].*(UPDATE|SELECT|DELETE).*\{/i.test(code)) hits.push({ rule_id: "STD-009", severity: "CRITICAL", detail: "Dynamic SQL interpolation forbidden" });
    if (/UPDATE\s+ledger_entries/i.test(code)) hits.push({ rule_id: "ADR-002", severity: "CRITICAL", detail: "Append-only ledger_entries mutated in place" });
    if (!/outbox_events/.test(code)) hits.push({ rule_id: "STD-005", severity: "CRITICAL", detail: "Missing transactional outbox_events" });
    badge.textContent = hits.length ? `${hits.length} Violations Found` : "0 Violations (Pass)";
    badge.className = hits.length ? "badge badge-danger" : "badge badge-ok";
    out.textContent = JSON.stringify({ violation_count: hits.length, violations: hits }, null, 2);
    return;
  }
  const res = await fetch("/api/audit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  const data = await res.json();
  badge.textContent = data.violation_count ? `${data.violation_count} Violations Found` : "0 Violations (Pass)";
  badge.className = data.violation_count ? "badge badge-danger" : "badge badge-ok";
  out.textContent = JSON.stringify(data, null, 2);
});

document.getElementById("btn-run-live").addEventListener("click", async () => {
  if (!LIVE_BACKEND) return;
  const btn = document.getElementById("btn-run-live");
  btn.disabled = true;
  btn.textContent = "Running Meko + Postgres E2E…";
  try {
    await fetch("/api/run-demo", { method: "POST" });
    await loadData();
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Live E2E Pipeline";
  }
});

loadData();
