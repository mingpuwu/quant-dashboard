(function () {
  const statusEl = document.getElementById("sc-status");
  const asofEl = document.getElementById("sc-asof");
  const subtitleEl = document.getElementById("sc-subtitle");
  const tbodyEl = document.getElementById("sc-tbody");
  const bucketTbodyEl = document.getElementById("sc-bucket-tbody");
  const disclaimerEl = document.getElementById("sc-disclaimer");

  let panelData = null;
  let currentSort = "prob";
  let currentLimit = 10;
  let selectedCode = null;

  const charts = {
    kline: null,
    shap: null,
    equity: null,
    calib: null,
    imp: null,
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

  function ensureChart(key, domId) {
    if (charts[key]) return charts[key];
    const el = document.getElementById(domId);
    if (!el) return null;
    charts[key] = echarts.init(el);
    return charts[key];
  }

  function renderKPIs(data) {
    const regime = data.style_regime || {};
    const funnel = data.funnel || {};
    const val = data.validation || {};
    const model = data.model || {};

    asofEl.textContent = data.asof || "—";
    subtitleEl.textContent =
      (model.mcap_desc || "20–100亿小市值") +
      " · " +
      (model.engine_name || "GBDT 截面模型") +
      " · 目标：" +
      (model.target_desc || "未来5日相对中证1000超额 ≥ 5%");

    // 1. 风格门控
    const pill = document.getElementById("sc-regime-pill");
    pill.textContent = regime.status || "中性";
    pill.className = "sc-pill " + (regime.level || "neutral");
    const c1000 = regime.csi1000_score != null ? Number(regime.csi1000_score).toFixed(1) : "—";
    const g2000 = regime.gz2000_score != null ? Number(regime.gz2000_score).toFixed(1) : "—";
    document.getElementById("sc-regime-val").textContent =
      "中证1000 " + c1000 + " / 国证2000 " + g2000;
    document.getElementById("sc-regime-sub").textContent = regime.advice || "";

    // 2. 异动漏斗
    document.getElementById("sc-funnel-val").textContent =
      (funnel.confirmed_anomaly || 0) + " 只触发异动";
    document.getElementById("sc-funnel-sub").textContent =
      "全A " +
      (funnel.market_total || 0) +
      " → 20–100亿 " +
      (funnel.in_mcap_range || 0) +
      " → 硬排雷后 " +
      (funnel.after_risk_filter || 0) +
      " → 精选 Top " +
      (funnel.output_top || 10);

    // 3. 样本外胜率
    document.getElementById("sc-hit-val").textContent =
      (val.top10_hit_rate != null ? Number(val.top10_hit_rate).toFixed(1) : "—") + "%";
    document.getElementById("sc-lift-pill").textContent =
      (val.top10_lift != null ? Number(val.top10_lift).toFixed(2) : "—") + "x 基准";
    document.getElementById("sc-hit-sub").textContent =
      "异动池基准胜率 " +
      Number(val.base_rate || 0).toFixed(1) +
      "% · 5日均最大涨幅 +" +
      Number(val.top10_avg_max_ret || 0).toFixed(1) +
      "% · 样本外累计超额 " +
      fmtPct(val.excess_cum_ret, true);

    // 4. 校准与可靠度
    document.getElementById("sc-auc-pill").textContent =
      "OOS AUC " + (val.auc != null ? Number(val.auc).toFixed(4) : "—");
    document.getElementById("sc-brier-val").textContent =
      "Brier " + (val.brier_cal != null ? Number(val.brier_cal).toFixed(4) : "—");
    document.getElementById("sc-model-sub").textContent =
      "训练 " +
      (model.train_samples || 0).toLocaleString() +
      " 条异动样本（" +
      (model.train_stocks || 0) +
      " 只小盘股）· OOS 验证 " +
      (val.oos_days || 0) +
      " 交易日";

    disclaimerEl.textContent = data.disclaimer || "";
  }

  function getSortedList() {
    const raw = (panelData && panelData.candidates ? panelData.candidates : []).slice();
    if (currentSort === "edge") {
      raw.sort(function (a, b) {
        return (b.edge_ratio || 0) - (a.edge_ratio || 0);
      });
    } else if (currentSort === "anomaly") {
      raw.sort(function (a, b) {
        return (b.anomaly_score || 0) - (a.anomaly_score || 0);
      });
    } else {
      raw.sort(function (a, b) {
        return (b.prob || 0) - (a.prob || 0) || (b.anomaly_score || 0) - (a.anomaly_score || 0);
      });
    }
    return raw.slice(0, currentLimit);
  }

  function renderTable() {
    const list = getSortedList();
    if (!list.length) {
      tbodyEl.innerHTML =
        '<tr><td colspan="8" style="text-align:center;color:var(--muted);padding:28px;">暂无满足条件的异动候选股，请点击右上角「同步数据」刷新。</td></tr>';
      return;
    }

    if (!selectedCode || !list.some(function (x) { return x.code === selectedCode; })) {
      selectedCode = list[0].code;
    }

    const html = list
      .map(function (item, idx) {
        const rankNum = idx + 1;
        const pctCls = item.pct_chg > 0 ? "up" : item.pct_chg < 0 ? "down" : "";
        const barW = Math.max(8, Math.min(100, Number(item.prob || 0) * 1.9));
        const isActive = item.code === selectedCode ? " active" : "";
        const indTxt =
          item.industry +
          (item.industry_pct != null ? " " + fmtPct(item.industry_pct, true) : "");
        const lhbHtml = item.lhb
          ? '<span class="sc-lhb-badge">龙虎榜 ' +
            (item.lhb.net_yi >= 0 ? "+" : "") +
            Number(item.lhb.net_yi).toFixed(2) +
            "亿</span>"
          : "";

        const sigHtml = (item.signals || [])
          .map(function (t) {
            return '<span class="sc-tag sig">' + esc(t) + "</span>";
          })
          .join("");
        const riskHtml = (item.risks || [])
          .map(function (t) {
            return '<span class="sc-tag risk">' + esc(t) + "</span>";
          })
          .join("");

        const riskCls = (item.crash_prob || 0) >= 30 ? " warn" : "";

        return (
          '<tr class="' +
          isActive +
          '" data-code="' +
          esc(item.code) +
          '">' +
          '<td><span class="sc-rank ' +
          (rankNum <= 3 ? "top3" : "") +
          '">' +
          rankNum +
          "</span></td>" +
          '<td><div class="sc-stock-main">' +
          '<div class="sc-stock-title"><span class="sc-stock-name">' +
          esc(item.name) +
          '</span><span class="sc-stock-code">' +
          esc(item.code) +
          "</span></div>" +
          '<div class="sc-stock-meta"><span class="sc-ind-badge">' +
          esc(indTxt) +
          "</span>" +
          lhbHtml +
          "</div></div></td>" +
          '<td class="sc-prob-cell"><div class="sc-prob-top"><span class="sc-prob-num">' +
          Number(item.prob).toFixed(1) +
          '%</span><span class="sc-lift">' +
          Number(item.lift_vs_base).toFixed(2) +
          'x 基准</span></div><div class="sc-prob-bar"><i style="width:' +
          barW.toFixed(1) +
          '%"></i></div></td>' +
          '<td class="num"><span class="sc-risk-num' +
          riskCls +
          '">' +
          (item.crash_prob != null ? Number(item.crash_prob).toFixed(1) + "%" : "—") +
          '</span><div style="font-size:11px;color:var(--muted);">盈亏比 ' +
          (item.edge_ratio != null ? Number(item.edge_ratio).toFixed(2) : "—") +
          "</div></td>" +
          '<td class="num"><div style="font-weight:650;color:var(--ink);">' +
          Number(item.price).toFixed(2) +
          '</div><div class="sc-pct ' +
          pctCls +
          '">' +
          fmtPct(item.pct_chg, true) +
          "</div></td>" +
          '<td class="num"><div style="font-weight:600;color:var(--ink);">' +
          Number(item.total_mcap_yi).toFixed(1) +
          ' 亿</div><div style="font-size:11px;color:var(--muted);">成交 ' +
          (item.amount_yi != null ? Number(item.amount_yi).toFixed(2) + "亿" : "—") +
          "</div></td>" +
          '<td class="num"><div>' +
          (item.turnover_rate != null ? Number(item.turnover_rate).toFixed(1) + "%" : "—") +
          '</div><div style="font-size:11px;color:var(--muted);">量比 ' +
          (item.volume_ratio != null ? Number(item.volume_ratio).toFixed(2) : "—") +
          "</div></td>" +
          '<td><div class="sc-tags">' +
          sigHtml +
          riskHtml +
          "</div></td>" +
          "</tr>"
        );
      })
      .join("");

    tbodyEl.innerHTML = html;

    tbodyEl.querySelectorAll("tr[data-code]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        selectedCode = tr.getAttribute("data-code");
        tbodyEl.querySelectorAll("tr[data-code]").forEach(function (row) {
          row.classList.toggle("active", row === tr);
        });
        const item = list.find(function (x) { return x.code === selectedCode; });
        if (item) renderStockDetail(item);
        if (window.matchMedia("(max-width: 900px)").matches) {
          const detail = document.querySelector(".sc-detail-grid");
          if (detail) detail.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    });

    const activeItem = list.find(function (x) {
      return x.code === selectedCode;
    });
    if (activeItem) {
      renderStockDetail(activeItem);
    }
  }

  function calcMA(closes, n) {
    return closes.map(function (_v, i) {
      if (i < n - 1) return null;
      let sum = 0;
      for (let j = i - n + 1; j <= i; j++) sum += closes[j];
      return Number((sum / n).toFixed(3));
    });
  }

  function renderStockDetail(item) {
    document.getElementById("sc-detail-name").textContent = item.name + " · 近 60 日量价走势";
    document.getElementById("sc-detail-code").textContent = item.std_code;

    document.getElementById("sc-detail-metrics").innerHTML =
      '<span>量能 Z 值 <b>' +
      Number(item.vol_z20).toFixed(2) +
      "σ</b></span>" +
      '<span>ATR 倍数 <b>' +
      Number(item.atr_ratio).toFixed(2) +
      "x</b></span>" +
      '<span>60日分位 <b>' +
      Number(item.pos_60d).toFixed(0) +
      "%</b></span>" +
      '<span>当日超额 <b>' +
      fmtPct(item.excess_ret_1d, true) +
      "</b></span>";

    const baseRate = panelData && panelData.validation ? panelData.validation.base_rate : 21.0;
    document.getElementById("sc-shap-summary").innerHTML =
      '<span>基准 <b>' +
      Number(baseRate).toFixed(1) +
      "%</b></span>" +
      '<span>→ 校准预测 <b style="color:var(--up);">' +
      Number(item.prob).toFixed(1) +
      "%</b></span>";

    // 1. K线图
    const kChart = ensureChart("kline", "sc-kline-chart");
    const bars = item.bars || [];
    if (kChart && bars.length) {
      const dates = bars.map(function (b) { return b.date; });
      const ohlc = bars.map(function (b) { return [b.open, b.close, b.low, b.high]; });
      const closes = bars.map(function (b) { return b.close; });
      const vols = bars.map(function (b) {
        return {
          value: b.volume,
          itemStyle: { color: b.close >= b.open ? "rgba(199,92,104,0.45)" : "rgba(57,134,107,0.42)" },
        };
      });

      kChart.setOption(
        {
          animationDuration: 300,
          tooltip: {
            trigger: "axis",
            axisPointer: { type: "cross" },
            backgroundColor: "rgba(255,255,255,0.96)",
            borderColor: "#e5edf1",
            textStyle: { color: "#263740", fontSize: 12 },
          },
          grid: [
            { left: 48, right: 16, top: 18, height: "58%" },
            { left: 48, right: 16, top: "79%", height: "15%" },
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
              axisLabel: { color: "#7b8b95", fontSize: 10 },
            },
          ],
          yAxis: [
            {
              scale: true,
              splitLine: { lineStyle: { color: "#edf3f6" } },
              axisLabel: { color: "#7b8b95", fontSize: 10 },
            },
            {
              gridIndex: 1,
              splitNumber: 2,
              splitLine: { show: false },
              axisLabel: { show: false },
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
            },
            {
              name: "MA5",
              type: "line",
              data: calcMA(closes, 5),
              smooth: true,
              showSymbol: false,
              lineStyle: { width: 1.3, color: "#2f7f78" },
            },
            {
              name: "MA20",
              type: "line",
              data: calcMA(closes, 20),
              smooth: true,
              showSymbol: false,
              lineStyle: { width: 1.3, color: "#d9822b", type: "dashed" },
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

    // 2. TreeSHAP 概率归因图
    const sChart = ensureChart("shap", "sc-shap-chart");
    const shaps = (item.shap || []).slice().reverse();
    if (sChart && shaps.length) {
      const labels = shaps.map(function (s) {
        return s.label + " (" + s.value + ")";
      });
      const vals = shaps.map(function (s) {
        const v = Number(s.contrib_pct || 0);
        return {
          value: v,
          itemStyle: {
            color: v >= 0 ? "#c75c68" : "#39866b",
            borderRadius: v >= 0 ? [0, 5, 5, 0] : [5, 0, 0, 5],
          },
        };
      });

      sChart.setOption(
        {
          animationDuration: 300,
          tooltip: {
            trigger: "axis",
            axisPointer: { type: "shadow" },
            backgroundColor: "rgba(255,255,255,0.96)",
            borderColor: "#e5edf1",
            textStyle: { color: "#263740", fontSize: 12 },
            formatter: function (params) {
              const p = params[0];
              if (!p) return "";
              const v = Number(p.value);
              return p.name + "<br/>对上涨概率边际贡献：<b>" + (v >= 0 ? "+" : "") + v.toFixed(2) + "%</b>";
            },
          },
          grid: { left: 155, right: 42, top: 14, bottom: 26 },
          xAxis: {
            type: "value",
            axisLabel: { color: "#7b8b95", fontSize: 10, formatter: "{value}%" },
            splitLine: { lineStyle: { color: "#edf3f6" } },
          },
          yAxis: {
            type: "category",
            data: labels,
            axisLine: { lineStyle: { color: "#dce6eb" } },
            axisTick: { show: false },
            axisLabel: { color: "#263740", fontSize: 11.5 },
          },
          series: [
            {
              type: "bar",
              barMaxWidth: 18,
              data: vals,
              label: {
                show: true,
                position: "right",
                color: "#526671",
                fontSize: 11,
                formatter: function (p) {
                  const v = Number(p.value);
                  return (v >= 0 ? "+" : "") + v.toFixed(1) + "%";
                },
              },
            },
          ],
        },
        true
      );
    }
  }

  function renderValidation(data) {
    const val = data.validation || {};

    // 1. 样本外净值曲线
    const eqSub = document.getElementById("sc-eq-sub");
    eqSub.textContent =
      "验证区间 " +
      (val.oos_start || "—") +
      " ~ " +
      (val.oos_end || "—") +
      "（共 " +
      (val.oos_samples || 0).toLocaleString() +
      " 条样本）· 每 5 日等权调仓扣 0.25% 成本 · 超额最大回撤 " +
      fmtPct(val.excess_max_dd, false);

    const eqChart = ensureChart("equity", "sc-equity-chart");
    const eq = val.equity_curve || [];
    if (eqChart && eq.length) {
      eqChart.setOption({
        animationDuration: 350,
        tooltip: {
          trigger: "axis",
          backgroundColor: "rgba(255,255,255,0.96)",
          borderColor: "#e5edf1",
          textStyle: { color: "#263740", fontSize: 12 },
        },
        legend: {
          top: 0,
          right: 8,
          textStyle: { color: "#526671", fontSize: 11.5 },
        },
        grid: { left: 48, right: 20, top: 34, bottom: 28 },
        xAxis: {
          type: "category",
          data: eq.map(function (p) { return p.date; }),
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisLabel: { color: "#7b8b95", fontSize: 10.5 },
        },
        yAxis: {
          type: "value",
          scale: true,
          axisLabel: { color: "#7b8b95", fontSize: 10.5 },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: [
          {
            name: "Top10 相对中证1000超额净值",
            type: "line",
            smooth: true,
            showSymbol: false,
            data: eq.map(function (p) { return p.excess_nav; }),
            lineStyle: { width: 2.4, color: "#c75c68" },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: "rgba(199, 92, 104, 0.20)" },
                { offset: 1, color: "rgba(199, 92, 104, 0.01)" },
              ]),
            },
          },
          {
            name: "全异动池绝对净值",
            type: "line",
            smooth: true,
            showSymbol: false,
            data: eq.map(function (p) { return p.pool_nav; }),
            lineStyle: { width: 1.6, color: "#8ba1ac", type: "dashed" },
          },
          {
            name: "Top10 绝对净值",
            type: "line",
            smooth: true,
            showSymbol: false,
            data: eq.map(function (p) { return p.top10_nav; }),
            lineStyle: { width: 1.8, color: "#2f7f78" },
          },
        ],
      });
    }

    // 2. 概率校准曲线
    const calChart = ensureChart("calib", "sc-calib-chart");
    const bins = val.calibration_curve || [];
    if (calChart && bins.length) {
      const maxVal = Math.max(
        40,
        Math.ceil(
          Math.max.apply(
            null,
            bins.map(function (b) {
              return Math.max(b.pred_prob, b.actual_rate);
            })
          ) / 5
        ) *
          5 +
          5
      );
      calChart.setOption({
        animationDuration: 350,
        tooltip: {
          trigger: "item",
          backgroundColor: "rgba(255,255,255,0.96)",
          borderColor: "#e5edf1",
          textStyle: { color: "#263740", fontSize: 12 },
          formatter: function (p) {
            if (!p.data || !p.data.meta) return "";
            const m = p.data.meta;
            return (
              "预测均值：<b>" +
              m.pred_prob.toFixed(1) +
              "%</b><br/>实际达标率：<b>" +
              m.actual_rate.toFixed(1) +
              "%</b><br/>5日平均超额：<b>" +
              fmtPct(m.avg_excess, true) +
              "</b><br/>桶内样本数：" +
              m.count
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: "#526671", fontSize: 11.5 } },
        grid: { left: 48, right: 20, top: 34, bottom: 32 },
        xAxis: {
          type: "value",
          name: "模型预测概率(%)",
          nameLocation: "middle",
          nameGap: 20,
          nameTextStyle: { color: "#7b8b95", fontSize: 11 },
          min: 5,
          max: maxVal,
          axisLabel: { color: "#7b8b95", fontSize: 10.5, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        yAxis: {
          type: "value",
          name: "实际达标率(%)",
          nameTextStyle: { color: "#7b8b95", fontSize: 11 },
          min: 5,
          max: maxVal,
          axisLabel: { color: "#7b8b95", fontSize: 10.5, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        series: [
          {
            name: "理想校准线 (y=x)",
            type: "line",
            showSymbol: false,
            silent: true,
            data: [
              [5, 5],
              [maxVal, maxVal],
            ],
            lineStyle: { color: "#9eb0b9", width: 1.4, type: "dashed" },
          },
          {
            name: "样本外校准实测",
            type: "line",
            smooth: 0.15,
            symbol: "circle",
            symbolSize: 8,
            data: bins.map(function (b) {
              return { value: [b.pred_prob, b.actual_rate], meta: b };
            }),
            itemStyle: { color: "#2f7f78" },
            lineStyle: { color: "#2f7f78", width: 2.3 },
          },
        ],
      });
    }

    // 3. 核心因子重要性
    const impChart = ensureChart("imp", "sc-imp-chart");
    const imps = (data.feature_importance || []).slice().reverse();
    if (impChart && imps.length) {
      impChart.setOption({
        animationDuration: 350,
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: "rgba(255,255,255,0.96)",
          borderColor: "#e5edf1",
          textStyle: { color: "#263740", fontSize: 12 },
        },
        grid: { left: 126, right: 44, top: 10, bottom: 24 },
        xAxis: {
          type: "value",
          axisLabel: { color: "#7b8b95", fontSize: 10.5, formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#edf3f6" } },
        },
        yAxis: {
          type: "category",
          data: imps.map(function (x) { return x.label; }),
          axisLine: { lineStyle: { color: "#dce6eb" } },
          axisTick: { show: false },
          axisLabel: { color: "#263740", fontSize: 11.5 },
        },
        series: [
          {
            name: "信息增益占比",
            type: "bar",
            barMaxWidth: 16,
            data: imps.map(function (x) { return x.importance; }),
            itemStyle: {
              borderRadius: [0, 6, 6, 0],
              color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                { offset: 0, color: "#78b7b0" },
                { offset: 1, color: "#2f7f78" },
              ]),
            },
            label: {
              show: true,
              position: "right",
              color: "#526671",
              fontSize: 11,
              formatter: "{c}%",
            },
          },
        ],
      });
    }

    // 4. 分档实证表
    const buckets = val.prob_buckets || [];
    bucketTbodyEl.innerHTML = buckets
      .map(function (b) {
        const excCls = b.avg_excess > 0 ? "up" : b.avg_excess < 0 ? "down" : "";
        return (
          "<tr>" +
          "<td><strong>" +
          esc(b.bucket) +
          "</strong></td>" +
          '<td class="num">' +
          Number(b.count).toLocaleString() +
          "</td>" +
          '<td class="num" style="font-weight:680;color:var(--ink);">' +
          Number(b.hit_rate).toFixed(1) +
          "%</td>" +
          '<td class="num sc-pct ' +
          excCls +
          '">' +
          fmtPct(b.avg_excess, true) +
          "</td>" +
          '<td class="num" style="color:var(--up);">+' +
          Number(b.avg_max_ret).toFixed(2) +
          "%</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  function bindControls() {
    document.querySelectorAll("#sc-sort-seg button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#sc-sort-seg button").forEach(function (b) {
          b.classList.remove("active");
        });
        btn.classList.add("active");
        currentSort = btn.getAttribute("data-sort") || "prob";
        renderTable();
      });
    });

    document.querySelectorAll("#sc-limit-seg button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#sc-limit-seg button").forEach(function (b) {
          b.classList.remove("active");
        });
        btn.classList.add("active");
        currentLimit = parseInt(btn.getAttribute("data-limit") || "10", 10);
        renderTable();
      });
    });

    window.addEventListener("resize", function () {
      Object.keys(charts).forEach(function (k) {
        if (charts[k]) charts[k].resize();
      });
    });
  }

  async function init() {
    bindControls();
    try {
      const res = await fetch("/api/smallcap-anomaly", { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || data.ok === false) {
        showStatus("暂无小盘异动数据：" + (data.error || "HTTP " + res.status) + "，请点击右上角「同步数据」生成。");
        return;
      }
      panelData = data;
      renderKPIs(data);
      renderTable();
      renderValidation(data);
    } catch (err) {
      showStatus("加载小盘异动数据失败：" + (err && err.message ? err.message : err));
    }
  }

  init();
})();
