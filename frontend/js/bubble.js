(function () {
  var BOARD_DEFS = {
    cn: {
      key: "cn",
      api: "/api/bubble",
      prefix: "bb",
      chartId: "bb-chart",
      gaugesId: "bb-gauges",
      legend: ["综合", "估值", "透支", "新买家", "情绪", "杠杆", "远期投机"],
      lines: [
        { name: "综合", key: "score", width: 2.2, color: "#9d2c2c", mark: true },
        { name: "估值", key: "valuation", width: 1, color: "#2b6cb0" },
        { name: "透支", key: "unsustainable", width: 1, color: "#d97706" },
        { name: "新买家", key: "newcomers", width: 1, color: "#7a5195" },
        { name: "情绪", key: "sentiment", width: 1, color: "#2e8b57" },
        { name: "杠杆", key: "leverage", width: 1, color: "#a32020" },
        { name: "远期投机", key: "basis", width: 1, color: "#7b8b95" }
      ]
    },
    us: {
      key: "us",
      api: "/api/bubble-us",
      prefix: "bb-us",
      chartId: "bb-us-chart",
      gaugesId: "bb-us-gauges",
      legend: ["综合", "偏离", "情绪", "成长溢价", "波动"],
      lines: [
        { name: "综合", key: "score", width: 2.2, color: "#9d2c2c", mark: true },
        { name: "偏离", key: "deviation", width: 1, color: "#2b6cb0" },
        { name: "情绪", key: "sentiment", width: 1, color: "#2e8b57" },
        { name: "成长溢价", key: "growth", width: 1, color: "#7a5195" },
        { name: "波动", key: "volatility", width: 1, color: "#d97706" }
      ]
    }
  };

  var charts = {};
  Object.keys(BOARD_DEFS).forEach(function (key) {
    var def = BOARD_DEFS[key];
    charts[key] = echarts.init(document.getElementById(def.chartId));
  });

  function zoneClass(zone) {
    if (zone === "冷") return "cold";
    if (zone === "偏低") return "cool";
    if (zone === "偏热") return "warm";
    if (zone === "泡沫") return "hot";
    return "mid";
  }

  function renderGauges(def, gauges) {
    document.getElementById(def.gaugesId).innerHTML = (gauges || []).map(function (g) {
      var width = Math.max(0, Math.min(100, Number(g.score) || 0));
      return (
        '<article class="bb-gauge">' +
          '<div class="bb-gauge-top"><strong>' + g.name + '</strong><span>' + width.toFixed(1) + '</span></div>' +
          '<div class="bb-track"><i style="width:' + width + '%"></i></div>' +
          '<p>' + (g.detail || "") + '</p>' +
          '<em>' + (g.note || "") + '</em>' +
        '</article>'
      );
    }).join("");
  }

  function tooltipPosition(chartEl) {
    return function (point, _params, _dom, _rect, size) {
      var box = chartEl.getBoundingClientRect();
      var tipW = size.contentSize[0];
      var tipH = size.contentSize[1];
      var pad = 8;
      var gap = 16;
      var vx = box.left + point[0] + gap;
      if (vx + tipW + pad > window.innerWidth) {
        vx = box.left + point[0] - tipW - gap;
      }
      vx = Math.max(pad, Math.min(window.innerWidth - tipW - pad, vx));

      var vy = box.top + point[1] - tipH / 2;
      if (vy + tipH + pad > window.innerHeight) {
        vy = window.innerHeight - tipH - pad;
      }
      if (vy < pad) {
        vy = pad;
      }
      return [vx - box.left, vy - box.top];
    };
  }

  function renderChart(def, panel) {
    var series = panel.series || [];
    var dates = series.map(function (p) { return p.date; });
    var markLine = def.lines[0].mark ? {
      silent: true,
      symbol: "none",
      data: [
        { yAxis: 80, lineStyle: { color: "#c4475d", type: "dashed" }, label: { formatter: "泡沫", color: "#c4475d" } },
        { yAxis: 20, lineStyle: { color: "#3d6b8a", type: "dashed" }, label: { formatter: "冷", color: "#3d6b8a" } }
      ]
    } : undefined;
    var chartEl = document.getElementById(def.chartId);
    var chart = charts[def.key];
    chart.setOption({
      backgroundColor: "transparent",
      animation: false,
      legend: {
        top: 0,
        textStyle: { color: "#7b8b95", fontSize: 12 },
        data: def.legend
      },
      grid: { left: 48, right: 64, top: 36, bottom: 46 },
      tooltip: {
        trigger: "axis",
        appendToBody: true,
        position: tooltipPosition(chartEl),
        backgroundColor: "rgba(255,255,255,0.96)",
        borderColor: "#e5edf1",
        textStyle: { color: "#263740", fontSize: 12 }
      },
      xAxis: {
        type: "category",
        data: dates,
        axisLabel: { color: "#7b8b95", fontSize: 11 },
        axisLine: { lineStyle: { color: "#d9d0c4" } }
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        axisLabel: { color: "#7b8b95" },
        splitLine: { lineStyle: { color: "#edf2f5" } }
      },
      dataZoom: [{ type: "slider", bottom: 8, height: 16 }],
      series: def.lines.map(function (line) {
        return {
          name: line.name,
          type: "line",
          data: series.map(function (p) { return p[line.key]; }),
          showSymbol: false,
          lineStyle: { width: line.width, color: line.color },
          itemStyle: { color: line.color },
          markLine: line.mark ? markLine : undefined
        };
      })
    });
  }

  function renderBoard(def, panel) {
    var p = def.prefix;
    document.getElementById(p + "-asof").textContent = panel.asof || "—";
    document.getElementById(p + "-score").textContent = panel.score != null ? Number(panel.score).toFixed(1) : "—";
    var zoneEl = document.getElementById(p + "-zone");
    zoneEl.textContent = panel.zone || "—";
    zoneEl.className = "bb-zone " + zoneClass(panel.zone);
    var delta = Number(panel.delta);
    var deltaEl = document.getElementById(p + "-delta");
    if (Number.isFinite(delta)) {
      deltaEl.textContent = "较上日 " + (delta > 0 ? "+" : "") + delta.toFixed(1);
      deltaEl.className = "bb-delta " + (delta > 0 ? "up" : delta < 0 ? "down" : "");
    }
    var noteEl = document.getElementById(p + "-note");
    if (noteEl) noteEl.textContent = panel.note || "";
    renderGauges(def, panel.gauges);
    renderChart(def, panel);
    charts[def.key].resize();
  }

  function loadBoard(key) {
    var def = BOARD_DEFS[key];
    if (location.protocol === "file:") {
      return Promise.reject(new Error("请勿用 file:// 直接打开，请先运行 start.bat"));
    }
    return fetch(def.api, { cache: "no-store" })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || "还没有读数，先点同步按钮");
          return data;
        });
      })
      .then(function (panel) { renderBoard(def, panel); })
      .catch(function (err) {
        var status = document.getElementById(def.prefix + "-status");
        status.hidden = false;
        status.textContent = err.message || "数据没有加载出来";
      });
  }

  function load() {
    return Promise.all(Object.keys(BOARD_DEFS).map(loadBoard));
  }

  // 滚轮整页翻页：板块内部先滚动，滚到底/顶后翻到下一/上一板块
  var pager = document.getElementById("bb-pager");
  if (pager) {
    var pages = Array.prototype.slice.call(pager.querySelectorAll(".bb-page"));
    var dots = Array.prototype.slice.call(document.querySelectorAll(".bb-dot"));
    var current = 0;
    var locked = false;

    function setPage(index, force) {
      index = Math.max(0, Math.min(pages.length - 1, index));
      if (index === current && !force) return;
      current = index;
      Object.keys(charts).forEach(function (key) {
        charts[key].dispatchAction({ type: "hideTip" });
      });
      pages.forEach(function (page, i) {
        page.style.transform = "translateY(" + ((i - current) * 100) + "%)";
      });
      dots.forEach(function (dot, i) {
        dot.classList.toggle("active", i === current);
      });
    }

    dots.forEach(function (dot) {
      dot.addEventListener("click", function () {
        setPage(Number(dot.getAttribute("data-page") || 0), true);
      });
    });

    pager.addEventListener("wheel", function (e) {
      if (locked) {
        e.preventDefault();
        return;
      }
      var page = pages[current];
      var atTop = page.scrollTop <= 2;
      var atBottom = page.scrollTop + page.clientHeight >= page.scrollHeight - 2;
      var down = e.deltaY > 0;
      if ((down && atBottom && current < pages.length - 1) || (!down && atTop && current > 0)) {
        e.preventDefault();
        locked = true;
        setPage(current + (down ? 1 : -1), false);
        window.setTimeout(function () { locked = false; }, 480);
      }
    }, { passive: false });
  }

  window.addEventListener("resize", function () {
    Object.keys(charts).forEach(function (key) { charts[key].resize(); });
  });
  load();
})();
