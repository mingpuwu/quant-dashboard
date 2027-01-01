(function () {
  const ORDER = ["大盘", "中盘", "小盘", "微盘", "科创"];
  const WINDOWS = [
    { key: "1d", label: "近一日", bars: 1 },
    { key: "5d", label: "近5日", bars: 5 },
    { key: "1m", label: "近一月", bars: 20 },
    { key: "6m", label: "近半年", bars: 120 },
  ];

  const SHARED_TABS_ID = "flow-shared-tabs";
  const PANELS = [
    {
      field: "in_flow",
      metricLabel: "全口径净流入",
      sharedTabsId: SHARED_TABS_ID,
      titleId: "flow-title",
      highlightId: "flow-highlight",
      chartId: "flow-chart",
      statusId: "flow-status",
    },
    {
      field: "main_in_flow",
      metricLabel: "主力净流入",
      compact: true,
      sharedTabsId: SHARED_TABS_ID,
      titleId: "flow-main-title",
      highlightId: "flow-main-highlight",
      chartId: "flow-main-chart",
      statusId: "flow-main-status",
    },
    {
      field: "mid_in_flow",
      metricLabel: "中单净流入",
      compact: true,
      sharedTabsId: SHARED_TABS_ID,
      titleId: "flow-mid-title",
      highlightId: "flow-mid-highlight",
      chartId: "flow-mid-chart",
      statusId: "flow-mid-status",
    },
    {
      field: "sml_in_flow",
      metricLabel: "小单净流入",
      compact: true,
      sharedTabsId: SHARED_TABS_ID,
      titleId: "flow-sml-title",
      highlightId: "flow-sml-highlight",
      chartId: "flow-sml-chart",
      statusId: "flow-sml-status",
    },
  ];

  let dailyRows = [];

  function fmtYi(n) {
    const yi = n / 1e8;
    return (yi > 0 ? "+" : "") + yi.toFixed(2) + " 亿";
  }

  function createPanel(cfg) {
    const chartEl = document.getElementById(cfg.chartId);
    const statusEl = document.getElementById(cfg.statusId);
    const highlightEl = document.getElementById(cfg.highlightId);
    const titleEl = document.getElementById(cfg.titleId);
    const ownTabsEl = cfg.tabsId ? document.getElementById(cfg.tabsId) : null;
    const sharedTabsEl = cfg.sharedTabsId
      ? document.getElementById(cfg.sharedTabsId)
      : null;
    const tabsEl = ownTabsEl || sharedTabsEl;
    if (!chartEl) return null;

    let chart = null;
    let activeKey = "1m";

    function showError(msg) {
      if (!statusEl) return;
      statusEl.hidden = false;
      statusEl.textContent = msg;
    }

    function clearError() {
      if (!statusEl) return;
      statusEl.hidden = true;
      statusEl.textContent = "";
    }

    function aggregate(bars) {
      const allDates = Array.from(new Set(dailyRows.map((r) => r.date))).sort();
      if (!allDates.length) return [];
      const windowDates = new Set(allDates.slice(-bars));
      const asof = allDates[allDates.length - 1];
      const byBucket = {};
      for (const r of dailyRows) {
        if (!windowDates.has(r.date)) continue;
        const val = r[cfg.field];
        if (val == null || Number.isNaN(val)) continue;
        if (!byBucket[r.bucket]) {
          byBucket[r.bucket] = { bucket: r.bucket, code: r.code, net: 0, days: 0, asof };
        }
        byBucket[r.bucket].net += val;
        byBucket[r.bucket].days += 1;
        byBucket[r.bucket].code = r.code;
      }
      return ORDER.filter((b) => byBucket[b]).map((b) => byBucket[b]);
    }

    function render(rows, windowLabel) {
      if (!rows.length) {
        showError(
          "当前窗口无数据。请运行 python fetch_style_flow.py 补齐历史（需含 " +
            cfg.field +
            "）。"
        );
        return;
      }
      clearError();

      let bestIn = rows[0];
      let bestOut = rows[0];
      for (const r of rows) {
        if (r.net > bestIn.net) bestIn = r;
        if (r.net < bestOut.net) bestOut = r;
      }
      if (titleEl) {
        titleEl.textContent = cfg.compact || cfg.sharedTabsId
          ? cfg.metricLabel + " · " + windowLabel
          : "风格资金 · " + windowLabel + "（ETF 代理 · " + cfg.metricLabel + "）";
      }
      if (highlightEl) {
        highlightEl.textContent = cfg.compact || cfg.sharedTabsId
          ? "截至 " +
            (rows[0].asof || "—") +
            (cfg.compact ? "\n" : " · ") +
            "最强流入 " +
            bestIn.bucket +
            " " +
            fmtYi(bestIn.net) +
            " · 最强流出 " +
            bestOut.bucket +
            " " +
            fmtYi(bestOut.net)
          : "截至 " +
            (rows[0].asof || "—") +
            " · 流入最强 " +
            bestIn.bucket +
            " " +
            fmtYi(bestIn.net) +
            " · 流出最强 " +
            bestOut.bucket +
            " " +
            fmtYi(bestOut.net);
      }

      const labels = cfg.compact
        ? rows.map((r) => r.bucket)
        : rows.map((r) => r.bucket + "\n" + r.code);
      const values = rows.map((r) => r.net / 1e8);
      const colors = values.map((v) => (v >= 0 ? "#c4475d" : "#2e8b57"));

      if (!chart) {
        chart = echarts.init(chartEl, null, { renderer: "canvas" });
        window.addEventListener("resize", () => chart && chart.resize());
      }

      chart.setOption({
        backgroundColor: "transparent",
        grid: cfg.compact
          ? { left: 44, right: 44, top: 12, bottom: 22 }
          : { left: 88, right: 72, top: 16, bottom: 24 },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: "rgba(255,255,255,0.96)",
          borderColor: "#e5edf1",
          textStyle: { color: "#263740" },
          formatter: function (params) {
            const p = params[0];
            const row = rows[p.dataIndex];
            return (
              row.bucket +
              "（" +
              row.code +
              "）<br/>" +
              windowLabel +
              " " +
              cfg.metricLabel +
              "：" +
              fmtYi(row.net) +
              "<br/>计入 " +
              row.days +
              " 个交易日"
            );
          },
        },
        xAxis: {
          type: "value",
          name: "亿元",
          nameTextStyle: { color: "#7b8b95", fontSize: cfg.compact ? 10 : 12 },
          axisLabel: { color: "#7b8b95", fontSize: cfg.compact ? 10 : 12 },
          splitLine: { lineStyle: { color: "#edf2f5" } },
          axisLine: { lineStyle: { color: "#d9d0c4" } },
        },
        yAxis: {
          type: "category",
          data: labels,
          axisLabel: {
            color: "#263740",
            lineHeight: 16,
            fontSize: cfg.compact ? 11 : 12,
          },
          axisLine: { lineStyle: { color: "#d9d0c4" } },
          axisTick: { show: false },
        },
        series: [
          {
            type: "bar",
            data: values.map((v, i) => ({
              value: v,
              itemStyle: { color: colors[i] },
            })),
            barWidth: cfg.compact ? 12 : 18,
            label: {
              show: true,
              position: "right",
              color: "#6f675e",
              fontSize: cfg.compact ? 10 : 12,
              formatter: function (p) {
                const v = p.value;
                return (v > 0 ? "+" : "") + v.toFixed(2);
              },
            },
          },
        ],
      });
      chart.resize();
    }

    function syncTabActive(key) {
      if (!tabsEl) return;
      tabsEl.querySelectorAll("button").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.key === key);
      });
    }

    function applyWindow(key) {
      activeKey = key;
      const win = WINDOWS.find((w) => w.key === key) || WINDOWS[1];
      syncTabActive(win.key);
      render(aggregate(win.bars), win.label);
    }

    if (ownTabsEl) {
      ownTabsEl.querySelectorAll("button").forEach((btn) => {
        btn.addEventListener("click", () => applyWindow(btn.dataset.key));
      });
    }

    return {
      refresh: function () {
        applyWindow(activeKey);
      },
      applyWindow: applyWindow,
      showError: showError,
      sharedTabsId: cfg.sharedTabsId || null,
    };
  }

  function bindSharedTabs(panels) {
    const groups = {};
    panels.forEach((p) => {
      if (!p.sharedTabsId) return;
      (groups[p.sharedTabsId] || (groups[p.sharedTabsId] = [])).push(p);
    });
    Object.keys(groups).forEach((tabsId) => {
      const el = document.getElementById(tabsId);
      if (!el) return;
      const group = groups[tabsId];
      el.querySelectorAll("button").forEach((btn) => {
        btn.addEventListener("click", () => {
          group.forEach((p) => p.applyWindow(btn.dataset.key));
        });
      });
    });
  }

  async function main() {
    const panels = PANELS.map(createPanel).filter(Boolean);
    if (!panels.length) return;
    bindSharedTabs(panels);

    if (location.protocol === "file:") {
      panels.forEach((p) => p.showError("请勿用 file:// 直接打开，请先运行 start.bat"));
      return;
    }

    try {
      const res = await fetch("/api/style-flow", { cache: "no-store" });
      const data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
      dailyRows = data.rows || [];
      if (!dailyRows.length) {
        panels.forEach((p) =>
          p.showError("日频资金为空。请运行：python backend/fetch_style_flow.py")
        );
        return;
      }
      panels.forEach((p) => p.refresh());
    } catch (err) {
      const msg = err && err.message ? err.message : String(err);
      panels.forEach((p) => p.showError(msg));
    }
  }

  main();
})();
