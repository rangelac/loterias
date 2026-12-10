(() => {
  const state = {
    modalities: [],
    currentModality: null,
    currentDraw: null,
    checkerSelected: new Set(),
    checkerTrevos: new Set([1, 2]),
    genMode: "fixed",
    genFixed: new Set(),
    genExcluded: new Set(),
    genPool: new Set(),
    generatedGames: [],
    savedGames: [],
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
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

  function padNum(n) {
    return String(n).padStart(2, "0");
  }

  function showToast(msg) {
    const toast = $("toast");
    toast.textContent = msg;
    toast.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove("show"), 2800);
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
    if (spec.id === "lotomania" || spec.id === "timemania") return spec.base_price;
    if (pickCount < spec.min_pick || pickCount > spec.max_pick) return 0;
    let combos = comb(pickCount, spec.min_pick);
    if (spec.trevos_max > 0) {
      const t = Math.max(spec.trevos_pick, Math.min(spec.trevos_max, trevosCount));
      combos *= comb(t, spec.trevos_pick);
    }
    return combos * spec.base_price;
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

  async function selectModality(modId) {
    const spec = state.modalities.find((m) => m.id === modId);
    if (!spec) return;
    state.currentModality = spec;
    document.documentElement.style.setProperty("--accent", spec.color);

    state.checkerSelected.clear();
    state.checkerTrevos = new Set(spec.trevos_max > 0 ? [1, 2] : []);
    state.genFixed.clear();
    state.genExcluded.clear();
    state.genPool.clear();
    state.generatedGames = [];
    $("checkerResultsArea").innerHTML = "";
    $("generatorResultsArea").innerHTML = "";
    $("simOutput").innerHTML = "";

    renderModalityBar();
    renderCheckerVolante();
    renderGeneratorControls();
    renderGeneratorVolante();
    renderSimulatorControls();
    updateBolaoSummary();

    await Promise.all([
      loadOfficialDraw(null),
      loadProbabilities(spec.min_pick),
      loadStatsAndSaved(),
    ]);
  }

  async function loadOfficialDraw(contestNum) {
    const spec = state.currentModality;
    if (!spec) return;
    $("resultMeta").textContent = "Consultando resultado oficial na Caixa...";
    $("drawnArea").innerHTML = "";
    try {
      const qs = contestNum ? `?contest=${contestNum}` : "";
      const draw = await api(`/api/results/${encodeURIComponent(spec.id)}${qs}`);
      state.currentDraw = draw;
      renderResultBanner(draw);
    } catch (err) {
      $("resultMeta").textContent = "Não foi possível carregar o concurso oficial agora.";
      $("resultTitle").textContent = spec.name;
      $("drawnArea").innerHTML = `<p class="hint">${escapeHtml(err.message)} — Você ainda pode usar o modo manual no Conferidor.</p>`;
      $("resultBottom").innerHTML = "";
    }
  }

  function renderResultBanner(draw) {
    const spec = state.currentModality;
    $("resultMeta").textContent = `${spec.name} · Concurso ${draw.numero} · ${draw.dataApuracao || ""}`;
    $("resultTitle").textContent = draw.acumulado
      ? `Acumulou! Prêmio estimado: ${formatBRL(draw.valorEstimadoProximoConcurso)}`
      : `Concurso ${draw.numero} apurado`;
    $("officialContestBadge").textContent = `#${draw.numero}`;
    $("contestInput").value = draw.numero || "";

    let html = `<div class="balls-row">${draw.dezenas
      .map((n) => `<span class="ball">${padNum(n)}</span>`)
      .join("")}`;

    if (draw.trevos && draw.trevos.length) {
      html += `<span class="badge badge-gold" style="margin-left:6px;">Trevos</span>`;
      html += draw.trevos.map((t) => `<span class="ball ball-trevo">${t}</span>`).join("");
    }
    html += `</div>`;

    if (draw.dezenas_segundo_sorteio && draw.dezenas_segundo_sorteio.length) {
      html += `<div class="balls-row"><span class="badge badge-muted">2º Sorteio</span>${draw.dezenas_segundo_sorteio
        .map((n) => `<span class="ball ball-sm">${padNum(n)}</span>`)
        .join("")}</div>`;
    }

    if (draw.extra_valor) {
      html += `<div><span class="badge badge-gold">${escapeHtml(spec.extra_label || "Extra")}: ${escapeHtml(draw.extra_valor)}</span></div>`;
    }
    $("drawnArea").innerHTML = html;

    const rateioBadges = (draw.listaRateioPremio || [])
      .slice(0, 4)
      .map((r) => {
        const winners = r.numeroDeGanhadores > 0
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

  function renderCheckerVolante() {
    const spec = state.currentModality;
    const grid = $("checkerVolante");
    const items = [];
    for (let n = spec.min_num; n <= spec.max_num; n++) {
      const sel = state.checkerSelected.has(n) ? "selected" : "";
      items.push(`<button type="button" class="num-btn ${sel}" data-num="${n}">${padNum(n)}</button>`);
    }
    grid.innerHTML = items.join("");
    grid.querySelectorAll(".num-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const n = Number(btn.dataset.num);
        if (state.checkerSelected.has(n)) {
          state.checkerSelected.delete(n);
        } else if (state.checkerSelected.size < spec.max_pick) {
          state.checkerSelected.add(n);
        } else {
          showToast(`Máximo de ${spec.max_pick} dezenas para ${spec.name}.`);
          return;
        }
        renderCheckerVolante();
      });
    });

    const trevosWrap = $("checkerTrevosWrap");
    if (spec.trevos_max > 0) {
      trevosWrap.classList.remove("hidden");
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
    } else {
      trevosWrap.classList.add("hidden");
    }

    const count = state.checkerSelected.size;
    const cost = computeLocalBetCost(spec, count, state.checkerTrevos.size);
    $("checkerPickCount").textContent = `${count} (mín. ${spec.min_pick})`;
    $("checkerPickCost").textContent = cost > 0 ? formatBRL(cost) : "—";
    $("checkerVolanteHint").textContent = `Selecione de ${spec.min_pick} a ${spec.max_pick} dezenas (${spec.min_num} a ${spec.max_num}).`;
  }

  function parseLinesToGames(text) {
    const lines = text
      .split(/\n+/)
      .map((l) => l.trim())
      .filter(Boolean);
    return lines.map((line) => {
      const [mainPart, trevosPart] = line.split("+");
      const numbers = (mainPart.match(/\d+/g) || []).map(Number);
      const trevos = trevosPart ? (trevosPart.match(/\d+/g) || []).map(Number) : [];
      return { numbers, trevos };
    });
  }

  async function runCheck() {
    const spec = state.currentModality;
    let games = parseLinesToGames($("bulkGamesInput").value);
    if (games.length === 0 && state.checkerSelected.size >= spec.min_pick) {
      games = [
        {
          numbers: Array.from(state.checkerSelected).sort((a, b) => a - b),
          trevos: Array.from(state.checkerTrevos).sort((a, b) => a - b),
        },
      ];
    }
    if (games.length === 0) {
      showToast("Selecione um jogo no volante ou cole seus jogos na lista.");
      return;
    }

    const source = document.querySelector('input[name="drawSource"]:checked').value;
    const payload = {
      modality: spec.id,
      contest_number: state.currentDraw ? state.currentDraw.numero : null,
      games,
    };

    if (source === "manual") {
      const drawn = ($("manualDrawnInput").value.match(/\d+/g) || []).map(Number);
      const trevos = ($("manualTrevosInput").value.match(/\d+/g) || []).map(Number);
      payload.manual_drawn = drawn;
      payload.manual_trevos = trevos;
      payload.contest_number = null;
    }

    try {
      const data = await api("/api/check", { method: "POST", body: JSON.stringify(payload) });
      renderCheckResults(data);
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderCheckResults(data) {
    const area = $("checkerResultsArea");
    const s = data.summary;
    const drawTitle = data.draw.numero ? `Concurso #${data.draw.numero}` : "Sorteio Manual";

    let html = `
      <div class="summary-bar">
        <div class="stat-card">
          <div class="stat-label">Concurso conferido</div>
          <div class="stat-value">${escapeHtml(drawTitle)}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Jogos conferidos</div>
          <div class="stat-value">${s.total_games}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Jogos premiados</div>
          <div class="stat-value" style="color:${s.winners_count > 0 ? "#34d399" : "inherit"}">${s.winners_count}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Prêmio estimado</div>
          <div class="stat-value" style="color:var(--gold)">${formatBRL(s.total_estimated_prize)}</div>
        </div>
      </div>
    `;

    html += data.results
      .map((r) => {
        const matchedSet = new Set(r.matched);
        const balls = r.numbers
          .map((n) => `<span class="ball ball-sm ${matchedSet.has(n) ? "ball-hit" : "ball-dim"}">${padNum(n)}</span>`)
          .join("");
        const tierBadges = r.awarded_tiers.length
          ? r.awarded_tiers
              .map(
                (t) =>
                  `<span class="badge badge-green">${escapeHtml(t.tier)}${t.multiplier > 1 ? ` (x${t.multiplier})` : ""} · ${formatBRL(t.total_prize)}</span>`
              )
              .join(" ")
          : `<span class="badge badge-muted">${r.hits} acerto(s)</span>`;

        const secondInfo = r.second_draw
          ? `<span class="badge ${r.second_draw.is_winner ? "badge-green" : "badge-muted"}">2º Sorteio: ${r.second_draw.hits} acertos</span>`
          : "";

        return `
          <div class="game-row ${r.is_winner ? "winner" : ""}">
            <div>
              <div style="font-weight:700;font-size:13px;margin-bottom:6px;">${escapeHtml(r.label)}</div>
              <div class="balls-row">${balls}</div>
            </div>
            <div class="inline-actions">${tierBadges} ${secondInfo}</div>
          </div>
        `;
      })
      .join("");

    area.innerHTML = html;
  }

  async function runBacktestVolante() {
    const spec = state.currentModality;
    const nums = Array.from(state.checkerSelected).sort((a, b) => a - b);
    if (nums.length < spec.min_pick) {
      showToast(`Selecione pelo menos ${spec.min_pick} dezenas no volante.`);
      return;
    }
    try {
      const data = await api("/api/backtest", {
        method: "POST",
        body: JSON.stringify({
          modality: spec.id,
          numbers: nums,
          trevos: Array.from(state.checkerTrevos),
          count: 15,
        }),
      });
      const area = $("checkerResultsArea");
      area.innerHTML = `
        <div class="card">
          <h3>Histórico nos últimos ${data.contests_checked} concursos (${escapeHtml(spec.name)})</h3>
          <p class="hint">Vitórias: <strong>${data.wins}</strong> · Melhor marca: <strong>${data.best_hits} acertos</strong> · Prêmio acumulado: <strong>${formatBRL(data.total_estimated_prize)}</strong></p>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Concurso</th><th>Data</th><th>Acertos</th><th>Dezenas acertadas</th><th>Status</th></tr></thead>
              <tbody>
                ${data.history
                  .map(
                    (h) => `<tr>
                      <td>#${h.contest}</td>
                      <td>${escapeHtml(h.date)}</td>
                      <td><strong>${h.hits}</strong></td>
                      <td>${h.matched.map(padNum).join(", ") || "—"}</td>
                      <td>${h.is_winner ? `<span class="badge badge-green">Premiado (${formatBRL(h.estimated_prize)})</span>` : `<span class="badge badge-muted">Sem prêmio</span>`}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderGeneratorControls() {
    const spec = state.currentModality;
    const sel = $("genPickCount");
    const opts = [];
    for (let k = spec.min_pick; k <= spec.max_pick; k++) {
      opts.push(`<option value="${k}">${k} dezenas</option>`);
    }
    sel.innerHTML = opts.join("");
    $("genTrevosWrap").classList.toggle("hidden", spec.trevos_max === 0);
    updateGenCostPreview();
  }

  function updateGenCostPreview() {
    const spec = state.currentModality;
    const pick = Number($("genPickCount").value || spec.min_pick);
    const qty = Math.max(1, Number($("genQuantity").value || 1));
    const tCount = Number($("genTrevosCount").value || 2);
    const total = computeLocalBetCost(spec, pick, tCount) * qty;
    $("genCostPreview").textContent = `Estimativa total (${qty} jogo(s)): ${formatBRL(total)}`;
  }

  function renderGeneratorVolante() {
    const spec = state.currentModality;
    const grid = $("genVolante");
    const items = [];
    for (let n = spec.min_num; n <= spec.max_num; n++) {
      let cls = "";
      if (state.genFixed.has(n)) cls = "gen-fixed";
      else if (state.genExcluded.has(n)) cls = "gen-excluded";
      else if (state.genPool.has(n)) cls = "gen-pool";
      items.push(`<button type="button" class="num-btn ${cls}" data-num="${n}">${padNum(n)}</button>`);
    }
    grid.innerHTML = items.join("");
    grid.querySelectorAll(".num-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const n = Number(btn.dataset.num);
        if (state.genMode === "fixed") {
          state.genExcluded.delete(n);
          if (state.genFixed.has(n)) state.genFixed.delete(n);
          else {
            state.genFixed.add(n);
            state.genPool.add(n);
          }
        } else if (state.genMode === "excluded") {
          state.genFixed.delete(n);
          state.genPool.delete(n);
          if (state.genExcluded.has(n)) state.genExcluded.delete(n);
          else state.genExcluded.add(n);
        } else {
          state.genExcluded.delete(n);
          if (state.genPool.has(n)) state.genPool.delete(n);
          else state.genPool.add(n);
        }
        renderGeneratorVolante();
      });
    });
    $("fixedCount").textContent = state.genFixed.size;
    $("excludedCount").textContent = state.genExcluded.size;
    $("poolCount").textContent = state.genPool.size;
  }

  async function runGenerate() {
    const spec = state.currentModality;
    const payload = {
      modality: spec.id,
      pick_count: Number($("genPickCount").value),
      quantity: Number($("genQuantity").value),
      fixed_numbers: Array.from(state.genFixed),
      excluded_numbers: Array.from(state.genExcluded),
      even_odd_balance: $("genEvenOdd").value,
      low_high_balance: $("genLowHigh").value,
      use_hot_weights: $("genHotWeights").checked,
      wheeling: $("genWheeling").checked,
      pool_numbers: Array.from(state.genPool),
      trevos_count: Number($("genTrevosCount").value || 2),
    };
    try {
      const data = await api("/api/generate", { method: "POST", body: JSON.stringify(payload) });
      state.generatedGames = data.games;
      renderGeneratedGames(data);
    } catch (err) {
      showToast(err.message);
    }
  }

  function formatGameLine(g) {
    const base = g.numbers.map(padNum).join(" ");
    return g.trevos && g.trevos.length ? `${base} + ${g.trevos.join(" ")}` : base;
  }

  function renderGeneratedGames(data) {
    const area = $("generatorResultsArea");
    const rows = data.games
      .map((g, idx) => {
        const balls = g.numbers.map((n) => `<span class="ball ball-sm">${padNum(n)}</span>`).join("");
        const trevos = (g.trevos || []).map((t) => `<span class="ball ball-sm ball-trevo">${t}</span>`).join("");
        return `
          <div class="game-row">
            <div>
              <div style="font-size:12px;color:var(--muted);margin-bottom:6px;">
                Jogo ${idx + 1} · ${g.evens}P/${g.odds}I · Soma ${g.sum} · ${formatBRL(g.cost)}
              </div>
              <div class="balls-row">${balls} ${trevos}</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm save-gen-btn" data-idx="${idx}">Salvar</button>
          </div>
        `;
      })
      .join("");

    area.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h3>${data.quantity} Jogos Gerados · Total ${formatBRL(data.total_cost)}</h3>
          <div class="inline-actions">
            <button type="button" class="btn btn-secondary btn-sm" id="copyGenBtn">Copiar todos</button>
            <button type="button" class="btn btn-secondary btn-sm" id="downloadGenBtn">Baixar .TXT</button>
            <button type="button" class="btn btn-primary btn-sm" id="sendGenToCheckBtn">Conferir agora</button>
          </div>
        </div>
        <div class="results-area" style="margin-top:8px;">${rows}</div>
      </div>
    `;

    $("copyGenBtn").addEventListener("click", async () => {
      const txt = state.generatedGames.map(formatGameLine).join("\n");
      await navigator.clipboard.writeText(txt);
      showToast("Jogos copiados para a área de transferência!");
    });

    $("downloadGenBtn").addEventListener("click", () => {
      const txt = state.generatedGames.map(formatGameLine).join("\n");
      const blob = new Blob([txt], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${state.currentModality.id}-jogos.txt`;
      a.click();
      URL.revokeObjectURL(url);
    });

    $("sendGenToCheckBtn").addEventListener("click", () => {
      $("bulkGamesInput").value = state.generatedGames.map(formatGameLine).join("\n");
      switchTab("checker");
      runCheck();
    });

    area.querySelectorAll(".save-gen-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const g = state.generatedGames[Number(btn.dataset.idx)];
        await saveGameToServer(state.currentModality.id, `Gerado`, g.numbers, g.trevos || []);
        btn.textContent = "Salvo!";
        btn.disabled = true;
      });
    });
  }

  function renderSimulatorControls() {
    const spec = state.currentModality;
    const sel = $("probPickSelect");
    const opts = [];
    for (let k = spec.min_pick; k <= spec.max_pick; k++) {
      opts.push(`<option value="${k}">${k} dezenas</option>`);
    }
    sel.innerHTML = opts.join("");
    $("simTrevosWrap").classList.toggle("hidden", spec.trevos_max === 0);
    fillSurpriseSimulator();
  }

  function fillSurpriseSimulator() {
    const spec = state.currentModality;
    const pool = [];
    for (let n = spec.min_num; n <= spec.max_num; n++) pool.push(n);
    const chosen = [];
    while (chosen.length < spec.min_pick && pool.length) {
      const idx = Math.floor(Math.random() * pool.length);
      chosen.push(pool.splice(idx, 1)[0]);
    }
    chosen.sort((a, b) => a - b);
    $("simNumbersInput").value = chosen.map(padNum).join(" ");
  }

  async function loadProbabilities(pickCount) {
    const spec = state.currentModality;
    try {
      const data = await api(`/api/probabilities/${encodeURIComponent(spec.id)}?pick=${pickCount}`);
      $("probBetCost").textContent = formatBRL(data.cost);
      $("probTableWrap").innerHTML = `
        <table>
          <thead><tr><th>Faixa</th><th>Probabilidade (1 em...)</th></tr></thead>
          <tbody>
            ${data.probabilities
              .map(
                (p) => `<tr>
                  <td>${escapeHtml(p.label)}</td>
                  <td><strong>${p.odds ? `1 em ${Number(p.odds).toLocaleString("pt-BR")}` : "—"}</strong></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      `;
    } catch (err) {
      $("probTableWrap").innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
    }
  }

  async function runSimulation() {
    const spec = state.currentModality;
    const numbers = ($("simNumbersInput").value.match(/\d+/g) || []).map(Number);
    const trevos = ($("simTrevosInput").value.match(/\d+/g) || []).map(Number);
    const iterations = Number($("simIterations").value);
    try {
      const data = await api("/api/simulate", {
        method: "POST",
        body: JSON.stringify({ modality: spec.id, numbers, trevos, iterations }),
      });
      const maxCount = Math.max(1, ...Object.values(data.hit_distribution));
      const bars = Object.entries(data.hit_distribution)
        .map(([hits, count]) => {
          const pct = Math.round((count / maxCount) * 100);
          return `<div class="bar-row">
            <span>${escapeHtml(hits)} acertos</span>
            <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
            <span>${count}x</span>
          </div>`;
        })
        .join("");

      $("simOutput").innerHTML = `
        <div class="summary-bar" style="margin-bottom:12px;">
          <div class="stat-card"><div class="stat-label">Sorteios premiados</div><div class="stat-value">${data.winning_draws} (${data.win_rate_pct}%)</div></div>
          <div class="stat-card"><div class="stat-label">Custo simulado</div><div class="stat-value">${formatBRL(data.total_spent)}</div></div>
          <div class="stat-card"><div class="stat-label">Melhor marca</div><div class="stat-value">${data.best_hits} acertos</div></div>
        </div>
        ${bars}
      `;
    } catch (err) {
      showToast(err.message);
    }
  }

  function updateBolaoSummary() {
    const total = Math.max(0, Number($("bolaoTotalValue").value || 0));
    const shares = Math.max(1, Number($("bolaoShares").value || 1));
    const fee = Math.max(0, Math.min(35, Number($("bolaoFee").value || 0)));
    const prize = Math.max(0, Number($("bolaoPrizeExample").value || 0));

    const totalWithFee = total * (1 + fee / 100);
    const perShare = totalWithFee / shares;
    const prizePerShare = prize / shares;
    $("bolaoSummary").innerHTML = `
      <div class="summary-bar">
        <div class="stat-card"><div class="stat-label">Valor por cota</div><div class="stat-value">${formatBRL(perShare)}</div></div>
        <div class="stat-card"><div class="stat-label">Total arrecadado</div><div class="stat-value">${formatBRL(totalWithFee)}</div></div>
        <div class="stat-card"><div class="stat-label">Prêmio por cota</div><div class="stat-value" style="color:#34d399">${formatBRL(prizePerShare)}</div></div>
      </div>
    `;
  }

  async function saveGameToServer(modality, label, numbers, trevos = []) {
    try {
      await api("/api/games", {
        method: "POST",
        body: JSON.stringify({ modality, label, numbers, trevos }),
      });
      showToast("Jogo salvo em Meus Jogos!");
      await loadSavedGamesOnly();
    } catch (err) {
      showToast(err.message);
    }
  }

  async function loadSavedGamesOnly() {
    const spec = state.currentModality;
    const data = await api(`/api/games?modality=${encodeURIComponent(spec.id)}`);
    state.savedGames = data.games || [];
    const container = $("savedGamesList");
    if (state.savedGames.length === 0) {
      container.innerHTML = `<p class="hint">Nenhum jogo salvo para ${escapeHtml(spec.name)} ainda.</p>`;
      return;
    }
    container.innerHTML = state.savedGames
      .map((g) => {
        const balls = g.numbers.map((n) => `<span class="ball ball-sm">${padNum(n)}</span>`).join("");
        return `<div class="game-row" style="margin-bottom:8px;">
          <div>
            <div style="font-size:12px;color:var(--muted);margin-bottom:6px;">${escapeHtml(g.label || "Jogo salvo")}</div>
            <div class="balls-row">${balls}</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm del-saved-btn" data-id="${g.id}">Remover</button>
        </div>`;
      })
      .join("");
    container.querySelectorAll(".del-saved-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api(`/api/games/${btn.dataset.id}`, { method: "DELETE" });
        await loadSavedGamesOnly();
      });
    });
  }

  async function loadStatsAndSaved() {
    const spec = state.currentModality;
    await loadSavedGamesOnly();
    $("statsContent").textContent = "Carregando estatísticas dos últimos 15 concursos...";
    try {
      const data = await api(`/api/results/${encodeURIComponent(spec.id)}/recent?count=15`);
      const s = data.stats;
      const hotHtml = s.hottest
        .map((x) => `<span class="badge badge-green">${padNum(x.number)} (${x.count}x)</span>`)
        .join(" ");
      const coldHtml = s.most_delayed
        .map((x) => `<span class="badge badge-gold">${padNum(x.number)} (${x.delay} atr.)</span>`)
        .join(" ");
      $("statsContent").innerHTML = `
        <p class="hint">Amostra: <strong>${s.sample_size}</strong> concursos recentes (até #${s.latest_contest || "—"}).</p>
        <h4>Dezenas mais sorteadas</h4>
        <div class="inline-actions" style="margin-bottom:14px;">${hotHtml}</div>
        <h4>Dezenas mais atrasadas</h4>
        <div class="inline-actions">${coldHtml}</div>
      `;
    } catch (err) {
      $("statsContent").innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
    }
  }

  function switchTab(tabId) {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabId}`));
  }

  function bindEvents() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("prevContestBtn").addEventListener("click", () => {
      if (state.currentDraw && state.currentDraw.numeroConcursoAnterior) {
        loadOfficialDraw(state.currentDraw.numeroConcursoAnterior);
      }
    });
    $("latestContestBtn").addEventListener("click", () => loadOfficialDraw(null));
    $("loadContestBtn").addEventListener("click", () => {
      const n = Number($("contestInput").value);
      if (n > 0) loadOfficialDraw(n);
    });

    $("checkerSurpriseBtn").addEventListener("click", () => {
      const spec = state.currentModality;
      const pool = [];
      for (let n = spec.min_num; n <= spec.max_num; n++) pool.push(n);
      state.checkerSelected.clear();
      while (state.checkerSelected.size < spec.min_pick && pool.length) {
        const idx = Math.floor(Math.random() * pool.length);
        state.checkerSelected.add(pool.splice(idx, 1)[0]);
      }
      renderCheckerVolante();
    });
    $("checkerClearBtn").addEventListener("click", () => {
      state.checkerSelected.clear();
      renderCheckerVolante();
    });

    $("addVolanteGameBtn").addEventListener("click", () => {
      const spec = state.currentModality;
      if (state.checkerSelected.size < spec.min_pick) {
        showToast(`Selecione pelo menos ${spec.min_pick} dezenas.`);
        return;
      }
      const line = formatGameLine({
        numbers: Array.from(state.checkerSelected).sort((a, b) => a - b),
        trevos: spec.trevos_max > 0 ? Array.from(state.checkerTrevos).sort((a, b) => a - b) : [],
      });
      const current = $("bulkGamesInput").value.trim();
      $("bulkGamesInput").value = current ? `${current}\n${line}` : line;
      showToast("Jogo adicionado à lista de conferência!");
    });

    $("saveVolanteGameBtn").addEventListener("click", async () => {
      const spec = state.currentModality;
      if (state.checkerSelected.size < spec.min_pick) {
        showToast(`Selecione pelo menos ${spec.min_pick} dezenas.`);
        return;
      }
      const nums = Array.from(state.checkerSelected).sort((a, b) => a - b);
      const trevos = spec.trevos_max > 0 ? Array.from(state.checkerTrevos).sort((a, b) => a - b) : [];
      await saveGameToServer(spec.id, "Volante", nums, trevos);
    });

    $("backtestVolanteBtn").addEventListener("click", runBacktestVolante);

    document.querySelectorAll('input[name="drawSource"]').forEach((r) => {
      r.addEventListener("change", () => {
        const manual = r.value === "manual" && r.checked;
        $("manualDrawBox").classList.toggle("hidden", !manual);
        $("manualTrevosWrap").classList.toggle("hidden", !(manual && state.currentModality.trevos_max > 0));
      });
    });

    $("runCheckBtn").addEventListener("click", runCheck);
    $("clearBulkBtn").addEventListener("click", () => {
      $("bulkGamesInput").value = "";
      $("checkerResultsArea").innerHTML = "";
    });

    $("loadSavedToCheckerBtn").addEventListener("click", () => {
      if (!state.savedGames.length) {
        showToast("Você ainda não tem jogos salvos nesta modalidade.");
        return;
      }
      $("bulkGamesInput").value = state.savedGames.map(formatGameLine).join("\n");
      showToast(`${state.savedGames.length} jogo(s) carregado(s).`);
    });

    $("checkAllSavedBtn").addEventListener("click", () => {
      if (!state.savedGames.length) {
        showToast("Nenhum jogo salvo nesta modalidade.");
        return;
      }
      $("bulkGamesInput").value = state.savedGames.map(formatGameLine).join("\n");
      switchTab("checker");
      runCheck();
    });

    document.querySelectorAll(".mode-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.genMode = pill.dataset.genMode;
        document.querySelectorAll(".mode-pill").forEach((p) => p.classList.toggle("active", p === pill));
        const hints = {
          fixed: "Clique nos números para marcá-los como <strong>Fixas</strong> (aparecem em todos os jogos).",
          excluded: "Clique nos números para <strong>Excluir</strong> dos jogos gerados.",
          pool: "Clique nos números que farão parte do conjunto de <strong>Fechamento</strong>.",
        };
        $("genModeHint").innerHTML = hints[state.genMode];
      });
    });

    $("genPickCount").addEventListener("change", updateGenCostPreview);
    $("genQuantity").addEventListener("input", updateGenCostPreview);
    $("genTrevosCount").addEventListener("change", updateGenCostPreview);
    $("runGenerateBtn").addEventListener("click", runGenerate);
    $("resetGenFiltersBtn").addEventListener("click", () => {
      state.genFixed.clear();
      state.genExcluded.clear();
      state.genPool.clear();
      renderGeneratorVolante();
    });

    $("simSurpriseBtn").addEventListener("click", fillSurpriseSimulator);
    $("runSimBtn").addEventListener("click", runSimulation);
    $("probPickSelect").addEventListener("change", (e) => loadProbabilities(Number(e.target.value)));
    ["bolaoTotalValue", "bolaoShares", "bolaoFee", "bolaoPrizeExample"].forEach((id) => {
      $(id).addEventListener("input", updateBolaoSummary);
    });
    $("refreshStatsBtn").addEventListener("click", loadStatsAndSaved);
  }

  async function init() {
    bindEvents();
    const data = await api("/api/modalities");
    state.modalities = data.modalities || [];
    if (state.modalities.length) {
      await selectModality(state.modalities[0].id);
    }
  }

  init().catch((err) => showToast(err.message));
})();
