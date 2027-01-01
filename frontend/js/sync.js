(function () {
  const actions = document.querySelector(".st-head-actions");
  if (!actions || location.protocol === "file:") return;

  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "sync-btn";
  btn.className = "sync-btn";
  btn.title = "同步所有页面";
  btn.disabled = true;
  btn.textContent = "检查中…";
  actions.appendChild(btn);

  const status = document.createElement("span");
  status.className = "sync-status";
  status.setAttribute("role", "status");
  document.querySelector(".st-head-meta").appendChild(status);

  const details = document.createElement("button");
  details.type = "button";
  details.className = "sync-errors";
  details.hidden = true;
  status.appendChild(details);
  const stamp = document.createTextNode("");
  status.prepend(stamp);

  let modal = document.getElementById("sync-modal");
  let modalText = document.getElementById("sync-modal-text");
  let modalClose = document.getElementById("sync-modal-close");

  if (!modal) {
    modal = document.createElement("div");
    modal.id = "sync-modal";
    modal.className = "modal";
    modal.hidden = true;

    const mask = document.createElement("div");
    mask.className = "modal-mask";

    const box = document.createElement("div");
    box.className = "modal-box";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-labelledby", "sync-modal-title");

    const title = document.createElement("div");
    title.id = "sync-modal-title";
    title.className = "modal-title";
    title.textContent = "同步提示";

    modalText = document.createElement("p");
    modalText.id = "sync-modal-text";
    modalText.className = "modal-text";

    modalClose = document.createElement("button");
    modalClose.id = "sync-modal-close";
    modalClose.type = "button";
    modalClose.className = "modal-close";
    modalClose.textContent = "知道了";

    box.appendChild(title);
    box.appendChild(modalText);
    box.appendChild(modalClose);
    modal.appendChild(mask);
    modal.appendChild(box);
    document.body.appendChild(modal);
  }

  function openModal(msg) {
    modalText.textContent = msg;
    modal.hidden = false;
    modalClose.focus();
  }

  function closeModal() {
    modal.hidden = true;
  }

  modalClose.addEventListener("click", closeModal);
  modal.addEventListener("click", function (e) {
    if (e.target && e.target.classList.contains("modal-mask")) closeModal();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeModal();
  });

  let lastId;
  let timer;
  let request;
  let running = false;
  let connected = false;
  const channel = window.BroadcastChannel ? new BroadcastChannel("dashboard-sync") : null;

  function setRunning(value) {
    running = value;
    btn.disabled = value;
    btn.textContent = value ? "同步中…" : "同步数据";
    btn.setAttribute("aria-busy", String(value));
  }

  function render(state) {
    const last = state.last;
    const id = last && last.id;
    if (connected && id === lastId && state.running === running) return;
    connected = true;
    const changed = lastId !== undefined && id && id !== lastId;
    lastId = id;
    setRunning(state.running);
    stamp.nodeValue = last ? "上次全站同步 " + last.finished_at.replace("T", " ") : "";
    const errors = last ? Object.entries(last.errors) : [];
    details.hidden = !errors.length;
    details.textContent = errors.length + " 项失败";
    details.onclick = function () {
      openModal(errors.map(([name, message]) => name + "：" + message).join("\n"));
    };
    if (changed) {
      if (document.getElementById("pf-save-btn")) {
        window.dispatchEvent(new Event("dashboard-synced"));
      } else {
        location.reload();
      }
    }
  }

  async function check(start = false) {
    if (request) {
      if (!start) return;
      request.abort();
    }
    clearTimeout(timer);
    const controller = new AbortController();
    request = controller;
    const timeout = setTimeout(() => controller.abort(), 10000);
    if (start) setRunning(true);
    try {
      const res = await fetch(start ? "/api/sync" : "/api/sync/status", {
        method: start ? "POST" : "GET",
        cache: "no-store",
        signal: controller.signal,
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const state = await res.json();
      if (request !== controller) return;
      render(state);
      if (start && channel) channel.postMessage("started");
    } catch (err) {
      if (request !== controller) return;
      // 请求超时不代表后台已停止。状态恢复前禁止重复提交。
      connected = false;
      btn.disabled = true;
      btn.textContent = running ? "同步中…" : "重新连接…";
      stamp.nodeValue = "暂时无法获取同步状态，正在重试";
      details.hidden = true;
      if (start) openModal("暂时无法确认同步是否开始，将自动重新查询状态。");
    } finally {
      clearTimeout(timeout);
      if (request === controller) {
        request = null;
        timer = setTimeout(check, btn.disabled ? 2000 : 5000);
      }
    }
  }

  btn.addEventListener("click", function () {
    if (!btn.disabled) check(true);
  });
  if (channel) channel.onmessage = function () {
    if (running) return;
    if (request) request.abort();
    request = null;
    setRunning(true);
    check();
  };
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) check();
  });
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) check();
  });
  check();
})();
