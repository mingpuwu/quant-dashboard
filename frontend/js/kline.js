(function () {
  const chartEl = document.getElementById("chart");
  const statusEl = document.getElementById("status");
  const asofEl = document.getElementById("asof");
  const lastCloseEl = document.getElementById("last-close");
  const chgEl = document.getElementById("chg");
  const rangeEl = document.getElementById("range");

  function showError(msg) {
    statusEl.hidden = false;
    statusEl.textContent = msg;
  }

  function fmtNum(n, digits) {
    if (!Number.isFinite(n)) return "—";
    return n.toLocaleString("zh-CN", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function updateSummary(bars) {
    if (!bars.length) return;
    const last = bars[bars.length - 1];
    const prev = bars.length > 1 ? bars[bars.length - 2] : null;
    const high = Math.max(...bars.map((b) => b.high));
    const low = Math.min(...bars.map((b) => b.low));

    asofEl.textContent = last.time;
    lastCloseEl.textContent = fmtNum(last.close, 2);
    rangeEl.textContent = fmtNum(high, 2) + " / " + fmtNum(low, 2);

    if (prev && prev.close) {
      const pct = ((last.close - prev.close) / prev.close) * 100;
      const sign = pct > 0 ? "+" : "";
      chgEl.textContent = sign + pct.toFixed(2) + "%";
      chgEl.classList.toggle("up", pct > 0);
      chgEl.classList.toggle("down", pct < 0);
    } else {
      chgEl.textContent = "—";
    }
  }

  function defaultZoomRange(dates) {
    if (!dates.length) return { start: 0, end: 100 };
    const year = String(new Date().getFullYear());
    let startIdx = dates.findIndex((d) => d.startsWith(year + "-"));
    if (startIdx < 0) {
      const lastYear = dates[dates.length - 1].slice(0, 4);
      startIdx = dates.findIndex((d) => d.startsWith(lastYear + "-"));
      if (startIdx < 0) startIdx = Math.max(0, dates.length - 120);
    }
    return {
      startValue: dates[startIdx],
      endValue: dates[dates.length - 1],
    };
  }

  function renderChart(bars, peers) {
    const chart = echarts.init(chartEl, null, { renderer: "canvas" });
    const dates = bars.map((b) => b.time);
    const ohlc = bars.map((b) => [b.open, b.close, b.low, b.high]);
    const volumes = bars.map((b, i) => {
      const up = b.close >= b.open;
      const prevClose = i > 0 ? bars[i - 1].close : b.open;
      const color = b.close >= prevClose ? "#c4475d" : "#2e8b57";
      return {
        value: b.volume,
        itemStyle: { color: up ? color : color },
      };
    });
    const zoom = defaultZoomRange(dates);

    const PEER_COLORS = { "SH.000300": "#2b6cb0", "SH.000905": "#7a5195" };
    const MAIN_COLOR = "#9d2c2c";
    const mainLine = {
      name: "中证1000",
      type: "line",
      data: bars.map((b) => b.close),
      connectNulls: true,
      showSymbol: false,
      symbol: "none",
      lineStyle: { width: 1.5, color: MAIN_COLOR },
      itemStyle: { color: MAIN_COLOR },
      emphasis: { disabled: true },
    };
    const peerSeries = (peers || []).map((peer) => {
      const closeMap = {};
      (peer.bars || []).forEach((b) => {
        if (b.close != null) closeMap[b.time] = b.close;
      });
      const color = PEER_COLORS[peer.code] || "#7b8b95";
      return {
        name: peer.name || peer.code,
        type: "line",
        yAxisIndex: peer.code === "SH.000300" ? 2 : 0,
        data: dates.map((d) => (d in closeMap ? closeMap[d] : null)),
        connectNulls: true,
        showSymbol: false,
        symbol: "none",
        lineStyle: { width: 1.5, color: color },
        itemStyle: { color: color },
        emphasis: { disabled: true },
      };
    });

    chart.setOption({
      animation: true,
      backgroundColor: "transparent",
      legend: {
        data: ["K线", "中证1000", "成交量"].concat(peerSeries.map((s) => s.name)),
        top: 0,
        textStyle: { color: "#7b8b95" },
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "cross" },
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740" },
      },
      axisPointer: {
        link: [{ xAxisIndex: "all" }],
        label: { backgroundColor: "#2f7f78" },
      },
      grid: [
        { left: 56, right: 60, top: 36, height: "58%" },
        { left: 56, right: 24, top: "76%", height: "14%" },
      ],
      xAxis: [
        {
          type: "category",
          data: dates,
          boundaryGap: true,
          axisLine: { lineStyle: { color: "#d9d0c4" } },
          axisLabel: { color: "#7b8b95" },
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
          axisLabel: { color: "#7b8b95" },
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
        {
          scale: true,
          gridIndex: 0,
          position: "right",
          axisLine: { show: false },
          axisLabel: { color: "#2b6cb0" },
          splitLine: { show: false },
          name: "沪深300",
          nameTextStyle: { color: "#2b6cb0" },
        },
      ],
      dataZoom: [
        {
          show: true,
          xAxisIndex: [0, 1],
          type: "slider",
          bottom: 8,
          height: 18,
          startValue: zoom.startValue,
          endValue: zoom.endValue,
          borderColor: "#e5edf1",
          fillerColor: "rgba(157, 44, 44, 0.12)",
          textStyle: { color: "#7b8b95" },
          handleStyle: { color: "#2f7f78" },
          dataBackground: {
            lineStyle: { color: "#dce7eb" },
            areaStyle: { color: "rgba(215, 203, 184, 0.35)" },
          },
        },
      ],
      series: [
        {
          name: "K线",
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
          name: "成交量",
          type: "bar",
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: volumes,
        },
      ].concat([mainLine]).concat(peerSeries),
    });

    window.addEventListener("resize", () => chart.resize());
  }

  async function main() {
    if (location.protocol === "file:") {
      showError("请勿用 file:// 直接打开本页。请先运行 start.bat，然后访问 http://127.0.0.1:8765/");
      return;
    }

    try {
      const res = await fetch("/api/kline", { cache: "no-store" });
      const data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) {
        throw new Error(data.error || "HTTP " + res.status);
      }
      const bars = data.bars || [];
      if (!bars.length) {
        showError("K 线为空。请先运行：python backend/fetch_csi2000.py（需 OpenD）");
        return;
      }
      updateSummary(bars);
      renderChart(bars, data.peers);
    } catch (err) {
      showError(err && err.message ? err.message : String(err));
    }
  }

  main();
})();
