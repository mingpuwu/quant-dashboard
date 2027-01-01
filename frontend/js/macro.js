(function () {
  var MACRO_API = "/api/global-macro";
  var COLORS = {
    "美国": "#9d2c2c",
    "日本": "#2b6cb0",
    "韩国": "#7a5195",
    "中国": "#c4475d",
    "德国": "#d97706",
    "法国": "#2e8b57",
    "英国": "#1d8f9e",
    "意大利": "#7b8b95"
  };
  var DASHES = {
    "中国": [8, 4]
  };

  var charts = {
    yield: echarts.init(document.getElementById("mb-yield")),
    cpi: echarts.init(document.getElementById("mb-cpi"))
  };

  function fmtDate(day) {
    if (!day) return "";
    return day.slice(8) === "01" ? day.slice(0, 7) : day;
  }

  function itemVal(entry, key) {
    var value = Number(entry[key]);
    return Number.isFinite(value) ? value.toFixed(2) + "%" : "—";
  }

  function renderCards(panel) {
    var latest = panel.latest || [];
    document.getElementById("mb-grid").innerHTML = latest.map(function (c) {
      var color = COLORS[c.name] || "#9d2c2c";
      return (
        '<article class="mb-card">' +
          '<h3 style="border-color:' + color + '">' + c.name + "</h3>" +
          '<div class="mb-item"><span>国债收益率</span>' +
            '<span class="rhs"><b>' + itemVal(c, "yield") + '</b><em>' + fmtDate(c.yield_date) + "</em></span></div>" +
          '<div class="mb-item"><span>CPI 同比</span>' +
            '<span class="rhs"><b>' + itemVal(c, "cpi") + '</b><em>' + fmtDate(c.cpi_date) + "</em></span></div>" +
        "</article>"
      );
    }).join("");
  }

  function renderChart(key, panel) {
    var block = panel[key] || {};
    var dates = block.dates || [];
    var seriesMap = block.series || {};
    var order = (panel.latest || []).map(function (c) { return c.name; });
    var names = order.filter(function (n) { return seriesMap[n]; });
    if (names.length === 0) names = Object.keys(seriesMap);
    charts[key].setOption({
      backgroundColor: "transparent",
      animation: false,
      legend: {
        type: "scroll",
        top: 0,
        textStyle: { color: "#7b8b95", fontSize: 12 },
        data: names
      },
      grid: { left: 48, right: 18, top: 32, bottom: 50 },
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 },
        valueFormatter: function (v) { return v == null ? "—" : Number(v).toFixed(2) + "%"; }
      },
      xAxis: {
        type: "category",
        data: dates,
        axisLabel: { color: "#7b8b95", fontSize: 11 },
        axisLine: { lineStyle: { color: "#d9d0c4" } }
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: { color: "#7b8b95", formatter: "{value}%" },
        splitLine: { lineStyle: { color: "#edf2f5" } }
      },
      dataZoom: [{ type: "slider", bottom: 8, height: 16 }],
      series: names.map(function (name) {
        return {
          name: name,
          type: "line",
          data: seriesMap[name],
          showSymbol: false,
          connectNulls: true,
          lineStyle: { width: 1.4, color: COLORS[name], type: DASHES[name] || "solid" },
          itemStyle: { color: COLORS[name] }
        };
      })
    });
    charts[key].resize();
  }

  function render(panel) {
    document.getElementById("mb-asof").textContent = panel.asof || "—";
    document.getElementById("mb-note").textContent = panel.note || "";
    renderCards(panel);
    renderChart("yield", panel);
    renderChart("cpi", panel);
  }

  function load() {
    if (location.protocol === "file:") {
      var status = document.getElementById("mb-status");
      status.hidden = false;
      status.textContent = "请勿用 file:// 直接打开，请先运行 start.bat";
      return Promise.resolve();
    }
    return fetch(MACRO_API, { cache: "no-store" })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "还没有数据，先点同步按钮");
          return data;
        });
      })
      .then(render)
      .catch(function (err) {
        var status = document.getElementById("mb-status");
        status.hidden = false;
        status.textContent = err.message || "数据没有加载出来";
      });
  }

  window.addEventListener("resize", function () {
    Object.keys(charts).forEach(function (key) { charts[key].resize(); });
  });
  if (window.ResizeObserver) {
    Object.keys(charts).forEach(function (key) {
      var el = document.getElementById(key === "yield" ? "mb-yield" : "mb-cpi");
      new ResizeObserver(function () { charts[key].resize(); }).observe(el);
    });
  }
  load();
})();
