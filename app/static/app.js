(() => {
  const CFG = window.__LOTERIAS_CONFIG__ || {};
  const state = {
    modalities: [],
    strategies: [],
    currentModality: null,
    currentDraw: null,
    dashboard: null,
    analytics: null,
    analyticsWindow: "all",
    heatmapMode: "freq",
    inspectedNumber: null,
    tableSort: { key: "number", dir: "asc" },
    charts: {},
    activeTab: "radar",
    // Checker
    checkerSelected: new Set(),
    checkerSuperSete: [0, 1, 2, 3, 4, 5, 6],
    checkerTrevos: new Set([1, 2]),
    // Strategy
    selectedStrategy: "equilibrio_ouro",
    stratMode: "fixed",
    stratFixed: new Set(),
    stratExcluded: new Set(),
    stratPool: new Set(),
    generatedResult: null,
    // History & Saved
    historyOffset: 0,
    historySearch: "",
    savedGames: [],
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBRL(val) {
    return Number(val || 0).toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
    });
  }

  function formatOdds(odds) {
    if (!odds) return "—";
    return `1 em ${Number(odds).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}`;
  }

  function padNum(n, spec) {
    const pad = spec ? spec.zero_pad : 2;
    return String(n).padStart(pad, "0");
  }

  function showToast(msg) {
    const toast = $("toast");
    toast.textContent = msg;
    toast.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove("show"), 3000);
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `Erro HTTP ${res.status}`);
    }
    return data;
  }

  function comb(n, k) {
    if (k < 0 || k > n) return 0;
    if (k === 0 || k === n) return 1;
    let res = 1;
    for (let i = 1; i <= Math.min(k, n - k); i++) {
      res = (res * (n - i + 1)) / i;
    }
    return Math.round(res);
  }

  function computeLocalBetCost(spec, pickCount, trevosCount = 2) {
    if (!spec) return 0;
    if (spec.id === "lotomania" || spec.id === "timemania" || spec.draw_type === "tickets") {
      return spec.base_price;
    }
    if (spec.draw_type === "columns") return spec.base_price;
    if (pickCount < spec.min_pick || pickCount > spec.max_pick) return 0;
    let combos = comb(pickCount, spec.min_pick);
    if (spec.trevos_max > 0) {
      const t = Math.max(spec.trevos_pick, Math.min(spec.trevos_max, trevosCount));
      combos *= comb(t, spec.trevos_pick);
    }
    return combos * spec.base_price;
  }

  // --- Theme & AdSense ---
  function initTheme() {
    const saved = localStorage.getItem("loterias_theme") || "dark";
    document.documentElement.setAttribute("data-theme", saved);
    $("themeToggleBtn").textContent = saved === "dark" ? "☀ Tema Claro" : "🌙 Tema Escuro";
    $("themeToggleBtn").addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      const nxt = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", nxt);
      localStorage.setItem("loterias_theme", nxt);
      $("themeToggleBtn").textContent = nxt === "dark" ? "☀ Tema Claro" : "🌙 Tema Escuro";
      if (state.analytics) renderAnalyticsCharts();
    });
  }

  function initAdSense() {
    const client = CFG.adsenseClientId;
    if (!client) return;
    const slots = [
      { id: "adSlotTop", slot: CFG.adsenseSlotTop },
      { id: "adSlotBottom", slot: CFG.adsenseSlotBottom },
    ];
    slots.forEach(({ id, slot }) => {
      if (!slot) return;
      const el = $(id);
      if (!el) return;
      el.classList.remove("hidden");
      el.innerHTML = `<ins class="adsbygoogle" style="display:block;width:100%;" data-ad-client="${escapeHtml(client)}" data-ad-slot="${escapeHtml(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>`;
      try {
        (window.adsbygoogle = window.adsbygoogle || []).push({});
      } catch (_e) {}
    });
  }

  // --- Tabs ---
  function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabId);
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabId}`);
    });
    if (tabId === "analytics") {
      loadAnalytics();
    } else if (tabId === "history") {
      loadHistory(0);
      loadSavedGames();
    }
  }

  // --- Sync Status & Dashboard ---
  function renderSyncPill(statuses, totalDraws) {
    const pill = $("syncStatusPill");
    const txt = $("syncStatusText");
    const syncing = (statuses || []).some((s) => s.status === "syncing");
    pill.classList.toggle("syncing", syncing);
    const totalFmt = Number(totalDraws || 0).toLocaleString("pt-BR");
    txt.textContent = syncing
      ? `Sincronizando histórico... (${totalFmt} concursos)`
      : `Banco próprio: ${totalFmt} concursos`;
  }

  async function refreshDashboard(showMsg = false) {
    try {
      const data = await api("/api/dashboard");
      state.dashboard = data;
      if (data.modalities && data.modalities.length) state.modalities = data.modalities;
      if (data.strategies && data.strategies.length) state.strategies = data.strategies;
      renderSyncPill(data.sync_status, data.total_draws);
      renderModalityBar();
      renderRadar();
      renderStrategyCards();
      if (showMsg) showToast("Radar e banco atualizados!");
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderModalityBar() {
    const bar = $("modalityBar");
    bar.innerHTML = state.modalities
      .map((m) => {
        const active = state.currentModality && state.currentModality.id === m.id;
        return `<button type="button" class="mod-pill ${active ? "active" : ""}" data-mod="${escapeHtml(m.id)}" style="--mod-color:${escapeHtml(m.color)}">
          <span class="mod-dot"></span>${escapeHtml(m.name)}
        </button>`;
      })
      .join("");
    bar.querySelectorAll(".mod-pill").forEach((btn) => {
      btn.addEventListener("click", () => selectModality(btn.dataset.mod));
    });
  }

  async function selectModality(modId, updateUrl = true) {
    const spec = state.modalities.find((m) => m.id === modId);
    if (!spec) return;
    state.currentModality = spec;
    document.documentElement.style.setProperty("--accent", spec.color);
    document.documentElement.style.setProperty("--grid-cols", String(spec.grid_cols || 10));

    if (updateUrl && window.history && window.history.replaceState) {
      window.history.replaceState({}, "", `/loteria/${encodeURIComponent(spec.id)}`);
    }

    state.checkerSelected.clear();
    state.checkerSuperSete = [0, 1, 2, 3, 4, 5, 6];
    state.checkerTrevos = new Set(spec.trevos_max > 0 ? [1, 2] : []);
    state.stratFixed.clear();
    state.stratExcluded.clear();
    state.stratPool.clear();
    state.generatedResult = null;
    state.inspectedNumber = null;
    state.historyOffset = 0;
    state.historySearch = "";
    if ($("historySearchInput")) $("historySearchInput").value = "";
    $("checkerResultsArea").innerHTML = "";
    $("strategyResultsArea").innerHTML = "";
    $("simOutput").innerHTML = "";
    $("budgetCompareOutput").innerHTML = "";

    renderModalityBar();
    renderStrategyControls();
    renderStrategyVolante();
    renderCheckerVolante();
    renderSimulatorControls();
    updateBolaoSummary();
    renderEditorial();

    await Promise.all([
      loadOfficialDraw(null),
      loadProbabilities(spec.min_pick),
      loadAnalytics(),
      loadHistory(0),
      loadSavedGames(),
    ]);
  }

  // --- Official Result Banner ---
  async function loadOfficialDraw(contestNum) {
    const spec = state.currentModality;
    if (!spec) return;
    $("resultMeta").textContent = "Consultando concurso oficial...";
    $("drawnArea").innerHTML = "";
    try {
      const qs = contestNum ? `?contest=${contestNum}` : "";
      const draw = await api(`/api/results/${encodeURIComponent(spec.id)}${qs}`);
      state.currentDraw = draw;
      renderResultBanner(draw);
    } catch (err) {
      $("resultMeta").textContent = "Não foi possível carregar o concurso agora.";
      $("resultTitle").textContent = spec.name;
      $("drawnArea").innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
      $("resultBottom").innerHTML = "";
    }
  }

  function renderResultBanner(draw) {
    const spec = state.currentModality;
    $("resultMeta").textContent = `${spec.name} · Concurso ${draw.numero} · ${draw.dataApuracao || ""} · Sorteios: ${spec.draw_days}`;
    $("resultTitle").textContent = draw.acumulado
      ? `Acumulou! Prêmio estimado: ${formatBRL(draw.valorEstimadoProximoConcurso)}`
      : `Concurso ${draw.numero} apurado`;
    $("officialContestBadge").textContent = `#${draw.numero}`;
    $("contestInput").value = draw.numero || "";

    const ballClass = spec.draw_type === "tickets" ? "ball ball-ticket" : "ball";
    let html = `<div class="balls-row">`;
    if (spec.draw_type === "columns") {
      html += draw.dezenas
        .map((n, idx) => `<div style="text-align:center;"><div style="font-size:0.65rem;color:var(--muted);">C${idx + 1}</div><span class="ball">${n}</span></div>`)
        .join("");
    } else if (spec.draw_type === "tickets") {
      html += draw.dezenas
        .map((n, idx) => `<div style="text-align:center;"><div style="font-size:0.65rem;color:var(--muted);">${idx + 1}º</div><span class="${ballClass}">${padNum(n, spec)}</span></div>`)
        .join("");
    } else {
      html += draw.dezenas.map((n) => `<span class="${ballClass}">${padNum(n, spec)}</span>`).join("");
    }

    if (draw.trevos && draw.trevos.length) {
      html += `<span class="badge badge-gold" style="margin-left:6px;">Trevos</span>`;
      html += draw.trevos.map((t) => `<span class="ball ball-trevo">${t}</span>`).join("");
    }
    html += `</div>`;

    if (draw.dezenas_segundo_sorteio && draw.dezenas_segundo_sorteio.length) {
      html += `<div class="balls-row"><span class="badge badge-muted">2º Sorteio</span>${draw.dezenas_segundo_sorteio
        .map((n) => `<span class="ball ball-sm">${padNum(n, spec)}</span>`)
        .join("")}</div>`;
    }

    if (draw.extra_valor) {
      html += `<div><span class="badge badge-gold">${escapeHtml(spec.extra_label || "Extra")}: ${escapeHtml(draw.extra_valor)}</span></div>`;
    }
    $("drawnArea").innerHTML = html;

    const rateioBadges = (draw.listaRateioPremio || [])
      .slice(0, 4)
      .map((r) => {
        const winners =
          r.numeroDeGanhadores > 0
            ? `${r.numeroDeGanhadores} ganh. (${formatBRL(r.valorPremio)})`
            : "0 ganh.";
        return `<span class="badge badge-muted">${escapeHtml(r.descricaoFaixa)}: ${escapeHtml(winners)}</span>`;
      })
      .join(" ");

    $("resultBottom").innerHTML = `
      <div class="inline-actions">${rateioBadges}</div>
      <div>Próximo sorteio: <strong>${escapeHtml(draw.dataProximoConcurso || "—")}</strong></div>
    `;
  }

  // --- TAB 1: RADAR ---
  function renderRadar() {
    const dash = state.dashboard;
    if (!dash || !dash.radar) return;
    const { items, highlights } = dash.radar;
    const h = highlights || {};

    const kpis = [
      { label: "Melhor Custo-Benefício (EV)", item: h.best_ev_today, sub: (x) => `EV ${x.jackpot_ev_pct}% · ${formatBRL(x.estimated_next_prize)}` },
      { label: "Mais Fácil de Premiar", item: h.easiest_to_win, sub: (x) => `Qualquer prêmio: ${formatOdds(x.any_prize_odds)}` },
      { label: "Maior Prêmio Hoje", item: h.biggest_jackpot, sub: (x) => `${formatBRL(x.estimated_next_prize)} · ${x.accumulated ? "Acumulada" : "Prêmio do dia"}` },
      { label: "Ideal para Bolão", item: h.best_for_bolao, sub: (x) => `Score ${x.opportunity_score}/100 · ${formatBRL(x.estimated_next_prize)}` },
    ];

    $("radarHighlights").innerHTML = kpis
      .map((k) => {
        if (!k.item) return "";
        return `<div class="kpi-card" data-mod="${escapeHtml(k.item.modality)}" style="border-top:3px solid ${escapeHtml(k.item.color)};">
          <div class="kpi-label">${escapeHtml(k.label)}</div>
          <div class="kpi-value" style="color:${escapeHtml(k.item.color)};">${escapeHtml(k.item.name)}</div>
          <div class="kpi-sub">${escapeHtml(k.sub(k.item))}</div>
        </div>`;
      })
      .join("");

    $("radarHighlights").querySelectorAll(".kpi-card").forEach((el) => {
      el.addEventListener("click", () => {
        selectModality(el.dataset.mod);
        switchTab("strategy");
      });
    });

    $("radarTableWrap").innerHTML = `<table>
      <thead>
        <tr>
          <th>Loteria</th>
          <th>Prêmio Estimado</th>
          <th>Status</th>
          <th>Chance Prêmio Principal</th>
          <th>Qualquer Prêmio</th>
          <th>Índice EV</th>
          <th>Oportunidade</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${items
          .map(
            (x) => `<tr>
              <td><span class="mod-dot" style="background:${escapeHtml(x.color)};display:inline-block;margin-right:6px;"></span><strong>${escapeHtml(x.name)}</strong></td>
              <td><strong>${formatBRL(x.estimated_next_prize)}</strong></td>
              <td><span class="badge ${x.accumulated ? "badge-gold" : "badge-muted"}">${escapeHtml(x.tag)}</span></td>
              <td>${formatOdds(x.jackpot_odds)}</td>
              <td>${formatOdds(x.any_prize_odds)}</td>
              <td>${x.jackpot_ev_pct}%</td>
              <td><strong>${x.opportunity_score}</strong>/100</td>
              <td><button type="button" class="btn btn-secondary btn-sm radar-pick-btn" data-mod="${escapeHtml(x.modality)}">Analisar</button></td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;

    $("radarTableWrap").querySelectorAll(".radar-pick-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectModality(btn.dataset.mod);
        switchTab("analytics");
      });
    });

    const latest = dash.latest_draws || {};
    $("radarDrawsGrid").innerHTML = state.modalities
      .map((spec) => {
        const d = latest[spec.id];
        if (!d) {
          return `<div class="mini-draw-card" data-mod="${escapeHtml(spec.id)}">
            <strong>${escapeHtml(spec.name)}</strong>
            <p class="hint">Sincronizando concursos...</p>
          </div>`;
        }
        const balls = (d.dezenas || [])
          .slice(0, 10)
          .map((n) => `<span class="ball ball-sm" style="background:${escapeHtml(spec.color)};">${padNum(n, spec)}</span>`)
          .join("");
        const more = (d.dezenas || []).length > 10 ? `<span class="badge badge-muted">+${d.dezenas.length - 10}</span>` : "";
        return `<div class="mini-draw-card" data-mod="${escapeHtml(spec.id)}">
          <div class="card-header" style="margin-bottom:8px;">
            <strong style="color:${escapeHtml(spec.color)};">${escapeHtml(spec.name)}</strong>
            <span class="badge badge-muted">#${d.numero} · ${escapeHtml(d.dataApuracao || "")}</span>
          </div>
          <div class="balls-row">${balls}${more}</div>
          <div class="hint" style="margin-top:8px;margin-bottom:0;">
            ${d.acumulado ? `Acumulou! Prêmio: <strong>${formatBRL(d.valorEstimadoProximoConcurso)}</strong>` : `Prêmio principal: <strong>${formatBRL(d.prize_main || d.valorEstimadoProximoConcurso)}</strong>`}
          </div>
        </div>`;
      })
      .join("");

    $("radarDrawsGrid").querySelectorAll(".mini-draw-card").forEach((card) => {
      card.addEventListener("click", () => {
        selectModality(card.dataset.mod);
        switchTab("checker");
      });
    });
  }

  // --- TAB 2: MELHOR FORMA DE GANHAR (STRATEGY) ---
  function renderStrategyCards() {
    const list = state.strategies.length
      ? state.strategies
      : [
          { id: "equilibrio_ouro", short: "Equilíbrio", name: "Equilíbrio de Ouro", description: "Faixa p15–p85, Par/Ímpar e Moldura." },
          { id: "ciclo_atraso", short: "Ciclo & Atraso", name: "Ciclo + Atraso", description: "Faltantes do ciclo atual + pressão." },
          { id: "quentes_afinidade", short: "Quentes & Pares", name: "Quentes + Pares", description: "Frequência + afinidade histórica." },
          { id: "anti_divisao", short: "Anti-Divisão", name: "Anti-Divisão", description: "Evita datas 01–31 e padrões comuns." },
          { id: "fechamento_matematico", short: "Fechamento", name: "Fechamento Matemático", description: "Desdobra grupo ampliado com economia." },
        ];

    $("strategyCards").innerHTML = list
      .map(
        (s) => `<button type="button" class="strat-card ${state.selectedStrategy === s.id ? "active" : ""}" data-strat="${escapeHtml(s.id)}">
          <div class="strat-card-title">${escapeHtml(s.name)}</div>
          <div class="strat-card-desc">${escapeHtml(s.description)}</div>
        </button>`
      )
      .join("");

    $("strategyCards").querySelectorAll(".strat-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedStrategy = btn.dataset.strat;
        if (state.selectedStrategy === "fechamento_matematico") {
          state.stratMode = "pool";
          updateStratModeUI();
        }
        renderStrategyCards();
      });
    });
  }

  function updateStratModeUI() {
    $("stratModePills").querySelectorAll(".mode-pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.genMode === state.stratMode);
    });
    const hints = {
      fixed: "Clique para marcar dezenas <strong>Fixas</strong> (presentes em todos os jogos).",
      excluded: "Clique para <strong>Excluir</strong> dezenas que não devem entrar.",
      pool: "Clique para escolher as dezenas do <strong>Pool de Fechamento</strong> (se vazio, o sistema escolhe as melhores automaticamente).",
    };
    $("stratModeHint").innerHTML = hints[state.stratMode] || "";
  }

  function renderStrategyControls() {
    const spec = state.currentModality;
    const sel = $("stratPickCount");
    const options = [];
    if (spec.draw_type === "set") {
      for (let p = spec.min_pick; p <= spec.max_pick; p++) {
        options.push(`<option value="${p}">${p} dezenas</option>`);
      }
    } else if (spec.draw_type === "columns") {
      options.push(`<option value="7">7 colunas (aposta simples)</option>`);
    } else {
      options.push(`<option value="1">1 bilhete</option>`);
    }
    sel.innerHTML = options.join("");
    $("stratTrevosWrap").classList.toggle("hidden", spec.trevos_max === 0);
    $("stratVolanteCard").classList.toggle("hidden", spec.draw_type === "tickets");
    updateStratCostPreview();
  }

  function updateStratCostPreview() {
    const spec = state.currentModality;
    const pick = Number($("stratPickCount").value || spec.min_pick);
    const qty = Math.max(1, Math.min(50, Number($("stratQuantity").value || 1)));
    const trevos = Number($("stratTrevosCount").value || 2);
    const unit = computeLocalBetCost(spec, pick, trevos);
    $("stratCostPreview").textContent = `Custo estimado: ${qty} jogo(s) × ${formatBRL(unit)} = ${formatBRL(unit * qty)}`;
  }

  function renderStrategyVolante() {
    const spec = state.currentModality;
    const grid = $("stratVolante");
    if (spec.draw_type !== "set") {
      grid.innerHTML = `<p class="hint">Para ${escapeHtml(spec.name)}, a geração usa pesos diretamente por coluna/faixa.</p>`;
      return;
    }
    const items = [];
    for (let n = spec.min_num; n <= spec.max_num; n++) {
      let cls = "";
      if (state.stratFixed.has(n)) cls = "fixed";
      else if (state.stratExcluded.has(n)) cls = "excluded";
      else if (state.stratPool.has(n)) cls = "pool";
      items.push(`<button type="button" class="num-btn ${cls}" data-num="${n}">${padNum(n, spec)}</button>`);
    }
    grid.innerHTML = items.join("");
    grid.querySelectorAll(".num-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const n = Number(btn.dataset.num);
        const mode = state.stratMode;
        if (mode === "fixed") {
          if (state.stratFixed.has(n)) state.stratFixed.delete(n);
          else {
            state.stratExcluded.delete(n);
            state.stratFixed.add(n);
          }
        } else if (mode === "excluded") {
          if (state.stratExcluded.has(n)) state.stratExcluded.delete(n);
          else {
            state.stratFixed.delete(n);
            state.stratPool.delete(n);
            state.stratExcluded.add(n);
          }
        } else {
          if (state.stratPool.has(n)) state.stratPool.delete(n);
          else {
            state.stratExcluded.delete(n);
            state.stratPool.add(n);
          }
        }
        renderStrategyVolante();
      });
    });
    $("stratFixedCount").textContent = state.stratFixed.size;
    $("stratExcludedCount").textContent = state.stratExcluded.size;
    $("stratPoolCount").textContent = state.stratPool.size;
  }

  async function runOptimize() {
    const spec = state.currentModality;
    try {
      const data = await api("/api/optimize", {
        method: "POST",
        body: JSON.stringify({
          modality: spec.id,
          strategy: state.selectedStrategy,
          pick_count: Number($("stratPickCount").value || spec.min_pick),
          quantity: Number($("stratQuantity").value || 5),
          fixed_numbers: Array.from(state.stratFixed),
          excluded_numbers: Array.from(state.stratExcluded),
          pool_numbers: Array.from(state.stratPool),
          trevos_count: Number($("stratTrevosCount").value || 2),
        }),
      });
      state.generatedResult = data;
      renderStrategyResults(data);
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderStrategyResults(data) {
    const spec = state.currentModality;
    const area = $("strategyResultsArea");
    let wheelHtml = "";
    if (data.wheeling) {
      const w = data.wheeling;
      const covRows = (w.coverage_report || [])
        .map((c) => `<span class="badge badge-info">${escapeHtml(c.label)}: ${c.guarantee_pct}%</span>`)
        .join(" ");
      wheelHtml = `<div class="card" style="border-left:4px solid #3b82f6;">
        <div class="card-header">
          <div>
            <h4>Fechamento Matemático com ${w.pool_size} Dezenas</h4>
            <p class="hint">Pool: ${w.pool_used.map((n) => padNum(n, spec)).join(" ")}</p>
          </div>
          ${
            w.savings_brl > 0
              ? `<span class="badge badge-success">Economia de ${formatBRL(w.savings_brl)} (${w.savings_pct}%) vs aposta múltipla (${formatBRL(w.multi_bet_equivalent_cost)})</span>`
              : ""
          }
        </div>
        <div class="inline-actions">Garantia estimada se as ${spec.draw_count} sorteadas caírem no pool: ${covRows}</div>
      </div>`;
    }

    const rowsHtml = data.games
      .map((g, idx) => {
        const balls = g.numbers.map((n) => `<span class="ball ball-sm">${padNum(n, spec)}</span>`).join("");
        const trevos = (g.trevos || []).map((t) => `<span class="ball ball-sm ball-trevo">${t}</span>`).join("");
        return `<div class="game-row">
          <div>
            <div class="balls-row">${balls}${trevos}</div>
            <div class="hint" style="margin-top:6px;margin-bottom:0;">
              Jogo ${idx + 1} · Soma: <strong>${g.sum}</strong> · ${g.evens}P/${g.odds}I · Anti-Divisão: <strong>${g.anti_split_score}/100</strong> · ${formatBRL(g.cost)}
            </div>
          </div>
          <div class="inline-actions">
            <span class="grade-pill grade-${escapeHtml(g.grade)}">Nota ${g.score} (${escapeHtml(g.grade)})</span>
            <button type="button" class="btn btn-ghost btn-sm strat-backtest-btn" data-idx="${idx}">História Toda</button>
            <button type="button" class="btn btn-secondary btn-sm strat-save-btn" data-idx="${idx}">Salvar</button>
          </div>
        </div>`;
      })
      .join("");

    area.innerHTML = `${wheelHtml}
      <div class="card">
        <div class="card-header">
          <div>
            <h3>${escapeHtml(data.strategy.name)} — ${data.quantity} Jogos (${formatBRL(data.total_cost)})</h3>
            <p class="hint">${escapeHtml(data.strategy.description)}</p>
          </div>
          <div class="inline-actions">
            <button type="button" class="btn btn-secondary btn-sm" id="copyStratWhatsBtn">Copiar p/ WhatsApp</button>
            <button type="button" class="btn btn-ghost btn-sm" id="exportStratCsvBtn">Exportar CSV</button>
            <button type="button" class="btn btn-primary btn-sm" id="sendStratToCheckerBtn">Enviar p/ Conferidor</button>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:8px;">${rowsHtml}</div>
      </div>`;

    $("copyStratWhatsBtn").addEventListener("click", () => {
      const lines = data.games.map((g, i) => `Jogo ${i + 1}: ${g.numbers.map((n) => padNum(n, spec)).join(" - ")}`);
      navigator.clipboard?.writeText(`*${spec.name} (${data.strategy.short})*\n${lines.join("\n")}\nTotal: ${formatBRL(data.total_cost)}`);
      showToast("Jogos copiados para WhatsApp!");
    });

    $("exportStratCsvBtn").addEventListener("click", () => {
      const csv = ["Jogo;Dezenas;Nota;Soma;Custo"]
        .concat(data.games.map((g, i) => `${i + 1};${g.numbers.map((n) => padNum(n, spec)).join(" ")};${g.score};${g.sum};${g.cost}`))
        .join("\n");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${spec.id}-${data.strategy.id}.csv`;
      a.click();
    });

    $("sendStratToCheckerBtn").addEventListener("click", () => {
      $("bulkGamesInput").value = data.games
        .map((g) => {
          const base = g.numbers.map((n) => padNum(n, spec)).join(" ");
          return g.trevos && g.trevos.length ? `${base} + ${g.trevos.join(" ")}` : base;
        })
        .join("\n");
      switchTab("checker");
      showToast("Jogos enviados para o Conferidor!");
    });

    area.querySelectorAll(".strat-save-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const g = data.games[Number(btn.dataset.idx)];
        try {
          await api("/api/games", {
            method: "POST",
            body: JSON.stringify({ modality: spec.id, label: `${data.strategy.short} (Nota ${g.score})`, numbers: g.numbers, trevos: g.trevos || [] }),
          });
          showToast("Jogo salvo em Meus Jogos!");
          loadSavedGames();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    area.querySelectorAll(".strat-backtest-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = data.games[Number(btn.dataset.idx)];
        runBacktest(g.numbers, g.trevos || [], "all");
        switchTab("checker");
      });
    });
  }

  // --- TAB 3: ANALYTICS ---
  async function loadAnalytics() {
    const spec = state.currentModality;
    if (!spec) return;
    try {
      const data = await api(`/api/analytics/${encodeURIComponent(spec.id)}?window=${encodeURIComponent(state.analyticsWindow)}`);
      state.analytics = data;
      renderAnalytics();
    } catch (err) {
      $("analyticsMeta").textContent = err.message;
    }
  }

  function destroyChart(id) {
    if (state.charts[id]) {
      state.charts[id].destroy();
      delete state.charts[id];
    }
  }

  function renderAnalytics() {
    const spec = state.currentModality;
    const a = state.analytics;
    if (!a) return;

    const chiInfo = a.chi_square ? ` · Uniformidade (Qui-quadrado): ${a.chi_square.uniformity_score_pct}%` : "";
    $("analyticsMeta").textContent = `${spec.name} · Analisando ${Number(a.sample_size).toLocaleString("pt-BR")} concursos (#${a.oldest_contest || "?"} ao #${a.latest_contest || "?"})${chiInfo}`;

    // Cycle Card
    if (spec.draw_type === "set" && a.cycle) {
      const cy = a.cycle;
      const missingHtml = cy.missing_numbers.length
        ? cy.missing_numbers.map((n) => `<span class="ball ball-sm" style="background:#a855f7;">${padNum(n, spec)}</span>`).join("")
        : `<span class="badge badge-success">Ciclo fechado no último concurso!</span>`;
      $("cycleCard").innerHTML = `
        <div class="card-header">
          <h3>Ciclo das Dezenas (#${cy.current_cycle_num})</h3>
          <span class="badge badge-info">${cy.drawn_in_cycle}/${cy.pool_size} sorteadas (${cy.progress_pct}%)</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${cy.progress_pct}%;"></div></div>
        <p class="hint">
          Ciclo atual dura <strong>${cy.current_cycle_draws}</strong> concursos · Média histórica: <strong>${cy.avg_length || "—"}</strong> concursos (${cy.completed_cycles} ciclos fechados).
        </p>
        <div style="margin:10px 0 6px;font-size:0.82rem;font-weight:700;">Dezenas faltantes para fechar o ciclo (${cy.missing_numbers.length}):</div>
        <div class="balls-row">${missingHtml}</div>
        ${
          cy.missing_numbers.length > 0 && cy.missing_numbers.length <= spec.max_pick
            ? `<div class="actions-row"><button type="button" class="btn btn-secondary btn-sm" id="useCycleMissingBtn">Fixar Faltantes no Estrategista</button></div>`
            : ""
        }
      `;
      if ($("useCycleMissingBtn")) {
        $("useCycleMissingBtn").addEventListener("click", () => {
          state.stratFixed = new Set(cy.missing_numbers.slice(0, spec.min_pick));
          state.selectedStrategy = "ciclo_atraso";
          renderStrategyCards();
          renderStrategyVolante();
          switchTab("strategy");
          showToast("Dezenas faltantes do ciclo fixadas no Estrategista!");
        });
      }
    } else if (spec.draw_type === "columns" && a.columns) {
      $("cycleCard").innerHTML = `
        <h3>Melhores Dígitos por Coluna (1 a 7)</h3>
        <div class="table-wrap"><table>
          <thead><tr><th>Coluna</th><th>Mais Sorteado</th><th>Mais Atrasado</th></tr></thead>
          <tbody>
            ${a.columns.map((c) => `<tr><td>Coluna ${c.column}</td><td><span class="badge badge-success">${c.best_digit}</span></td><td><span class="badge badge-info">${c.most_delayed_digit}</span></td></tr>`).join("")}
          </tbody>
        </table></div>`;
    } else {
      $("cycleCard").innerHTML = `
        <h3>Finais Mais Sorteados (Loteria Federal)</h3>
        <div class="balls-row">${(a.top_final_dezenas || []).slice(0, 10).map((x) => `<span class="badge badge-gold">Final ${escapeHtml(x.dezena)} (${x.count}x)</span>`).join("")}</div>`;
    }

    // Heatmap Volante
    renderHeatmap();

    // Co-occurrence
    if (a.cooccurrence) {
      const pairs = (a.cooccurrence.top_pairs || [])
        .slice(0, 12)
        .map((p) => `<div class="badge badge-muted">${p.numbers.map((n) => padNum(n, spec)).join(" + ")} <strong>(${p.count}x)</strong></div>`)
        .join(" ");
      const trips = (a.cooccurrence.top_triplets || [])
        .slice(0, 8)
        .map((t) => `<div class="badge badge-info">${t.numbers.map((n) => padNum(n, spec)).join("-")} (${t.count}x)</div>`)
        .join(" ");
      $("cooccurrenceWrap").innerHTML = `
        <h3>Duplas &amp; Trincas de Maior Afinidade</h3>
        <p class="hint">Combinações que historicamente mais saíram juntas nos mesmos concursos.</p>
        <div style="font-size:0.8rem;font-weight:700;margin-bottom:6px;">Top Duplas</div>
        <div class="inline-actions" style="margin-bottom:12px;">${pairs || "—"}</div>
        <div style="font-size:0.8rem;font-weight:700;margin-bottom:6px;">Top Trincas</div>
        <div class="inline-actions">${trips || "—"}</div>
      `;
    } else {
      $("cooccurrenceWrap").innerHTML = `<h3>Resumo de Premiações</h3><p class="hint">Taxa de acumulação histórica: <strong>${a.jackpots ? a.jackpots.accumulation_rate_pct : 0}%</strong></p>`;
    }

    renderAnalyticsTable();
    renderAnalyticsCharts();
  }

  function renderHeatmap() {
    const spec = state.currentModality;
    const a = state.analytics;
    const grid = $("analyticsHeatmap");
    if (!a || !a.frequencies || spec.draw_type === "tickets") {
      grid.innerHTML = `<p class="hint">Mapa de calor não aplicável ao formato de bilhetes.</p>`;
      $("numberInspector").innerHTML = "";
      return;
    }

    const mode = state.heatmapMode;
    grid.innerHTML = a.frequencies
      .map((f) => {
        const cls = mode === "freq" ? `heat-${f.heat}` : f.delay_pressure >= 1.8 ? "heat-overdue" : f.delay_pressure >= 1.1 ? "heat-warm" : "heat-neutral";
        const sub = mode === "freq" ? `${f.count}x` : `${f.current_delay}d`;
        return `<button type="button" class="num-btn ${cls}" data-num="${f.number}">
          <span>${padNum(f.number, spec)}</span>
          <span class="heat-sub">${sub}</span>
        </button>`;
      })
      .join("");

    grid.querySelectorAll(".num-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.inspectedNumber = Number(btn.dataset.num);
        renderInspector();
      });
    });
    if (state.inspectedNumber === null && a.hottest && a.hottest.length) {
      state.inspectedNumber = a.hottest[0].number;
    }
    renderInspector();
  }

  function renderInspector() {
    const spec = state.currentModality;
    const a = state.analytics;
    const box = $("numberInspector");
    if (!a || state.inspectedNumber === null) {
      box.innerHTML = "";
      return;
    }
    const item = (a.frequencies || []).find((f) => f.number === state.inspectedNumber);
    if (!item) return;
    const partners = ((a.cooccurrence || {}).partners || {})[String(item.number)] || [];
    const pHtml = partners.map((p) => `<span class="badge badge-muted">${padNum(p.number, spec)} (${p.count}x)</span>`).join(" ");
    box.innerHTML = `
      <div><strong>Dezena ${padNum(item.number, spec)}</strong> · Saiu <strong>${item.count}x</strong> (${item.pct}%, esperado ${item.expected_count}) · Z-Score: <strong>${item.z_score}</strong></div>
      <div class="hint" style="margin:4px 0;">Atraso atual: <strong>${item.current_delay}</strong> · Médio: <strong>${item.avg_delay}</strong> · Máximo: <strong>${item.max_delay}</strong> · Pressão: <strong>${item.delay_pressure}x</strong></div>
      ${pHtml ? `<div class="inline-actions" style="margin-top:6px;"><span class="hint" style="margin:0;">Maiores parceiras:</span> ${pHtml}</div>` : ""}
    `;
  }

  function renderAnalyticsTable() {
    const spec = state.currentModality;
    const a = state.analytics;
    if (!a || !a.frequencies) return;
    const { key, dir } = state.tableSort;
    const rows = [...a.frequencies].sort((x, y) => {
      const vx = x[key] ?? 0;
      const vy = y[key] ?? 0;
      return dir === "asc" ? vx - vy : vy - vx;
    });
    $("analyticsTableWrap").innerHTML = `<table>
      <thead>
        <tr>
          <th class="sortable" data-sort="number">Dez</th>
          <th class="sortable" data-sort="count">Freq</th>
          <th class="sortable" data-sort="pct">%</th>
          <th class="sortable" data-sort="z_score">Z</th>
          <th class="sortable" data-sort="current_delay">Atraso</th>
          <th class="sortable" data-sort="avg_delay">Média</th>
          <th class="sortable" data-sort="delay_pressure">Pressão</th>
        </tr>
      </thead>
      <tbody>
        ${rows
          .map(
            (r) => `<tr>
              <td><strong>${padNum(r.number, spec)}</strong></td>
              <td>${r.count}</td>
              <td>${r.pct}%</td>
              <td>${r.z_score}</td>
              <td>${r.current_delay}</td>
              <td>${r.avg_delay}</td>
              <td><span class="badge ${r.delay_pressure >= 1.8 ? "badge-info" : "badge-muted"}">${r.delay_pressure}x</span></td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;

    $("analyticsTableWrap").querySelectorAll("th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.sort;
        if (state.tableSort.key === k) {
          state.tableSort.dir = state.tableSort.dir === "asc" ? "desc" : "asc";
        } else {
          state.tableSort = { key: k, dir: k === "number" ? "asc" : "desc" };
        }
        renderAnalyticsTable();
      });
    });
  }

  function renderAnalyticsCharts() {
    if (typeof window.Chart === "undefined") return;
    const spec = state.currentModality;
    const a = state.analytics;
    if (!a) return;

    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const textCol = isLight ? "#475569" : "#94a3b8";
    const gridCol = isLight ? "rgba(15,23,42,0.08)" : "rgba(148,163,184,0.1)";

    // 1. Frequency Chart
    destroyChart("chartFreq");
    const freqs = a.frequencies || [];
    if (freqs.length) {
      state.charts.chartFreq = new window.Chart($("chartFreq"), {
        type: "bar",
        data: {
          labels: freqs.map((f) => padNum(f.number, spec)),
          datasets: [
            {
              label: "Aparições",
              data: freqs.map((f) => f.count),
              backgroundColor: spec.color + "cc",
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textCol, maxRotation: 0 }, grid: { display: false } },
            y: { ticks: { color: textCol }, grid: { color: gridCol } },
          },
        },
      });
    }

    // 2. Sum Distribution Chart
    destroyChart("chartSum");
    const hist = ((a.patterns || {}).sum_stats || {}).histogram || [];
    if (hist.length) {
      state.charts.chartSum = new window.Chart($("chartSum"), {
        type: "bar",
        data: {
          labels: hist.map((h) => h.range),
          datasets: [
            {
              label: "% dos Concursos",
              data: hist.map((h) => h.pct),
              backgroundColor: "#3b82f6cc",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textCol }, grid: { display: false } },
            y: { ticks: { color: textCol }, grid: { color: gridCol } },
          },
        },
      });
    }

    // 3. Even/Odd Chart
    destroyChart("chartPatterns");
    const eo = ((a.patterns || {}).even_odd || []).slice(0, 7);
    if (eo.length) {
      state.charts.chartPatterns = new window.Chart($("chartPatterns"), {
        type: "bar",
        data: {
          labels: eo.map((x) => x.label),
          datasets: [
            {
              label: "% dos Concursos",
              data: eo.map((x) => x.pct),
              backgroundColor: "#10b981cc",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textCol }, grid: { display: false } },
            y: { ticks: { color: textCol }, grid: { color: gridCol } },
          },
        },
      });
    }

    // 4. Jackpot Evolution
    destroyChart("chartJackpot");
    const timeline = (a.jackpots || {}).recent_timeline || [];
    if (timeline.length) {
      state.charts.chartJackpot = new window.Chart($("chartJackpot"), {
        type: "line",
        data: {
          labels: timeline.map((t) => `#${t.contest}`),
          datasets: [
            {
              label: "Prêmio Estimado (R$)",
              data: timeline.map((t) => t.estimated_prize),
              borderColor: "#f59e0b",
              backgroundColor: "rgba(245, 158, 11, 0.16)",
              fill: true,
              tension: 0.3,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textCol }, grid: { display: false } },
            y: { ticks: { color: textCol }, grid: { color: gridCol } },
          },
        },
      });
    }
  }

  // --- TAB 4: CHECKER & ALL-TIME BACKTEST ---
  function renderCheckerVolante() {
    const spec = state.currentModality;
    const grid = $("checkerVolante");
    const ssWrap = $("checkerSuperSete");
    const fedWrap = $("checkerFederalWrap");
    const trevosWrap = $("checkerTrevosWrap");

    grid.classList.toggle("hidden", spec.draw_type !== "set");
    ssWrap.classList.toggle("hidden", spec.draw_type !== "columns");
    fedWrap.classList.toggle("hidden", spec.draw_type !== "tickets");
    trevosWrap.classList.toggle("hidden", spec.trevos_max === 0);
    $("manualTrevosWrap").classList.toggle("hidden", spec.trevos_max === 0);

    if (spec.draw_type === "set") {
      const items = [];
      for (let n = spec.min_num; n <= spec.max_num; n++) {
        const sel = state.checkerSelected.has(n) ? "selected" : "";
        items.push(`<button type="button" class="num-btn ${sel}" data-num="${n}">${padNum(n, spec)}</button>`);
      }
      grid.innerHTML = items.join("");
      grid.querySelectorAll(".num-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const n = Number(btn.dataset.num);
          if (state.checkerSelected.has(n)) state.checkerSelected.delete(n);
          else if (state.checkerSelected.size < spec.max_pick) state.checkerSelected.add(n);
          else {
            showToast(`Máximo de ${spec.max_pick} dezenas para ${spec.name}.`);
            return;
          }
          renderCheckerVolante();
        });
      });

      const count = state.checkerSelected.size;
      const cost = computeLocalBetCost(spec, count, state.checkerTrevos.size);
      $("checkerPickCount").textContent = `${count} (mín. ${spec.min_pick})`;
      $("checkerPickCost").textContent = cost > 0 ? formatBRL(cost) : "—";
      $("checkerVolanteHint").textContent = `Selecione de ${spec.min_pick} a ${spec.max_pick} dezenas (${spec.min_num} a ${spec.max_num}).`;
      updateLiveScore(count >= spec.min_pick ? Array.from(state.checkerSelected) : null);
    } else if (spec.draw_type === "columns") {
      ssWrap.innerHTML = Array.from({ length: 7 }, (_, cIdx) => {
        const btns = Array.from({ length: 10 }, (_, d) => {
          const sel = state.checkerSuperSete[cIdx] === d ? "selected" : "";
          return `<button type="button" class="ss-digit ${sel}" data-col="${cIdx}" data-d="${d}">${d}</button>`;
        }).join("");
        return `<div class="ss-col"><div class="ss-col-title">Col ${cIdx + 1}</div>${btns}</div>`;
      }).join("");
      ssWrap.querySelectorAll(".ss-digit").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.checkerSuperSete[Number(btn.dataset.col)] = Number(btn.dataset.d);
          renderCheckerVolante();
        });
      });
      $("checkerPickCount").textContent = "7 colunas";
      $("checkerPickCost").textContent = formatBRL(spec.base_price);
      $("checkerVolanteHint").textContent = "Escolha 1 dígito (0 a 9) em cada uma das 7 colunas.";
      $("checkerScoreLive").classList.add("hidden");
    } else {
      $("checkerPickCount").textContent = "1 bilhete";
      $("checkerPickCost").textContent = formatBRL(spec.base_price);
      $("checkerVolanteHint").textContent = "Digite o número do bilhete (até 6 dígitos).";
      $("checkerScoreLive").classList.add("hidden");
    }

    if (spec.trevos_max > 0) {
      const tGrid = $("checkerTrevos");
      tGrid.innerHTML = Array.from({ length: spec.trevos_max }, (_, idx) => idx + 1)
        .map((t) => `<button type="button" class="trevo-btn ${state.checkerTrevos.has(t) ? "selected" : ""}" data-t="${t}">${t}</button>`)
        .join("");
      tGrid.querySelectorAll(".trevo-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const t = Number(btn.dataset.t);
          if (state.checkerTrevos.has(t)) state.checkerTrevos.delete(t);
          else state.checkerTrevos.add(t);
          renderCheckerVolante();
        });
      });
    }
  }

  let _scoreTimer = null;
  function updateLiveScore(numbers) {
    const box = $("checkerScoreLive");
    if (!numbers) {
      box.classList.add("hidden");
      return;
    }
    clearTimeout(_scoreTimer);
    _scoreTimer = setTimeout(async () => {
      try {
        const sc = await api("/api/score", {
          method: "POST",
          body: JSON.stringify({ modality: state.currentModality.id, numbers }),
        });
        box.classList.remove("hidden");
        box.innerHTML = `
          <div class="card-header" style="margin-bottom:6px;">
            <strong>Raio-X Estatístico Instantâneo</strong>
            <span class="grade-pill grade-${escapeHtml(sc.grade)}">Nota ${sc.total_score}/100 (${escapeHtml(sc.grade)})</span>
          </div>
          <div class="inline-actions">
            ${sc.criteria.map((c) => `<span class="badge ${c.passed ? "badge-success" : "badge-muted"}">${escapeHtml(c.label)}: ${c.score}/${c.max_score}</span>`).join(" ")}
          </div>
          ${sc.recommendations && sc.recommendations.length ? `<div class="hint" style="margin-top:6px;margin-bottom:0;">Dica: ${escapeHtml(sc.recommendations[0])}</div>` : ""}
        `;
      } catch (_e) {}
    }, 180);
  }

  function getCheckerNumbers() {
    const spec = state.currentModality;
    if (spec.draw_type === "columns") return [...state.checkerSuperSete];
    if (spec.draw_type === "tickets") {
      const val = Number(($("checkerFederalInput").value || "").replace(/\D/g, "") || 0);
      return [val];
    }
    return Array.from(state.checkerSelected).sort((a, b) => a - b);
  }

  function parseLinesToGames(text) {
    return text
      .split(/\n+/)
      .map((l) => l.trim())
      .filter(Boolean)
      .map((line) => {
        const [mainPart, trevosPart] = line.split("+");
        const numbers = (mainPart.match(/\d+/g) || []).map(Number);
        const trevos = trevosPart ? (trevosPart.match(/\d+/g) || []).map(Number) : [];
        return { numbers, trevos };
      });
  }

  async function runBulkCheck() {
    const spec = state.currentModality;
    const games = parseLinesToGames($("bulkGamesInput").value);
    if (!games.length) {
      showToast("Informe ao menos um jogo para conferir.");
      return;
    }
    const source = document.querySelector('input[name="drawSource"]:checked').value;
    const payload = {
      modality: spec.id,
      contest_number: state.currentDraw ? state.currentDraw.numero : null,
      games,
    };
    if (source === "manual") {
      payload.manual_drawn = ($("manualDrawnInput").value.match(/\d+/g) || []).map(Number);
      payload.manual_trevos = ($("manualTrevosInput").value.match(/\d+/g) || []).map(Number);
    }
    try {
      const res = await api("/api/check", { method: "POST", body: JSON.stringify(payload) });
      renderCheckResults(res);
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderCheckResults(res) {
    const spec = state.currentModality;
    const drawnSet = new Set(res.draw.dezenas || []);
    const s = res.summary;
    const rows = res.results
      .map((r) => {
        const balls = r.numbers
          .map((n) => `<span class="ball ball-sm ${drawnSet.has(n) ? "ball-hit" : ""}">${padNum(n, spec)}</span>`)
          .join("");
        const tiers = (r.awarded_tiers || [])
          .map((t) => `<span class="badge badge-success">${escapeHtml(t.tier)}${t.multiplier > 1 ? ` ×${t.multiplier}` : ""} (${formatBRL(t.total_prize)})</span>`)
          .join(" ");
        const derived = (r.derived_matches || []).map((d) => `<span class="badge badge-info">${escapeHtml(d)}</span>`).join(" ");
        return `<div class="game-row ${r.is_winner ? "winner" : ""}">
          <div>
            <div class="balls-row">${balls}</div>
            <div class="hint" style="margin-top:6px;margin-bottom:0;">${escapeHtml(r.label)} · <strong>${r.hits} acerto(s)</strong></div>
          </div>
          <div class="inline-actions">${tiers || derived || `<span class="badge badge-muted">Sem premiação principal</span>`}</div>
        </div>`;
      })
      .join("");

    $("checkerResultsArea").innerHTML = `<div class="card">
      <div class="card-header">
        <h3>Resultado da Conferência (${s.winners_count}/${s.total_games} premiados)</h3>
        <span class="badge badge-gold">Prêmio estimado: ${formatBRL(s.total_estimated_prize)}</span>
      </div>
      <div style="display:flex;flex-direction:column;gap:8px;">${rows}</div>
    </div>`;
  }

  async function runBacktest(numbers, trevos, windowMode) {
    const spec = state.currentModality;
    try {
      const res = await api("/api/backtest", {
        method: "POST",
        body: JSON.stringify({ modality: spec.id, numbers, trevos, window: windowMode, count: 15 }),
      });
      const jackpotBadge = res.ever_hit_jackpot
        ? `<span class="badge badge-success">Já acertou o prêmio máximo no concurso #${res.ever_hit_jackpot.contest} (${escapeHtml(res.ever_hit_jackpot.date)})!</span>`
        : `<span class="badge badge-muted">Nunca acertou o prêmio máximo em ${res.contests_checked} concursos</span>`;
      const breakdown = Object.entries(res.hits_breakdown || {})
        .slice(0, 8)
        .map(([h, cnt]) => `<span class="badge badge-muted">${h} acertos: ${cnt}x</span>`)
        .join(" ");
      const rows = (res.history || [])
        .map(
          (h) => `<tr>
            <td>#${h.contest}</td>
            <td>${escapeHtml(h.date)}</td>
            <td><strong>${h.hits} acertos</strong></td>
            <td>${(h.awarded_tiers || []).map((t) => escapeHtml(t.tier)).join(", ")}</td>
            <td><strong>${formatBRL(h.estimated_prize)}</strong></td>
          </tr>`
        )
        .join("");

      $("checkerResultsArea").innerHTML = `<div class="card">
        <div class="card-header">
          <div>
            <h3>Backtest em ${Number(res.contests_checked).toLocaleString("pt-BR")} Concursos</h3>
            <p class="hint">Premiou em <strong>${res.wins}</strong> concursos · Melhor marca: <strong>${res.best_hits} acertos</strong> · Prêmio acumulado: <strong>${formatBRL(res.total_estimated_prize)}</strong></p>
          </div>
          ${jackpotBadge}
        </div>
        <div class="inline-actions" style="margin-bottom:12px;">${breakdown}</div>
        ${
          rows
            ? `<div class="table-wrap"><table><thead><tr><th>Concurso</th><th>Data</th><th>Acertos</th><th>Faixas</th><th>Prêmio</th></tr></thead><tbody>${rows}</tbody></table></div>`
            : `<p class="hint">Nenhuma premiação encontrada na janela analisada.</p>`
        }
      </div>`;
    } catch (err) {
      showToast(err.message);
    }
  }

  // --- TAB 5: SIMULATOR & BOLAO ---
  function renderSimulatorControls() {
    const spec = state.currentModality;
    $("simTrevosWrap").classList.toggle("hidden", spec.trevos_max === 0);
    const sel = $("probPickSelect");
    const opts = [];
    if (spec.draw_type === "set") {
      for (let p = spec.min_pick; p <= spec.max_pick; p++) opts.push(`<option value="${p}">${p} dezenas</option>`);
    } else if (spec.draw_type === "columns") {
      for (let p = 7; p <= 21; p++) opts.push(`<option value="${p}">${p} marcações</option>`);
    } else {
      opts.push(`<option value="1">1 bilhete</option>`);
    }
    sel.innerHTML = opts.join("");
  }

  async function loadProbabilities(pickCount) {
    const spec = state.currentModality;
    try {
      const data = await api(`/api/probabilities/${encodeURIComponent(spec.id)}?pick=${pickCount}`);
      $("probBetCost").textContent = formatBRL(data.cost);
      $("probTableWrap").innerHTML = `<table>
        <thead><tr><th>Faixa</th><th>Probabilidade</th></tr></thead>
        <tbody>
          ${data.probabilities.map((r) => `<tr><td>${escapeHtml(r.label)}</td><td><strong>${formatOdds(r.odds)}</strong></td></tr>`).join("")}
        </tbody>
      </table>`;
    } catch (_e) {}
  }

  function updateBolaoSummary() {
    const total = Math.max(1, Number($("bolaoTotalValue").value || 0));
    const shares = Math.max(2, Number($("bolaoShares").value || 2));
    const fee = Math.max(0, Math.min(35, Number($("bolaoFee").value || 0)));
    const prize = Math.max(0, Number($("bolaoPrizeExample").value || 0));
    const totalWithFee = total * (1 + fee / 100);
    const perShare = totalWithFee / shares;
    const prizePerShare = prize / shares;
    $("bolaoSummary").innerHTML = `
      <div>Total do bolão: <strong>${formatBRL(totalWithFee)}</strong> · Valor por cota (${shares}x): <strong>${formatBRL(perShare)}</strong></div>
      <div class="hint" style="margin:4px 0 0;">Se o bolão ganhar ${formatBRL(prize)}, cada cota recebe <strong>${formatBRL(prizePerShare)}</strong>.</div>
    `;
  }

  function compareBudget() {
    const spec = state.currentModality;
    const budget = Math.max(spec.base_price, Number($("budgetAmountInput").value || 0));
    const simpleCount = Math.floor(budget / spec.base_price);
    let bestMulti = null;
    if (spec.draw_type === "set") {
      for (let p = spec.min_pick + 1; p <= spec.max_pick; p++) {
        const c = computeLocalBetCost(spec, p, 2);
        if (c <= budget) bestMulti = { pick: p, cost: c, combos: comb(p, spec.min_pick) };
      }
    }
    $("budgetCompareOutput").innerHTML = `<div class="inspector-box">
      <div>Com <strong>${formatBRL(budget)}</strong> na ${escapeHtml(spec.name)}:</div>
      <ul style="margin:6px 0 0 18px;padding:0;">
        <li><strong>${simpleCount} apostas simples</strong> (ou fechamento otimizado de ${simpleCount} jogos) = ${simpleCount} combinações distintas (${formatBRL(simpleCount * spec.base_price)}).</li>
        ${
          bestMulti
            ? `<li>Ou <strong>1 aposta múltipla de ${bestMulti.pick} dezenas</strong> = ${bestMulti.combos} combinações concentradas (${formatBRL(bestMulti.cost)}).</li>`
            : `<li>Orçamento abaixo do valor de uma aposta múltipla — use apostas simples ou bolão!</li>`
        }
      </ul>
    </div>`;
  }

  // --- TAB 6: HISTORY & SAVED GAMES ---
  async function loadHistory(offset = 0) {
    const spec = state.currentModality;
    if (!spec) return;
    state.historyOffset = Math.max(0, offset);
    try {
      const qs = new URLSearchParams({
        limit: "20",
        offset: String(state.historyOffset),
      });
      if (state.historySearch) qs.set("search", state.historySearch);
      const data = await api(`/api/history/${encodeURIComponent(spec.id)}?${qs.toString()}`);

      $("historyTableWrap").innerHTML = data.draws.length
        ? `<table>
            <thead><tr><th>Concurso</th><th>Data</th><th>Dezenas</th><th>Status</th><th></th></tr></thead>
            <tbody>
              ${data.draws
                .map(
                  (d) => `<tr>
                    <td><strong>#${d.numero}</strong></td>
                    <td>${escapeHtml(d.dataApuracao)}</td>
                    <td>${d.dezenas.map((n) => padNum(n, spec)).join(" ")}</td>
                    <td><span class="badge ${d.acumulado ? "badge-gold" : "badge-success"}">${d.acumulado ? "Acumulou" : `${d.winners_main || 0} ganh.`}</span></td>
                    <td><button type="button" class="btn btn-ghost btn-sm hist-load-btn" data-c="${d.numero}">Ver</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>`
        : `<p class="hint">Nenhum concurso encontrado.</p>`;

      $("historyTableWrap").querySelectorAll(".hist-load-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          loadOfficialDraw(Number(btn.dataset.c));
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      });

      const page = Math.floor(state.historyOffset / 20) + 1;
      const totalPages = Math.max(1, Math.ceil(data.total / 20));
      $("historyPagination").innerHTML = `
        <button type="button" class="btn btn-ghost btn-sm" id="histPrevBtn" ${state.historyOffset === 0 ? "disabled" : ""}>◀ Anterior</button>
        <span class="hint" style="margin:0;">Página ${page} de ${totalPages} (${data.total} concursos)</span>
        <button type="button" class="btn btn-ghost btn-sm" id="histNextBtn" ${state.historyOffset + 20 >= data.total ? "disabled" : ""}>Próxima ▶</button>
      `;
      $("histPrevBtn")?.addEventListener("click", () => loadHistory(state.historyOffset - 20));
      $("histNextBtn")?.addEventListener("click", () => loadHistory(state.historyOffset + 20));
    } catch (err) {
      $("historyTableWrap").innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
    }
  }

  async function loadSavedGames() {
    const spec = state.currentModality;
    if (!spec) return;
    try {
      const data = await api(`/api/games?modality=${encodeURIComponent(spec.id)}`);
      state.savedGames = data.games || [];
      const wrap = $("savedGamesList");
      if (!state.savedGames.length) {
        wrap.innerHTML = `<p class="hint">Nenhum jogo salvo ainda para ${escapeHtml(spec.name)}.</p>`;
        return;
      }
      wrap.innerHTML = state.savedGames
        .map(
          (g) => `<div class="game-row" style="margin-bottom:8px;">
            <div>
              <div class="balls-row">${g.numbers.map((n) => `<span class="ball ball-sm">${padNum(n, spec)}</span>`).join("")}</div>
              <div class="hint" style="margin-top:4px;margin-bottom:0;">${escapeHtml(g.label || "Jogo Salvo")}</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm del-saved-btn" data-id="${g.id}">Excluir</button>
          </div>`
        )
        .join("");

      wrap.querySelectorAll(".del-saved-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await api(`/api/games/${btn.dataset.id}`, { method: "DELETE" });
          loadSavedGames();
        });
      });
    } catch (_e) {}
  }

  // --- Editorial SEO & FAQ ---
  function renderEditorial() {
    const spec = state.currentModality;
    if (!spec) return;
    $("editorialSection").innerHTML = `
      <h3>Guia Completo da ${escapeHtml(spec.name)} — Regras, Estatísticas e Estratégia</h3>
      <p class="hint">${escapeHtml(spec.seo_description)} Os sorteios ocorrem em <strong>${escapeHtml(spec.draw_days)}</strong> e a aposta mínima custa <strong>${formatBRL(spec.base_price)}</strong>.</p>
      <details class="faq-item" open>
        <summary>Como funciona o banco de dados histórico da ${escapeHtml(spec.name)}?</summary>
        <p>O portal loterias.cartao.in mantém todos os concursos oficiais da Caixa sincronizados localmente desde o primeiro sorteio, permitindo análise instantânea de frequência, ciclo das dezenas, atrasos, duplas e backtest completo.</p>
      </details>
      <details class="faq-item">
        <summary>Existe alguma fórmula garantida para ganhar na ${escapeHtml(spec.name)}?</summary>
        <p>Não. Cada sorteio é estatisticamente independente. O que realmente otimiza suas apostas são: (1) usar fechamentos combinatórios para cobrir mais dezenas com menor custo, (2) organizar bolões com cotas transparentes e (3) evitar combinações populares (como datas 01–31 e sequências) para não dividir um eventual prêmio.</p>
      </details>
    `;
  }

  // --- Wire Events & Init ---
  function wireEvents() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("syncTriggerBtn").addEventListener("click", async () => {
      try {
        await api("/api/sync/trigger", { method: "POST" });
        showToast("Sincronização completa iniciada em segundo plano!");
        setTimeout(() => refreshDashboard(true), 4000);
      } catch (err) {
        showToast(err.message);
      }
    });

    $("refreshRadarBtn").addEventListener("click", () => refreshDashboard(true));

    $("prevContestBtn").addEventListener("click", () => {
      if (state.currentDraw && state.currentDraw.numero > 1) {
        loadOfficialDraw(state.currentDraw.numero - 1);
      }
    });
    $("loadContestBtn").addEventListener("click", () => {
      const val = Number($("contestInput").value);
      if (val >= 1) loadOfficialDraw(val);
    });
    $("latestContestBtn").addEventListener("click", () => loadOfficialDraw(null));

    // Strategy events
    $("stratModePills").querySelectorAll(".mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.stratMode = btn.dataset.genMode;
        updateStratModeUI();
      });
    });
    $("stratPickCount").addEventListener("change", updateStratCostPreview);
    $("stratQuantity").addEventListener("input", updateStratCostPreview);
    $("stratTrevosCount").addEventListener("change", updateStratCostPreview);
    $("runOptimizeBtn").addEventListener("click", runOptimize);
    $("resetStratVolanteBtn").addEventListener("click", () => {
      state.stratFixed.clear();
      state.stratExcluded.clear();
      state.stratPool.clear();
      renderStrategyVolante();
    });

    // Analytics events
    $("windowPills").querySelectorAll(".mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.analyticsWindow = btn.dataset.window;
        $("windowPills").querySelectorAll(".mode-pill").forEach((p) => p.classList.toggle("active", p === btn));
        loadAnalytics();
      });
    });
    $("heatmapModePills").querySelectorAll(".mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.heatmapMode = btn.dataset.hmode;
        $("heatmapModePills").querySelectorAll(".mode-pill").forEach((p) => p.classList.toggle("active", p === btn));
        renderHeatmap();
      });
    });

    // Checker events
    $("checkerSurpriseBtn").addEventListener("click", () => {
      const spec = state.currentModality;
      if (spec.draw_type === "columns") {
        state.checkerSuperSete = Array.from({ length: 7 }, () => Math.floor(Math.random() * 10));
      } else if (spec.draw_type === "tickets") {
        $("checkerFederalInput").value = String(Math.floor(Math.random() * 100000)).padStart(6, "0");
      } else {
        const pool = [];
        for (let n = spec.min_num; n <= spec.max_num; n++) pool.push(n);
        state.checkerSelected.clear();
        while (state.checkerSelected.size < spec.min_pick) {
          state.checkerSelected.add(pool[Math.floor(Math.random() * pool.length)]);
        }
      }
      renderCheckerVolante();
    });

    $("checkerClearBtn").addEventListener("click", () => {
      state.checkerSelected.clear();
      renderCheckerVolante();
    });

    $("addVolanteGameBtn").addEventListener("click", () => {
      const spec = state.currentModality;
      const nums = getCheckerNumbers();
      if (spec.draw_type === "set" && nums.length < spec.min_pick) {
        showToast(`Selecione ao menos ${spec.min_pick} dezenas.`);
        return;
      }
      const line = nums.map((n) => padNum(n, spec)).join(" ");
      const finalLine = spec.trevos_max > 0 ? `${line} + ${Array.from(state.checkerTrevos).join(" ")}` : line;
      const cur = $("bulkGamesInput").value.trim();
      $("bulkGamesInput").value = cur ? `${cur}\n${finalLine}` : finalLine;
      showToast("Jogo adicionado à lista de conferência!");
    });

    $("saveVolanteGameBtn").addEventListener("click", async () => {
      const spec = state.currentModality;
      const nums = getCheckerNumbers();
      try {
        await api("/api/games", {
          method: "POST",
          body: JSON.stringify({ modality: spec.id, label: `Volante ${spec.name}`, numbers: nums, trevos: Array.from(state.checkerTrevos) }),
        });
        showToast("Jogo salvo!");
        loadSavedGames();
      } catch (err) {
        showToast(err.message);
      }
    });

    $("backtestAllBtn").addEventListener("click", () => runBacktest(getCheckerNumbers(), Array.from(state.checkerTrevos), "all"));
    $("backtest15Btn").addEventListener("click", () => runBacktest(getCheckerNumbers(), Array.from(state.checkerTrevos), "15"));

    document.querySelectorAll('input[name="drawSource"]').forEach((r) => {
      r.addEventListener("change", () => {
        $("manualDrawBox").classList.toggle("hidden", r.value !== "manual" || !r.checked);
      });
    });

    $("runCheckBtn").addEventListener("click", runBulkCheck);
    $("clearBulkBtn").addEventListener("click", () => {
      $("bulkGamesInput").value = "";
      $("checkerResultsArea").innerHTML = "";
    });
    $("loadSavedToCheckerBtn").addEventListener("click", () => {
      if (!state.savedGames.length) {
        showToast("Nenhum jogo salvo nesta modalidade.");
        return;
      }
      const spec = state.currentModality;
      $("bulkGamesInput").value = state.savedGames.map((g) => {
        const base = g.numbers.map((n) => padNum(n, spec)).join(" ");
        return g.trevos && g.trevos.length ? `${base} + ${g.trevos.join(" ")}` : base;
      }).join("\n");
      showToast("Meus Jogos carregados no conferidor!");
    });

    // Simulator & Bolao events
    $("simSurpriseBtn").addEventListener("click", () => {
      const spec = state.currentModality;
      if (spec.draw_type === "columns") {
        $("simNumbersInput").value = Array.from({ length: 7 }, () => Math.floor(Math.random() * 10)).join(" ");
      } else if (spec.draw_type === "tickets") {
        $("simNumbersInput").value = String(Math.floor(Math.random() * 100000)).padStart(6, "0");
      } else {
        const picked = new Set();
        const span = spec.max_num - spec.min_num + 1;
        while (picked.size < spec.min_pick) picked.add(spec.min_num + Math.floor(Math.random() * span));
        $("simNumbersInput").value = Array.from(picked).sort((a, b) => a - b).map((n) => padNum(n, spec)).join(" ");
      }
    });

    $("runSimBtn").addEventListener("click", async () => {
      const spec = state.currentModality;
      const nums = ($("simNumbersInput").value.match(/\d+/g) || []).map(Number);
      const trevos = ($("simTrevosInput").value.match(/\d+/g) || []).map(Number);
      try {
        const sim = await api("/api/simulate", {
          method: "POST",
          body: JSON.stringify({ modality: spec.id, numbers: nums, trevos, iterations: Number($("simIterations").value || 2000) }),
        });
        $("simOutput").innerHTML = `
          <div><strong>${sim.iterations.toLocaleString("pt-BR")} sorteios simulados</strong> · Gasto total simulado: <strong>${formatBRL(sim.total_spent)}</strong></div>
          <div style="margin-top:6px;">Sorteios premiados: <strong>${sim.winning_draws}</strong> (${sim.win_rate_pct}%) · Melhor marca: <strong>${sim.best_hits} acertos</strong></div>
        `;
      } catch (err) {
        showToast(err.message);
      }
    });

    $("probPickSelect").addEventListener("change", () => loadProbabilities(Number($("probPickSelect").value)));
    $("budgetCompareBtn").addEventListener("click", compareBudget);
    ["bolaoTotalValue", "bolaoShares", "bolaoFee", "bolaoPrizeExample"].forEach((id) => {
      $(id).addEventListener("input", updateBolaoSummary);
    });
    $("copyBolaoBtn").addEventListener("click", () => {
      navigator.clipboard?.writeText($("bolaoSummary").innerText);
      showToast("Resumo do bolão copiado!");
    });

    // History events
    $("historySearchBtn").addEventListener("click", () => {
      state.historySearch = $("historySearchInput").value.trim();
      loadHistory(0);
    });
    $("historyClearBtn").addEventListener("click", () => {
      $("historySearchInput").value = "";
      state.historySearch = "";
      loadHistory(0);
    });
    $("checkAllSavedBtn").addEventListener("click", () => {
      if (!state.savedGames.length) return showToast("Nenhum jogo salvo.");
      const spec = state.currentModality;
      $("bulkGamesInput").value = state.savedGames.map((g) => {
        const base = g.numbers.map((n) => padNum(n, spec)).join(" ");
        return g.trevos && g.trevos.length ? `${base} + ${g.trevos.join(" ")}` : base;
      }).join("\n");
      switchTab("checker");
      runBulkCheck();
    });
  }

  async function init() {
    initTheme();
    initAdSense();
    wireEvents();
    await refreshDashboard(false);
    const initial = CFG.initialModality && state.modalities.some((m) => m.id === CFG.initialModality)
      ? CFG.initialModality
      : (state.modalities[0] ? state.modalities[0].id : "megasena");
    await selectModality(initial, Boolean(CFG.initialModality));
    if (CFG.initialModality) switchTab("analytics");
  }

  init();
})();
