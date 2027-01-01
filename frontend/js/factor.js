(function () {
  const statusEl = document.getElementById("ft-status");
  const asofEl = document.getElementById("ft-asof");
  const subtitleEl = document.getElementById("ft-subtitle");
  const tbodyEl = document.getElementById("ft-tbody");

  let panelData = null;
  let currentSort = "score";
  let selectedCode = null;
  let klineSeq = 0;
  let klineAnchor = null;

  const charts = { radar: null, gauge: null, kline: null };
  const klineBarsCache = {};

  const STATE_LABEL = { good: "正面", neutral: "中性", bad: "风险" };
  const STATE_PILL = { good: "favorable", neutral: "neutral", bad: "hot" };

  /* 内核返回的英文枚举 -> 中文标签 */
  const ENUM_ZH = {
    // quant_regime
    trending_bullish: "趋势上行",
    trending_bearish: "趋势下行",
    volatility_squeeze: "波动收敛",
    volatility_expansion: "波动扩张",
    range_bound: "区间震荡",
    insufficient_data: "样本不足",
    // adx_regime
    strong_trend: "强趋势",
    emerging_trend: "趋势初起",
    weak_trend: "弱趋势",
    no_trend: "无趋势",
    unknown: "未知",
    // donchian_signal
    inside: "区间内",
    breakout_20_high: "突破20日高",
    breakdown_20_low: "跌破20日低",
    breakout_10_high: "突破10日高",
    breakdown_10_low: "跌破10日低",
    // obv_trend / divergence
    rising: "上行",
    falling: "下行",
    flat: "走平",
    none: "无",
    bullish_divergence: "底背离",
    bearish_divergence: "顶背离",
    bullish: "看多",
    bearish: "看空",
    neutral: "中性",
    overbought: "超买",
    oversold: "超卖",
    overbought_extension: "超买延伸",
    // macd
    golden_cross: "金叉",
    golden_cross_low: "零轴下金叉",
    dead_cross: "死叉",
  };

  function zh(value) {
    if (value == null || value === "") return "—";
    const key = String(value);
    return ENUM_ZH[key] || key;
  }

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

  function ensureChart(key, domId) {
    if (charts[key]) return charts[key];
    const el = document.getElementById(domId);
    if (!el) return null;
    charts[key] = echarts.init(el);
    return charts[key];
  }

  function scoreClass(score) {
    if (score >= 70) return "up";
    if (score < 45) return "down";
    return "";
  }

  /* ---------- 概览 ---------- */
  function renderKPIs(data) {
    const summary = data.summary || {};
    asofEl.textContent = data.asof || "—";
    const kernel = data.kernel || {};
    subtitleEl.textContent =
      "候选股池逐只做 BOLL / ATR / VCP / KDJ / ADX / OBV / 动量因子体检 · 趋势打分 + K 线形态 · " +
      "内核 " + (kernel.vendor || "daily_stock_analysis") + " · Python " + (kernel.python || "—");

    document.getElementById("ft-total").textContent = summary.total != null ? summary.total : "—";
    document.getElementById("ft-total-sub").textContent =
      "源面板截至 " + (data.source_panel_asof || "—") + (summary.skipped ? " · 跳过 " + summary.skipped : "");

    const avg = summary.avg_score;
    const avgEl = document.getElementById("ft-avg");
    avgEl.textContent = avg != null ? fmtNum(avg, 1) : "—";
    avgEl.className = "sc-kpi-val " + scoreClass(avg);

    document.getElementById("ft-strong").textContent = summary.strong != null ? summary.strong : "—";
    document.getElementById("ft-weak").textContent = summary.weak != null ? summary.weak : "—";
    document.getElementById("ft-disclaimer").textContent = data.disclaimer || "";
  }

  /* ---------- 榜单 ---------- */
  function sortedEntries() {
    const list = (panelData.entries || []).slice();
    if (currentSort === "prob") {
      list.sort(function (a, b) { return (b.prob || 0) - (a.prob || 0); });
    } else if (currentSort === "good") {
      list.sort(function (a, b) { return (b.good_count || 0) - (a.good_count || 0); });
    } else {
      list.sort(function (a, b) { return (b.factor_score || 0) - (a.factor_score || 0); });
    }
    return list;
  }

  function renderChecksInline(entry) {
    const checks = entry.checks || [];
    return checks.map(function (c) {
      const cls = STATE_PILL[c.state] || "neutral";
      const title = c.name + "：" + c.detail;
      return '<span class="sc-pill ' + cls + ' ft-mini-pill" title="' + esc(title) + '">' +
        esc(c.name) + "</span>";
    }).join("");
  }

  function renderTable() {
    const list = sortedEntries();
    tbodyEl.innerHTML = list.map(function (entry, idx) {
      const active = entry.std_code === selectedCode ? " active" : "";
      const trend = entry.trend || {};
      const patternCount = (entry.patterns || []).length;
      return (
        '<tr data-code="' + esc(entry.std_code) + '" class="' + active.trim() + '">' +
          '<td class="ft-c-rank">' + (idx + 1) + "</td>" +
          '<td class="ft-c-name"><b>' + esc(entry.name) + '</b><span class="ft-sub">' + esc(entry.std_code) +
            " · " + esc(entry.industry || "—") + "</span></td>" +
          '<td class="ft-c-score num" data-label="体检分"><b class="' + scoreClass(entry.factor_score) + '">' + entry.factor_score + "</b></td>" +
          '<td class="ft-c-trend num" data-label="趋势分">' + (trend.score != null ? trend.score : "—") + "</td>" +
          '<td class="ft-c-ma">' + esc(trend.ma_alignment || "—") + "</td>" +
          '<td class="ft-c-pills"><div class="ft-pill-row">' + renderChecksInline(entry) + "</div></td>" +
          '<td class="ft-c-price num">' + fmtNum(entry.price, 2) +
            '<span class="ft-sub ' + (entry.pct_chg > 0 ? "up" : entry.pct_chg < 0 ? "down" : "") + '">' +
            fmtPct(entry.pct_chg, true) + "</span></td>" +
          '<td class="ft-c-pattern num" data-label="形态">' + (patternCount ? patternCount + " 个" : "—") + "</td>" +
        "</tr>"
      );
    }).join("");

    Array.prototype.forEach.call(tbodyEl.querySelectorAll("tr"), function (tr) {
      tr.addEventListener("click", function () {
        selectEntry(tr.getAttribute("data-code"), tr);
      });
    });
  }

  /* ---------- 详情 ---------- */
  function updateActiveRow() {
    Array.prototype.forEach.call(tbodyEl.querySelectorAll("tr"), function (tr) {
      tr.classList.toggle("active", tr.getAttribute("data-code") === selectedCode);
    });
  }

  function selectEntry(code, anchorRow) {
    if (!panelData) return;
    const entry = (panelData.entries || []).find(function (e) { return e.std_code === code; });
    if (!entry) return;
    selectedCode = code;
    updateActiveRow();
    renderDetail(entry);
    if (anchorRow) openKlinePopup(entry, anchorRow);
  }

  function renderDetail(entry) {
    const trend = entry.trend || {};
    const quant = entry.quant || {};

    document.getElementById("ft-detail-name").textContent = entry.name || "—";
    document.getElementById("ft-detail-code").textContent = entry.std_code || "";

    const metrics = [
      "体检分 <b>" + entry.factor_score + "</b>",
      "趋势分 <b>" + (trend.score != null ? trend.score : "—") + "</b>",
      "正面 <b>" + entry.good_count + "</b> / 风险 <b>" + entry.bad_count + "</b>",
      "K线 <b>" + entry.bars_used + "</b> 根",
    ];
    document.getElementById("ft-detail-metrics").innerHTML = metrics.join("　");

    renderRadar(entry);
    renderCheckList(entry);
    renderTrend(entry);
    renderLevels(entry);
    renderFactors(entry);
  }

  /* ---------- 日 K 蜡烛图浮窗 ---------- */
  function positionKlinePopup(anchorRow) {
    const pop = document.getElementById("ft-kline-pop");
    if (!pop || !anchorRow) return;
    const margin = 12;
    const gap = 10;
    const rect = anchorRow.getBoundingClientRect();
    const popW = pop.offsetWidth;
    const popH = pop.offsetHeight;

    let left = rect.left;
    left = Math.max(margin, Math.min(left, window.innerWidth - popW - margin));

    let placement = "below";
    let top = rect.bottom + gap;
    if (top + popH > window.innerHeight - margin) {
      const above = rect.top - popH - gap;
      if (above >= margin) {
        top = above;
        placement = "above";
      } else {
        top = Math.max(margin, Math.min(rect.bottom + gap, window.innerHeight - popH - margin));
        placement = "overlap";
      }
    }

    const cell = anchorRow.children[1] || anchorRow;
    const cellRect = cell.getBoundingClientRect();
    const arrowX = Math.max(20, Math.min(cellRect.left + 36 - left, popW - 20));

    pop.setAttribute("data-placement", placement);
    pop.style.left = Math.round(left) + "px";
    pop.style.top = Math.round(top) + "px";
    pop.style.setProperty("--ft-arrow-x", Math.round(arrowX) + "px");
  }

  function closeKlinePopup() {
    const pop = document.getElementById("ft-kline-pop");
    if (!pop || !pop.classList.contains("open")) return;
    pop.classList.remove("open");
    klineSeq++;
    klineAnchor = null;
    const chart = charts.kline;
    if (chart) chart.hideLoading();
  }

  function openKlinePopup(entry, anchorRow) {
    const pop = document.getElementById("ft-kline-pop");
    if (!pop) return;
    klineAnchor = anchorRow;
    pop.classList.add("open");
    positionKlinePopup(anchorRow);
    loadKline(entry);
  }

  function calcMA(closes, n) {
    let sum = 0;
    return closes.map(function (c, i) {
      sum += c;
      if (i >= n) sum -= closes[i - n];
      return i >= n - 1 ? Number((sum / n).toFixed(3)) : null;
    });
  }

  function klineMessage(msg) {
    const chart = ensureChart("kline", "ft-kline-chart");
    if (!chart) return;
    chart.hideLoading();
    chart.clear();
    chart.setOption({
      title: {
        text: msg,
        left: "center",
        top: "middle",
        textStyle: { color: "#7b8b95", fontSize: 13, fontWeight: 400 },
      },
    });
  }

  function loadKline(entry) {
    const code = entry.std_code;
    const titleEl = document.getElementById("ft-kline-title");
    if (titleEl) titleEl.textContent = (entry.name || code) + " · 日 K 走势";

    if (klineBarsCache[code]) {
      drawKline(entry, klineBarsCache[code]);
      return;
    }
    const seq = ++klineSeq;
    const chart = ensureChart("kline", "ft-kline-chart");
    if (chart) {
      chart.showLoading({
        text: "加载 K 线…",
        color: "#2f7f78",
        textColor: "#7b8b95",
        maskColor: "rgba(255,255,255,0.6)",
        fontSize: 12,
      });
    }
    fetch("/api/factor-kline/" + encodeURIComponent(code), { cache: "no-store" })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
          return data;
        });
      })
      .then(function (data) {
        klineBarsCache[code] = data.bars || [];
        if (seq !== klineSeq || selectedCode !== code) return;
        drawKline(entry, klineBarsCache[code]);
      })
      .catch(function (err) {
        if (seq !== klineSeq || selectedCode !== code) return;
        klineMessage(err && err.message ? err.message : "K 线加载失败");
      });
  }

  function drawKline(entry, bars) {
    const chart = ensureChart("kline", "ft-kline-chart");
    if (!chart) return;
    chart.hideLoading();
    const subEl = document.getElementById("ft-kline-sub");
    if (!bars.length) {
      if (subEl) subEl.textContent = "缺少该标的日 K 缓存";
      klineMessage("缺少该标的日 K 缓存，请先点「同步数据」");
      return;
    }

    const dates = bars.map(function (b) { return b.time; });
    const ohlc = bars.map(function (b) { return [b.open, b.close, b.low, b.high]; });
    const closes = bars.map(function (b) { return b.close; });
    const vols = bars.map(function (b) {
      return {
        value: b.volume,
        itemStyle: { color: b.close >= b.open ? "rgba(199,92,104,0.5)" : "rgba(57,134,107,0.45)" },
      };
    });

    const trend = entry.trend || {};
    const levelData = [];
    (trend.support_levels || []).forEach(function (v, i) {
      if (v == null) return;
      levelData.push({
        yAxis: v,
        name: "支撑" + (i ? i + 1 : ""),
        lineStyle: { color: "#39866b", type: "dashed", width: 1 },
        label: { color: "#39866b", fontSize: 10, position: "insideEndTop" },
      });
    });
    (trend.resistance_levels || []).forEach(function (v, i) {
      if (v == null) return;
      levelData.push({
        yAxis: v,
        name: "压力" + (i ? i + 1 : ""),
        lineStyle: { color: "#c75c68", type: "dashed", width: 1 },
        label: { color: "#c75c68", fontSize: 10, position: "insideEndTop" },
      });
    });

    if (subEl) {
      subEl.textContent =
        "前复权日 K（" + bars.length + " 根，默认显示近 120 根，可拖动缩放）· MA5 / MA10 / MA20 / MA60 · 虚线为支撑 / 压力位";
    }

    const DEFAULT_SPAN = 120;
    const zoomStart = Math.max(0, dates.length - DEFAULT_SPAN);
    const zoomEnd = dates.length - 1;

    chart.setOption(
      {
        animation: true,
        animationDuration: 300,
        legend: {
          data: ["日K", "MA5", "MA10", "MA20", "MA60"],
          top: 0,
          left: 8,
          itemWidth: 14,
          itemHeight: 8,
          textStyle: { color: "#526671", fontSize: 11 },
        },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "cross" },
          backgroundColor: "rgba(255,255,255,0.96)",
          borderColor: "#e5edf1",
          textStyle: { color: "#263740", fontSize: 12 },
          formatter: function (params) {
            if (!params || !params.length) return "";
            const idx = params[0].dataIndex;
            const bar = bars[idx];
            if (!bar) return "";
            const prev = idx > 0 ? bars[idx - 1] : null;
            const chg = prev && prev.close ? ((bar.close - prev.close) / prev.close) * 100 : null;
            const chgColor = chg == null ? "#526671" : chg > 0 ? "#c75c68" : chg < 0 ? "#39866b" : "#526671";
            const lines = [
              "<b>" + esc(bar.time) + "</b>",
              "开 " + fmtNum(bar.open, 2) + "　收 " + fmtNum(bar.close, 2),
              "高 " + fmtNum(bar.high, 2) + "　低 " + fmtNum(bar.low, 2),
            ];
            if (chg != null) {
              lines.push('涨跌 <span style="color:' + chgColor + '">' + fmtPct(chg, true) + "</span>");
            }
            lines.push("量 " + Number(bar.volume || 0).toLocaleString("zh-CN", { maximumFractionDigits: 0 }));
            return lines.join("<br/>");
          },
        },
        axisPointer: {
          link: [{ xAxisIndex: "all" }],
          label: { backgroundColor: "#2f7f78" },
        },
        grid: [
          { left: 52, right: 18, top: 32, height: "56%" },
          { left: 52, right: 18, top: "70%", height: "14%" },
        ],
        xAxis: [
          {
            type: "category",
            data: dates,
            axisLine: { lineStyle: { color: "#dce6eb" } },
            axisLabel: { show: false },
            axisTick: { show: false },
          },
          {
            type: "category",
            gridIndex: 1,
            data: dates,
            axisLine: { lineStyle: { color: "#dce6eb" } },
            axisLabel: { color: "#7b8b95", fontSize: 10, hideOverlap: true },
            axisTick: { show: false },
          },
        ],
        yAxis: [
          {
            scale: true,
            splitLine: { lineStyle: { color: "#eef3f6" } },
            axisLabel: { color: "#7b8b95", fontSize: 10 },
          },
          {
            gridIndex: 1,
            splitNumber: 2,
            splitLine: { show: false },
            axisLabel: { show: false },
          },
        ],
        dataZoom: [
          {
            type: "inside",
            xAxisIndex: [0, 1],
            startValue: zoomStart,
            endValue: zoomEnd,
            zoomOnMouseWheel: false,
            moveOnMouseWheel: false,
          },
          {
            type: "slider",
            xAxisIndex: [0, 1],
            startValue: zoomStart,
            endValue: zoomEnd,
            bottom: 2,
            height: 14,
            borderColor: "#e5edf1",
            fillerColor: "rgba(47,127,120,0.12)",
            textStyle: { color: "#7b8b95", fontSize: 10 },
            handleStyle: { color: "#2f7f78" },
            dataBackground: {
              lineStyle: { color: "#dce7eb" },
              areaStyle: { color: "rgba(215,203,184,0.3)" },
            },
          },
        ],
        series: [
          {
            name: "日K",
            type: "candlestick",
            data: ohlc,
            itemStyle: {
              color: "#c75c68",
              color0: "#39866b",
              borderColor: "#c75c68",
              borderColor0: "#39866b",
            },
            markLine: {
              symbol: "none",
              silent: true,
              lineStyle: { type: "dashed", width: 1 },
              data: levelData,
            },
          },
          {
            name: "MA5",
            type: "line",
            data: calcMA(closes, 5),
            showSymbol: false,
            lineStyle: { width: 1.2, color: "#2f7f78" },
          },
          {
            name: "MA10",
            type: "line",
            data: calcMA(closes, 10),
            showSymbol: false,
            lineStyle: { width: 1.2, color: "#d9822b" },
          },
          {
            name: "MA20",
            type: "line",
            data: calcMA(closes, 20),
            showSymbol: false,
            lineStyle: { width: 1.2, color: "#6b7bd6" },
          },
          {
            name: "MA60",
            type: "line",
            data: calcMA(closes, 60),
            showSymbol: false,
            lineStyle: { width: 1.2, color: "#8a99a3", type: "dashed" },
          },
          {
            name: "成交量",
            type: "bar",
            xAxisIndex: 1,
            yAxisIndex: 1,
            data: vols,
          },
        ],
      },
      true
    );
  }

  function renderRadar(entry) {
    const chart = ensureChart("radar", "ft-radar-chart");
    if (!chart) return;
    const checks = entry.checks || [];
    const STATE_SCORE = { good: 100, neutral: 55, bad: 12 };
    const indicator = checks.map(function (c) {
      return { name: c.name, max: 100 };
    });
    const values = checks.map(function (c) { return STATE_SCORE[c.state] != null ? STATE_SCORE[c.state] : 55; });

    chart.setOption({
      backgroundColor: "transparent",
      animation: true,
      tooltip: {
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 },
      },
      radar: {
        indicator: indicator,
        center: ["50%", "54%"],
        radius: "62%",
        axisName: { color: "#526671", fontSize: 11 },
        splitLine: { lineStyle: { color: "#e5edf1" } },
        splitArea: { areaStyle: { color: ["rgba(255,255,255,0.4)", "rgba(240,247,249,0.6)"] } },
        axisLine: { lineStyle: { color: "#e5edf1" } },
      },
      series: [
        {
          type: "radar",
          symbolSize: 5,
          data: [
            {
              value: values,
              name: entry.name,
              areaStyle: { color: "rgba(47,127,120,0.18)" },
              lineStyle: { color: "#2f7f78", width: 2 },
              itemStyle: { color: "#2f7f78" },
            },
          ],
        },
      ],
    }, true);
    chart.resize();
  }

  function renderCheckList(entry) {
    const listEl = document.getElementById("ft-check-list");
    const checks = entry.checks || [];
    listEl.innerHTML = checks.map(function (c) {
      const cls = STATE_PILL[c.state] || "neutral";
      return (
        '<li class="ft-check-item">' +
          '<span class="ft-check-name">' + esc(c.name) + "</span>" +
          '<span class="sc-pill ' + cls + '">' + (STATE_LABEL[c.state] || c.state) + "</span>" +
          '<span class="ft-check-detail">' + esc(c.detail) + "</span>" +
        "</li>"
      );
    }).join("");
  }

  function renderTrend(entry) {
    const trend = entry.trend || {};
    const subEl = document.getElementById("ft-trend-sub");
    subEl.textContent =
      (trend.trend_status || "—") + " · " + (trend.ma_alignment || "均线未成形") +
      " · MACD " + zh(trend.macd_status) +
      " · RSI6 " + fmtNum(trend.rsi6, 1) + "（" + zh(trend.rsi_status) + "）";

    const chart = ensureChart("gauge", "ft-gauge");
    if (chart) {
      chart.setOption({
        backgroundColor: "transparent",
        animation: true,
        series: [
          {
            type: "gauge",
            startAngle: 210,
            endAngle: -30,
            min: 0,
            max: 100,
            radius: "92%",
            center: ["50%", "58%"],
            progress: { show: true, width: 12, itemStyle: { color: trend.score >= 60 ? "#c75c68" : trend.score < 40 ? "#39866b" : "#2f7f78" } },
            axisLine: { lineStyle: { width: 12, color: [[1, "#eef4f6"]] } },
            axisTick: { show: false },
            splitLine: { show: false },
            axisLabel: { show: false },
            pointer: { show: false },
            anchor: { show: false },
            title: { show: false },
            detail: {
              valueAnimation: true,
              offsetCenter: [0, "0%"],
              fontSize: 26,
              fontWeight: 600,
              color: "#1b3039",
              formatter: "{value}",
            },
            data: [{ value: trend.score != null ? trend.score : 0 }],
          },
        ],
      }, true);
      chart.resize();
    }

    const reasonsEl = document.getElementById("ft-reasons");
    const risksEl = document.getElementById("ft-risks");
    const reasons = trend.signal_reasons || [];
    const risks = trend.risk_factors || [];
    reasonsEl.innerHTML = reasons.length
      ? reasons.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("")
      : '<li class="ft-empty">无正面信号</li>';
    risksEl.innerHTML = risks.length
      ? risks.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("")
      : '<li class="ft-empty">无风险提示</li>';
  }

  function renderLevels(entry) {
    const trend = entry.trend || {};
    const supports = (trend.support_levels || []).filter(function (v) { return v != null; });
    const resists = (trend.resistance_levels || []).filter(function (v) { return v != null; });
    const blocks = [
      { label: "现价", value: entry.price, cls: "" },
      { label: "MA5", value: trend.ma5, cls: "" },
      { label: "MA10", value: trend.ma10, cls: "" },
      { label: "MA20", value: trend.ma20, cls: "" },
      { label: "MA60", value: trend.ma60, cls: "" },
      { label: "支撑位", value: supports.length ? supports[0] : null, cls: "down" },
      { label: "压力位", value: resists.length ? resists[0] : null, cls: "up" },
      { label: "乖离 MA5", value: trend.bias_ma5, cls: "", suffix: "%" },
    ];
    document.getElementById("ft-levels").innerHTML = blocks.map(function (b) {
      const shown = b.suffix === "%" ? fmtPct(b.value, true) : fmtNum(b.value, 3);
      return (
        '<div class="ft-level-item">' +
          '<span class="ft-level-label">' + b.label + "</span>" +
          '<span class="ft-level-val ' + (b.cls || "") + '">' + shown + "</span>" +
        "</div>"
      );
    }).join("");
  }

  function renderFactors(entry) {
    const q = entry.quant || {};
    const items = [
      { label: "综合分", value: q.quant_composite_score, digits: 0 },
      { label: "因子状态", value: zh(q.quant_regime), raw: true },
      { label: "ADX(14)", value: q.adx_14, digits: 1 },
      { label: "ADX 状态", value: zh(q.adx_regime), raw: true },
      { label: "ATR%", value: q.atr_pct, digits: 2, suffix: "%" },
      { label: "VCP 收敛比", value: q.vcp_contraction_ratio, digits: 2 },
      { label: "BOLL 带宽%", value: q.boll_bandwidth_pct, digits: 2, suffix: "%" },
      { label: "BOLL 收口", value: q.boll_squeeze ? "是" : "否", raw: true },
      { label: "Donchian", value: zh(q.donchian_signal), raw: true },
      { label: "KDJ K/D/J", value: [q.kdj_k, q.kdj_d, q.kdj_j], digits: 1, triple: true },
      { label: "OBV 趋势", value: zh(q.obv_trend), raw: true },
      { label: "MFI(14)", value: q.mfi_14, digits: 1 },
      { label: "ROC 20日%", value: q.roc_20_pct, digits: 2, suffix: "%" },
      { label: "距60日高%", value: q.dist_from_high_60_pct, digits: 2, suffix: "%" },
      { label: "60日最大回撤%", value: q.max_drawdown_60_pct, digits: 2, suffix: "%" },
      { label: "Sharpe(60)", value: q.sharpe_60, digits: 2 },
    ];
    document.getElementById("ft-factor-grid").innerHTML = items.map(function (it) {
      let shown;
      if (it.raw) {
        shown = it.value;
      } else if (it.triple) {
        shown = (it.value || []).map(function (v) { return fmtNum(v, it.digits); }).join(" / ");
      } else {
        shown = fmtNum(it.value, it.digits) + (it.suffix || "");
      }
      return (
        '<div class="ft-factor-item">' +
          '<span class="ft-factor-label">' + esc(it.label) + "</span>" +
          '<span class="ft-factor-val">' + esc(shown) + "</span>" +
        "</div>"
      );
    }).join("");
  }

  /* ---------- AI 体检总评 ---------- */
  const aiBtn = document.getElementById("ft-ai-btn");
  const aiModal = document.getElementById("ft-ai-modal");
  const aiTextEl = document.getElementById("ft-ai-modal-text");
  const aiMetaEl = document.getElementById("ft-ai-modal-meta");
  const aiRefreshBtn = document.getElementById("ft-ai-refresh");
  const aiCopyBtn = document.getElementById("ft-ai-copy");
  const aiCloseBtn = document.getElementById("ft-ai-modal-close");
  let aiReviewText = "";
  let aiLoading = false;

  function setAiLoading(flag) {
    aiLoading = flag;
    if (aiBtn) {
      aiBtn.disabled = flag;
      aiBtn.textContent = flag ? "AI体检中…" : "AI体检";
    }
    if (aiRefreshBtn) aiRefreshBtn.disabled = flag;
    if (aiCopyBtn) aiCopyBtn.disabled = flag || !aiReviewText;
  }

  function closeAiModal() {
    if (aiModal) aiModal.hidden = true;
  }

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
    } catch (e) {
      // ignore
    }
    document.body.removeChild(ta);
  }

  function copyAiReview() {
    if (!aiReviewText) return;
    const done = function () {
      if (!aiCopyBtn) return;
      aiCopyBtn.textContent = "已复制";
      setTimeout(function () { aiCopyBtn.textContent = "复制结论"; }, 1500);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(aiReviewText).then(done, function () {
        fallbackCopy(aiReviewText);
        done();
      });
    } else {
      fallbackCopy(aiReviewText);
      done();
    }
  }

  function requestAiReview(refresh) {
    if (!aiModal || aiLoading) return;
    aiModal.hidden = false;
    setAiLoading(true);
    aiReviewText = "";
    aiTextEl.textContent = "正在让大模型审阅候选池体检数据，通常需要 10-30 秒…";
    aiMetaEl.textContent = "";
    fetch("/api/factor-ai-review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: !!refresh }),
    })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
          return data;
        });
      })
      .then(function (data) {
        aiReviewText = data.review || "";
        aiTextEl.textContent = aiReviewText;
        const meta = [];
        if (data.model) meta.push("模型 " + data.model);
        if (data.generated_at) meta.push("生成于 " + data.generated_at);
        if (data.cached) meta.push("按当前体检面板复用了上次结果，可点「重新生成」");
        aiMetaEl.textContent = meta.join(" · ");
      })
      .catch(function (err) {
        aiReviewText = "";
        const msg = err && err.message ? err.message : "AI 体检失败";
        aiTextEl.textContent = msg;
        if (/ai_config|缺少\s*(api_key|base_url|model)/.test(msg)) {
          aiMetaEl.textContent = "请先填写 AI 接口配置，保存后会自动重新生成。";
          openAiConfig(true);
        } else {
          aiMetaEl.textContent = "可点「接口配置」检查 Base URL / API Key / Model，或稍后重试。";
        }
      })
      .then(function () {
        setAiLoading(false);
      });
  }

  if (aiBtn) aiBtn.addEventListener("click", function () { requestAiReview(false); });
  if (aiRefreshBtn) aiRefreshBtn.addEventListener("click", function () { requestAiReview(true); });
  if (aiCopyBtn) aiCopyBtn.addEventListener("click", copyAiReview);
  if (aiCloseBtn) aiCloseBtn.addEventListener("click", closeAiModal);
  if (aiModal) {
    const aiMask = aiModal.querySelector(".modal-mask");
    if (aiMask) aiMask.addEventListener("click", closeAiModal);
  }

  /* ---------- AI 接口配置 ---------- */
  const aiConfigBtn = document.getElementById("ft-ai-config-btn");
  const aiConfigOpenBtn = document.getElementById("ft-ai-config-open");
  const aiConfigModal = document.getElementById("ft-ai-config-modal");
  const aiConfigForm = document.getElementById("ft-ai-config-form");
  const aiBaseInput = document.getElementById("ft-ai-base-url");
  const aiModelInput = document.getElementById("ft-ai-model");
  const aiKeyInput = document.getElementById("ft-ai-api-key");
  const aiKeyHint = document.getElementById("ft-ai-key-hint");
  const aiConfigStatus = document.getElementById("ft-ai-config-status");
  const aiConfigSave = document.getElementById("ft-ai-config-save");
  const aiConfigCancel = document.getElementById("ft-ai-config-cancel");
  let aiConfigAutoRun = false;
  let aiConfigSaving = false;

  function setConfigStatus(msg, ok) {
    if (!aiConfigStatus) return;
    aiConfigStatus.textContent = msg || "";
    aiConfigStatus.classList.toggle("ok", !!ok);
  }

  function applyConfigHint(data) {
    if (aiKeyHint) {
      aiKeyHint.textContent = data && data.has_api_key
        ? "已配置 " + (data.api_key_hint || "") + "，留空则保持不变"
        : "尚未配置 API Key";
    }
    if (aiKeyInput) aiKeyInput.placeholder = data && data.has_api_key ? "留空保持不变" : "sk-...";
  }

  function closeAiConfig() {
    if (aiConfigModal) aiConfigModal.hidden = true;
    aiConfigAutoRun = false;
  }

  function openAiConfig(autoRun) {
    if (!aiConfigModal) return;
    aiConfigAutoRun = !!autoRun;
    setConfigStatus("", false);
    if (aiKeyInput) aiKeyInput.value = "";
    if (aiKeyHint) aiKeyHint.textContent = "读取中…";
    aiConfigModal.hidden = false;
    fetch("/api/ai-config", { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (data) {
        if (!aiBaseInput || !aiModelInput) return;
        aiBaseInput.value = data.base_url || "";
        aiModelInput.value = data.model || "";
        applyConfigHint(data);
      })
      .catch(function () {
        if (aiKeyHint) aiKeyHint.textContent = "读取配置失败，可直接填写并保存";
      });
  }

  function saveAiConfig() {
    if (aiConfigSaving) return;
    const baseUrl = aiBaseInput ? aiBaseInput.value.trim() : "";
    const model = aiModelInput ? aiModelInput.value.trim() : "";
    const apiKey = aiKeyInput ? aiKeyInput.value.trim() : "";
    if (!baseUrl || !model) {
      setConfigStatus("请填写 Base URL 和 Model", false);
      return;
    }
    aiConfigSaving = true;
    if (aiConfigSave) {
      aiConfigSave.disabled = true;
      aiConfigSave.textContent = "保存中…";
    }
    setConfigStatus("", false);
    fetch("/api/ai-config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ base_url: baseUrl, model: model, api_key: apiKey }),
    })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
          return data;
        });
      })
      .then(function (data) {
        setConfigStatus("配置已保存", true);
        if (aiKeyInput) aiKeyInput.value = "";
        applyConfigHint(data);
        const runAfter = aiConfigAutoRun;
        setTimeout(function () {
          closeAiConfig();
          if (runAfter) requestAiReview(false);
        }, 500);
      })
      .catch(function (err) {
        setConfigStatus(err && err.message ? err.message : "保存失败", false);
      })
      .then(function () {
        aiConfigSaving = false;
        if (aiConfigSave) {
          aiConfigSave.disabled = false;
          aiConfigSave.textContent = "保存配置";
        }
      });
  }

  if (aiConfigBtn) aiConfigBtn.addEventListener("click", function () { openAiConfig(false); });
  if (aiConfigOpenBtn) aiConfigOpenBtn.addEventListener("click", function () { openAiConfig(false); });
  if (aiConfigCancel) aiConfigCancel.addEventListener("click", closeAiConfig);
  if (aiConfigForm) {
    aiConfigForm.addEventListener("submit", function (e) {
      e.preventDefault();
      saveAiConfig();
    });
  }
  if (aiConfigModal) {
    const cfgMask = aiConfigModal.querySelector(".modal-mask");
    if (cfgMask) cfgMask.addEventListener("click", closeAiConfig);
  }

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (aiConfigModal && !aiConfigModal.hidden) {
      closeAiConfig();
      return;
    }
    if (aiModal && !aiModal.hidden) closeAiModal();
  });

  /* ---------- 加载 ---------- */
  function render(data) {
    panelData = data;
    renderKPIs(data);
    renderTable();
    const entries = sortedEntries();
    if (entries.length) selectEntry(entries[0].std_code);
  }

  function load() {
    if (location.protocol === "file:") {
      showStatus("请勿用 file:// 直接打开，请先运行 start.bat");
      return Promise.resolve();
    }
    return fetch("/api/factor-panel", { cache: "no-store" })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "还没有数据，先点「同步数据」");
          return data;
        });
      })
      .then(render)
      .catch(function (err) {
        showStatus(err.message || "数据没有加载出来");
      });
  }

  /* ---------- 事件 ---------- */
  const seg = document.getElementById("ft-sort-seg");
  if (seg) {
    seg.addEventListener("click", function (e) {
      const btn = e.target.closest("button[data-sort]");
      if (!btn) return;
      Array.prototype.forEach.call(seg.querySelectorAll("button"), function (b) {
        b.classList.toggle("active", b === btn);
      });
      currentSort = btn.getAttribute("data-sort");
      closeKlinePopup();
      renderTable();
    });
  }

  const closeBtn = document.getElementById("ft-kline-close");
  if (closeBtn) closeBtn.addEventListener("click", closeKlinePopup);

  document.addEventListener("mousedown", function (e) {
    const pop = document.getElementById("ft-kline-pop");
    if (!pop || !pop.classList.contains("open")) return;
    if (pop.contains(e.target)) return;
    if (e.target.closest && e.target.closest("#ft-tbody tr")) return;
    closeKlinePopup();
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeKlinePopup();
  });

  window.addEventListener("scroll", function () {
    if (!klineAnchor || !document.contains(klineAnchor)) return;
    const rect = klineAnchor.getBoundingClientRect();
    if (rect.bottom < 0 || rect.top > window.innerHeight) {
      closeKlinePopup();
      return;
    }
    positionKlinePopup(klineAnchor);
  }, { passive: true });

  window.addEventListener("resize", function () {
    Object.keys(charts).forEach(function (k) { if (charts[k]) charts[k].resize(); });
    if (klineAnchor) positionKlinePopup(klineAnchor);
  });
  if (window.ResizeObserver) {
    [["radar", "ft-radar-chart"], ["gauge", "ft-gauge"], ["kline", "ft-kline-chart"]].forEach(function (pair) {
      const el = document.getElementById(pair[1]);
      if (el) new ResizeObserver(function () { if (charts[pair[0]]) charts[pair[0]].resize(); }).observe(el);
    });
    const popEl = document.getElementById("ft-kline-pop");
    if (popEl) {
      new ResizeObserver(function () {
        if (klineAnchor && popEl.classList.contains("open")) positionKlinePopup(klineAnchor);
      }).observe(popEl);
    }
  }

  load();
})();
