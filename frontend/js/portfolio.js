(function () {
  const DATA_URL = "/api/portfolio";
  const SAVE_URL = "/api/portfolio";
  const STORAGE_KEY = "futu-dashboard-portfolio-demo";
  const PIE_COLORS = [
    "#3d8b83",
    "#6f9fc6",
    "#d6a15f",
    "#8d7fb0",
    "#cf7f8a",
    "#7fa38a",
    "#9aa7b1",
    "#b58b6a",
  ];

  const asofEl = document.getElementById("pf-asof");
  const noteEl = document.getElementById("pf-note");
  const statusEl = document.getElementById("pf-status");
  const pieStatusEl = document.getElementById("pf-pie-status");
  const tableBody = document.getElementById("pf-tbody");
  const pieEl = document.getElementById("pf-pie-chart");
  const saveBtn = document.getElementById("pf-save-btn");
  const addBtn = document.getElementById("pf-add-btn");
  const totalAssetsInput = document.getElementById("pf-total-assets");
  const cashInput = document.getElementById("pf-cash");
  const dayPnlInput = document.getElementById("pf-day-pnl");
  const marketValueEl = document.getElementById("pf-market-value");
  const totalPnlEl = document.getElementById("pf-total-pnl");
  const totalReturnEl = document.getElementById("pf-total-return");

  let dirty = false;
  let state = {
    asof: "",
    note: "",
    cash: 0,
    total_assets: 0,
    day_pnl: 0,
    positions: [],
  };

  function showStatus(msg, isError) {
    if (!statusEl) return;
    statusEl.hidden = false;
    statusEl.textContent = msg;
    statusEl.style.color = isError ? "#a32020" : "#2e8b57";
  }

  function showPieError(msg) {
    if (!pieStatusEl) return;
    pieStatusEl.hidden = false;
    pieStatusEl.textContent = msg;
  }

  function fmtMoney(n, digits) {
    if (!Number.isFinite(n)) return "—";
    return n.toLocaleString("zh-CN", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtPct(n) {
    if (!Number.isFinite(n)) return "—";
    const sign = n > 0 ? "+" : "";
    return sign + n.toFixed(2) + "%";
  }

  function fmtSignedMoney(n) {
    if (!Number.isFinite(n)) return "—";
    const sign = n > 0 ? "+" : "";
    return sign + fmtMoney(n, 2);
  }

  function setSigned(el, n, text) {
    if (!el) return;
    el.textContent = text;
    el.classList.toggle("up", n > 0);
    el.classList.toggle("down", n < 0);
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function enrichPosition(p) {
    const qty = Number(p.qty) || 0;
    const cost = Number(p.cost) || 0;
    const price = Number(p.price) || 0;
    const marketValue = qty * price;
    const costValue = qty * cost;
    const pnl = marketValue - costValue;
    const returnPct = costValue ? (pnl / costValue) * 100 : 0;
    return {
      name: p.name || "",
      code: p.code || "",
      channel: p.channel || "",
      currency: p.currency || "CNY",
      qty: qty,
      cost: cost,
      price: price,
      marketValue: marketValue,
      costValue: costValue,
      pnl: pnl,
      returnPct: returnPct,
    };
  }

  function calcDerived() {
    const rows = state.positions.map(enrichPosition);
    const marketValue = rows.reduce(function (s, p) {
      return s + p.marketValue;
    }, 0);
    const costValue = rows.reduce(function (s, p) {
      return s + p.costValue;
    }, 0);
    const totalPnl = marketValue - costValue;
    const totalReturn = costValue ? (totalPnl / costValue) * 100 : 0;
    return {
      rows: rows,
      marketValue: marketValue,
      totalPnl: totalPnl,
      totalReturn: totalReturn,
    };
  }

  function renderSummary() {
    const d = calcDerived();
    if (totalAssetsInput) totalAssetsInput.value = String(state.total_assets);
    if (cashInput) cashInput.value = String(state.cash);
    if (dayPnlInput) dayPnlInput.value = String(state.day_pnl);
    if (marketValueEl) marketValueEl.textContent = fmtMoney(d.marketValue, 2);
    setSigned(totalPnlEl, d.totalPnl, fmtSignedMoney(d.totalPnl));
    setSigned(totalReturnEl, d.totalReturn, fmtPct(d.totalReturn));
    if (asofEl) asofEl.textContent = state.asof || "—";
    if (noteEl) noteEl.textContent = state.note || "可编辑 demo";
  }

  function renderPie() {
    if (!pieEl) return;
    try {
      const d = calcDerived();
      const slices = d.rows
        .filter(function (p) {
          return p.marketValue > 0;
        })
        .map(function (p) {
          return { name: p.name || p.code || "未命名", value: p.marketValue };
        });
      if ((Number(state.cash) || 0) > 0) {
        slices.push({ name: "现金", value: Number(state.cash) });
      }
      slices.sort(function (a, b) {
        return b.value - a.value;
      });
      if (!slices.length) {
        pieEl.innerHTML = "";
        showPieError("无可绘制的持仓/现金数据。");
        return;
      }
      if (pieStatusEl) {
        pieStatusEl.hidden = true;
        pieStatusEl.textContent = "";
      }
      const total = slices.reduce(function (s, p) {
        return s + p.value;
      }, 0);
      let cursor = 0;
      const stops = [];
      const legend = [];
      for (let i = 0; i < slices.length; i++) {
        const p = slices[i];
        const share = (p.value / total) * 100;
        const start = cursor;
        const end = cursor + share;
        const color = p.name === "现金" ? "#cbd6dc" : PIE_COLORS[i % PIE_COLORS.length];
        stops.push(color + " " + start.toFixed(2) + "% " + end.toFixed(2) + "%");
        legend.push(
          '<li><span class="pf-swatch" style="background:' +
            color +
            '"></span><span class="pf-leg-name">' +
            escapeHtml(p.name) +
            '</span><span class="pf-leg-pct">' +
            share.toFixed(1) +
            "%</span></li>"
        );
        cursor = end;
      }
      pieEl.innerHTML =
        '<div class="pf-pie-layout">' +
        '<div class="pf-pie-disk" style="background: conic-gradient(' +
        stops.join(", ") +
        ');"></div>' +
        '<ul class="pf-pie-legend">' +
        legend.join("") +
        "</ul></div>";
    } catch (err) {
      showPieError("饼图渲染失败：" + (err && err.message ? err.message : err));
    }
  }

  function renderTable() {
    if (!tableBody) return;
    tableBody.innerHTML = "";
    state.positions.forEach(function (raw, index) {
      const p = enrichPosition(raw);
      const tr = document.createElement("tr");
      tr.dataset.index = String(index);
      tr.innerHTML =
        '<td><input class="pf-cell" data-field="name" value="' +
        escapeHtml(p.name) +
        '" /></td>' +
        '<td><input class="pf-cell" data-field="code" value="' +
        escapeHtml(p.code) +
        '" /></td>' +
        '<td><input class="pf-cell" data-field="channel" value="' +
        escapeHtml(p.channel) +
        '" /></td>' +
        '<td class="num"><input class="pf-cell num" data-field="qty" type="number" step="any" value="' +
        p.qty +
        '" /></td>' +
        '<td class="num"><input class="pf-cell num" data-field="cost" type="number" step="any" value="' +
        p.cost +
        '" /></td>' +
        '<td class="num"><input class="pf-cell num" data-field="price" type="number" step="any" value="' +
        p.price +
        '" /></td>' +
        '<td class="num">' +
        fmtMoney(p.marketValue, 2) +
        "</td>" +
        '<td class="num ' +
        (p.pnl > 0 ? "up" : p.pnl < 0 ? "down" : "") +
        '">' +
        fmtSignedMoney(p.pnl) +
        "</td>" +
        '<td class="num ' +
        (p.returnPct > 0 ? "up" : p.returnPct < 0 ? "down" : "") +
        '">' +
        fmtPct(p.returnPct) +
        "</td>" +
        '<td><input class="pf-cell" data-field="currency" value="' +
        escapeHtml(p.currency) +
        '" /></td>' +
        '<td><button type="button" class="pf-del-btn" data-action="delete">减少</button></td>';
      tableBody.appendChild(tr);
    });
  }

  function refresh() {
    renderSummary();
    renderPie();
    renderTable();
  }

  function loadState(data) {
    const summary = data.summary || {};
    state = {
      asof: data.asof || new Date().toISOString().slice(0, 10),
      note: data.note || "可编辑 demo",
      cash: Number(summary.cash) || 0,
      total_assets: Number(summary.total_assets) || 0,
      day_pnl: Number(summary.day_pnl) || 0,
      positions: (data.positions || []).map(function (p) {
        return {
          name: p.name || "",
          code: p.code || "",
          channel: p.channel || "",
          currency: p.currency || "CNY",
          qty: Number(p.qty) || 0,
          cost: Number(p.cost) || 0,
          price: Number(p.price) || 0,
        };
      }),
    };
    refresh();
  }

  function buildPayload() {
    const d = calcDerived();
    return {
      asof: state.asof || new Date().toISOString().slice(0, 10),
      note: state.note || "可编辑 demo",
      currency: "CNY",
      summary: {
        total_assets: Number(state.total_assets) || 0,
        cash: Number(state.cash) || 0,
        total_market_value: d.marketValue,
        total_pnl: d.totalPnl,
        total_return_pct: Number(d.totalReturn.toFixed(2)),
        day_pnl: Number(state.day_pnl) || 0,
      },
      positions: state.positions.map(function (p) {
        return {
          name: p.name || "",
          code: p.code || "",
          channel: p.channel || "",
          qty: Number(p.qty) || 0,
          cost: Number(p.cost) || 0,
          price: Number(p.price) || 0,
          currency: p.currency || "CNY",
        };
      }),
    };
  }

  function persistLocal(payload) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch (e) {
      /* ignore */
    }
  }

  async function saveAll() {
    const payload = buildPayload();
    persistLocal(payload);
    dirty = false;
    if (location.protocol === "file:") {
      showStatus("已保存到浏览器本地（file:// 无法写 JSON 文件）", false);
      return;
    }
    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = "保存中…";
    }
    try {
      const res = await fetch(SAVE_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok || !data.ok) {
        throw new Error(data.error || "HTTP " + res.status);
      }
      showStatus(dirty ? "已保存，仍有新修改" : "已保存", false);
    } catch (err) {
      dirty = true;
      showStatus(
        "写入文件失败，已先存浏览器本地：" +
          (err && err.message ? err.message : err),
        true
      );
    } finally {
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.textContent = "保存持仓";
      }
    }
  }

  function bindEditors() {
    document.addEventListener("input", function (event) {
      if (event.target.matches(".pf-input, .pf-cell")) dirty = true;
    });
    if (totalAssetsInput) {
      totalAssetsInput.addEventListener("change", function () {
        state.total_assets = Number(totalAssetsInput.value) || 0;
      });
    }
    if (cashInput) {
      cashInput.addEventListener("change", function () {
        state.cash = Number(cashInput.value) || 0;
        renderSummary();
        renderPie();
      });
    }
    if (dayPnlInput) {
      dayPnlInput.addEventListener("change", function () {
        state.day_pnl = Number(dayPnlInput.value) || 0;
        renderSummary();
      });
    }
    if (addBtn) {
      addBtn.addEventListener("click", function () {
        dirty = true;
        state.positions.push({
          name: "新标的",
          code: "",
          channel: "",
          qty: 0,
          cost: 0,
          price: 0,
          currency: "CNY",
        });
        refresh();
      });
    }
    if (saveBtn) saveBtn.addEventListener("click", saveAll);

    if (tableBody) {
      tableBody.addEventListener("change", function (e) {
        const input = e.target;
        if (!input || !input.classList.contains("pf-cell")) return;
        const tr = input.closest("tr");
        if (!tr) return;
        const index = Number(tr.dataset.index);
        const field = input.getAttribute("data-field");
        if (!state.positions[index] || !field) return;
        if (field === "qty" || field === "cost" || field === "price") {
          state.positions[index][field] = Number(input.value) || 0;
        } else {
          state.positions[index][field] = input.value;
        }
        refresh();
      });
      tableBody.addEventListener("click", function (e) {
        const btn = e.target.closest("[data-action='delete']");
        if (!btn) return;
        const tr = btn.closest("tr");
        if (!tr) return;
        const index = Number(tr.dataset.index);
        if (!Number.isFinite(index)) return;
        dirty = true;
        state.positions.splice(index, 1);
        refresh();
      });
    }
  }

  function readInlineData() {
    const el = document.getElementById("pf-inline-data");
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return null;
    }
  }

  function readLocalData() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  async function readPortfolio() {
    const res = await fetch(DATA_URL, { cache: "no-store" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
    if (!dirty && !saveBtn.disabled) loadState(data);
  }

  async function main() {
    bindEditors();
    const local = readLocalData();
    if (local) {
      loadState(local);
    } else {
      const inline = readInlineData();
      if (inline) loadState(inline);
    }

    if (location.protocol === "file:") {
      showStatus("file:// 模式：修改可保存到浏览器本地。建议用 start.bat 启动以便写入 JSON。", false);
      return;
    }

    if (!local) {
      try {
        await readPortfolio();
      } catch (err) {
        if (!readInlineData()) showStatus("加载失败：" + err.message, true);
      }
    }
  }

  window.addEventListener("dashboard-synced", async function () {
    if (dirty || saveBtn.disabled) return;
    try {
      await readPortfolio();
    } catch (err) {
      showStatus("持仓读取失败，已保留当前内容", true);
    }
  });

  main();
})();
