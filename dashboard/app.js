(() => {
  const $ = (id) => document.getElementById(id);

  const state = {
    symbol: "XAUUSD",
    category: "ALL",
    theme: localStorage.getItem("fx_theme") || "dark",
    chartEngine: localStorage.getItem("fx_chart_engine") || "tv",
    activeTab: "workspace",
    indicators: { ema20: true, ema50: true, bb: false, rsi: true, vol: true, levels: true },
    tvKeyWorkspace: null,
    tvKeyPro: null,
    lwcInstances: {},
    chartCache: {},
    analyticsSource: "backtest",
    analyticsData: null,
    aiData: null,
    liveQuotes: {},
    prevQuotes: {},
    lotUserEdited: false,
    propFirms: [],
    propDeals: null,
    selectedFirmConfig: null,
    sidebarCollapsed: localStorage.getItem("fx_sidebar_collapsed") === "1",
    practice: {
      allCandles: [],
      cursor: 0,
      chart: null,
      series: null,
      ro: null,
      playTimer: null,
      equity: 10000,
      pos: null,
      wins: 0,
      losses: 0,
    },
    data: null,
    news: null,
    ticket: null,
  };

  function setText(id, txt) { const el = $(id); if (el) el.textContent = txt; }
  function setHtml(id, html) { const el = $(id); if (el) el.innerHTML = html; }

  function fmtIST(dateOrSec = null, withSec = true) {
    let d;
    if (dateOrSec === null || dateOrSec === undefined) d = new Date();
    else if (typeof dateOrSec === "number") d = new Date(dateOrSec * 1000);
    else d = new Date(dateOrSec);
    if (Number.isNaN(d.getTime())) return String(dateOrSec || "");
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Kolkata",
      hour12: false,
      hour: "2-digit",
      minute: "2-digit",
      ...(withSec ? { second: "2-digit" } : {}),
    }).format(d);
    return parts + " IST";
  }

  function fmtISTChart(sec, showDate = false) {
    if (typeof sec === "string") return sec;
    if (typeof sec === "object" && sec !== null && "year" in sec) {
      return `${sec.year}-${String(sec.month).padStart(2, "0")}-${String(sec.day).padStart(2, "0")}`;
    }
    const d = new Date(Number(sec) * 1000);
    if (Number.isNaN(d.getTime())) return String(sec);
    const opts = showDate
      ? { timeZone: "Asia/Kolkata", hour12: false, day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }
      : { timeZone: "Asia/Kolkata", hour12: false, hour: "2-digit", minute: "2-digit" };
    return new Intl.DateTimeFormat("en-IN", opts).format(d);
  }

  function esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function instOf(sym) {
    const list = state.data?.instruments || [];
    return list.find((i) => i.symbol === sym) || { symbol: sym, name: sym, decimals: 2, category: "FX" };
  }

  function fmtPx(val, decimals = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toFixed(decimals);
  }

  function fmtUsd(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return "$" + Number(val).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function toast(msg, isBad = false) {
    const el = document.createElement("div");
    el.className = "toast" + (isBad ? " bad" : "");
    el.textContent = msg;
    $("toastStack").appendChild(el);
    setTimeout(() => el.remove(), 3800);
  }

  function applyTheme(t) {
    state.theme = t;
    document.documentElement.setAttribute("data-theme", t);
    localStorage.setItem("fx_theme", t);
    $("themeIcon").textContent = t === "dark" ? "☀" : "🌙";
    state.tvKeyWorkspace = null;
    state.tvKeyPro = null;
    if (state.data) {
      renderActiveChart(true);
      renderTimemachine(state.data.timemachine);
    }
  }

  function setBusy(btn, busy) {
    if (!btn) return;
    btn.classList.toggle("loading", busy);
    btn.disabled = busy;
  }

  async function api(path, payload = null) {
    const opts = payload
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
      : { method: "GET" };
    const r = await fetch(path, opts);
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  }

  // ---------------- Render Master State ----------------

  function renderAll(st) {
    if (!st) return;
    state.data = st;
    populateBacktestSymbols(st.instruments);
    renderWatchlist(st.instruments, st.watchlist, st.prices);
    renderSessions(st.clocks);
    renderHero(st);
    renderEntry(st.entry, st.plan);
    renderExit(st.plan);
    renderTimemachine(st.timemachine);
    renderSizingAndRisk(st.orders, st.state?.risk, st.config);
    renderBroker(st.orders, st.state?.risk, st.state?.broker, st.portfolio);
    renderAlerts(st.alerts, st.state?.alerts, st.prices);
    renderScannerTable(st.watchlist);
    if (st.prop_firms) {
      state.propFirms = st.prop_firms;
      renderPropFirmsExplorer();
    }
    syncLotDefaults(st);
    renderSkillsHub(st.skills_hub);
    if (state.aiData) renderAI(state.aiData);
    if (state.analyticsData) renderAnalytics(state.analyticsData);
    if (state.news) renderNews(state.news);
  }

  // ---------------- Real-Time TradingView Quote Sync (3s, IST) ----------------

  async function syncQuotes() {
    if (document.hidden) return;
    try {
      const qRes = await api("/api/quotes");
      const quotes = qRes.quotes || {};
      Object.entries(state.liveQuotes || {}).forEach(([sym, q]) => {
        if (q && q.price !== undefined) state.prevQuotes[sym] = q.price;
      });
      state.liveQuotes = quotes;
      if (state.data) {
        if (!state.data.prices) state.data.prices = { prices: {} };
        Object.entries(quotes).forEach(([sym, q]) => {
          state.data.prices.prices[sym] = q.price;
          const row = (state.data.watchlist?.rows || []).find((r) => r.symbol === sym);
          if (row) {
            row.price = q.price;
            if (q.chg_pct !== null && q.chg_pct !== undefined) row.chg_pct = q.chg_pct;
          }
        });
        renderHero(state.data, true);
        renderWatchlist(state.data.instruments, state.data.watchlist, state.data.prices);
        if (!state.lotUserEdited) syncLotDefaults(state.data);
      }
      const nowTxt = qRes.ist || fmtIST();
      const activeQ = quotes[state.symbol];
      if ($("liveSyncText")) {
        $("liveSyncText").textContent = activeQ ? `LIVE (${activeQ.source}) · ${nowTxt}` : `LIVE · ${nowTxt}`;
      }
    } catch (_) {}
  }

  // ---------------- Minimal Pair-Locked Lot Calculator ----------------

  function syncLotDefaults(st) {
    const entryEl = $("lcEntry");
    const stopEl = $("lcStop");
    const riskEl = $("lcRiskUsd");
    if (!entryEl || !stopEl || !riskEl) return;

    setText("lcTitle", `Lot Calculator — ${state.symbol}`);
    setText("lcLotLabel", `${state.symbol} Lot Size`);

    if (!state.lotUserEdited) {
      const inst = instOf(state.symbol);
      const livePx = state.liveQuotes[state.symbol]?.price ?? st?.prices?.prices?.[state.symbol] ?? st?.entry?.live_price;
      const plan = st?.plan?.symbol === state.symbol ? st.plan : null;
      if (plan && plan.entry && plan.stop) {
        entryEl.value = fmtPx(plan.entry, inst.decimals);
        stopEl.value = fmtPx(plan.stop, inst.decimals);
      } else if (livePx) {
        entryEl.value = fmtPx(livePx, inst.decimals);
        stopEl.value = fmtPx(livePx * 0.995, inst.decimals);
      }
      if (!riskEl.value) riskEl.value = "100";
      runLotCalc();
    }
  }

  async function runLotCalc() {
    const sym = state.symbol;
    const riskUsd = Number($("lcRiskUsd")?.value || 100);
    const entry = Number($("lcEntry")?.value || 0);
    const stop = Number($("lcStop")?.value || 0);
    setText("lcTitle", `Lot Calculator — ${sym}`);
    setText("lcLotLabel", `${sym} Lot Size`);
    if (!entry || !stop || entry === stop || riskUsd <= 0) {
      setText("lc-lot-main", "—");
      setText("lc-pips", "—");
      return;
    }
    try {
      const data = await api("/api/lot-calc", {
        symbol: sym,
        balance: 100000,
        risk_usd: riskUsd,
        entry,
        stop,
      });
      const r = data.result;
      setText("lc-lot-main", `${r.std_lots} lots (${r.units} ${r.unit})`);
      setText("lc-pips", `${r.stop_pips} pips · ${fmtUsd(r.pip_value_per_lot)}/lot`);
    } catch (_) {}
  }

  // ---------------- Top 30 Prop Firms & Live Deals ----------------

  function renderPropFirmsExplorer() {
    const firms = state.propFirms || [];
    const typeFilter = $("pfTypeFilter")?.value || "ALL";
    const matchingFirms = firms.filter((f) => typeFilter === "ALL" || (f.programs || []).some((p) => p.type === typeFilter));

    const fSel = $("pfFirmSelect");
    if (!fSel) return;
    const prevFirm = fSel.value;
    fSel.innerHTML = matchingFirms.map((f) => `<option value="${esc(f.id)}">${esc(f.name)}</option>`).join("");
    if (prevFirm && matchingFirms.some((f) => f.id === prevFirm)) fSel.value = prevFirm;

    renderSelectedFirmProgram();
  }

  function renderSelectedFirmProgram() {
    const firms = state.propFirms || [];
    const typeFilter = $("pfTypeFilter")?.value || "ALL";
    const firm = firms.find((f) => f.id === $("pfFirmSelect")?.value) || firms[0];
    if (!firm) return;

    setText("pfSelectedTitle", `Prop Firm Rules & Offers — ${firm.name}`);
    setText("dealsTitle", `Live Promotions & Offers — ${firm.name} & Top 30`);

    const progs = typeFilter === "ALL" ? firm.programs : firm.programs.filter((p) => p.type === typeFilter);
    const pSel = $("pfProgramSelect");
    const prevProg = pSel?.value;
    if (pSel) {
      pSel.innerHTML = progs.map((p, i) => `<option value="${i}">${esc(p.type)} — ${esc(p.name)}</option>`).join("");
      if (prevProg && Number(prevProg) < progs.length) pSel.value = prevProg;
    }

    const prog = progs[Number(pSel?.value || 0)] || progs[0];
    if (!prog) return;

    const sSel = $("pfSizeSelect");
    const prevSize = Number(sSel?.value);
    if (sSel) {
      sSel.innerHTML = (prog.sizes || []).map((sz) => `<option value="${sz}">$${sz.toLocaleString()}</option>`).join("");
      if (prevSize && (prog.sizes || []).includes(prevSize)) sSel.value = String(prevSize);
    }

    const sz = Number(sSel?.value || prog.sizes[0] || 10000);
    const p1Usd = Math.round(sz * (prog.p1_target_pct || 0) / 100);
    const p2Usd = Math.round(sz * (prog.p2_target_pct || 0) / 100);
    const dailyUsd = Math.round(sz * (prog.daily_dd_pct || 0) / 100);
    const maxUsd = Math.round(sz * (prog.max_dd_pct || 0) / 100);

    setText("pf-k-size", `$${sz.toLocaleString()}`);
    setText("pf-k-tgt", prog.p1_target_pct
      ? (prog.p2_target_pct ? `${prog.p1_target_pct}% ($${p1Usd.toLocaleString()}) / ${prog.p2_target_pct}% ($${p2Usd.toLocaleString()})` : `${prog.p1_target_pct}% ($${p1Usd.toLocaleString()})`)
      : "Instant (0%)");
    setText("pf-k-daily", prog.daily_dd_pct ? `${prog.daily_dd_pct}% ($${dailyUsd.toLocaleString()})` : "No Daily Limit");
    setText("pf-k-max", `${prog.max_dd_pct}% ($${maxUsd.toLocaleString()})`);
    setText("pf-k-split", prog.split);
    setText("pf-k-lev", prog.leverage);

    const rows = [
      ["Account Type", `${prog.type} (${prog.name})`, "Time Limit", prog.time_limit],
      ["Daily DD Method", prog.daily_dd_type, "Max DD Method", prog.max_dd_type],
      ["Min Trading Days", `${prog.min_days} day(s)`, "Stop-Loss Mandatory", prog.stop_required ? "YES (Required)" : "Optional (Recommended)"],
      ["News Trading", prog.news_rule, "Weekend Holding", prog.weekend_rule],
      ["EA / Bots", prog.ea_bots, "Consistency Rule", prog.consistency],
      ["Payout Schedule", prog.payout, "Markets Supported", firm.category],
    ];
    setHtml("pfDetailRulesBody", rows.map(([k1, v1, k2, v2]) => `
      <tr>
        <td style="font-family:var(--sans);color:var(--muted);">${esc(k1)}</td>
        <td><strong>${esc(v1)}</strong></td>
        <td style="font-family:var(--sans);color:var(--muted);">${esc(k2)}</td>
        <td><strong>${esc(v2)}</strong></td>
      </tr>
    `).join(""));

    state.selectedFirmConfig = { firm, prog, size: sz };
    if (state.propDeals) renderPropDealsList(state.propDeals);
  }

  function renderPropDealsList(data) {
    const list = $("propDealsList");
    if (!data || !list) return;
    const selFirm = state.selectedFirmConfig?.firm?.name || "";
    const deals = (data.deals || []).slice().sort((a, b) => {
      const am = selFirm && (a.firm || "").toLowerCase().includes(selFirm.toLowerCase().split(" ")[0]);
      const bm = selFirm && (b.firm || "").toLowerCase().includes(selFirm.toLowerCase().split(" ")[0]);
      if (am !== bm) return am ? -1 : 1;
      return (b.is_new ? 1 : 0) - (a.is_new ? 1 : 0);
    });
    setText("dealsMeta", `Updated ${data.checked_at} · ${data.count} active promo items (${data.new_count} new)`);
    list.innerHTML = deals.length ? deals.map((d) => {
      const matchFirm = selFirm && (d.firm || "").toLowerCase().includes(selFirm.toLowerCase().split(" ")[0]);
      return `
      <div class="deal-card ${d.is_new || matchFirm ? "is-new" : ""}">
        <div class="deal-top">
          <span><strong>${esc(d.firm)}</strong> ${d.is_new ? '<span class="pill sm good">NEW</span>' : ""} ${matchFirm ? '<span class="pill sm accent">SELECTED</span>' : ""}</span>
          <span class="pill sm warn">${esc(d.badge)}</span>
        </div>
        <a href="${esc(d.link)}" target="_blank" rel="noopener">${esc(d.title)}</a>
        <div class="sub">${esc(d.time)}</div>
      </div>`;
    }).join("") : `<div class="sub">No active prop firm deals fetched right now.</div>`;
  }

  async function loadPropDeals(notifyNew = false) {
    try {
      const data = await api("/api/prop-deals");
      state.propDeals = data;
      renderPropDealsList(data);
      if (notifyNew && data.new_count > 0) {
        const first = data.deals.find((d) => d.is_new);
        if (first) toast(`New Prop Promo (${first.firm}): ${first.badge}`);
      }
    } catch (_) {}
  }

  function renderHero(st, isLiveTick = false) {
    const inst = instOf(state.symbol);
    const row = (st.watchlist?.rows || []).find((r) => r.symbol === state.symbol);
    const px = row?.price ?? st.prices?.prices?.[state.symbol] ?? st.entry?.live_price;
    const prevPx = state.prevQuotes[state.symbol];
    setText("heroSymbol", state.symbol);
    setText("heroName", `${inst.name} · ${inst.category}`);
    const hp = $("heroPrice");
    if (hp) {
      hp.textContent = px !== undefined && px !== null ? fmtPx(px, inst.decimals) : "—";
      if (isLiveTick && prevPx !== undefined && px !== undefined && px !== prevPx) {
        hp.classList.remove("tick-up", "tick-down");
        void hp.offsetWidth;
        hp.classList.add(px > prevPx ? "tick-up" : "tick-down");
      }
    }
    const chgEl = $("heroChg");
    if (chgEl) {
      if (row && row.chg_pct !== undefined) {
        chgEl.textContent = `${row.chg_pct >= 0 ? "+" : ""}${row.chg_pct.toFixed(2)}%`;
        chgEl.className = "hero-chg " + (row.chg_pct >= 0 ? "good" : "bad");
      } else {
        chgEl.textContent = "";
      }
    }
  }

  function renderWatchlist(instruments, watchlist, prices) {
    const rail = $("watchlistRail");
    const rowsBySym = {};
    (watchlist?.rows || []).forEach((r) => { rowsBySym[r.symbol] = r; });

    const filtered = (instruments || []).filter((i) => state.category === "ALL" || i.category === state.category);
    rail.innerHTML = filtered.map((inst) => {
      const r = rowsBySym[inst.symbol];
      const px = r?.price ?? prices?.prices?.[inst.symbol];
      const chg = r?.chg_pct;
      const hasSetup = (r?.setups || []).length > 0;
      const active = inst.symbol === state.symbol ? "active" : "";
      return `<div class="watch-item ${active}" data-sym="${esc(inst.symbol)}">
        <div class="watch-left">
          <div class="watch-sym">${esc(inst.symbol)} ${hasSetup ? '<span class="setup-dot" title="Active setup"></span>' : ""}</div>
          <div class="watch-cat">${esc(inst.category)}</div>
        </div>
        <div class="watch-right">
          <div class="watch-px">${px !== undefined && px !== null ? fmtPx(px, inst.decimals) : "—"}</div>
          <div class="watch-chg ${chg >= 0 ? "good" : "bad"}">${chg !== undefined ? (chg >= 0 ? "+" : "") + chg.toFixed(2) + "%" : ""}</div>
        </div>
      </div>`;
    }).join("");

    rail.querySelectorAll(".watch-item").forEach((el) => {
      el.addEventListener("click", () => selectSymbol(el.dataset.sym));
    });
  }

  function renderSessions(clocks) {
    if (!clocks) return;
    $("sessionsList").innerHTML = (clocks.sessions || []).map((s) => `
      <div class="sess-row">
        <span class="sess-name"><span class="sess-dot ${s.open ? "open" : ""}"></span>${esc(s.name)}</span>
        <span class="sess-hours">${esc(s.hours)}</span>
      </div>
    `).join("");
  }

  // ---------------- Entry & Candlestick Chart ----------------

  function renderEntry(entry, plan) {
    if (!entry || entry.symbol !== state.symbol) {
      setText("entryBadge", "IDLE");
      if ($("entryBadge")) $("entryBadge").className = "pill neutral";
      setText("entryReason", `Click Analyze Pair to load ${state.symbol} bars & breakout status.`);
      setText("en-orh", "—"); setText("en-orl", "—"); setText("en-px", "—"); setText("en-side", "—");
      renderActiveChart();
      return;
    }

    const dec = entry.decimals ?? instOf(entry.symbol).decimals;
    const st = (entry.status || "waiting").toLowerCase();
    setText("entryBadge", st.toUpperCase());
    if ($("entryBadge")) $("entryBadge").className = "pill " + (st === "triggered" ? "good" : st === "waiting" ? "warn" : "neutral");
    setText("entryReason", entry.reason || "");

    const or = entry.opening_range;
    setText("en-orh", or ? fmtPx(or.high, dec) : "—");
    setText("en-orl", or ? fmtPx(or.low, dec) : "—");
    setText("en-px", entry.price ? fmtPx(entry.price, dec) : "—");
    setText("en-side", (entry.side || "buy").toUpperCase());
    if ($("en-side")) $("en-side").className = "kpi-v " + (entry.side === "sell" ? "bad" : "good");

    renderActiveChart();
  }

  function tvIntervalOf(iv) {
    return { "1m": "1", "5m": "5", "15m": "15", "1h": "60", "4h": "240", "1d": "D" }[iv] || "5";
  }

  function setChartEngine(eng) {
    state.chartEngine = eng;
    localStorage.setItem("fx_chart_engine", eng);
    [$("chartEngineToggle"), $("proEngineToggle")].forEach((grp) => {
      if (!grp) return;
      grp.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.engine === eng));
    });
    renderActiveChart(true);
  }

  function renderActiveChart(forceTv = false) {
    const isProTab = state.activeTab === "pro-chart";
    const iv = isProTab ? ($("proInterval")?.value || "5m") : ($("entryInterval")?.value || "5m");
    const inst = instOf(state.symbol);
    const tvSym = inst.tv || `OANDA:${state.symbol}`;
    if ($("proChartTitle")) $("proChartTitle").textContent = `TradingView Full Terminal — ${tvSym}`;

    const useTv = state.chartEngine === "tv";
    if (!isProTab) {
      $("tvChartBox").classList.toggle("hidden", !useTv);
      $("lwcChartBox").classList.toggle("hidden", useTv);
      if (useTv) mountTradingView("tvWidgetMount", tvSym, iv, "workspace", forceTv);
      else mountLightweight("lwcMainMount", "lwcRsiMount", "lwcOhlc", state.symbol, iv);
    } else {
      $("proTvBox").classList.toggle("hidden", !useTv);
      $("proLwcBox").classList.toggle("hidden", useTv);
      if (useTv) mountTradingView("tvProMount", tvSym, iv, "pro", forceTv);
      else mountLightweight("proLwcMainMount", "proLwcRsiMount", "proLwcOhlc", state.symbol, iv);
    }
  }

  function mountTradingView(containerId, tvSym, iv, slot, force) {
    const key = `${tvSym}|${iv}|${state.theme}`;
    const cacheProp = slot === "pro" ? "tvKeyPro" : "tvKeyWorkspace";
    if (!force && state[cacheProp] === key) return;
    const mount = $(containerId);
    if (!mount) return;

    if (typeof window.TradingView === "undefined" || !window.TradingView.widget) {
      mount.innerHTML = `<div class="tv-fallback">
        <div><strong>TradingView external script (s3.tradingview.com) could not load here.</strong></div>
        <div>Switch to our built-in <strong>Strategy Chart (Lightweight Charts)</strong> for full interactive candlesticks, zoom/pan, EMA/BB/RSI &amp; ORB + SL/TP overlays.</div>
        <button type="button" class="btn btn-primary" onclick="document.querySelector('#chartEngineToggle button[data-engine=lwc]').click()">Open Strategy Chart</button>
      </div>`;
      return;
    }

    state[cacheProp] = key;
    mount.innerHTML = "";
    new window.TradingView.widget({
      container_id: containerId,
      autosize: true,
      symbol: tvSym,
      interval: tvIntervalOf(iv),
      timezone: "Asia/Kolkata",
      theme: state.theme,
      style: "1",
      locale: "en",
      enable_publishing: false,
      allow_symbol_change: true,
      hide_side_toolbar: false,
      withdateranges: true,
      save_image: true,
      details: false,
      studies: ["MAExp@tv-basicstudies"],
    });
  }

  async function mountLightweight(mainId, rsiId, ohlcId, symbol, iv) {
    const mainEl = $(mainId);
    const rsiEl = $(rsiId);
    if (!mainEl || !window.LightweightCharts) return;

    const ck = `${symbol}|${iv}`;
    let chartData = state.chartCache[ck];
    if (!chartData) {
      try {
        chartData = await api(`/api/chart?symbol=${encodeURIComponent(symbol)}&interval=${encodeURIComponent(iv)}`);
        state.chartCache[ck] = chartData;
      } catch (e) {
        toast("Chart fetch error: " + e.message, true);
        return;
      }
    }

    // Destroy previous charts in this slot
    const prev = state.lwcInstances[mainId];
    if (prev) {
      try { prev.ro?.disconnect(); prev.main.remove(); prev.rsi?.remove(); } catch (_) {}
    }

    const isDark = state.theme === "dark";
    const bg = isDark ? "#0b101b" : "#f8fafc";
    const textCol = isDark ? "#94a3b8" : "#475569";
    const gridCol = isDark ? "rgba(148,163,184,0.08)" : "rgba(15,23,42,0.06)";
    const borderCol = isDark ? "rgba(148,163,184,0.16)" : "#cbd5e1";
    const dec = chartData.decimals ?? 2;

    const baseOpts = (el, h) => ({
      width: el.clientWidth || 620,
      height: h,
      layout: { background: { color: bg }, textColor: textCol, fontFamily: "JetBrains Mono, monospace", fontSize: 11 },
      grid: { vertLines: { color: gridCol }, horzLines: { color: gridCol } },
      crosshair: { mode: window.LightweightCharts.CrosshairMode.Normal },
      localization: { timeFormatter: (t) => fmtISTChart(t, true) + " IST" },
      rightPriceScale: { borderColor: borderCol },
      timeScale: {
        borderColor: borderCol,
        timeVisible: iv !== "1d",
        secondsVisible: false,
        tickMarkFormatter: (t) => fmtISTChart(t, iv === "1d"),
      },
    });

    const mainChart = window.LightweightCharts.createChart(mainEl, baseOpts(mainEl, mainEl.clientHeight || 340));
    const candles = mainChart.addCandlestickSeries({
      upColor: isDark ? "#10b981" : "#059669",
      downColor: isDark ? "#f43f5e" : "#e11d48",
      borderVisible: false,
      wickUpColor: isDark ? "#10b981" : "#059669",
      wickDownColor: isDark ? "#f43f5e" : "#e11d48",
      priceFormat: { type: "price", precision: dec, minMove: Math.pow(10, -dec) },
    });
    candles.setData(chartData.candles || []);

    if (state.indicators.vol) {
      const vol = mainChart.addHistogramSeries({
        priceFormat: { type: "volume" },
        priceScaleId: "",
        scaleMargins: { top: 0.82, bottom: 0 },
      });
      vol.setData((chartData.candles || []).map((c) => ({
        time: c.time,
        value: c.volume,
        color: c.close >= c.open ? "rgba(16,185,129,0.28)" : "rgba(244,63,94,0.28)",
      })));
    }

    if (state.indicators.ema20 && chartData.ema20?.length) {
      const s = mainChart.addLineSeries({ color: "#38bdf8", lineWidth: 1.6, title: "EMA 20", priceLineVisible: false });
      s.setData(chartData.ema20);
    }
    if (state.indicators.ema50 && chartData.ema50?.length) {
      const s = mainChart.addLineSeries({ color: "#f59e0b", lineWidth: 1.6, title: "EMA 50", priceLineVisible: false });
      s.setData(chartData.ema50);
    }
    if (state.indicators.bb && chartData.bb?.upper?.length) {
      const up = mainChart.addLineSeries({ color: "rgba(129,140,248,0.65)", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      const lo = mainChart.addLineSeries({ color: "rgba(129,140,248,0.65)", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      up.setData(chartData.bb.upper);
      lo.setData(chartData.bb.lower);
    }

    // Skill Overlays: Opening Range High/Low + Stop Loss + Profit Target
    if (state.indicators.levels) {
      const entryDoc = state.data?.entry?.symbol === symbol ? state.data.entry : null;
      const planDoc = state.data?.plan?.symbol === symbol ? state.data.plan : null;
      if (entryDoc?.opening_range) {
        candles.createPriceLine({ price: entryDoc.opening_range.high, color: "#38bdf8", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "OR High" });
        candles.createPriceLine({ price: entryDoc.opening_range.low, color: "#38bdf8", lineWidth: 1, lineStyle: 3, axisLabelVisible: true, title: "OR Low" });
      }
      if (planDoc) {
        candles.createPriceLine({ price: planDoc.stop, color: "#f43f5e", lineWidth: 2, lineStyle: 0, axisLabelVisible: true, title: "STOP" });
        candles.createPriceLine({ price: planDoc.target, color: "#10b981", lineWidth: 2, lineStyle: 0, axisLabelVisible: true, title: "TARGET" });
      }
    }

    // Crosshair OHLC readout
    mainChart.subscribeCrosshairMove((param) => {
      const out = $(ohlcId);
      if (!out) return;
      const bar = param?.seriesData?.get(candles);
      if (bar) {
        out.innerHTML = `<strong>${esc(symbol)}</strong> O ${bar.open.toFixed(dec)} · H ${bar.high.toFixed(dec)} · L ${bar.low.toFixed(dec)} · C ${bar.close.toFixed(dec)}`;
      }
    });

    let rsiChart = null;
    if (rsiEl) {
      rsiEl.classList.toggle("hidden", !state.indicators.rsi);
      if (state.indicators.rsi && chartData.rsi14?.length) {
        rsiChart = window.LightweightCharts.createChart(rsiEl, Object.assign(baseOpts(rsiEl, rsiEl.clientHeight || 96), {
          timeScale: { visible: false },
        }));
        const rsiSeries = rsiChart.addLineSeries({ color: "#a78bfa", lineWidth: 1.6, title: "RSI 14", priceLineVisible: false });
        rsiSeries.setData(chartData.rsi14);
        rsiSeries.createPriceLine({ price: 70, color: "rgba(244,63,94,0.45)", lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
        rsiSeries.createPriceLine({ price: 30, color: "rgba(16,185,129,0.45)", lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
        mainChart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
          if (range) rsiChart.timeScale().setVisibleLogicalRange(range);
        });
      }
    }

    mainChart.timeScale().fitContent();
    const ro = new ResizeObserver(() => {
      if (mainEl.clientWidth > 0) mainChart.applyOptions({ width: mainEl.clientWidth });
      if (rsiChart && rsiEl.clientWidth > 0) rsiChart.applyOptions({ width: rsiEl.clientWidth });
    });
    ro.observe(mainEl);
    state.lwcInstances[mainId] = { main: mainChart, rsi: rsiChart, ro };
  }

  // ---------------- Exit Plan ----------------

  function renderExit(plan) {
    if (!plan || plan.symbol !== state.symbol) {
      $("ex-entry").textContent = "—"; $("ex-stop").textContent = "—"; $("ex-target").textContent = "—";
      $("exMeta").textContent = "Set stop & target before sizing.";
      return;
    }
    const dec = plan.decimals ?? instOf(plan.symbol).decimals;
    $("ex-entry").textContent = fmtPx(plan.entry, dec);
    $("ex-stop").textContent = fmtPx(plan.stop, dec);
    $("ex-target").textContent = fmtPx(plan.target, dec);

    const rr = Math.max(0.2, Number(plan.reward_risk || 1));
    const riskPct = Math.round((1 / (1 + rr)) * 100);
    $("exRiskSeg").style.width = riskPct + "%";
    $("exRewardSeg").style.width = (100 - riskPct) + "%";
    $("exRiskSeg").textContent = `RISK ${plan.risk_pips} pips`;
    $("exRewardSeg").textContent = `REWARD ${rr.toFixed(1)}R`;
    $("exMeta").textContent = `${plan.side.toUpperCase()} · ${plan.stop_label} · Flat by ${plan.flat_by}`;
  }

  // ---------------- Time Machine ----------------

  function renderTimemachine(tm) {
    if (!tm || !tm.mc || tm.plan?.symbol !== state.symbol) {
      $("tm-t").textContent = "—"; $("tm-s").textContent = "—"; $("tm-n").textContent = "—"; $("tm-r").textContent = "—";
      $("tmVerdict").textContent = "Run Replay to evaluate statistical odds for the current trade plan.";
      $("tmHistory").textContent = "";
      $("tmFanSvg").innerHTML = ""; $("tmHistSvg").innerHTML = "";
      $("tmChartEmpty").classList.remove("hidden");
      return;
    }
    const mc = tm.mc;
    const dec = tm.plan?.decimals ?? instOf(state.symbol).decimals;
    $("tm-t").textContent = (mc.p_target * 100).toFixed(1) + "%";
    $("tm-s").textContent = (mc.p_stop * 100).toFixed(1) + "%";
    $("tm-n").textContent = (mc.p_neither * 100).toFixed(1) + "%";
    $("tm-r").textContent = (mc.avg_R >= 0 ? "+" : "") + Number(mc.avg_R).toFixed(3);
    $("tmVerdict").textContent = tm.verdict || "";

    const h = tm.history || {};
    const histTxt = h.triggered
      ? `History (${h.sessions}d): ${h.triggered} setups → ${h.target}T / ${h.stop}S / ${h.close} open (Avg R ${h.avg_R >= 0 ? "+" : ""}${Number(h.avg_R).toFixed(3)})`
      : "No prior triggered sessions in 45d window.";
    $("tmHistory").textContent = `${histTxt} · Seed ${mc.seed} · Median ${fmtPx(mc.median_close, dec)} (${fmtPx(mc.p5_close, dec)}–${fmtPx(mc.p95_close, dec)})`;

    renderTmFan(tm, dec);
    renderTmHist(tm, dec);
  }

  function renderTmFan(tm, dec) {
    const svg = $("tmFanSvg");
    const empty = $("tmChartEmpty");
    const bands = tm.mc?.bands || [];
    if (!bands.length) { svg.innerHTML = ""; empty.classList.remove("hidden"); return; }
    empty.classList.add("hidden");

    const isDark = state.theme === "dark";
    const accent = isDark ? "#38bdf8" : "#0284c7";
    const good = isDark ? "#10b981" : "#059669";
    const bad = isDark ? "#f43f5e" : "#e11d48";
    const grid = isDark ? "rgba(148,163,184,0.10)" : "rgba(15,23,42,0.08)";

    const W = 460, H = 190, PAD_L = 8, PAD_R = 62, PAD_T = 12, PAD_B = 14;
    const plotW = W - PAD_L - PAD_R, plotH = H - PAD_T - PAD_B;
    const plan = tm.plan || {};
    const vals = [];
    bands.forEach((b) => vals.push(b[0], b[4]));
    if (plan.stop) vals.push(plan.stop);
    if (plan.target) vals.push(plan.target);
    const minP = Math.min(...vals), maxP = Math.max(...vals);
    const pad = Math.max((maxP - minP) * 0.05, 1e-6);
    const lo = minP - pad, hi = maxP + pad, span = hi - lo;
    const xOf = (i) => PAD_L + (i / Math.max(1, bands.length - 1)) * plotW;
    const yOf = (p) => PAD_T + ((hi - p) / span) * plotH;
    const poly = (a, b) => [...bands.map((r, i) => `${xOf(i).toFixed(1)},${yOf(r[b]).toFixed(1)}`), ...bands.map((r, i) => `${xOf(i).toFixed(1)},${yOf(r[a]).toFixed(1)}`).reverse()].join(" ");
    const med = bands.map((r, i) => `${xOf(i).toFixed(1)},${yOf(r[2]).toFixed(1)}`).join(" ");

    let html = "";
    [lo, (lo + hi) / 2, hi].forEach((p) => {
      const y = yOf(p);
      html += `<line x1="${PAD_L}" y1="${y}" x2="${W - PAD_R}" y2="${y}" stroke="${grid}" />`;
      html += `<text x="${W - PAD_R + 5}" y="${y + 3}" fill="#64748b" font-size="9.5" font-family="JetBrains Mono, monospace">${p.toFixed(dec)}</text>`;
    });
    html += `<polygon points="${poly(0, 4)}" fill="rgba(56,189,248,0.14)" />`;
    html += `<polygon points="${poly(1, 3)}" fill="rgba(56,189,248,0.24)" />`;
    html += `<polyline points="${med}" fill="none" stroke="${accent}" stroke-width="2" />`;
    if (plan.target) html += `<line x1="${PAD_L}" y1="${yOf(plan.target)}" x2="${W - PAD_R}" y2="${yOf(plan.target)}" stroke="${good}" stroke-width="1.3" stroke-dasharray="4,3" />`;
    if (plan.stop) html += `<line x1="${PAD_L}" y1="${yOf(plan.stop)}" x2="${W - PAD_R}" y2="${yOf(plan.stop)}" stroke="${bad}" stroke-width="1.3" stroke-dasharray="4,3" />`;
    svg.innerHTML = html;
  }

  function renderTmHist(tm, dec) {
    const svg = $("tmHistSvg");
    const h = tm.mc?.hist;
    const bins = h?.bins;
    if (!bins || !bins.length) { svg.innerHTML = ""; return; }
    const W = 200, H = 190, PAD_T = 20, PAD_B = 20, PAD_X = 8;
    const maxC = Math.max(...bins, 1);
    const entry = tm.plan?.entry || 0;
    const side = tm.plan?.side || "buy";
    const lo = Number(h.lo), hi = Number(h.hi), stepP = (hi - lo) / bins.length;
    const bw = (W - PAD_X * 2) / bins.length;
    let html = `<text x="${W / 2}" y="12" text-anchor="middle" fill="#64748b" font-size="9.5" font-family="JetBrains Mono, monospace">Close Distribution</text>`;
    bins.forEach((c, i) => {
      const bh = ((c || 0) / maxC) * (H - PAD_T - PAD_B);
      const x = PAD_X + i * bw;
      const y = H - PAD_B - bh;
      const mid = lo + (i + 0.5) * stepP;
      const win = side === "buy" ? mid >= entry : mid <= entry;
      html += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(1.5, bw - 1).toFixed(1)}" height="${bh.toFixed(1)}" fill="${win ? "rgba(16,185,129,0.78)" : "rgba(244,63,94,0.78)"}" rx="1" />`;
    });
    html += `<text x="${PAD_X}" y="${H - 5}" fill="#64748b" font-size="8.5" font-family="JetBrains Mono, monospace">${lo.toFixed(dec > 2 ? 2 : 0)}</text>`;
    html += `<text x="${W - PAD_X}" y="${H - 5}" text-anchor="end" fill="#64748b" font-size="8.5" font-family="JetBrains Mono, monospace">${hi.toFixed(dec > 2 ? 2 : 0)}</text>`;
    svg.innerHTML = html;
  }

  // ---------------- Sizing & Risk ----------------

  function renderSizingAndRisk(ordersDoc, risk, cfg) {
    const sz = ordersDoc?.sizing;
    if (sz && sz.symbol === state.symbol) {
      $("sz-qty").textContent = sz.refusal ? "REFUSED" : `${sz.qty} ${sz.unit} (${sz.lots} lots)`;
      $("sz-bind").textContent = sz.refusal || `Notional ${fmtUsd(sz.notional_usd)} · Max loss ${fmtUsd(sz.max_loss)} · Bound by ${sz.bound_by}`;
      $("limitsList").innerHTML = (sz.limits || []).map((l) => `
        <div class="limit-chip ${l.binds ? "binds" : ""}">
          <div class="limit-chip-top"><span>${esc(l.name)}</span><span>${l.qty} (${l.lots}L)</span></div>
          <div class="limit-chip-sub">${esc(l.how)}</div>
        </div>
      `).join("");
    } else {
      $("sz-qty").textContent = "—";
      $("sz-bind").textContent = `Equity ${fmtUsd(cfg?.budget || 10000)} · Max risk ${fmtUsd(cfg?.max_loss_per_trade_usd || 100)}`;
      $("limitsList").innerHTML = "";
    }

    const maxT = cfg?.max_trades_per_day ?? 5;
    if (!risk) {
      $("rk-badge").textContent = "UNCHECKED";
      $("rk-badge").className = "pill neutral lg";
      $("rk-meta").textContent = `Daily: 0 / ${maxT} trades`;
      $("riskMessages").innerHTML = "";
      return;
    }
    const pass = (risk.block || 0) === 0 && (risk.pass || 0) > 0;
    $("rk-badge").textContent = pass ? "PASS" : "BLOCK";
    $("rk-badge").className = "pill lg " + (pass ? "good" : "bad");
    $("rk-meta").textContent = `Daily: ${risk.today?.entries_placed ?? 0}/${maxT} · Risk ${fmtUsd(risk.today?.loss_at_risk ?? 0)}/${fmtUsd(cfg?.max_daily_loss_usd ?? 300)}`;
    const msgs = [];
    (risk.results || []).forEach((r) => {
      (r.reasons || []).forEach((x) => msgs.push(`<div class="bad">✗ ${esc(x)}</div>`));
      (r.warnings || []).forEach((x) => msgs.push(`<div class="warn">⚠ ${esc(x)}</div>`));
      (r.info || []).forEach((x) => msgs.push(`<div>• ${esc(x)}</div>`));
    });
    $("riskMessages").innerHTML = msgs.join("");
  }

  // ---------------- Broker ----------------

  function renderBroker(ordersDoc, riskDoc, brokerDoc, portfolio) {
    const orders = ordersDoc?.orders || [];
    const r0 = riskDoc?.results?.[0];
    const pass = r0 && r0.verdict === "PASS";
    const approved = state.ticket?.approved;

    if (!orders.length) {
      $("ticketSummary").textContent = "Build & validate a trade plan first.";
      $("g1Status").textContent = "Waiting for Risk PASS";
    } else {
      const o = orders[0];
      $("ticketSummary").innerHTML = `<strong>${o.side.toUpperCase()} ${o.qty} ${esc(o.unit || "")} ${esc(o.symbol)}</strong> (${o.lots ?? ""} lots) · SL <strong>${esc(o.stop_loss_stop_price || "—")}</strong> · TP <strong>${esc(o.take_profit_limit_price || "—")}</strong>`;
      $("g1Status").innerHTML = pass
        ? `<span class="good">PASS · READY (${esc(r0.fingerprint)})</span>`
        : `<span class="bad">${esc(r0?.reasons?.[0] || "Run Size & Check")}</span>`;
    }
    if (approved) $("yesInput").value = "yes";
  }

  // ---------------- Alerts & News ----------------

  function renderAlerts(alertsDoc, alertsState, prices) {
    const px = prices?.prices?.[state.symbol];
    const dec = instOf(state.symbol).decimals;
    $("miniAlertQuote").textContent = px ? `${state.symbol}: ${fmtPx(px, dec)} (Yahoo delayed)` : "Live quotes & macro feed";

    const rules = alertsDoc?.rules || [];
    const miniHtml = rules.slice(0, 4).map((r) => {
      const st = alertsState?.[r.id];
      return `<div class="mini-row">
        <span><strong>${esc(r.symbol)}</strong> ${esc(r.type)} ${esc(r.price ?? r.pct ?? "")}</span>
        <span class="pill sm ${st?.triggered_at ? "warn" : "neutral"}">${st?.triggered_at ? "RANG" : "WATCH"}</span>
      </div>`;
    }).join("");
    $("miniAlerts").innerHTML = miniHtml || `<div class="sub">No active alerts. Click + Plan Alerts after sizing.</div>`;

    $("alertsFullList").innerHTML = rules.length ? rules.map((r) => {
      const st = alertsState?.[r.id];
      return `<div class="alert-card ${st?.triggered_at ? "rang" : ""}">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>${esc(r.symbol)} · ${esc(r.type)} ${esc(r.price ?? r.pct ?? "")}</strong>
          <div style="display:flex;gap:6px;">
            <span class="pill sm ${st?.triggered_at ? "warn" : "neutral"}">${st?.triggered_at ? "RANG" : "WATCH"}</span>
            <button type="button" class="btn btn-outline sm" data-del-alert="${esc(r.id)}">Remove</button>
          </div>
        </div>
        <div class="sub">${esc(st?.message || r.note || "")}</div>
      </div>`;
    }).join("") : `<div class="sub">No alert rules created yet.</div>`;

    $("alertsFullList").querySelectorAll("button[data-del-alert]").forEach((b) => {
      b.addEventListener("click", () => runAlerts("delete", { id: b.dataset.delAlert }));
    });
  }

  function renderNews(news) {
    const items = news?.items || [];
    $("miniNews").innerHTML = items.slice(0, 3).map((it) => `
      <div class="mini-row" style="display:block;">
        <a href="${esc(it.link)}" target="_blank" rel="noopener">${esc(it.title)}</a>
        <div class="sub">${esc(it.time)} ${(it.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join(" ")}</div>
      </div>
    `).join("") || `<div class="sub">No recent headlines for ${esc(state.symbol)}.</div>`;

    $("newsFeedFull").innerHTML = items.length ? items.map((it) => `
      <div class="news-card">
        <a href="${esc(it.link)}" target="_blank" rel="noopener">${esc(it.title)}</a>
        <div class="news-tags">
          <span>${esc(it.source)}</span>
          <span>${esc(it.time)}</span>
          ${(it.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}
        </div>
      </div>
    `).join("") : `<div class="sub">No recent headlines returned for ${esc(state.symbol)}.</div>`;
  }

  // ---------------- Scanner & Portfolio Tabs ----------------

  function renderScannerTable(wl) {
    const body = $("scannerTableBody");
    const rows = wl?.rows || [];
    if (wl?.as_of) $("scannerMeta").textContent = `Scanned ${wl.scanned}/${wl.universe} pairs · Session start ${wl.session_start} · Updated ${wl.as_of}`;
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="8" style="text-align:center;color:var(--muted);padding:24px;">Click Scan All 13 Pairs to load live prices & setups.</td></tr>`;
      return;
    }
    body.innerHTML = rows.map((r) => {
      const dec = r.decimals ?? 2;
      const setups = (r.setups || []).map((s) => `<span class="pill sm ${s.includes("Short") || s.includes("Overbought") ? "bad" : "good"}">${esc(s)}</span>`).join(" ");
      return `<tr>
        <td><strong>${esc(r.symbol)}</strong></td>
        <td>${esc(r.category)}</td>
        <td class="num">${fmtPx(r.price, dec)}</td>
        <td class="num ${r.chg_pct >= 0 ? "good" : "bad"}">${r.chg_pct !== undefined ? (r.chg_pct >= 0 ? "+" : "") + r.chg_pct.toFixed(2) + "%" : "—"}</td>
        <td class="num">${r.or_low !== null ? `${fmtPx(r.or_low, dec)} – ${fmtPx(r.or_high, dec)}` : "—"}</td>
        <td class="num">${r.rsi ?? "—"}</td>
        <td>${setups || '<span class="sub">Ranging</span>'}</td>
        <td class="num"><button type="button" class="btn btn-soft sm" data-analyze-sym="${esc(r.symbol)}">Analyze</button></td>
      </tr>`;
    }).join("");

    body.querySelectorAll("button[data-analyze-sym]").forEach((b) => {
      b.addEventListener("click", () => {
        switchTab("workspace");
        selectSymbol(b.dataset.analyzeSym);
      });
    });
  }

  // ---------------- Strategy Backtester & Interactive Practice Simulator ----------------

  function populateBacktestSymbols(instruments) {
    const sel = $("btSymbol");
    if (!sel || sel.options.length || !(instruments || []).length) return;
    sel.innerHTML = instruments.map((i) => `<option value="${esc(i.symbol)}">${esc(i.symbol)} (${esc(i.category)})</option>`).join("");
    sel.value = state.symbol;
  }

  function renderBacktestResult(res) {
    if (!res) return;
    const dec = res.decimals ?? 2;
    const pnlEl = $("bt-pnl");
    if (pnlEl) {
      pnlEl.textContent = (res.net_pnl_usd >= 0 ? "+" : "") + fmtUsd(res.net_pnl_usd);
      pnlEl.className = "kpi-v " + (res.net_pnl_usd >= 0 ? "good" : "bad");
    }
    setText("bt-wr", `${res.win_rate}% (${res.wins}W / ${res.losses}L)`);
    setText("bt-pf", String(res.profit_factor));
    const expEl = $("bt-exp");
    if (expEl) {
      expEl.textContent = `${res.expectancy_usd >= 0 ? "+" : ""}${fmtUsd(res.expectancy_usd)} (${res.expectancy_r}R)`;
      expEl.className = "kpi-v " + (res.expectancy_usd >= 0 ? "good" : "bad");
    }
    setText("bt-dd", `-${fmtUsd(res.max_drawdown_usd)} (${res.max_drawdown_pct}%)`);
    setText("bt-cnt", `${res.total_trades} / ${res.bars_tested} bars`);

    const svg = $("btEquitySvg");
    const empty = $("btEquityEmpty");
    const eq = res.equity_curve || [];
    if (svg && empty) {
      if (eq.length < 2) {
        svg.innerHTML = "";
        empty.classList.remove("hidden");
      } else {
        empty.classList.add("hidden");
        const isDark = state.theme === "dark";
        const accent = isDark ? "#38bdf8" : "#0284c7";
        const good = isDark ? "#10b981" : "#059669";
        const bad = isDark ? "#f43f5e" : "#e11d48";
        const grid = isDark ? "rgba(148,163,184,0.10)" : "rgba(15,23,42,0.08)";
        const W = 820, H = 240, PAD_L = 58, PAD_R = 16, PAD_T = 16, PAD_B = 20;
        const plotW = W - PAD_L - PAD_R, plotH = H - PAD_T - PAD_B;
        const vals = eq.map((p) => p.equity);
        const minE = Math.min(...vals), maxE = Math.max(...vals);
        const pad = Math.max((maxE - minE) * 0.1, 10);
        const lo = minE - pad, hi = maxE + pad, span = hi - lo;
        const xOf = (i) => PAD_L + (i / Math.max(1, eq.length - 1)) * plotW;
        const yOf = (v) => PAD_T + ((hi - v) / span) * plotH;
        let html = "";
        [lo, (lo + hi) / 2, hi].forEach((v) => {
          const y = yOf(v);
          html += `<line x1="${PAD_L}" y1="${y}" x2="${W - PAD_R}" y2="${y}" stroke="${grid}" />`;
          html += `<text x="6" y="${y + 4}" fill="#64748b" font-size="10" font-family="JetBrains Mono, monospace">$${Math.round(v).toLocaleString()}</text>`;
        });
        const pts = eq.map((p, i) => `${xOf(i).toFixed(1)},${yOf(p.equity).toFixed(1)}`).join(" ");
        const lineCol = res.net_pnl_usd >= 0 ? good : bad;
        html += `<polyline points="${pts}" fill="none" stroke="${lineCol}" stroke-width="2.5" />`;
        html += `<circle cx="${xOf(eq.length - 1).toFixed(1)}" cy="${yOf(eq[eq.length - 1].equity).toFixed(1)}" r="4" fill="${accent}" />`;
        svg.innerHTML = html;
      }
    }

    const trades = res.trades || [];
    setHtml("btTradesBody", trades.length ? trades.map((t) => {
      const rVal = Number(t.pnl_r ?? t.r ?? 0);
      const pVal = Number(t.pnl_usd ?? t.pnl ?? 0);
      return `
      <tr>
        <td>${esc(t.open_ist)}</td>
        <td>${esc(t.close_ist)}</td>
        <td class="${t.side === "buy" ? "good" : "bad"}">${esc(t.side.toUpperCase())}</td>
        <td class="num">${fmtPx(t.entry, dec)}</td>
        <td class="num bad">${fmtPx(t.stop, dec)}</td>
        <td class="num good">${fmtPx(t.target, dec)}</td>
        <td class="num">${fmtPx(t.exit, dec)}</td>
        <td class="num ${rVal >= 0 ? "good" : "bad"}">${rVal >= 0 ? "+" : ""}${rVal.toFixed(2)}R</td>
        <td class="num ${pVal >= 0 ? "good" : "bad"}">${pVal >= 0 ? "+" : ""}${fmtUsd(pVal)}</td>
      </tr>
    `;
    }).join("") : `<tr><td colspan="9" style="text-align:center;color:var(--muted);padding:18px;">No trades triggered for this rule &amp; timeframe. Try 15m or another strategy.</td></tr>`);
  }

  async function runBacktest() {
    const btn = $("btnRunBacktest");
    setBusy(btn, true);
    try {
      const data = await api("/api/backtest", {
        symbol: $("btSymbol")?.value || state.symbol,
        interval: $("btInterval")?.value || "15m",
        strategy: $("btStrategy")?.value || "ema_cross",
        direction: $("btDir")?.value || "both",
        initial_capital: Number($("btCapital")?.value || 10000),
        risk_usd: Number($("btRisk")?.value || 100),
        rr: Number($("btRR")?.value || 2),
      });
      renderBacktestResult(data.result);
      toast(`Backtest finished: ${data.result.symbol} (${data.result.total_trades} trades)`);
    } catch (e) { toast(e.message, true); }
    finally { setBusy(btn, false); }
  }

  function updatePracticeStats() {
    const pr = state.practice;
    const bar = pr.allCandles[pr.cursor - 1];
    let flt = 0;
    if (pr.pos && bar) {
      const movePct = pr.pos.side === "buy"
        ? (bar.close - pr.pos.entry) / pr.pos.entry
        : (pr.pos.entry - bar.close) / pr.pos.entry;
      flt = movePct * pr.pos.notional;
    }
    setText("pr-sim-eq", fmtUsd(pr.equity + flt));
    setText("pr-sim-pos", pr.pos ? `${pr.pos.side.toUpperCase()} @ ${fmtPx(pr.pos.entry, instOf(state.symbol).decimals)}` : "Flat");
    const fltEl = $("pr-sim-float");
    if (fltEl) {
      fltEl.textContent = (flt >= 0 ? "+" : "") + fmtUsd(flt);
      fltEl.className = "kpi-v " + (flt >= 0 ? "good" : "bad");
    }
    setText("pr-sim-rec", `${pr.wins}W / ${pr.losses}L`);
  }

  async function loadPracticeChart() {
    const mount = $("prChartMount");
    if (!mount || !window.LightweightCharts) return;
    stopPracticePlay();
    const sym = $("btSymbol")?.value || state.symbol;
    const iv = $("btInterval")?.value || "15m";
    try {
      const data = await api(`/api/chart?symbol=${encodeURIComponent(sym)}&interval=${encodeURIComponent(iv)}`);
      const candles = data.candles || [];
      if (candles.length < 30) { toast("Not enough bars for practice replay", true); return; }
      const pr = state.practice;
      if (pr.chart) {
        try { pr.ro?.disconnect(); pr.chart.remove(); } catch (_) {}
      }
      const isDark = state.theme === "dark";
      const dec = data.decimals ?? 2;
      pr.chart = window.LightweightCharts.createChart(mount, {
        width: mount.clientWidth || 620,
        height: 310,
        layout: { background: { color: isDark ? "#0b101b" : "#f8fafc" }, textColor: isDark ? "#94a3b8" : "#475569", fontFamily: "JetBrains Mono, monospace", fontSize: 11 },
        grid: { vertLines: { color: isDark ? "rgba(148,163,184,0.08)" : "rgba(15,23,42,0.06)" }, horzLines: { color: isDark ? "rgba(148,163,184,0.08)" : "rgba(15,23,42,0.06)" } },
        localization: { timeFormatter: (t) => fmtISTChart(t, true) + " IST" },
        timeScale: { timeVisible: true, secondsVisible: false, tickMarkFormatter: (t) => fmtISTChart(t, iv === "1d") },
      });
      pr.series = pr.chart.addCandlestickSeries({
        upColor: isDark ? "#10b981" : "#059669",
        downColor: isDark ? "#f43f5e" : "#e11d48",
        borderVisible: false,
        wickUpColor: isDark ? "#10b981" : "#059669",
        wickDownColor: isDark ? "#f43f5e" : "#e11d48",
        priceFormat: { type: "price", precision: dec, minMove: Math.pow(10, -dec) },
      });
      pr.ro = new ResizeObserver(() => { if (mount.clientWidth > 50) pr.chart.applyOptions({ width: mount.clientWidth }); });
      pr.ro.observe(mount);

      pr.allCandles = candles;
      pr.cursor = Math.max(25, Math.floor(candles.length * 0.45));
      pr.equity = Number($("btCapital")?.value || 10000);
      pr.pos = null;
      pr.wins = 0;
      pr.losses = 0;
      pr.series.setData(candles.slice(0, pr.cursor));
      pr.chart.timeScale().fitContent();
      updatePracticeStats();
      toast(`Practice chart loaded: ${sym} ${iv} (${pr.cursor}/${candles.length} bars)`);
    } catch (e) { toast(e.message, true); }
  }

  function stepPracticeBar() {
    const pr = state.practice;
    if (!pr.series || !pr.allCandles.length) return;
    if (pr.cursor >= pr.allCandles.length) {
      stopPracticePlay();
      toast("Reached end of practice replay history");
      return;
    }
    const bar = pr.allCandles[pr.cursor];
    pr.cursor += 1;
    pr.series.update(bar);
    updatePracticeStats();
  }

  function stopPracticePlay() {
    const pr = state.practice;
    if (pr.playTimer) {
      clearInterval(pr.playTimer);
      pr.playTimer = null;
      setText("btnPrPlay", "▶ Auto Play");
    }
  }

  function togglePracticePlay() {
    const pr = state.practice;
    if (!pr.allCandles.length) { loadPracticeChart(); return; }
    if (pr.playTimer) {
      stopPracticePlay();
    } else {
      pr.playTimer = setInterval(stepPracticeBar, 450);
      setText("btnPrPlay", "⏸ Pause");
    }
  }

  function openPracticeTrade(side) {
    const pr = state.practice;
    const bar = pr.allCandles[pr.cursor - 1];
    if (!bar) { toast("Load Practice Chart first", true); return; }
    if (pr.pos) closePracticePosition();
    const riskUsd = Number($("btRisk")?.value || 100);
    pr.pos = { side, entry: bar.close, notional: riskUsd * 100 };
    updatePracticeStats();
  }

  function closePracticePosition() {
    const pr = state.practice;
    const bar = pr.allCandles[pr.cursor - 1];
    if (!pr.pos || !bar) return;
    const movePct = pr.pos.side === "buy"
      ? (bar.close - pr.pos.entry) / pr.pos.entry
      : (pr.pos.entry - bar.close) / pr.pos.entry;
    const pnl = movePct * pr.pos.notional;
    pr.equity += pnl;
    if (pnl >= 0) pr.wins += 1; else pr.losses += 1;
    pr.pos = null;
    updatePracticeStats();
  }

  // ---------------- AI Intelligence, Analytics & Skills Hub ----------------

  function renderAI(ai) {
    if (!ai || ai.error) {
      if (ai?.error) $("aiThesisBox").textContent = ai.error;
      return;
    }
    const dec = ai.decimals ?? 2;
    const gradeCls = ai.score >= 78 ? "good" : (ai.score >= 60 ? "warn" : "bad");
    [$("aiGradeBadge"), $("aiDeepGrade")].forEach((el) => {
      if (!el) return;
      el.textContent = `${ai.grade} · ${ai.score}/100`;
      el.className = `ai-grade-pill ${el.id === "aiDeepGrade" ? "lg " : ""}${gradeCls}`;
    });
    $("aiRegimeLine").textContent = `${ai.symbol} · ${ai.regime} · ${ai.bias}`;
    $("aiThesisBox").textContent = ai.thesis;
    $("aiConfluenceChips").innerHTML = (ai.confluences || []).map((c) => `
      <span class="conf-chip ${c.passed ? "ok" : "no"}" title="${esc(c.detail)}">${c.passed ? "✓" : "✗"} ${esc(c.name)}</span>
    `).join("");

    $("aiDeepTitle").textContent = `AI Market Intelligence — ${ai.symbol}`;
    $("ai-regime").textContent = ai.regime;
    $("ai-bias").textContent = ai.bias;
    $("ai-bias").className = "kpi-v " + (ai.bias.includes("Bullish") ? "good" : "bad");
    $("ai-atr").textContent = `${ai.atr_pips} pips (${ai.bb_width_pct}%)`;
    $("ai-rsi").textContent = `${ai.rsi_5m} / ${ai.rsi_1h}`;
    $("ai-sr").textContent = `${fmtPx(ai.support_48h, dec)} – ${fmtPx(ai.resistance_48h, dec)}`;
    $("ai-inv").textContent = fmtPx(ai.invalidation, dec);
    $("aiDeepThesis").textContent = ai.thesis;
    $("aiConfluenceBody").innerHTML = (ai.confluences || []).map((c) => `
      <tr>
        <td><strong>${esc(c.name)}</strong></td>
        <td><span class="pill sm ${c.passed ? "good" : "bad"}">${c.passed ? "PASS" : "FAIL"}</span></td>
        <td>${esc(c.points)}</td>
        <td style="font-family:var(--sans);color:var(--text-2);">${esc(c.detail)}</td>
      </tr>
    `).join("");
  }

  function renderAnalytics(an) {
    if (!an) return;
    const pnlCls = an.net_pnl_usd >= 0 ? "good" : "bad";
    $("an-pnl").textContent = `${an.net_pnl_usd >= 0 ? "+" : ""}${fmtUsd(an.net_pnl_usd)}`;
    $("an-pnl").className = "kpi-v " + pnlCls;
    $("an-wr").textContent = `${an.win_rate}% (${an.wins}W/${an.losses}L)`;
    $("an-pf").textContent = an.profit_factor.toFixed(2);
    $("an-exp").textContent = `${an.expectancy_usd >= 0 ? "+" : ""}${fmtUsd(an.expectancy_usd)} (${an.expectancy_r >= 0 ? "+" : ""}${an.expectancy_r}R)`;
    $("an-dd").textContent = `-${fmtUsd(an.max_drawdown_usd)} (-${an.max_drawdown_pct}%)`;
    $("an-cnt").textContent = `${an.total_trades} · ${an.payoff_ratio.toFixed(2)}:1`;

    renderEquityCurveSvg(an);

    const renderBuckets = (bodyId, rows) => {
      const el = $(bodyId);
      if (!rows || !rows.length) {
        el.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:16px;">No closed trades yet.</td></tr>`;
        return;
      }
      el.innerHTML = rows.map((r) => `
        <tr>
          <td><strong>${esc(r.key)}</strong></td>
          <td class="num">${r.trades}</td>
          <td class="num">${r.win_rate}%</td>
          <td class="num">${r.profit_factor}</td>
          <td class="num ${r.avg_r >= 0 ? "good" : "bad"}">${r.avg_r >= 0 ? "+" : ""}${r.avg_r}R</td>
          <td class="num ${r.net_pnl >= 0 ? "good" : "bad"}">${r.net_pnl >= 0 ? "+" : ""}${fmtUsd(r.net_pnl)}</td>
        </tr>
      `).join("");
    };
    renderBuckets("anInstBody", an.by_instrument);
    renderBuckets("anSessBody", an.by_session);
  }

  function renderEquityCurveSvg(an) {
    const svg = $("equityCurveSvg");
    const empty = $("equityEmpty");
    const pts = an.equity_curve || [];
    if (pts.length < 2) {
      svg.innerHTML = "";
      empty.classList.remove("hidden");
      return;
    }
    empty.classList.add("hidden");
    const isDark = state.theme === "dark";
    const gridCol = isDark ? "rgba(148,163,184,0.10)" : "rgba(15,23,42,0.08)";
    const accent = isDark ? "#38bdf8" : "#0284c7";
    const bad = isDark ? "#f43f5e" : "#e11d48";
    const W = 820, H = 250, PAD_L = 12, PAD_R = 68, PAD_T = 14, EQ_H = 152, DD_TOP = 182, DD_H = 52;
    const plotW = W - PAD_L - PAD_R;

    const eqVals = pts.map((p) => p.equity);
    const minEq = Math.min(...eqVals), maxEq = Math.max(...eqVals);
    const spanEq = Math.max(10, maxEq - minEq);
    const xOf = (i) => PAD_L + (i / (pts.length - 1)) * plotW;
    const yEq = (v) => PAD_T + ((maxEq - v) / spanEq) * EQ_H;

    const minDd = Math.min(...pts.map((p) => p.dd_pct), -1);
    const yDd = (v) => DD_TOP + (Math.abs(v) / Math.max(1, Math.abs(minDd))) * DD_H;

    let html = "";
    [minEq, (minEq + maxEq) / 2, maxEq].forEach((v) => {
      const y = yEq(v);
      html += `<line x1="${PAD_L}" y1="${y}" x2="${W - PAD_R}" y2="${y}" stroke="${gridCol}" />`;
      html += `<text x="${W - PAD_R + 6}" y="${y + 3}" fill="#64748b" font-size="9.5" font-family="JetBrains Mono, monospace">$${v.toFixed(0)}</text>`;
    });

    const eqPoly = pts.map((p, i) => `${xOf(i).toFixed(1)},${yEq(p.equity).toFixed(1)}`).join(" ");
    const eqArea = `${PAD_L},${PAD_T + EQ_H} ${eqPoly} ${W - PAD_R},${PAD_T + EQ_H}`;
    html += `<polygon points="${eqArea}" fill="rgba(56,189,248,0.12)" />`;
    html += `<polyline points="${eqPoly}" fill="none" stroke="${accent}" stroke-width="2" />`;

    // Underwater Drawdown Sub-chart
    html += `<line x1="${PAD_L}" y1="${DD_TOP}" x2="${W - PAD_R}" y2="${DD_TOP}" stroke="${gridCol}" />`;
    html += `<text x="${W - PAD_R + 6}" y="${DD_TOP + 10}" fill="${bad}" font-size="9" font-family="JetBrains Mono, monospace">DD ${minDd.toFixed(1)}%</text>`;
    const ddPoly = pts.map((p, i) => `${xOf(i).toFixed(1)},${yDd(p.dd_pct).toFixed(1)}`).join(" ");
    const ddArea = `${PAD_L},${DD_TOP} ${ddPoly} ${W - PAD_R},${DD_TOP}`;
    html += `<polygon points="${ddArea}" fill="rgba(244,63,94,0.22)" />`;
    html += `<polyline points="${ddPoly}" fill="none" stroke="${bad}" stroke-width="1.3" />`;
    svg.innerHTML = html;
  }

  // (Prop Firm Risk Monitor card removed as requested — Top 30 selector shows selected firm rules & offers)

  function renderSkillsHub(hub) {
    if (!hub) return;
    $("sk-paper").textContent = hub.paper_mode ? "ACTIVE (PAPER)" : "LIVE CONFIG";
    const sc = hub.scanner_status || {};
    $("sk-scanner").textContent = `${sc.scanned}/${sc.universe} pairs (${sc.hits} setups)`;
    const al = hub.alert_status || {};
    $("sk-alerts").textContent = `${al.rules} watching · ${al.rang} rang`;
    $("sk-logs-cnt").textContent = (hub.logs || []).length;

    $("skillsMatrixBody").innerHTML = (hub.skills || []).map((s) => {
      const stCls = s.last_status === "OK" ? "good" : (s.last_status === "ERR" ? "bad" : "neutral");
      return `<tr>
        <td>${esc(s.num)}</td>
        <td><strong>${esc(s.id)}</strong><div class="sub">${esc(s.name)}</div></td>
        <td><span class="pill sm ${s.scope.includes("FX") ? "accent" : "neutral"}">${esc(s.scope)}</span></td>
        <td style="font-family:var(--sans);color:var(--text-2);">${esc(s.desc)}</td>
        <td>${esc(s.last_at)}${s.duration_ms !== null && s.duration_ms !== undefined ? ` (${s.duration_ms}ms)` : ""}</td>
        <td><span class="pill sm ${stCls}">${esc(s.last_status)}</span></td>
        <td class="num"><button type="button" class="btn btn-soft sm" data-run-skill="${esc(s.id)}">Run</button></td>
      </tr>`;
    }).join("");

    $("skillsMatrixBody").querySelectorAll("button[data-run-skill]").forEach((b) => {
      b.addEventListener("click", async () => {
        setBusy(b, true);
        try {
          const data = await api("/api/skills/run", { skill_id: b.dataset.runSkill, symbol: state.symbol, session: $("sessionSelect").value });
          renderAll(data.state);
          toast(`${b.dataset.runSkill}: ${data.result?.log?.summary || "done"}`, !data.result?.ok);
        } catch (e) { toast(e.message, true); }
        finally { setBusy(b, false); }
      });
    });

    $("skillLogsList").innerHTML = (hub.logs || []).length ? hub.logs.map((l) => `
      <div class="log-row">
        <div style="display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:11.5px;">
          <span><span class="pill sm ${l.status === "OK" ? "good" : "bad"}">${esc(l.status)}</span> <strong>${esc(l.skill)}</strong> (${l.duration_ms}ms)</span>
          <span class="sub">${esc(l.at)}</span>
        </div>
        <div class="sub" style="margin-top:4px;">${esc(l.summary)}</div>
      </div>
    `).join("") : `<div class="sub">No skill runs logged yet.</div>`;
  }

  async function loadAnalytics(src = state.analyticsSource) {
    state.analyticsSource = src;
    try {
      const data = await api(`/api/analytics?source=${encodeURIComponent(src)}`);
      state.analyticsData = data;
      renderAnalytics(data);
    } catch (e) { toast("Analytics error: " + e.message, true); }
  }

  async function loadAI() {
    try {
      const data = await api("/api/ai", { symbol: state.symbol });
      state.aiData = data.result;
      renderAI(state.aiData);
    } catch (e) { toast("AI error: " + e.message, true); }
  }

  // ---------------- Actions ----------------

  function setSidebarCollapsed(collapsed) {
    state.sidebarCollapsed = !!collapsed;
    localStorage.setItem("fx_sidebar_collapsed", state.sidebarCollapsed ? "1" : "0");
    $("appShell")?.classList.toggle("sidebar-collapsed", state.sidebarCollapsed);
    setTimeout(() => { window.dispatchEvent(new Event("resize")); }, 300);
  }

  function switchTab(tabId) {
    state.activeTab = tabId;
    $("tabBar").querySelectorAll("button[data-tab]").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + tabId));
    if (tabId === "workspace" || tabId === "pro-chart") {
      renderActiveChart();
    } else if (tabId === "backtester") {
      if ($("btSymbol") && !$("btSymbol").value) $("btSymbol").value = state.symbol;
      if (!state.practice.allCandles.length) loadPracticeChart();
    } else if (tabId === "analytics") {
      if (!state.analyticsData) loadAnalytics();
      if (!state.aiData || state.aiData.symbol !== state.symbol) loadAI();
    } else if (tabId === "prop-firms") {
      if (!state.propDeals) loadPropDeals(false);
    }
  }

  async function selectSymbol(sym) {
    state.symbol = sym;
    state.lotUserEdited = false;
    if ($("btSymbol")) $("btSymbol").value = sym;
    syncLotDefaults(state.data);
    await analyzeAll();
  }

  async function analyzeAll() {
    const btn = $("btnAnalyzeAll");
    setBusy(btn, true);
    try {
      const data = await api("/api/analyze", {
        symbol: state.symbol,
        session: $("sessionSelect").value,
        interval: $("entryInterval").value,
        side: $("entrySide").value,
        stop_rule: $("exitStop").value,
        target_rule: $("exitTarget").value,
        replays: Number($("tmReplays").value || 5000),
        seed: Number($("tmSeed").value || 19),
      });
      state.news = data.results?.news;
      state.ticket = data.results?.broker?.tickets?.[0] || null;
      if (data.results?.ai) state.aiData = data.results.ai;
      state.lotUserEdited = false;
      renderAll(data.state);
      toast(`${state.symbol}: All tools updated`);
    } catch (e) { toast(e.message, true); }
    finally { setBusy(btn, false); }
  }

  async function runAlerts(action, extra = {}) {
    try {
      const data = await api("/api/alerts", Object.assign({ action, symbol: state.symbol }, extra));
      renderAll(data.state);
      if (data.result?.rings?.length) toast(data.result.rings[0].message);
    } catch (e) { toast(e.message, true); }
  }

  async function runBroker(action, extra = {}) {
    try {
      const data = await api("/api/broker", Object.assign({ action, index: 1 }, extra));
      state.ticket = data.result?.tickets?.[0] || null;
      renderAll(data.state);
      if (data.result?.message) toast(data.result.message, !data.result.ok);
    } catch (e) { toast(e.message, true); }
  }

  function initEvents() {
    applyTheme(state.theme);
    setSidebarCollapsed(state.sidebarCollapsed);
    setChartEngine(state.chartEngine);
    $("themeToggle")?.addEventListener("click", () => applyTheme(state.theme === "dark" ? "light" : "dark"));
    $("btnSidebarClose")?.addEventListener("click", () => setSidebarCollapsed(true));
    $("btnSidebarToggle")?.addEventListener("click", () => setSidebarCollapsed(!state.sidebarCollapsed));

    [$("chartEngineToggle"), $("proEngineToggle")].forEach((grp) => {
      if (!grp) return;
      grp.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => setChartEngine(b.dataset.engine)));
    });

    [$("lwcIndPills"), $("proLwcIndPills")].forEach((grp) => {
      if (!grp) return;
      grp.querySelectorAll("button[data-ind]").forEach((b) => {
        b.addEventListener("click", () => {
          const k = b.dataset.ind;
          state.indicators[k] = !state.indicators[k];
          document.querySelectorAll(`button[data-ind="${k}"]`).forEach((x) => x.classList.toggle("active", state.indicators[k]));
          renderActiveChart();
        });
      });
    });

    $("entryInterval").addEventListener("change", () => {
      if ($("proInterval")) $("proInterval").value = $("entryInterval").value;
      renderActiveChart();
    });
    if ($("proInterval")) {
      $("proInterval").addEventListener("change", () => {
        $("entryInterval").value = $("proInterval").value;
        renderActiveChart();
      });
    }

    $("tabBar").querySelectorAll("button[data-tab]").forEach((b) => {
      b.addEventListener("click", () => switchTab(b.dataset.tab));
    });

    $("catFilter").querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        state.category = b.dataset.cat;
        $("catFilter").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
        if (state.data) renderWatchlist(state.data.instruments, state.data.watchlist, state.data.prices);
      });
    });

    $("btnAnalyzeAll").addEventListener("click", analyzeAll);
    $("sessionSelect").addEventListener("change", analyzeAll);

    $("btnRefreshWatch").addEventListener("click", async () => {
      const data = await api("/api/scanner", { session: $("sessionSelect").value });
      renderAll(data.state);
      await syncQuotes();
      toast("Watchlist refreshed across all 15 pairs");
    });

    // Pair-locked Minimal Lot Calculator (Entry, Stop-Loss, Dollar Risk)
    ["lcEntry", "lcStop", "lcRiskUsd"].forEach((id) => {
      $(id)?.addEventListener("input", () => { state.lotUserEdited = true; runLotCalc(); });
    });
    $("btnApplyLot")?.addEventListener("click", async () => {
      const sym = state.symbol;
      const entry = Number($("lcEntry")?.value);
      const stop = Number($("lcStop")?.value);
      if (!entry || !stop || entry === stop) return;
      const side = stop < entry ? "buy" : "sell";
      await api("/api/exit", { symbol: sym, side, entry, stop_rule: `price:${stop}`, target_rule: $("exitTarget")?.value || "1.5R" });
      await api("/api/budget", {});
      const rk = await api("/api/risk", {});
      renderAll(rk.state);
      toast(`Applied ${sym} Lot Plan (${side.toUpperCase()} @ ${entry})`);
    });

    // Prop Firms Explorer & Live Deals
    $("pfTypeFilter")?.addEventListener("change", renderPropFirmsExplorer);
    $("pfFirmSelect")?.addEventListener("change", renderSelectedFirmProgram);
    $("pfProgramSelect")?.addEventListener("change", renderSelectedFirmProgram);
    $("pfSizeSelect")?.addEventListener("change", renderSelectedFirmProgram);
    $("btnRefreshDeals")?.addEventListener("click", async () => {
      const b = $("btnRefreshDeals"); setBusy(b, true);
      await loadPropDeals(true);
      setBusy(b, false);
    });

    // Strategy Backtester & Interactive Practice Simulator
    $("btnRunBacktest")?.addEventListener("click", runBacktest);
    $("btnPrLoad")?.addEventListener("click", loadPracticeChart);
    $("btnPrStep")?.addEventListener("click", stepPracticeBar);
    $("btnPrPlay")?.addEventListener("click", togglePracticePlay);
    $("btnPrBuy")?.addEventListener("click", () => openPracticeTrade("buy"));
    $("btnPrSell")?.addEventListener("click", () => openPracticeTrade("sell"));
    $("btnPrClose")?.addEventListener("click", closePracticePosition);

    $("btnRunScanner").addEventListener("click", async () => {
      const b = $("btnRunScanner"); setBusy(b, true);
      try {
        const data = await api("/api/scanner", { session: $("sessionSelect").value });
        renderAll(data.state);
        toast("Scanned all 15 pairs");
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnCheckEntry").addEventListener("click", async () => {
      const b = $("btnCheckEntry"); setBusy(b, true);
      try {
        const data = await api("/api/entry", { symbol: state.symbol, session: $("sessionSelect").value, interval: $("entryInterval").value, side: $("entrySide").value });
        renderAll(data.state);
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnBuildPlan").addEventListener("click", async () => {
      const b = $("btnBuildPlan"); setBusy(b, true);
      try {
        await api("/api/exit", { symbol: state.symbol, side: $("entrySide").value === "auto" ? null : $("entrySide").value, stop_rule: $("exitStop").value, target_rule: $("exitTarget").value });
        const sz = await api("/api/budget", {});
        const rk = await api("/api/risk", {});
        state.ticket = null;
        renderAll(rk.state);
        toast("Plan, sizing & risk updated");
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnRunTM").addEventListener("click", async () => {
      const b = $("btnRunTM"); setBusy(b, true);
      try {
        const data = await api("/api/timemachine", { symbol: state.symbol, replays: Number($("tmReplays").value || 5000), seed: Number($("tmSeed").value || 19) });
        renderAll(data.state);
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnSizeAndRisk").addEventListener("click", async () => {
      const b = $("btnSizeAndRisk"); setBusy(b, true);
      try {
        await api("/api/budget", {});
        const rk = await api("/api/risk", {});
        const br = await api("/api/broker", { action: "show" });
        state.ticket = br.result?.tickets?.[0] || null;
        renderAll(br.state);
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnApprove").addEventListener("click", () => runBroker("approve", { reply: $("yesInput").value }));
    $("btnPaperAllow").addEventListener("click", () => runBroker("result", { status: "placed" }));
    $("btnPaperDeny").addEventListener("click", () => runBroker("result", { status: "denied" }));
    $("btnFlatten").addEventListener("click", () => runBroker("flatten", { symbol: state.symbol }));

    $("btnAddPlanAlert").addEventListener("click", () => runAlerts("add_plan"));
    $("btnQuickCheckAlert").addEventListener("click", () => runAlerts("check"));
    $("btnCheckAlertsFull").addEventListener("click", () => runAlerts("check"));
    $("alertForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runAlerts("add", { type: $("alType").value, value: $("alVal").value.trim() });
      $("alVal").value = "";
    });

    $("btnFetchNews").addEventListener("click", async () => {
      const data = await api("/api/news", { symbol: state.symbol });
      state.news = data.result;
      renderAll(data.state);
    });

    $("btnRefreshAI").addEventListener("click", loadAI);
    $("btnRunAIDeep").addEventListener("click", loadAI);
    $("btnRefreshAnalytics").addEventListener("click", () => loadAnalytics(state.analyticsSource));
    $("analyticsSourceToggle").querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        $("analyticsSourceToggle").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
        loadAnalytics(b.dataset.src);
      });
    });

    $("btnRunAllSkills")?.addEventListener("click", async () => {
      const b = $("btnRunAllSkills"); setBusy(b, true);
      try {
        const data = await api("/api/skills/run-all", { symbol: state.symbol, session: $("sessionSelect").value });
        renderAll(data.state);
        toast("Executed all active Trading Skills");
      } catch (e) { toast(e.message, true); }
      finally { setBusy(b, false); }
    });

    $("btnReset").addEventListener("click", async () => {
      const data = await api("/api/reset", { keep_config: true });
      state.news = null; state.ticket = null;
      renderAll(data.state);
      toast("Session state reset");
    });
  }

  async function boot() {
    initEvents();
    try {
      const st = await api("/api/state");
      renderAll(st);
      // Clear any leftover non-FX symbol and analyze XAUUSD cleanly on boot
      if (!st.watchlist || st.entry?.symbol !== state.symbol || (st.watchlist.rows || []).some((r) => r.symbol === "TSLA")) {
        await api("/api/reset", { keep_config: true });
        await analyzeAll();
      } else {
        const [newsRes] = await Promise.all([api("/api/news", { symbol: state.symbol }), loadAI()]);
        state.news = newsRes.result;
        renderNews(state.news);
      }
      await syncQuotes();
      loadPropDeals(false);
      setInterval(syncQuotes, 3000);
      setInterval(() => loadPropDeals(true), 60000);
    } catch (e) {
      toast("Backend connection failed: " + e.message, true);
    }
  }

  boot();
})();
