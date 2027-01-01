(function () {
  const INDICES = [
    { key: "IXIC", name: "纳斯达克综合", shortName: "纳指", code: "US.IXIC", color: "#2b6cb0", volLabel: "成交量" },
    { key: "HSI", name: "恒生指数", shortName: "恒指", code: "HK.HSI", color: "#d97706", volLabel: "成交额" },
    { key: "HS300", name: "沪深300", shortName: "沪深300", code: "SH.000300", color: "#c4475d", volLabel: "成交量" },
  ];

  const SPEC_BY_KEY = {};
  INDICES.forEach(function (s) { SPEC_BY_KEY[s.key] = s; });

  const state = {
    range: "ytd",
    selected: new Set(["IXIC", "HSI", "HS300"]),
    barsByKey: {},
    barMapByKey: {},
    chart: null,
  };

  const chartEl = document.getElementById("gi-main-chart");
  const titleEl = document.getElementById("gi-chart-title");
  const hintEl = document.getElementById("gi-chart-hint");
  const statusEl = document.getElementById("gi-status");
  const cardsEl = document.getElementById("gi-cards");
  const rangeTabs = document.getElementById("gi-range-tabs");
  const selectAllBtn = document.getElementById("gi-select-all");

  function setStatus(msg) {
    if (!statusEl) return;
    if (!msg) {
      statusEl.hidden = true;
      statusEl.textContent = "";
    } else {
      statusEl.hidden = false;
      statusEl.textContent = msg;
    }
  }

  function fmtNum(n, digits) {
    if (!Number.isFinite(n)) return "—";
    return n.toLocaleString("zh-CN", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtPct(v) {
    if (!Number.isFinite(v)) return "—";
    return (v > 0 ? "+" : "") + v.toFixed(2) + "%";
  }

  function fmtVol(v) {
    if (!Number.isFinite(v) || v <= 0) return "—";
    if (v >= 1e8) return (v / 1e8).toFixed(2) + " 亿";
    if (v >= 1e4) return (v / 1e4).toFixed(2) + " 万";
    return fmtNum(v, 0);
  }

  function calcMA(bars, n) {
    const out = new Array(bars.length);
    let sum = 0;
    for (let i = 0; i < bars.length; i++) {
      sum += bars[i].close;
      if (i >= n) sum -= bars[i - n].close;
      out[i] = i >= n - 1 ? Number((sum / n).toFixed(2)) : null;
    }
    return out;
  }

  function shiftDate(isoDate, months, years) {
    const parts = isoDate.split("-").map(Number);
    const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    if (years) d.setUTCFullYear(d.getUTCFullYear() - years);
    if (months) d.setUTCMonth(d.getUTCMonth() - months);
    const y = d.getUTCFullYear();
    const m = String(d.getUTCMonth() + 1).padStart(2, "0");
    const day = String(d.getUTCDate()).padStart(2, "0");
    return y + "-" + m + "-" + day;
  }

  function resolveCutoff(lastDate, rangeKey) {
    if (!lastDate || rangeKey === "all") return null;
    if (rangeKey === "3m") return shiftDate(lastDate, 3, 0);
    if (rangeKey === "6m") return shiftDate(lastDate, 6, 0);
    if (rangeKey === "ytd") return lastDate.slice(0, 4) + "-01-01";
    if (rangeKey === "1y") return shiftDate(lastDate, 0, 1);
    if (rangeKey === "3y") return shiftDate(lastDate, 0, 3);
    return null;
  }

  function resolveStartIdx(dates, rangeKey) {
    if (!dates.length) return 0;
    const cutoff = resolveCutoff(dates[dates.length - 1], rangeKey);
    if (!cutoff) return 0;
    const idx = dates.findIndex(function (d) { return d >= cutoff; });
    return idx >= 0 ? idx : Math.max(0, dates.length - 60);
  }

  function getActiveSpecs() {
    return INDICES.filter(function (s) {
      return state.selected.has(s.key) && state.barsByKey[s.key] && state.barsByKey[s.key].length;
    });
  }

  function syncCardSelectionUI() {
    INDICES.forEach(function (spec) {
      const card = document.querySelector('.gi-card[data-key="' + spec.key + '"]');
      if (!card) return;
      const isOn = state.selected.has(spec.key);
      card.classList.toggle("active", isOn);
      card.setAttribute("aria-pressed", isOn ? "true" : "false");
    });
    if (selectAllBtn) {
      selectAllBtn.disabled = state.selected.size === INDICES.length;
    }
  }

  function updateCards() {
    const latestDates = INDICES.map(function (spec) {
      const bars = state.barsByKey[spec.key];
      return bars && bars.length ? bars[bars.length - 1].time : "";
    }).filter(Boolean).sort();
    const headerAsof = document.getElementById("gi-asof");
    if (headerAsof) headerAsof.textContent = latestDates[latestDates.length - 1] || "—";

    INDICES.forEach(function (spec) {
      const bars = state.barsByKey[spec.key];
      const card = document.querySelector('.gi-card[data-key="' + spec.key + '"]');
      if (!card || !bars || !bars.length) return;

      const last = bars[bars.length - 1];
      const prev = bars.length > 1 ? bars[bars.length - 2] : null;
      const dayPct = prev && prev.close ? ((last.close - prev.close) / prev.close) * 100 : null;

      const dates = bars.map(function (b) { return b.time; });
      const startIdx = resolveStartIdx(dates, state.range);
      const baseOpen = bars[startIdx] ? bars[startIdx].open : null;
      const winPct = baseOpen ? ((last.close - baseOpen) / baseOpen) * 100 : null;

      const closeEl = card.querySelector('[data-field="close"]');
      const chgEl = card.querySelector('[data-field="chg"]');
      const winEl = card.querySelector('[data-field="win"]');
      const asofEl = card.querySelector('[data-field="asof"]');

      if (closeEl) closeEl.textContent = fmtNum(last.close, 2);
      if (chgEl) {
        chgEl.textContent = dayPct !== null ? fmtPct(dayPct) : "—";
        chgEl.classList.toggle("up", dayPct !== null && dayPct > 0);
        chgEl.classList.toggle("down", dayPct !== null && dayPct < 0);
      }
      if (winEl) {
        winEl.textContent = "窗累计 " + (winPct !== null ? fmtPct(winPct) : "—");
      }
      if (asofEl) {
        asofEl.textContent = "截至 " + last.time;
      }
    });
  }

  function ensureChart() {
    if (!state.chart) {
      state.chart = echarts.init(chartEl, null, { renderer: "canvas" });
    }
    return state.chart;
  }

  function renderSingleIndex(spec) {
    const bars = state.barsByKey[spec.key];
    const chart = ensureChart();
    const dates = bars.map(function (b) { return b.time; });
    const ohlc = bars.map(function (b) { return [b.open, b.close, b.low, b.high]; });
    const ma5 = calcMA(bars, 5);
    const ma20 = calcMA(bars, 20);
    const ma60 = calcMA(bars, 60);
    const volumes = bars.map(function (b, i) {
      const prevClose = i > 0 ? bars[i - 1].close : b.open;
      const color = b.close >= prevClose ? "#c4475d" : "#2e8b57";
      return { value: b.volume, itemStyle: { color: color, opacity: 0.72 } };
    });

    const startIdx = resolveStartIdx(dates, state.range);
    const slice = bars.slice(startIdx);
    const winHigh = Math.max.apply(null, slice.map(function (b) { return b.high; }));
    const winLow = Math.min.apply(null, slice.map(function (b) { return b.low; }));

    titleEl.innerHTML = spec.name + ' <span class="code">' + spec.code + '</span> · 日 K（原始点位）';
    hintEl.textContent = "区间高 " + fmtNum(winHigh, 2) + " / 低 " + fmtNum(winLow, 2) + " · 点击其他上方卡片可叠加对比";

    chart.setOption({
      animation: false,
      backgroundColor: "transparent",
      legend: {
        top: 0,
        left: 0,
        itemWidth: 12,
        itemHeight: 8,
        textStyle: { color: "#7b8b95", fontSize: 12 },
        data: ["日K", "MA5", "MA20", "MA60"],
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "cross" },
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 },
        formatter: function (params) {
          if (!params || !params.length) return "";
          const i = params[0].dataIndex;
          const b = bars[i];
          if (!b) return "";
          const prev = i > 0 ? bars[i - 1] : null;
          const pct = prev && prev.close ? ((b.close - prev.close) / prev.close) * 100 : null;
          const pctColor = pct === null ? "#263740" : pct > 0 ? "#c4475d" : pct < 0 ? "#2e8b57" : "#263740";
          const lines = [
            "<strong>" + b.time + "</strong> · " + spec.name,
            "开 " + fmtNum(b.open, 2) + " &nbsp; 高 " + fmtNum(b.high, 2),
            "低 " + fmtNum(b.low, 2) + " &nbsp; 收 <strong>" + fmtNum(b.close, 2) + "</strong>",
            '当日 <span style="color:' + pctColor + ';font-weight:600">' + fmtPct(pct) + "</span>",
            spec.volLabel + " " + fmtVol(b.volume),
          ];
          const maBits = [];
          if (ma5[i] != null) maBits.push("MA5 " + fmtNum(ma5[i], 2));
          if (ma20[i] != null) maBits.push("MA20 " + fmtNum(ma20[i], 2));
          if (ma60[i] != null) maBits.push("MA60 " + fmtNum(ma60[i], 2));
          if (maBits.length) lines.push('<span style="color:#7b8b95">' + maBits.join(" · ") + "</span>");
          return lines.join("<br>");
        },
      },
      axisPointer: {
        link: [{ xAxisIndex: "all" }],
        label: { backgroundColor: "#2f7f78" },
      },
      grid: [
        { left: 62, right: 20, top: 34, height: "60%" },
        { left: 62, right: 20, top: "77%", height: "13%" },
      ],
      xAxis: [
        {
          type: "category",
          data: dates,
          boundaryGap: true,
          axisLine: { lineStyle: { color: "#d9d0c4" } },
          axisLabel: { color: "#7b8b95", fontSize: 11 },
          splitLine: { show: false },
          min: "dataMin",
          max: "dataMax",
        },
        {
          type: "category",
          gridIndex: 1,
          data: dates,
          boundaryGap: true,
          axisLine: { lineStyle: { color: "#d9d0c4" } },
          axisLabel: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          min: "dataMin",
          max: "dataMax",
        },
      ],
      yAxis: [
        {
          scale: true,
          axisLine: { show: false },
          axisLabel: { color: "#7b8b95", fontSize: 11 },
          splitLine: { lineStyle: { color: "#edf2f5" } },
        },
        {
          scale: true,
          gridIndex: 1,
          splitNumber: 2,
          axisLabel: { show: false },
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
        },
      ],
      dataZoom: [
        {
          type: "inside",
          xAxisIndex: [0, 1],
          startValue: dates[startIdx],
          endValue: dates[dates.length - 1],
        },
        {
          show: true,
          type: "slider",
          xAxisIndex: [0, 1],
          bottom: 6,
          height: 18,
          startValue: dates[startIdx],
          endValue: dates[dates.length - 1],
          showDetail: false,
          showDataShadow: false,
          moveHandleSize: 0,
          brushSelect: false,
          borderColor: "#e5edf1",
          fillerColor: "rgba(157, 44, 44, 0.12)",
          handleStyle: { color: "#2f7f78" },
        },
      ],
      series: [
        {
          name: "日K",
          type: "candlestick",
          data: ohlc,
          itemStyle: {
            color: "#c4475d",
            color0: "#2e8b57",
            borderColor: "#c4475d",
            borderColor0: "#2e8b57",
          },
        },
        {
          name: "MA5",
          type: "line",
          data: ma5,
          showSymbol: false,
          itemStyle: { color: "#d49b35" },
          lineStyle: { width: 1.1, color: "#d49b35" },
        },
        {
          name: "MA20",
          type: "line",
          data: ma20,
          showSymbol: false,
          itemStyle: { color: "#3b6ea5" },
          lineStyle: { width: 1.2, color: "#3b6ea5" },
        },
        {
          name: "MA60",
          type: "line",
          data: ma60,
          showSymbol: false,
          itemStyle: { color: "#7a5195" },
          lineStyle: { width: 1.2, color: "#7a5195" },
        },
        {
          name: spec.volLabel,
          type: "bar",
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: volumes,
        },
      ],
    }, true);
  }

  function renderMultiIndices(specs) {
    const chart = ensureChart();
    const dateSet = new Set();
    specs.forEach(function (spec) {
      state.barsByKey[spec.key].forEach(function (b) { dateSet.add(b.time); });
    });
    const dates = Array.from(dateSet).sort();
    const startIdx = resolveStartIdx(dates, state.range);
    const startDate = dates[startIdx];

    // 窗累计仍用起点开盘价算涨跌幅，仅用于卡片/悬停提示，不进纵坐标
    const baseByKey = {};
    specs.forEach(function (spec) {
      const bars = state.barsByKey[spec.key];
      const firstInWin = bars.find(function (b) { return b.time >= startDate; }) || bars[0];
      baseByKey[spec.key] = firstInWin ? firstInWin.open : 1;
    });

    // 各指数量级不同：每只指数独占一条真实点位 Y 轴，同图叠加看形态
    const yAxes = specs.map(function (spec, i) {
      return {
        type: "value",
        scale: true,
        position: i === 0 ? "left" : "right",
        offset: i <= 1 ? 0 : 58 * (i - 1),
        axisLine: { show: true, lineStyle: { color: spec.color, width: 1.5 } },
        axisTick: { show: true, lineStyle: { color: spec.color } },
        axisLabel: {
          color: spec.color,
          fontSize: 11,
          formatter: function (v) {
            return Number(v).toLocaleString("zh-CN", { maximumFractionDigits: 0 });
          },
        },
        splitLine: {
          show: i === 0,
          lineStyle: { color: "#edf2f5" },
        },
      };
    });

    const series = [];
    specs.forEach(function (spec, axisIdx) {
      const map = state.barMapByKey[spec.key];
      const candleData = [];
      const closeLine = [];
      dates.forEach(function (d) {
        const b = map[d];
        if (!b) {
          candleData.push(["-", "-", "-", "-"]);
          closeLine.push(null);
          return;
        }
        candleData.push([b.open, b.close, b.low, b.high]);
        closeLine.push(b.close);
      });
      series.push({
        name: spec.name + " K线",
        type: "candlestick",
        yAxisIndex: axisIdx,
        data: candleData,
        barMaxWidth: 8,
        z: 2,
        itemStyle: {
          color: spec.color,
          color0: "#ffffff",
          borderColor: spec.color,
          borderColor0: spec.color,
          borderWidth: 1,
          opacity: 0.5,
        },
      });
      series.push({
        name: spec.name,
        type: "line",
        yAxisIndex: axisIdx,
        data: closeLine,
        showSymbol: false,
        connectNulls: true,
        z: 5,
        itemStyle: { color: spec.color },
        lineStyle: { width: 1.3, color: spec.color, type: "solid" },
      });
    });

    const names = specs.map(function (s) { return s.shortName; }).join(" / ");
    titleEl.textContent = names + " · 同图真实点位对比";
    hintEl.textContent = "纵坐标为各指数真实点位（每条 Y 轴同色对应）· 彩色实线=收盘连线 · 半透明蜡烛=当日高低开收";

    const leftPad = 68;
    const rightPad = specs.length === 1 ? 24 : 24 + 58 * (specs.length - 1);

    chart.setOption({
      animation: false,
      backgroundColor: "transparent",
      legend: {
        top: 0,
        left: 0,
        selectedMode: false,
        itemWidth: 18,
        itemHeight: 3,
        textStyle: { color: "#5c564e", fontSize: 12 },
        data: specs.map(function (s) { return s.name; }),
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "cross" },
        backgroundColor: "rgba(255,255,255,0.97)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 },
        formatter: function (params) {
          if (!params || !params.length) return "";
          const i = params[0].dataIndex;
          const day = dates[i];
          const lines = ["<strong>" + day + "</strong>"];
          specs.forEach(function (spec) {
            const b = state.barMapByKey[spec.key][day];
            const dot = '<span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:' + spec.color + '"></span>';
            if (!b) {
              lines.push(dot + spec.name + '：<span style="color:#9a9186">休市</span>');
              return;
            }
            const base = baseByKey[spec.key];
            const cumPct = base ? ((b.close / base) - 1) * 100 : null;
            const bars = state.barsByKey[spec.key];
            const idxInOwn = b._idx;
            const prev = idxInOwn > 0 ? bars[idxInOwn - 1] : null;
            const dayPct = prev && prev.close ? ((b.close - prev.close) / prev.close) * 100 : null;
            const dayColor = dayPct === null ? "#263740" : dayPct > 0 ? "#c4475d" : dayPct < 0 ? "#2e8b57" : "#263740";
            lines.push(
              dot + "<strong>" + spec.name + "</strong> " +
              "收 " + fmtNum(b.close, 2) +
              '（日 <span style="color:' + dayColor + ';font-weight:600">' + fmtPct(dayPct) + "</span> · 窗 " + fmtPct(cumPct) + "）" +
              '<br><span style="color:#7b8b95;padding-left:14px">开 ' + fmtNum(b.open, 2) + " · 高 " + fmtNum(b.high, 2) + " · 低 " + fmtNum(b.low, 2) + "</span>"
            );
          });
          return lines.join("<br>");
        },
      },
      grid: { left: leftPad, right: rightPad, top: 38, bottom: 56 },
      xAxis: {
        type: "category",
        data: dates,
        boundaryGap: true,
        axisLine: { lineStyle: { color: "#d9d0c4" } },
        axisLabel: { color: "#7b8b95", fontSize: 11 },
        splitLine: { show: false },
        min: "dataMin",
        max: "dataMax",
      },
      yAxis: yAxes,
      dataZoom: [
        {
          type: "inside",
          xAxisIndex: 0,
          startValue: dates[startIdx],
          endValue: dates[dates.length - 1],
        },
        {
          show: true,
          type: "slider",
          xAxisIndex: 0,
          bottom: 8,
          height: 20,
          startValue: dates[startIdx],
          endValue: dates[dates.length - 1],
          showDetail: false,
          showDataShadow: false,
          moveHandleSize: 0,
          brushSelect: false,
          borderColor: "#e5edf1",
          fillerColor: "rgba(157, 44, 44, 0.12)",
          handleStyle: { color: "#2f7f78" },
        },
      ],
      series: series,
    }, true);
  }

  function render() {
    syncCardSelectionUI();
    updateCards();
    const specs = getActiveSpecs();
    if (!specs.length) {
      setStatus("暂无可展示的数据，请先点击「同步数据」或运行 python fetch_global_indices.py");
      return;
    }
    setStatus("");
    if (specs.length === 1) {
      renderSingleIndex(specs[0]);
    } else {
      renderMultiIndices(specs);
    }
  }

  async function loadOne(spec) {
    const res = await fetch("/api/indices/" + spec.key, { cache: "no-store" });
    const data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.error || (spec.name + " HTTP " + res.status));
    const bars = data.bars || [];
    const map = {};
    bars.forEach(function (b, idx) {
      b._idx = idx;
      map[b.time] = b;
    });
    state.barsByKey[spec.key] = bars;
    state.barMapByKey[spec.key] = map;
  }

  async function loadAll() {
    if (location.protocol === "file:") {
      setStatus("请勿用 file:// 直接打开，请先运行 start.bat");
      return;
    }
    const errors = [];
    await Promise.all(
      INDICES.map(function (spec) {
        return loadOne(spec).catch(function (err) {
          errors.push(err && err.message ? err.message : String(err));
        });
      })
    );
    render();
    if (errors.length && !getActiveSpecs().length) {
      setStatus("加载指数数据失败：" + errors.join("；"));
    }
  }

  function toggleIndex(key) {
    if (state.selected.has(key)) {
      // 至少保留一个选中，避免空白图
      if (state.selected.size <= 1) return;
      state.selected.delete(key);
    } else {
      state.selected.add(key);
    }
    render();
  }

  function selectOnly(key) {
    state.selected = new Set([key]);
    render();
  }

  if (cardsEl) {
    cardsEl.addEventListener("click", function (e) {
      const onlyBtn = e.target.closest("button[data-only]");
      if (onlyBtn) {
        e.stopPropagation();
        selectOnly(onlyBtn.getAttribute("data-only"));
        return;
      }
      const card = e.target.closest(".gi-card[data-key]");
      if (card) {
        toggleIndex(card.getAttribute("data-key"));
      }
    });
    cardsEl.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" && e.key !== " ") return;
      const card = e.target.closest(".gi-card[data-key]");
      if (card && e.target === card) {
        e.preventDefault();
        toggleIndex(card.getAttribute("data-key"));
      }
    });
  }

  if (selectAllBtn) {
    selectAllBtn.addEventListener("click", function () {
      state.selected = new Set(INDICES.map(function (s) { return s.key; }));
      render();
    });
  }

  if (rangeTabs) {
    rangeTabs.addEventListener("click", function (e) {
      const btn = e.target.closest("button[data-range]");
      if (!btn) return;
      state.range = btn.getAttribute("data-range");
      rangeTabs.querySelectorAll("button").forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      render();
    });
  }

  window.addEventListener("resize", function () {
    if (state.chart) state.chart.resize();
  });

  loadAll();
})();
