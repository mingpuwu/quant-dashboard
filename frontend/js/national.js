(function () {
  var chartEl = document.getElementById("nt-chart");
  var statusEl = document.getElementById("nt-status");
  var chart = echarts.init(chartEl);

  function showError(message) {
    statusEl.hidden = false;
    statusEl.textContent = message;
  }

  function num(value) {
    if (value == null || value === "") return "—";
    return Number(value).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function renderStats(panel) {
    var lastCal = panel.last_calibrated;
    var bits = [
      ["最新国家队份额", num(panel.latest_nt_yi) + " 亿份", panel.uncalibrated_from ? "含未校准" : "报告值"],
      ["最近校准", lastCal ? num(lastCal.nt_yi) + " 亿份" : "—", lastCal ? lastCal.date : ""],
      ["中证500", num(panel.latest_csi500), panel.asof],
      ["宽基只数", String((panel.basket || []).length), "前十名中出现过汇金或证金"]
    ];
    document.getElementById("nt-stats").innerHTML = bits.map(function (item) {
      return (
        '<div class="nt-stat"><span>' + item[0] + '</span><strong>' + item[1] +
        '</strong><em>' + item[2] + '</em></div>'
      );
    }).join("");
  }

  function renderTable(basket) {
    var body = document.querySelector("#nt-basket tbody");
    body.innerHTML = (basket || []).map(function (fund) {
      var ratio = fund.last_ratio == null ? "—" : (fund.last_ratio * 100).toFixed(1) + "%";
      return (
        "<tr><td>" + fund.code + "</td><td>" + fund.name + "</td><td>" + fund.last_period +
        "</td><td>" + (fund.last_publish || "—") + "</td><td>" + num(fund.last_nt_yi) +
        "</td><td>" + ratio + "</td><td>" + fund.extend + "</td></tr>"
      );
    }).join("");
  }

  function renderChart(panel) {
    var series = panel.series || [];
    var dates = series.map(function (point) { return point.date; });
    var index = series.map(function (point) { return point.csi500; });
    var solid = series.map(function (point) { return point.calibrated ? point.nt_yi : null; });
    var dashed = series.map(function (point, i) {
      if (point.calibrated) return null;
      return point.nt_yi;
    });
    var firstDash = dashed.findIndex(function (value) { return value != null; });
    if (firstDash > 0) dashed[firstDash - 1] = solid[firstDash - 1];

    var area = [];
    if (panel.uncalibrated_from) {
      area = [[
        { xAxis: panel.uncalibrated_from, name: "未校准估计" },
        { xAxis: dates[dates.length - 1] }
      ]];
    }

    chart.setOption({
      backgroundColor: "#fff",
      animation: false,
      legend: {
        top: 4,
        left: "center",
        itemWidth: 16,
        itemGap: 18,
        textStyle: { color: "#5c564e", fontSize: 12 },
        data: ["国家队持仓", "未校准延伸", "中证500"]
      },
      grid: { left: 58, right: 58, top: 40, bottom: 42 },
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 },
        formatter: function (items) {
          if (!items || !items.length) return "";
          var i = items[0].dataIndex;
          var point = series[i];
          var lines = [point.date, "国家队 " + num(point.nt_yi) + " 亿份" + (point.calibrated ? "" : "（未校准）"), "中证500 " + num(point.csi500)];
          return lines.join("<br>");
        }
      },
      xAxis: {
        type: "category",
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: "#d9d0c4" } },
        axisLabel: { color: "#7b8b95", fontSize: 11 },
        splitLine: { show: false }
      },
      yAxis: [
        {
          type: "value",
          min: 0,
          axisLabel: { color: "#2f7f78" },
          splitLine: { lineStyle: { color: "#edf2f5" } }
        },
        {
          type: "value",
          scale: true,
          axisLabel: { color: "#1f7a4d" },
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: "国家队持仓",
          type: "line",
          yAxisIndex: 0,
          showSymbol: false,
          connectNulls: false,
          data: solid,
          lineStyle: { color: "#c62828", width: 1.6 },
          itemStyle: { color: "#c62828" },
          markArea: {
            silent: true,
            itemStyle: { color: "rgba(236, 220, 190, 0.55)" },
            label: { color: "#8a6a3b", fontSize: 12 },
            data: area
          }
        },
        {
          name: "未校准延伸",
          type: "line",
          yAxisIndex: 0,
          showSymbol: false,
          connectNulls: false,
          data: dashed,
          lineStyle: { color: "#c62828", width: 1.6, type: "dashed" },
          itemStyle: { color: "#c62828" }
        },
        {
          name: "中证500",
          type: "line",
          yAxisIndex: 1,
          showSymbol: false,
          data: index,
          lineStyle: { color: "#2e7d4f", width: 1.2 },
          itemStyle: { color: "#2e7d4f" }
        }
      ]
    });
  }

  if (location.protocol === "file:") {
    showError("请勿用 file:// 直接打开，请先运行 start.bat");
    return;
  }

  fetch("/api/national-team", { cache: "no-store" })
    .then(function (res) {
      return res.json().then(function (data) {
        if (!res.ok) throw new Error(data.error || "还没有国家队数据，请点击「同步数据」");
        return data;
      });
    })
    .then(function (panel) {
      document.getElementById("nt-asof").textContent = panel.asof || "—";
      document.getElementById("nt-note").textContent = panel.note || "";
      renderStats(panel);
      renderTable(panel.basket);
      renderChart(panel);
    })
    .catch(function (err) {
      showError(err.message || "数据没有加载出来");
    });

  window.addEventListener("resize", function () { chart.resize(); });
})();
