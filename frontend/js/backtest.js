(function () {
  const statusEl = document.getElementById("bt-status");
  const asofEl = document.getElementById("bt-asof");

  const charts = { equity: null, monthly: null, gate: null, cross: null };

  let data = null;
  let selectedVariant = 0;
  let gateTab = "grid";
  let gateSelected = { grid: 0, relative: 0 };

  const STRATEGY_LABEL = { buy_hold: "买入持有", ma60: "MA60 择时", ma200: "MA200 择时" };
  const SERIES_COLOR = {
    bench: "#9d2c2c",
    v1: "#2f7f78",
    v2: "#d9822b",
    buyHold: "#7a5195",
    ma60: "#2f7f78",
    ma200: "#d9822b",
    up: "#c75c68",
    down: "#39866b",
  };
  const TOOLTIP = {
    backgroundColor: "rgba(255,255,255,0.96)",
    borderColor: "#e5edf1",
    textStyle: { color: "#263740", fontSize: 12 },
  };

  function showStatus(msg) {
    statusEl.hidden = false;
    statusEl.textContent = msg;
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtPct(v, showPlus) {
    if (v == null || !isFinite(v)) return "—";
    const s = showPlus && v > 0 ? "+" : "";
    return s + Number(v).toFixed(2) + "%";
  }

  function fmtNum(v, digits) {
    if (v == null || !isFinite(v)) return "—";
    return Number(v).toFixed(digits == null ? 2 : digits);
  }

  function signCls(v) {
    if (v == null || !isFinite(v) || v === 0) return "";
    return v > 0 ? "up" : "down";
  }

  function ensureChart(key, domId) {
    if (charts[key]) return charts[key];
    const el = document.getElementById(domId);
    if (!el) return null;
    charts[key] = echarts.init(el);
    return charts[key];
  }

  function emptyRow(tbody, colspan, msg) {
    tbody.innerHTML =
      '<tr><td colspan="' + colspan + '" style="text-align:center;color:var(--muted);padding:26px;">' +
      esc(msg) + "</td></tr>";
  }

  function mean(arr) {
    const nums = arr.filter(function (v) { return typeof v === "number" && isFinite(v); });
    if (!nums.length) return null;
    return nums.reduce(function (a, b) { return a + b; }, 0) / nums.length;
  }

  function getGateItems(tab) {
    const raw = (tab === "grid" ? data.regime_grid : data.regime_relative) || [];
    return raw
      .map(function (x) {
        return {
          rule: x.rule,
          avg_ret: x.avg_ret,
          avg_excess: x.avg_excess,
          avg_mdd: x.avg_mdd,
          worst: x.worst_month != null ? x.worst_month : x.worst,
          pos: x.pos_months != null ? x.pos_months : x.pos,
          total: x.total_months != null ? x.total_months : x.n_months,
          trades: x.trades,
          blocked: x.blocked_days != null ? x.blocked_days : x.blocked,
          months: x.months || [],
        };
      })
      .sort(function (a, b) { return (b.avg_excess || 0) - (a.avg_excess || 0); });
  }

  /* ---------- 概览 KPI ---------- */
  function renderKPIs() {
    const oct = data.october || {};
    asofEl.textContent = String(oct.generated_at || "").slice(0, 10) || "—";

    const results = oct.results || [];
    const v1 = results.find(function (r) { return String(r.label || "").indexOf("V1") === 0; }) || results[0];

    if (v1) {
      document.getElementById("bt-oct-pill").textContent = "中证1000 " + fmtPct(v1.bench_ret, true);
      const retEl = document.getElementById("bt-oct-ret");
      retEl.textContent = fmtPct(v1.total_ret, true);
      retEl.className = "sc-kpi-val " + signCls(v1.total_ret);
      document.getElementById("bt-oct-sub").textContent =
        "超额 " + fmtPct(v1.excess, true) +
        " · 最大回撤 " + fmtPct(v1.mdd, false) +
        " · " + (v1.n_trades || 0) + " 笔 · 胜率 " + fmtNum(v1.win_rate, 1) + "%" +
        " · 期末权益 " + Number(v1.final_equity || 0).toLocaleString("zh-CN", { maximumFractionDigits: 0 }) + " 元";
    }

    const monthly = data.monthly || [];
    if (monthly.length) {
      const excMean = mean(monthly.map(function (m) { return m.v1_excess; }));
      const retMean = mean(monthly.map(function (m) { return m.v1_ret; }));
      const benchMean = mean(monthly.map(function (m) { return m.bench; }));
      const v2Mean = mean(monthly.map(function (m) { return m.v2_excess; }));
      const pos = monthly.filter(function (m) { return (m.v1_excess || 0) > 0; }).length;
      document.getElementById("bt-mon-pill").textContent = "正超额 " + pos + "/" + monthly.length + " 月";
      const excEl = document.getElementById("bt-mon-exc");
      excEl.textContent = fmtPct(excMean, true);
      excEl.className = "sc-kpi-val " + signCls(excMean);
      document.getElementById("bt-mon-sub").textContent =
        "V1 月均收益 " + fmtPct(retMean, true) + " · 中证1000 月均 " + fmtPct(benchMean, true) +
        " · V2 月均超额 " + fmtPct(v2Mean, true);
    }

    const grid = getGateItems("grid");
    const gridBase = grid.find(function (x) { return String(x.rule || "").indexOf("无门控") === 0; });
    if (grid.length) {
      const best = grid[0];
      document.getElementById("bt-grid-pill").textContent = "正超额 " + best.pos + "/" + best.total + " 月";
      document.getElementById("bt-grid-exc").textContent = fmtPct(best.avg_excess, true);
      document.getElementById("bt-grid-sub").textContent =
        best.rule + " · 月均回撤 " + fmtPct(best.avg_mdd, false) +
        " · 最差单月 " + fmtPct(best.worst, true) +
        (gridBase ? " · 无门控基准 " + fmtPct(gridBase.avg_excess, true) : "") +
        " · 拦截 " + best.blocked + " 日";
    }

    const rel = getGateItems("relative");
    const relBase = rel.find(function (x) { return String(x.rule || "").indexOf("无门控") >= 0; });
    if (rel.length) {
      const best = rel[0];
      document.getElementById("bt-rel-pill").textContent = "正超额 " + best.pos + "/" + best.total + " 月";
      document.getElementById("bt-rel-exc").textContent = fmtPct(best.avg_excess, true);
      document.getElementById("bt-rel-sub").textContent =
        best.rule + " · 月均回撤 " + fmtPct(best.avg_mdd, false) +
        " · 最差单月 " + fmtPct(best.worst, true) +
        (relBase ? " · 无门控基准 " + fmtPct(relBase.avg_excess, true) : "") +
        " · 拦截 " + best.blocked + " 日";
    }
  }

  /* ---------- 10 月方案对比 ---------- */
  function renderVariantTable() {
    const oct = data.october || {};
    const results = oct.results || [];
    const tbody = document.getElementById("bt-variant-tbody");
    if (!results.length) {
      emptyRow(tbody, 8, "缺少小市值 10 月回测结果，请先运行 backtest_smallcap_strategy.py");
      return;
    }

    document.getElementById("bt-oct-subtitle").textContent =
      "信号窗口 " + ((oct.signal_window || []).join(" ~ ") || "—") +
      " · 模拟窗口 " + ((oct.sim_window || []).join(" ~ ") || "—") +
      " · 样本 " + (oct.universe != null ? oct.universe : "—") + " 只" +
      " · 日均异动 " + fmtNum(oct.daily_anomaly_avg, 1) + " 只" +
      " · 次日开盘成交 / T+1 / 涨跌停不可成交 / 双边费用与滑点";

    tbody.innerHTML = results
      .map(function (r, idx) {
        const active = idx === selectedVariant ? " active" : "";
        return (
          '<tr class="bt-row' + active + '" data-idx="' + idx + '">' +
          '<td class="bt-cell-title" data-label="方案"><b>' + esc(r.label) + "</b></td>" +
          '<td class="num" data-label="总收益"><b class="' + signCls(r.total_ret) + '">' + fmtPct(r.total_ret, true) + "</b></td>" +
          '<td class="num" data-label="超额"><span class="' + signCls(r.excess) + '">' + fmtPct(r.excess, true) + "</span></td>" +
          '<td class="num" data-label="最大回撤">' + fmtPct(r.mdd, false) + "</td>" +
          '<td class="num" data-label="胜率">' + fmtNum(r.win_rate, 1) + "%</td>" +
          '<td class="num" data-label="交易">' + (r.n_trades || 0) + " 笔</td>" +
          '<td class="num" data-label="均盈 / 均亏">' + fmtPct(r.avg_win, true) + " / " + fmtPct(r.avg_loss, true) + "</td>" +
          '<td class="num" data-label="止盈/止损/到期/换股">' +
            (r.tp || 0) + " / " + (r.sl || 0) + " / " + (r.expire || 0) + " / " + (r.swap || 0) +
          "</td>" +
          "</tr>"
        );
      })
      .join("");

    tbody.querySelectorAll("tr[data-idx]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        selectedVariant = Number(tr.getAttribute("data-idx"));
        tbody.querySelectorAll("tr[data-idx]").forEach(function (row) {
          row.classList.toggle("active", row === tr);
        });
        renderVariantDetail();
      });
    });
  }

  function renderVariantDetail() {
    const oct = data.october || {};
    const results = oct.results || [];
    const r = results[selectedVariant] || results[0];
    if (!r) return;

    document.getElementById("bt-equity-title").textContent = r.label;
    document.getElementById("bt-equity-code").textContent = (oct.sim_window || []).join(" ~ ");
    document.getElementById("bt-equity-metrics").innerHTML =
      "<span>期末权益 <b>" + Number(r.final_equity || 0).toLocaleString("zh-CN", { maximumFractionDigits: 0 }) + "</b></span>" +
      "<span>总收益 <b>" + fmtPct(r.total_ret, true) + "</b></span>" +
      "<span>中证1000 <b>" + fmtPct(r.bench_ret, true) + "</b></span>" +
      "<span>超额 <b>" + fmtPct(r.excess, true) + "</b></span>" +
      "<span>最大回撤 <b>" + fmtPct(r.mdd, false) + "</b></span>";

    renderEquityChart(r);
    renderVariantKv(r);
    renderTrades(r);
  }

  function renderEquityChart(r) {
    const chart = ensureChart("equity", "bt-equity-chart");
    if (!chart) return;
    const curve = r.curve || [];
    if (!curve.length) {
      chart.clear();
      return;
    }
    const initial = Number((data.october && data.october.initial_capital) || 100000);
    const dates = curve.map(function (p) { return p.date; });
    const strategy = curve.map(function (p) { return p.equity; });
    const benchMap = {};
    (data.benchmark || []).forEach(function (p) { benchMap[p.date] = p.equity; });
    const bench = dates.map(function (d) { return benchMap[d] != null ? benchMap[d] : null; });

    chart.setOption(
      {
        animationDuration: 350,
        tooltip: {
          trigger: "axis",
          backgroundColor: TOOLTIP.backgroundColor,
          borderColor: TOOLTIP.borderColor,
          textStyle: TOOLTIP.textStyle,
          formatter: function (params) {
            if (!params || !params.length) return "";
            const lines = [params[0].axisValue];
            params.forEach(function (p) {
              if (p.value == null) return;
              const v = Number(p.value);
              const pct = (v / initial - 1) * 100;
              lines.push(
                p.marker + p.seriesName + "：<b>" +
                v.toLocaleString("zh-CN", { maximumFractionDigits: 0 }) + "</b>（" +
                (pct >= 0 ? "+" : "") + pct.toFixed(2) + "%）"
              );
            });
            return lines.join("<br/>");
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: "#526671", fontSize: 11.5 } },
        grid: { left: 56, right: 22, top: 34, bottom: 28 },
        xAxis: {
          type: "category",
          data: dates,
          boundaryGap: false,
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisTick: { show: false },
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: function (v) { return String(v).slice(5); } },
        },
        yAxis: {
          type: "value",
          scale: true,
          axisLabel: {
            color: "#7b8b95",
            fontSize: 10,
            formatter: function (v) { return (v / 10000).toFixed(1) + "万"; },
          },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: [
          {
            name: "方案净值",
            type: "line",
            data: strategy,
            symbol: "circle",
            symbolSize: 5,
            lineStyle: { width: 2, color: SERIES_COLOR.v1 },
            itemStyle: { color: SERIES_COLOR.v1 },
            areaStyle: {
              color: {
                type: "linear",
                x: 0, y: 0, x2: 0, y2: 1,
                colorStops: [
                  { offset: 0, color: "rgba(47,127,120,0.18)" },
                  { offset: 1, color: "rgba(47,127,120,0.02)" },
                ],
              },
            },
            markLine: {
              silent: true,
              symbol: "none",
              label: { show: false },
              lineStyle: { color: "#9aa8b0", type: "dashed", width: 1 },
              data: [{ yAxis: initial }],
            },
          },
          {
            name: "中证1000 基准",
            type: "line",
            data: bench,
            symbol: "none",
            connectNulls: true,
            lineStyle: { width: 1.6, color: SERIES_COLOR.bench, type: "dashed" },
            itemStyle: { color: SERIES_COLOR.bench },
          },
        ],
      },
      true
    );
  }

  function renderVariantKv(r) {
    const kv = [
      ["交易笔数", (r.n_trades || 0) + " 笔"],
      ["胜率", fmtNum(r.win_rate, 1) + "%"],
      ["均盈", fmtPct(r.avg_win, true)],
      ["均亏", fmtPct(r.avg_loss, true)],
      ["盈利持有", fmtNum(r.avg_hold_win, 1) + " 日"],
      ["亏损持有", fmtNum(r.avg_hold_loss, 1) + " 日"],
      ["止盈次数", String(r.tp || 0)],
      ["止损次数", String(r.sl || 0)],
      ["到期 / 换股", (r.expire || 0) + " / " + (r.swap || 0)],
      ["期末权益", "¥" + Number(r.final_equity || 0).toLocaleString("zh-CN", { maximumFractionDigits: 0 })],
    ];
    document.getElementById("bt-variant-kv").innerHTML = kv
      .map(function (pair) {
        return (
          '<div class="bt-kv-item"><span class="bt-kv-label">' + esc(pair[0]) +
          '</span><span class="bt-kv-val">' + esc(pair[1]) + "</span></div>"
        );
      })
      .join("");
  }

  function renderTrades(r) {
    const trades = r.trades || [];
    const wins = trades.filter(function (t) { return t.pnl > 0; }).length;
    document.getElementById("bt-trade-title").textContent = "逐笔交易明细 · " + r.label;
    document.getElementById("bt-trade-sub").textContent =
      (trades.length ? "共 " + trades.length + " 笔 · 盈利 " + wins + " / 亏损 " + (trades.length - wins) : "") +
      " · 均盈 " + fmtPct(r.avg_win, true) + " / 均亏 " + fmtPct(r.avg_loss, true) +
      " · 次日开盘买入，盘中止盈/止损，到期或换股平仓";

    const tbody = document.getElementById("bt-trade-tbody");
    if (!trades.length) {
      emptyRow(tbody, 11, "该方案在模拟窗口内没有成交");
      return;
    }

    tbody.innerHTML = trades
      .map(function (t) {
        const retPct = (t.ret || 0) * 100;
        const cls = signCls(retPct);
        const pnl = Number(t.pnl || 0);
        const reason = String(t.reason || "");
        const reasonCls = reason.indexOf("止盈") === 0 ? " win" : reason.indexOf("止损") === 0 ? " loss" : "";
        return (
          '<tr class="bt-row bt-static">' +
          '<td class="bt-cell-title" data-label="标的"><b>' + esc(t.name) + "</b> " +
          '<span class="sc-stock-code">' + esc(t.sym) + "</span></td>" +
          '<td data-label="买入日">' + esc(t.entry_date) + "</td>" +
          '<td data-label="卖出日">' + esc(t.exit_date) + "</td>" +
          '<td class="num" data-label="买入价">' + fmtNum(t.entry_px, 3) + "</td>" +
          '<td class="num" data-label="卖出价">' + fmtNum(t.exit_px, 3) + "</td>" +
          '<td class="num" data-label="股数">' + Number(t.shares || 0).toLocaleString("zh-CN") + "</td>" +
          '<td class="num" data-label="收益率"><b class="' + cls + '">' + fmtPct(retPct, true) + "</b></td>" +
          '<td class="num" data-label="盈亏(元)"><span class="' + cls + '">' +
            (pnl >= 0 ? "+" : "") + pnl.toFixed(2) + "</span></td>" +
          '<td data-label="平仓原因"><span class="bt-reason' + reasonCls + '">' + esc(reason) + "</span></td>" +
          '<td class="num" data-label="持有">' + (t.days != null ? t.days + " 日" : "—") + "</td>" +
          '<td class="num" data-label="信号概率">' + fmtNum(t.prob, 1) + "%</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  /* ---------- 逐月滚动样本外 ---------- */
  function renderMonthly() {
    const monthly = data.monthly || [];
    const tbody = document.getElementById("bt-monthly-tbody");
    const chart = ensureChart("monthly", "bt-monthly-chart");
    if (!monthly.length) {
      emptyRow(tbody, 7, "缺少逐月滚动回测结果，请先运行 backtest_smallcap_monthly.py");
      if (chart) chart.clear();
      return;
    }

    const months = monthly.map(function (m) { return m.month; });
    const pos = monthly.filter(function (m) { return (m.v1_excess || 0) > 0; }).length;
    document.getElementById("bt-monthly-sub").textContent =
      "每月仅用该月之前的数据训练 / 校准，模拟窗口为当月 · 严格样本外 · V1 正超额月 " +
      pos + "/" + monthly.length + " · 悬停柱形查看单月详情，逐月明细见右侧表格";

    document.getElementById("bt-monthly-tbody").innerHTML = monthly
      .map(function (m) {
        return (
          "<tr>" +
          '<td data-label="月份"><b>' + esc(m.month) + "</b></td>" +
          '<td class="num" data-label="中证1000"><span class="' + signCls(m.bench) + '">' + fmtPct(m.bench, true) + "</span></td>" +
          '<td class="num" data-label="V1 收益"><span class="' + signCls(m.v1_ret) + '">' + fmtPct(m.v1_ret, true) + "</span></td>" +
          '<td class="num" data-label="V1 超额"><b class="' + signCls(m.v1_excess) + '">' + fmtPct(m.v1_excess, true) + "</b></td>" +
          '<td class="num bt-hide-xs" data-label="V1 回撤">' + fmtPct(m.v1_mdd, false) + "</td>" +
          '<td class="num bt-hide-sm" data-label="V2 收益"><span class="' + signCls(m.v2_ret) + '">' + fmtPct(m.v2_ret, true) + "</span></td>" +
          '<td class="num" data-label="V2 超额"><span class="' + signCls(m.v2_excess) + '">' + fmtPct(m.v2_excess, true) + "</span></td>" +
          "</tr>"
        );
      })
      .join("");

    if (!chart) return;
    chart.setOption(
      {
        animationDuration: 350,
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: TOOLTIP.backgroundColor,
          borderColor: TOOLTIP.borderColor,
          textStyle: TOOLTIP.textStyle,
          formatter: function (params) {
            if (!params || !params.length) return "";
            const idx = params[0].dataIndex;
            const m = monthly[idx];
            if (!m) return "";
            const lines = [m.month];
            params.forEach(function (p) {
              if (p.value == null) return;
              const v = Number(p.value);
              lines.push(p.marker + p.seriesName + "：" + (v > 0 ? "+" : "") + v.toFixed(2) + "%");
            });
            lines.push(
              '<span style="color:#7b8b95;">V1 超额 ' + fmtPct(m.v1_excess, true) +
              " · 回撤 " + fmtPct(m.v1_mdd, false) +
              " · " + (m.v1_trades || 0) + " 笔 · 胜率 " + fmtNum(m.v1_win, 1) + "%</span>"
            );
            return lines.join("<br/>");
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: "#526671", fontSize: 11.5 } },
        grid: { left: 48, right: 18, top: 34, bottom: 26 },
        xAxis: {
          type: "category",
          data: months,
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisTick: { show: false },
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: function (v) { return String(v).slice(2); } },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: [
          {
            name: "中证1000",
            type: "bar",
            barMaxWidth: 14,
            data: monthly.map(function (m) { return m.bench; }),
            itemStyle: { color: SERIES_COLOR.bench, opacity: 0.55, borderRadius: [3, 3, 0, 0] },
          },
          {
            name: "V1 收益",
            type: "bar",
            barMaxWidth: 14,
            data: monthly.map(function (m) { return m.v1_ret; }),
            itemStyle: { color: SERIES_COLOR.v1, borderRadius: [3, 3, 0, 0] },
          },
          {
            name: "V2 收益",
            type: "bar",
            barMaxWidth: 14,
            data: monthly.map(function (m) { return m.v2_ret; }),
            itemStyle: { color: SERIES_COLOR.v2, opacity: 0.8, borderRadius: [3, 3, 0, 0] },
          },
        ],
      },
      true
    );
  }

  /* ---------- 小盘风格门控 ---------- */
  function renderGateTable() {
    const items = getGateItems(gateTab);
    const tbody = document.getElementById("bt-gate-tbody");
    document.getElementById("bt-gate-sub").textContent =
      gateTab === "grid"
        ? "15 个月度窗口统一检验 · 以情绪温度绝对阈值（如 ≥48）决定是否允许开新仓 · 点击规则行查看逐月明细"
        : "15 个月度窗口统一检验 · 以过去 250 交易日自身分位 ≥ 阈值决定是否允许开新仓 · 点击规则行查看逐月明细";

    if (!items.length) {
      emptyRow(tbody, 8, "缺少门控检验结果，请先运行 backtest_regime_grid.py / backtest_regime_relative.py");
      const chart = ensureChart("gate", "bt-gate-chart");
      if (chart) chart.clear();
      return;
    }

    let sel = gateSelected[gateTab];
    if (!(sel >= 0 && sel < items.length)) sel = 0;
    gateSelected[gateTab] = sel;

    tbody.innerHTML = items
      .map(function (x, idx) {
        const active = idx === sel ? " active" : "";
        const best = idx === 0 ? " top3" : "";
        return (
          '<tr class="bt-row' + active + '" data-idx="' + idx + '">' +
          '<td class="bt-cell-title" data-label="规则"><span class="sc-rank' + best + '">' + (idx + 1) + "</span> " +
          '<b class="bt-rule-text">' + esc(x.rule) + "</b></td>" +
          '<td class="num" data-label="月均收益"><span class="' + signCls(x.avg_ret) + '">' + fmtPct(x.avg_ret, true) + "</span></td>" +
          '<td class="num" data-label="月均超额"><b class="' + signCls(x.avg_excess) + '">' + fmtPct(x.avg_excess, true) + "</b></td>" +
          '<td class="num" data-label="月均回撤">' + fmtPct(x.avg_mdd, false) + "</td>" +
          '<td class="num" data-label="最差单月"><span class="' + signCls(x.worst) + '">' + fmtPct(x.worst, true) + "</span></td>" +
          '<td class="num" data-label="正超额月">' + x.pos + "/" + x.total + "</td>" +
          '<td class="num" data-label="交易数">' + (x.trades || 0) + "</td>" +
          '<td class="num" data-label="拦截日">' + (x.blocked || 0) + "</td>" +
          "</tr>"
        );
      })
      .join("");

    tbody.querySelectorAll("tr[data-idx]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        gateSelected[gateTab] = Number(tr.getAttribute("data-idx"));
        tbody.querySelectorAll("tr[data-idx]").forEach(function (row) {
          row.classList.toggle("active", row === tr);
        });
        renderGateDetail();
      });
    });

    renderGateDetail();
  }

  function renderGateDetail() {
    const items = getGateItems(gateTab);
    const x = items[gateSelected[gateTab]] || items[0];
    if (!x) return;

    document.getElementById("bt-gate-title").textContent = "逐月明细 · " + x.rule;
    document.getElementById("bt-gate-code").textContent = x.months.length + " 个月";
    document.getElementById("bt-gate-metrics").innerHTML =
      "<span>月均收益 <b>" + fmtPct(x.avg_ret, true) + "</b></span>" +
      "<span>月均超额 <b>" + fmtPct(x.avg_excess, true) + "</b></span>" +
      "<span>月均回撤 <b>" + fmtPct(x.avg_mdd, false) + "</b></span>" +
      "<span>最差单月 <b>" + fmtPct(x.worst, true) + "</b></span>" +
      "<span>交易 <b>" + (x.trades || 0) + "</b> 笔</span>" +
      "<span>拦截 <b>" + (x.blocked || 0) + "</b> 日</span>";

    const chart = ensureChart("gate", "bt-gate-chart");
    if (!chart) return;
    const months = x.months || [];
    if (!months.length) {
      chart.clear();
      return;
    }

    chart.setOption(
      {
        animationDuration: 300,
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: TOOLTIP.backgroundColor,
          borderColor: TOOLTIP.borderColor,
          textStyle: TOOLTIP.textStyle,
          formatter: function (params) {
            if (!params || !params.length) return "";
            const m = months[params[0].dataIndex];
            if (!m) return "";
            return (
              m.m + "<br/>月度收益：<b>" + fmtPct(m.ret, true) + "</b>" +
              "<br/>月度超额：<b>" + fmtPct(m.exc, true) + "</b>" +
              "<br/>最大回撤：" + fmtPct(m.mdd, false) +
              (m.t != null ? "<br/>交易：" + m.t + " 笔" : "")
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: "#526671", fontSize: 11.5 } },
        grid: { left: 48, right: 18, top: 32, bottom: 26 },
        xAxis: {
          type: "category",
          data: months.map(function (m) { return m.m; }),
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisTick: { show: false },
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: function (v) { return String(v).slice(2); } },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: [
          {
            name: "月度收益",
            type: "bar",
            barMaxWidth: 18,
            data: months.map(function (m) {
              const v = Number(m.ret || 0);
              return {
                value: v,
                itemStyle: {
                  color: v >= 0 ? SERIES_COLOR.up : SERIES_COLOR.down,
                  borderRadius: v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
                },
              };
            }),
          },
          {
            name: "月度超额",
            type: "line",
            data: months.map(function (m) { return m.exc; }),
            symbol: "circle",
            symbolSize: 5,
            lineStyle: { width: 1.6, color: SERIES_COLOR.v2, type: "dashed" },
            itemStyle: { color: SERIES_COLOR.v2 },
          },
        ],
      },
      true
    );
  }

  /* ---------- 跨市场均线择时 ---------- */
  function renderCross() {
    const cross = data.cross_market || {};
    const results = cross.results || {};
    const markets = Object.keys(results);
    const tbody = document.getElementById("bt-cross-tbody");
    const chart = ensureChart("cross", "bt-cross-chart");
    document.getElementById("bt-cross-sub").textContent = cross.note || "—";

    if (!markets.length) {
      emptyRow(tbody, 7, "缺少跨市场择时回测结果，请先运行 research_strategy_clean.py");
      if (chart) chart.clear();
      return;
    }

    const keys = ["buy_hold", "ma60", "ma200"];
    const rows = [];
    markets.forEach(function (market) {
      let bestKey = null;
      let bestSharpe = -Infinity;
      keys.forEach(function (k) {
        const s = results[market] && results[market][k];
        if (s && s.sharpe != null && s.sharpe > bestSharpe) {
          bestSharpe = s.sharpe;
          bestKey = k;
        }
      });
      keys.forEach(function (k) {
        const s = results[market] && results[market][k];
        if (!s) return;
        rows.push(
          "<tr" + (k === bestKey ? ' class="bt-best"' : "") + ">" +
          '<td class="bt-cell-title" data-label="标的 / 策略"><b>' + esc(market) + "</b> " +
          '<span class="bt-strategy-tag">' + esc(STRATEGY_LABEL[k] || k) +
          (k === bestKey ? ' · <i>夏普最优</i>' : "") + "</span></td>" +
          '<td class="num" data-label="累计收益"><b class="' + signCls(s.total) + '">' + fmtPct(s.total, true) + "</b></td>" +
          '<td class="num bt-hide-xs" data-label="年化"><span class="' + signCls(s.cagr) + '">' + fmtPct(s.cagr, true) + "</span></td>" +
          '<td class="num" data-label="最大回撤">' + fmtPct(s.mdd, false) + "</td>" +
          '<td class="num" data-label="夏普">' + fmtNum(s.sharpe, 2) + "</td>" +
          '<td class="num bt-hide-sm" data-label="卡玛">' + fmtNum(s.calmar, 2) + "</td>" +
          '<td class="num bt-hide-sm" data-label="持仓占比">' + (s.exposure != null ? fmtNum(s.exposure, 1) + "%" : "—") + "</td>" +
          "</tr>"
        );
      });
    });
    tbody.innerHTML = rows.join("");

    if (!chart) return;
    const seriesColors = { buy_hold: SERIES_COLOR.buyHold, ma60: SERIES_COLOR.ma60, ma200: SERIES_COLOR.ma200 };
    chart.setOption(
      {
        animationDuration: 350,
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: TOOLTIP.backgroundColor,
          borderColor: TOOLTIP.borderColor,
          textStyle: TOOLTIP.textStyle,
          formatter: function (params) {
            if (!params || !params.length) return "";
            const market = params[0].axisValue;
            const lines = [market + " · 最大回撤"];
            params.forEach(function (p) {
              const key = p.seriesName;
              const item = Object.keys(STRATEGY_LABEL).find(function (k) { return STRATEGY_LABEL[k] === key; });
              const s = item && results[market] ? results[market][item] : null;
              lines.push(
                p.marker + key + "：<b>" + fmtPct(p.value, false) + "</b>" +
                (s ? "（夏普 " + fmtNum(s.sharpe, 2) + " · 累计 " + fmtPct(s.total, true) + "）" : "")
              );
            });
            return lines.join("<br/>");
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: "#526671", fontSize: 11.5 } },
        grid: { left: 48, right: 18, top: 34, bottom: 26 },
        xAxis: {
          type: "category",
          data: markets,
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisTick: { show: false },
          axisLabel: { color: "#7b8b95", fontSize: 11 },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#7b8b95", fontSize: 10, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: keys.map(function (k) {
          return {
            name: STRATEGY_LABEL[k],
            type: "bar",
            barMaxWidth: 22,
            data: markets.map(function (m) {
              const s = results[m] && results[m][k];
              return s && s.mdd != null ? s.mdd : null;
            }),
            itemStyle: { color: seriesColors[k], borderRadius: [0, 0, 3, 3] },
          };
        }),
      },
      true
    );
  }

  /* ---------- 加载与初始化 ---------- */
  function bindGateSeg() {
    const seg = document.getElementById("bt-gate-seg");
    if (!seg) return;
    seg.querySelectorAll("button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const tab = btn.getAttribute("data-tab");
        if (tab === gateTab) return;
        gateTab = tab;
        seg.querySelectorAll("button").forEach(function (b) {
          b.classList.toggle("active", b === btn);
        });
        renderGateTable();
      });
    });
  }

  function renderAll() {
    renderKPIs();
    renderVariantTable();
    renderVariantDetail();
    renderMonthly();
    renderGateTable();
    renderCross();
  }

  async function load() {
    try {
      const res = await fetch("/api/backtest", { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      data = await res.json();
      renderAll();
    } catch (err) {
      showStatus("加载回测数据失败：" + err.message + "（请确认已通过本地服务访问，并已生成回测结果文件）");
    }
  }

  window.addEventListener("resize", function () {
    Object.keys(charts).forEach(function (key) {
      if (charts[key]) charts[key].resize();
    });
  });

  bindGateSeg();
  load();
})();
