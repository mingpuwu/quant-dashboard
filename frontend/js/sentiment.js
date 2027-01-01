(function () {
  const listEl = document.getElementById("st-list");
  const statusEl = document.getElementById("st-status");
  const asofEl = document.getElementById("st-asof");

  const ZONES = [
    { name: "冰点", color: "#d5e3ea" },
    { name: "恐慌边缘", color: "#d7e6d4" },
    { name: "中性", color: "#f3ecdf" },
    { name: "偏热", color: "#f0dcc8" },
    { name: "狂热", color: "#f0c9cf" },
  ];

  function showStatus(msg) {
    statusEl.hidden = false;
    statusEl.textContent = msg;
  }

  function fmtDelta(n) {
    const sign = n > 0 ? "+" : "";
    return sign + Number(n).toFixed(1);
  }

  function deltaClass(n) {
    if (n > 0) return "up";
    if (n < 0) return "down";
    return "";
  }

  function thermometer(score) {
    const wrap = document.createElement("div");
    wrap.className = "st-thermo";

    const ticks = document.createElement("div");
    ticks.className = "st-ticks";
    [55, 75, 100].forEach(function (n) {
      const tick = document.createElement("span");
      tick.style.left = n + "%";
      tick.textContent = String(n);
      ticks.appendChild(tick);
    });

    const trackWrap = document.createElement("div");
    trackWrap.className = "st-track-wrap";
    const track = document.createElement("div");
    track.className = "st-track";
    ZONES.forEach(function (zone) {
      const seg = document.createElement("i");
      seg.style.background = zone.color;
      track.appendChild(seg);
    });
    const mark = document.createElement("em");
    mark.className = "st-mark";
    mark.style.left = Math.max(0, Math.min(100, score)) + "%";
    trackWrap.appendChild(track);
    trackWrap.appendChild(mark);

    const labels = document.createElement("div");
    labels.className = "st-zones";
    ZONES.forEach(function (zone) {
      const label = document.createElement("span");
      label.textContent = zone.name;
      labels.appendChild(label);
    });

    wrap.appendChild(ticks);
    wrap.appendChild(trackWrap);
    wrap.appendChild(labels);
    return wrap;
  }

  function renderRow(item) {
    const row = document.createElement("article");
    row.className = "st-row";

    const name = document.createElement("h2");
    name.className = "st-name";
    name.textContent = item.name;

    const scoreBox = document.createElement("div");
    scoreBox.className = "st-scorebox";
    const score = document.createElement("div");
    score.className = "st-score";
    score.innerHTML = Number(item.score).toFixed(1) + "<small>/100</small>";
    const badge = document.createElement("span");
    badge.className = "st-badge z-" + item.zone;
    badge.textContent = "【" + item.zone + "】";
    scoreBox.appendChild(score);
    scoreBox.appendChild(badge);

    const parts = document.createElement("p");
    parts.className = "st-parts";
    const bits = [
      "趋势 " + Number(item.trend).toFixed(1),
      "量能 " + Number(item.volume).toFixed(1),
      item.leverage == null ? "杠杆 —" : "杠杆(全市场) " + Number(item.leverage).toFixed(1),
    ];
    parts.textContent = bits.join("  |  ");
    if (item.row_note) {
      const note = document.createElement("span");
      note.className = "st-row-note";
      note.textContent = "  |  [" + item.row_note + "]";
      parts.appendChild(note);
    }

    const delta = document.createElement("div");
    delta.className = "st-delta " + deltaClass(item.delta);
    delta.textContent = "较昨 " + fmtDelta(item.delta);

    const ident = document.createElement("div");
    ident.className = "st-ident";
    ident.appendChild(name);
    ident.appendChild(scoreBox);

    const main = document.createElement("div");
    main.className = "st-main";
    main.appendChild(ident);
    main.appendChild(thermometer(item.score));
    main.appendChild(delta);
    main.appendChild(parts);

    row.appendChild(main);
    return row;
  }

  if (location.protocol === "file:") {
    showStatus("请勿用 file:// 直接打开，请先运行 start.bat");
    return;
  }

  fetch("/api/sentiment", { cache: "no-store" })
    .then(function (res) {
      return res.json().then(function (data) {
        if (!res.ok) throw new Error(data.error || "缺少情绪数据");
        return data;
      });
    })
    .then(function (panel) {
      const indices = panel.indices || [];
      if (!indices.length) throw new Error("情绪面板没有指数读数");
      asofEl.textContent = panel.asof || "—";
      indices.forEach(function (item) {
        listEl.appendChild(renderRow(item));
      });
    })
    .catch(function (err) {
      showStatus(
        (err && err.message ? err.message : "读取失败") +
          "。请在本目录运行 python fetch_sentiment.py，或点击「同步数据」。"
      );
    });
})();
