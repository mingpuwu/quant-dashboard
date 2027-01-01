(function () {
  const nav = document.querySelector(".st-sidebar .st-nav");
  const active = nav && nav.querySelector("a.active");
  if (!nav || !active || !window.matchMedia) return;

  function reveal() {
    if (!window.matchMedia("(max-width: 900px)").matches) return;
    const navRect = nav.getBoundingClientRect();
    const activeRect = active.getBoundingClientRect();
    const offset = activeRect.left - navRect.left - (navRect.width - activeRect.width) / 2;
    nav.scrollLeft = Math.max(0, Math.round(nav.scrollLeft + offset));
  }

  reveal();
  window.addEventListener("resize", reveal);
  window.addEventListener("load", reveal);
})();
