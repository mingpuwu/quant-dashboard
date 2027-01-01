(function () {
  const DRAFT_KEY = "stgDraftV1";

  const TEMPLATES = [
    {
      id: "ma",
      name: "双均线择时（单票）",
      code: [
        "# 双均线择时：MA5 上穿 MA20 满仓买入，下穿清仓",
        "# 收盘后产生信号，委托在次日开盘成交",
        "def initialize(context):",
        "    g.security = '600399.XSHG'",
        "",
        "def handle_data(context, data):",
        "    hist = attribute_history(g.security, 22, fields=('close',))",
        "    if len(hist) < 21:",
        "        return",
        "    ma5 = hist['close'][-5:].mean()",
        "    ma20 = hist['close'][-20:].mean()",
        "    pos = context.portfolio.positions.get(g.security)",
        "    if ma5 > ma20 and not pos:",
        "        order_target_percent(g.security, 1.0)",
        "    elif ma5 < ma20 and pos:",
        "        order_target(g.security, 0)",
        "",
      ].join("\n"),
    },
    {
      id: "momentum",
      name: "小盘动量轮动（前5·月度）",
      code: [
        "# 小盘动量轮动：每 20 个交易日按近 20 日涨幅排序，等权持有前 5 只",
        "def initialize(context):",
        "    g.days = 0",
        "    g.securities = list(get_all_securities().index)",
        "",
        "def handle_data(context, data):",
        "    g.days += 1",
        "    if g.days % 20 != 1:",
        "        return",
        "    closes = get_history(21, '1d', 'close', g.securities)",
        "    mom = closes.iloc[-1] / closes.iloc[0] - 1",
        "    top = mom.dropna().sort_values(ascending=False).head(5).index.tolist()",
        "    log.info('调仓', context.current_dt.strftime('%Y-%m-%d'), '持有', top)",
        "    for code in list(context.portfolio.positions.keys()):",
        "        if code not in top:",
        "            order_target(code, 0)",
        "    for code in top:",
        "        order_target_percent(code, 0.2)",
        "",
      ].join("\n"),
    },
    {
      id: "reversal",
      name: "小盘反转（超跌前5·月度）",
      code: [
        "# 小盘反转：每 20 个交易日买入近 20 日跌幅最大的 5 只（等权）",
        "def initialize(context):",
        "    g.days = 0",
        "    g.securities = list(get_all_securities().index)",
        "",
        "def handle_data(context, data):",
        "    g.days += 1",
        "    if g.days % 20 != 1:",
        "        return",
        "    closes = get_history(21, '1d', 'close', g.securities)",
        "    mom = closes.iloc[-1] / closes.iloc[0] - 1",
        "    low = mom.dropna().sort_values(ascending=True).head(5).index.tolist()",
        "    log.info('调仓', context.current_dt.strftime('%Y-%m-%d'), '持有', low)",
        "    for code in list(context.portfolio.positions.keys()):",
        "        if code not in low:",
        "            order_target(code, 0)",
        "    for code in low:",
        "        order_target_percent(code, 0.2)",
        "",
      ].join("\n"),
    },
    {
      id: "blank",
      name: "空白策略模板",
      code: [
        "def initialize(context):",
        "    # 初始化：设置策略参数",
        "    g.days = 0",
        "",
        "def handle_data(context, data):",
        "    # 每个交易日收盘后调用",
        "    g.days += 1",
        "    if g.days == 1:",
        "        log.info('开始回测', context.current_dt.strftime('%Y-%m-%d'))",
        "",
      ].join("\n"),
    },
  ];

  const COLOR = {
    strategy: "#2f7f78",
    bench: "#9d2c2c",
    dd: "#39866b",
    up: "#c75c68",
    down: "#39866b",
  };

  const TOOLTIP = {
    trigger: "axis",
    backgroundColor: "rgba(255,255,255,0.96)",
    borderColor: "#e5edf1",
    borderWidth: 1,
    textStyle: { color: "#33474f", fontSize: 12 },
    axisPointer: { type: "line", lineStyle: { color: "#c9d9df" } },
  };

  const state = {
    runs: [],
    data: null,
    current: null,
    tab: "trades",
    running: false,
    dragging: false,
    editorTouched: false,
    charts: { equity: null, dd: null },
  };

  const $ = (id) => document.getElementById(id);

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtPct(v, digits = 2, signed = true) {
    if (v == null || !isFinite(v)) return "—";
    const n = v * 100;
    const sign = signed && n > 0 ? "+" : "";
    return sign + n.toFixed(digits) + "%";
  }

  function fmtNum(v, digits = 2) {
    if (v == null || !isFinite(v)) return "—";
    return Number(v).toLocaleString("zh-CN", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function tone(v) {
    if (v == null || !isFinite(v) || Math.abs(v) < 1e-9) return "";
    return v > 0 ? "up" : "down";
  }

  function showStatus(msg, kind) {
    const el = $("stg-status");
    if (!msg) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = msg;
    el.className = "st-status" + (kind ? " " + kind : "");
  }

  // ---------- 编辑器 ----------
  const codeEl = () => $("stg-code");
  const gutterEl = () => $("stg-gutter");

  function updateGutter() {
    const lines = Math.max(codeEl().value.split("\n").length, 1);
    const count = Math.max(lines, 28);
    let out = [];
    for (let i = 1; i <= count; i++) out.push(i);
    gutterEl().textContent = out.join("\n");
    gutterEl().scrollTop = codeEl().scrollTop;
  }

  function applyTemplate(tpl, keepStatus) {
    codeEl().value = tpl.code;
    updateGutter();
    saveDraft();
    if (!keepStatus) showStatus("已载入模板「" + tpl.name + "」，点击「运行回测」执行", "info");
  }

  function currentTemplate() {
    const id = $("stg-template").value;
    return TEMPLATES.find((t) => t.id === id) || TEMPLATES[0];
  }

  function saveDraft() {
    try {
      const payload = {
        code: codeEl().value,
        template: $("stg-template").value,
        start: $("stg-start").value,
        end: $("stg-end").value,
        capital: $("stg-capital").value,
        benchmark: $("stg-benchmark").value,
      };
      localStorage.setItem(DRAFT_KEY, JSON.stringify(payload));
    } catch (err) {
      /* 忽略本地存储失败 */
    }
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      return obj && typeof obj === "object" ? obj : null;
    } catch (err) {
      return null;
    }
  }

  // ---------- 运行 ----------
  async function fetchJson(url, options) {
    const resp = await fetch(url, options);
    let body = null;
    try {
      body = await resp.json();
    } catch (err) {
      body = null;
    }
    if (!resp.ok) {
      const msg = (body && (body.error || body.detail)) || "请求失败（HTTP " + resp.status + "）";
      throw new Error(msg);
    }
    return body || {};
  }

  async function runBacktest() {
    if (state.running) return;
    const code = codeEl().value;
    if (!code.trim()) {
      showStatus("策略代码不能为空", "error");
      return;
    }
    const start = $("stg-start").value;
    const end = $("stg-end").value;
    if (!start || !end) {
      showStatus("请填写开始与结束日期", "error");
      return;
    }
    if (start > end) {
      showStatus("开始日期不能晚于结束日期", "error");
      return;
    }
    const capital = Number($("stg-capital").value);
    if (!isFinite(capital) || capital < 1000) {
      showStatus("初始资金需不少于 1000 元", "error");
      return;
    }
    saveDraft();
    state.running = true;
    const btn = $("stg-run");
    btn.disabled = true;
    btn.textContent = "回测运行中…";
    showStatus("正在本地子进程运行回测，通常需要 2 ~ 10 秒…", "info");
    try {
      const body = await fetchJson("/api/strategy/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          code: code,
          start_date: start,
          end_date: end,
          capital: capital,
          benchmark: $("stg-benchmark").value,
        }),
      });
      if (!body.ok) {
        showError(body.error || "策略执行失败", body.traceback || "", body.logs || []);
        showStatus("回测失败：" + (body.error || "策略执行失败"), "error");
        return;
      }
      const run = body.run;
      state.runs = [run].concat(state.runs.filter((r) => r.id !== run.id)).slice(0, 12);
      state.current = run;
      renderRun(run);
      populateHistory(run.id);
      const m = run.metrics || {};
      showStatus(
        "回测完成 · " + run.params.start_date + " ~ " + run.params.end_date +
          " · 总收益 " + fmtPct(m.total_ret) + " · 超额 " + fmtPct(m.excess) + " · 成交 " + (m.n_trades || 0) + " 笔",
        "ok"
      );
    } catch (err) {
      showStatus("回测请求失败：" + (err && err.message ? err.message : err), "error");
    } finally {
      state.running = false;
      btn.disabled = false;
      btn.textContent = "运行回测";
    }
  }

  // ---------- 结果渲染 ----------
  function setKpi(id, text, cls) {
    const el = $(id);
    if (!el) return;
    el.textContent = text;
    el.className = "sc-kpi-val" + (cls ? " " + cls : "");
  }

  function renderRun(run) {
    state.current = run;
    $("stg-error").hidden = true;
    const m = run.metrics || {};
    const p = run.params || {};
    const buys = (run.trades || []).filter((t) => t.side === "buy").length;
    const sells = (run.trades || []).filter((t) => t.side === "sell").length;

    setKpi("stg-kpi-ret", fmtPct(m.total_ret), tone(m.total_ret));
    setKpi("stg-kpi-annual", fmtPct(m.annual_ret), tone(m.annual_ret));
    setKpi("stg-kpi-excess", fmtPct(m.excess), tone(m.excess));
    setKpi("stg-kpi-mdd", fmtPct(m.mdd, 2, false), "down");
    setKpi("stg-kpi-sharpe", m.sharpe == null ? "—" : Number(m.sharpe).toFixed(2), tone(m.sharpe));
    setKpi("stg-kpi-win", m.n_sells ? fmtPct(m.win_rate, 1, false) : "—", "");
    setKpi("stg-kpi-trades", String(m.n_trades == null ? "—" : m.n_trades), "");
    setKpi("stg-kpi-final", fmtNum(m.final_equity, 0) + " 元", tone(m.total_ret));

    $("stg-kpi-ret-pill").textContent = "基准 " + fmtPct(m.bench_ret);
    $("stg-kpi-ret-pill").className = "sc-pill neutral";
    $("stg-kpi-ret-sub").textContent =
      (p.start_date || "") + " ~ " + (p.end_date || "") + " · " + (m.n_days || 0) + " 个交易日";
    $("stg-kpi-annual-sub").textContent = "按 252 交易日折算";
    $("stg-kpi-excess-pill").textContent = p.benchmark_name || p.benchmark || "基准";
    $("stg-kpi-excess-pill").className = "sc-pill " + (m.excess > 0 ? "favorable" : m.excess < 0 ? "unfavorable" : "neutral");
    $("stg-kpi-excess-sub").textContent = "相对基准 " + fmtPct(m.bench_ret) + " · " + (m.excess >= 0 ? "跑赢" : "跑输");
    $("stg-kpi-mdd-sub").textContent = "区间最大回撤";
    $("stg-kpi-sharpe-sub").textContent = "无风险利率 0 · 日收益年化";
    $("stg-kpi-win-sub").textContent = "盈利 " + (m.n_wins || 0) + " / 卖出 " + (m.n_sells || 0) +
      (m.n_sells ? " · 均盈 " + fmtPct(m.avg_win) + " / 均亏 " + fmtPct(m.avg_loss) : "");
    $("stg-kpi-trades-sub").textContent = "买入 " + buys + " · 卖出 " + sells;
    $("stg-kpi-final-sub").textContent = "初始 " + fmtNum(m.initial_capital, 0) + " 元";

    $("stg-equity-sub").textContent =
      "策略 vs " + (p.benchmark_name || p.benchmark || "基准") + "（按初始资金归一）· " + (p.start_date || "") + " ~ " + (p.end_date || "") +
      " · 运行于 " + (run.created_at || "");
    $("stg-detail-sub").textContent =
      "初始资金 " + fmtNum(m.initial_capital, 0) + " 元 · 股票池 " + (m.stocks || "—") + " 只 · 次日开盘撮合（滑点 0.05%）· 佣金最低 5 元";

    $("stg-tab-trades-n").textContent = String((run.trades || []).length);
    $("stg-tab-holdings-n").textContent = String((run.holdings || []).length);
    $("stg-tab-logs-n").textContent = String((run.logs || []).length);

    renderEquity(run);
    renderDrawdown(run);
    renderTrades(run.trades || []);
    renderHoldings(run.holdings || []);
    renderLogs(run.logs || []);
  }

  function ensureChart(key, id) {
    const el = $(id);
    if (!el || !window.echarts) return null;
    if (!state.charts[key]) state.charts[key] = window.echarts.init(el);
    return state.charts[key];
  }

  function axisBase() {
    return {
      axisLine: { lineStyle: { color: "#dce6eb" } },
      axisTick: { show: false },
      axisLabel: { color: "#7b8b95", fontSize: 11 },
      splitLine: { lineStyle: { color: "#edf3f6" } },
    };
  }

  function renderEquity(run) {
    const chart = ensureChart("equity", "stg-equity-chart");
    if (!chart) return;
    const curve = run.curve || [];
    const dates = curve.map((p) => p.date);
    const initial = (run.metrics && run.metrics.initial_capital) || 100000;
    const strat = curve.map((p) => +(p.equity / 10000).toFixed(4));
    const bench = curve.map((p) => +(p.bench / 10000).toFixed(4));
    const opt = {
      animationDuration: 300,
      tooltip: Object.assign({}, TOOLTIP, {
        formatter: function (params) {
          if (!params || !params.length) return "";
          const idx = params[0].dataIndex;
          const pt = curve[idx];
          if (!pt) return "";
          const sr = pt.equity / initial - 1;
          const br = pt.bench / initial - 1;
          return (
            "<b>" + esc(pt.date) + "</b><br/>" +
            "策略：" + fmtNum(pt.equity, 2) + " 元（" + fmtPct(sr) + "）<br/>" +
            "基准：" + fmtNum(pt.bench, 2) + " 元（" + fmtPct(br) + "）<br/>" +
            "持仓 " + (pt.positions || 0) + " 只 · 现金 " + fmtNum(pt.cash, 0) + " 元"
          );
        },
      }),
      legend: { top: 2, right: 4, itemWidth: 14, itemHeight: 8, textStyle: { color: "#526671", fontSize: 11 } },
      grid: { left: 46, right: 14, top: 30, bottom: 26 },
      xAxis: Object.assign(
        { type: "category", data: dates, boundaryGap: false, axisLabel: { color: "#7b8b95", fontSize: 11, hideOverlap: true } },
        { axisLine: { lineStyle: { color: "#dce6eb" } }, axisTick: { show: false }, splitLine: { show: false } }
      ),
      yAxis: Object.assign({ type: "value", scale: true, axisLabel: { color: "#7b8b95", fontSize: 11, formatter: "{value} 万" } }, {
        axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: "#edf3f6" } },
      }),
      series: [
        {
          name: "策略净值",
          type: "line",
          data: strat,
          showSymbol: false,
          lineStyle: { color: COLOR.strategy, width: 1.8 },
          itemStyle: { color: COLOR.strategy },
          areaStyle: {
            color: new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(47,127,120,0.20)" },
              { offset: 1, color: "rgba(47,127,120,0.02)" },
            ]),
          },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: "#9fb0b9", type: "dashed", width: 1 },
            label: { formatter: "初始", color: "#7b8b95", fontSize: 10 },
            data: [{ yAxis: +(initial / 10000).toFixed(4) }],
          },
        },
        {
          name: "基准",
          type: "line",
          data: bench,
          showSymbol: false,
          lineStyle: { color: COLOR.bench, width: 1.4, type: "dashed" },
          itemStyle: { color: COLOR.bench },
        },
      ],
    };
    chart.setOption(opt, true);
  }

  function renderDrawdown(run) {
    const chart = ensureChart("dd", "stg-dd-chart");
    if (!chart) return;
    const curve = run.curve || [];
    const dates = curve.map((p) => p.date);
    let peak = 0;
    const dd = curve.map((p) => {
      peak = Math.max(peak, p.equity);
      return +(peak > 0 ? (p.equity / peak - 1) * 100 : 0).toFixed(2);
    });
    const opt = {
      animationDuration: 300,
      tooltip: Object.assign({}, TOOLTIP, {
        formatter: function (params) {
          if (!params || !params.length) return "";
          const idx = params[0].dataIndex;
          const pt = curve[idx];
          return "<b>" + esc(pt.date) + "</b><br/>回撤：" + dd[idx].toFixed(2) + "%";
        },
      }),
      grid: { left: 46, right: 14, top: 16, bottom: 22 },
      xAxis: {
        type: "category",
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: "#dce6eb" } },
        axisTick: { show: false },
        axisLabel: { color: "#7b8b95", fontSize: 11, hideOverlap: true },
        splitLine: { show: false },
      },
      yAxis: {
        type: "value",
        max: 0,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: "#7b8b95", fontSize: 11, formatter: "{value}%" },
        splitLine: { lineStyle: { color: "#edf3f6" } },
      },
      series: [
        {
          name: "回撤",
          type: "line",
          data: dd,
          showSymbol: false,
          lineStyle: { color: COLOR.dd, width: 1.4 },
          itemStyle: { color: COLOR.dd },
          areaStyle: { color: "rgba(57,134,107,0.18)" },
        },
      ],
    };
    chart.setOption(opt, true);
  }

  function renderTrades(trades) {
    const tbody = $("stg-trades-tbody");
    if (!trades.length) {
      tbody.innerHTML = '<tr class="stg-empty-row"><td colspan="9">本次回测没有成交记录（可能未触发下单，或资金不足 / 一字涨跌停未成交，详见运行日志）</td></tr>';
      return;
    }
    const rows = trades.map((t) => {
      const side = t.side === "buy" ? '<span class="stg-side buy">买入</span>' : '<span class="stg-side sell">卖出</span>';
      const pnl = t.side === "sell" && t.pnl != null
        ? '<span class="' + tone(t.pnl) + '">' + fmtNum(t.pnl, 2) + "</span>"
        : "—";
      const ret = t.side === "sell" && t.ret != null
        ? '<span class="' + tone(t.ret) + '">' + fmtPct(t.ret) + "</span>"
        : "—";
      return (
        '<tr class="bt-static">' +
        '<td class="bt-cell-title" data-label="日期">' + esc(t.date) + "</td>" +
        '<td data-label="标的">' + esc(t.name) + ' <span class="sc-stock-code">' + esc(t.code) + "</span></td>" +
        '<td data-label="方向">' + side + "</td>" +
        '<td class="num" data-label="成交价">' + fmtNum(t.price, 3) + "</td>" +
        '<td class="num" data-label="数量">' + fmtNum(t.amount, 0) + "</td>" +
        '<td class="num" data-label="成交额">' + fmtNum(t.value, 2) + "</td>" +
        '<td class="num" data-label="费用">' + fmtNum(t.fee, 2) + "</td>" +
        '<td class="num" data-label="盈亏(元)">' + pnl + "</td>" +
        '<td class="num" data-label="收益率">' + ret + "</td>" +
        "</tr>"
      );
    });
    tbody.innerHTML = rows.join("");
  }

  function renderHoldings(holdings) {
    const tbody = $("stg-holdings-tbody");
    if (!holdings.length) {
      tbody.innerHTML = '<tr class="stg-empty-row"><td colspan="6">期末无持仓</td></tr>';
      return;
    }
    const rows = holdings.map((h) => {
      return (
        '<tr class="bt-static">' +
        '<td class="bt-cell-title" data-label="标的">' + esc(h.name) + ' <span class="sc-stock-code">' + esc(h.code) + "</span></td>" +
        '<td class="num" data-label="持仓数量">' + fmtNum(h.amount, 0) + "</td>" +
        '<td class="num" data-label="成本价">' + fmtNum(h.avg_cost, 3) + "</td>" +
        '<td class="num" data-label="现价">' + fmtNum(h.price, 3) + "</td>" +
        '<td class="num" data-label="市值">' + fmtNum(h.value, 2) + "</td>" +
        '<td class="num" data-label="浮动盈亏"><span class="' + tone(h.pnl_ratio) + '">' + fmtPct(h.pnl_ratio) + "</span></td>" +
        "</tr>"
      );
    });
    tbody.innerHTML = rows.join("");
  }

  function renderLogs(logs) {
    const el = $("stg-logs");
    if (!logs.length) {
      el.textContent = "（无日志输出）";
      return;
    }
    const html = logs.map((l) => {
      const date = l.date ? '<span class="stg-log-date">[' + esc(l.date) + "]</span> " : "";
      let tag = "";
      let cls = "";
      if (l.level === "warn") {
        tag = '<span class="stg-log-warn">[警告]</span> ';
        cls = "stg-log-warn";
      } else if (l.level === "error") {
        tag = '<span class="stg-log-error">[错误]</span> ';
        cls = "stg-log-error";
      }
      const msg = esc(l.msg);
      return date + tag + (cls ? '<span class="' + cls + '">' + msg + "</span>" : msg);
    });
    el.innerHTML = html.join("\n");
  }

  function showError(msg, trace, logs) {
    const box = $("stg-error");
    box.hidden = false;
    $("stg-error-msg").textContent = msg || "策略执行失败";
    const pre = $("stg-error-trace");
    if (trace) {
      pre.hidden = false;
      pre.textContent = trace.trim();
    } else {
      pre.hidden = true;
      pre.textContent = "";
    }
    $("stg-tab-trades-n").textContent = state.current ? String((state.current.trades || []).length) : "0";
    if (logs && logs.length) {
      renderLogs(logs);
      $("stg-tab-logs-n").textContent = String(logs.length);
      switchTab("logs");
    }
  }

  function switchTab(tab) {
    state.tab = tab;
    const buttons = $("stg-tabs").querySelectorAll("button");
    buttons.forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === tab));
    $("stg-panel-trades").hidden = tab !== "trades";
    $("stg-panel-holdings").hidden = tab !== "holdings";
    $("stg-panel-logs").hidden = tab !== "logs";
  }

  function populateHistory(selectedId) {
    const sel = $("stg-history");
    if (!state.runs.length) {
      sel.innerHTML = '<option value="">暂无历史</option>';
      sel.value = "";
      return;
    }
    const opts = ['<option value="">历史运行（' + state.runs.length + "）</option>"];
    state.runs.forEach((run) => {
      const m = run.metrics || {};
      const label =
        (run.created_at || "").slice(5, 16) + " · " + fmtPct(m.total_ret) + " · " +
        ((run.params && run.params.start_date) || "").slice(2) + "~" + ((run.params && run.params.end_date) || "").slice(2);
      opts.push('<option value="' + esc(run.id) + '">' + esc(label) + "</option>");
    });
    sel.innerHTML = opts.join("");
    sel.value = selectedId || "";
  }

  function renderEmpty() {
    setKpi("stg-kpi-ret", "—", "");
    setKpi("stg-kpi-annual", "—", "");
    setKpi("stg-kpi-excess", "—", "");
    setKpi("stg-kpi-mdd", "—", "");
    setKpi("stg-kpi-sharpe", "—", "");
    setKpi("stg-kpi-win", "—", "");
    setKpi("stg-kpi-trades", "—", "");
    setKpi("stg-kpi-final", "—", "");
    ["stg-kpi-ret-pill", "stg-kpi-excess-pill"].forEach((id) => { $(id).textContent = "—"; });
    ["stg-kpi-ret-sub", "stg-kpi-annual-sub", "stg-kpi-excess-sub", "stg-kpi-mdd-sub",
      "stg-kpi-sharpe-sub", "stg-kpi-win-sub", "stg-kpi-trades-sub", "stg-kpi-final-sub",
      "stg-equity-sub", "stg-detail-sub"].forEach((id) => { $(id).textContent = "尚未运行回测"; });
    renderTrades([]);
    renderHoldings([]);
    renderLogs([]);
    $("stg-tab-trades-n").textContent = "0";
    $("stg-tab-holdings-n").textContent = "0";
    $("stg-tab-logs-n").textContent = "0";
    [["equity", "stg-equity-chart", "运行回测后显示净值曲线"], ["dd", "stg-dd-chart", "运行回测后显示回撤曲线"]].forEach((item) => {
      const chart = ensureChart(item[0], item[1]);
      if (chart) {
        chart.setOption({
          graphic: {
            type: "text",
            left: "center",
            top: "middle",
            style: { text: item[2], fill: "#9fb0b9", fontSize: 12 },
          },
          xAxis: { show: false },
          yAxis: { show: false },
          series: [],
        }, true);
      }
    });
  }

  // ---------- 初始化 ----------
  function fillSelect(sel, items, value) {
    sel.innerHTML = items.map((it) => '<option value="' + esc(it.code) + '">' + esc(it.name) + "</option>").join("");
    if (value && items.some((it) => it.code === value)) sel.value = value;
  }

  async function loadState() {
    const draft = loadDraft();
    try {
      const body = await fetchJson("/api/strategy/runs");
      state.runs = Array.isArray(body.runs) ? body.runs : [];
      state.data = body.data || null;
    } catch (err) {
      showStatus("读取历史运行失败：" + (err && err.message ? err.message : err), "error");
      state.runs = [];
    }
    const data = state.data || {};
    $("stg-asof").textContent = data.asof || data.end || "—";
    if (data.start && data.end) {
      $("stg-data-note").textContent =
        "本地股票池 " + (data.stocks || 0) + " 只小盘股（" + data.start + " ~ " + data.end + "）+ " +
        ((data.indices || []).length) + " 个指数基准 · 回测区间需在数据范围内 · 简化引擎仅供研究";
      ["stg-start", "stg-end"].forEach((id) => {
        $(id).min = data.start;
        $(id).max = data.end;
      });
      const defaultStart = data.start <= "2025-01-01" ? "2025-01-01" : data.start;
      $("stg-start").value = draft && draft.start ? draft.start : defaultStart;
      $("stg-end").value = draft && draft.end ? draft.end : data.end;
    } else {
      $("stg-data-note").textContent = "本地行情缓存缺失，请先点击右上角「同步数据」拉取小盘异动数据";
    }
    const indices = (data.indices && data.indices.length ? data.indices : [
      { code: "SH.000852", name: "中证1000" },
      { code: "SH.000300", name: "沪深300" },
      { code: "SH.000905", name: "中证500" },
    ]).map((it) => ({ code: it.code, name: it.name + "（" + it.code + "）" }));
    fillSelect($("stg-benchmark"), indices, (draft && draft.benchmark) || "SH.000852");
    if (draft && draft.capital) $("stg-capital").value = draft.capital;

    const tplSel = $("stg-template");
    tplSel.innerHTML = TEMPLATES.map((t) => '<option value="' + esc(t.id) + '">' + esc(t.name) + "</option>").join("");
    const tplId = draft && draft.template && TEMPLATES.some((t) => t.id === draft.template) ? draft.template : TEMPLATES[0].id;
    tplSel.value = tplId;
    if (draft && typeof draft.code === "string" && draft.code.trim()) {
      codeEl().value = draft.code;
      state.editorTouched = true;
    } else {
      codeEl().value = currentTemplate().code;
    }
    updateGutter();
    saveDraft();

    populateHistory(state.runs.length ? state.runs[0].id : "");
    if (state.runs.length) {
      renderRun(state.runs[0]);
    } else {
      renderEmpty();
    }
  }

  function bindEvents() {
    $("stg-template").addEventListener("change", () => {
      applyTemplate(currentTemplate());
      saveDraft();
    });
    $("stg-reset").addEventListener("click", () => {
      applyTemplate(currentTemplate());
    });
    $("stg-run").addEventListener("click", runBacktest);
    ["stg-start", "stg-end", "stg-capital", "stg-benchmark"].forEach((id) => {
      $(id).addEventListener("change", saveDraft);
    });
    $("stg-history").addEventListener("change", () => {
      const id = $("stg-history").value;
      if (!id) return;
      const run = state.runs.find((r) => r.id === id);
      if (run) {
        renderRun(run);
        showStatus("已载入历史运行结果（不会改动当前编辑器代码）", "info");
      }
    });
    $("stg-tabs").querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    const ta = codeEl();
    ta.addEventListener("input", () => {
      state.editorTouched = true;
      updateGutter();
      saveDraft();
    });
    ta.addEventListener("scroll", () => {
      gutterEl().scrollTop = ta.scrollTop;
    });
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        const start = ta.selectionStart;
        const end = ta.selectionEnd;
        ta.value = ta.value.slice(0, start) + "    " + ta.value.slice(end);
        ta.selectionStart = ta.selectionEnd = start + 4;
        updateGutter();
        saveDraft();
      } else if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runBacktest();
      }
    });

    window.addEventListener("resize", () => {
      Object.keys(state.charts).forEach((key) => {
        const chart = state.charts[key];
        if (chart) chart.resize();
      });
    });
  }

  bindEvents();
  loadState();
})();
