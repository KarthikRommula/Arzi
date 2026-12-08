// Arzi landing page: the header shadow on scroll, the feature tabs (arrow keys, Home/End),
// and the recorded demo call in the "Speak" panel. Without this file the first panel shows
// and the page still reads; the tabs are buttons that do nothing.
(() => {
  // ---------- header shadow once the page scrolls ----------
  const header = document.getElementById("siteHeader");
  const onScroll = () => header?.classList.toggle("scrolled", scrollY > 4);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ---------- language tabs: show that language's part of the call ----------
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  const callLines = [...document.querySelectorAll("#callLines li")];
  const callList = document.getElementById("callLines");
  function select(tab, { focus = false, scroll = true } = {}) {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
    }
    const lang = tab.dataset.lang;
    callLines.forEach((l) => l.classList.toggle("sel", l.dataset.lang === lang));
    const first = callLines.find((l) => l.dataset.lang === lang);
    if (scroll && first && callList) callList.scrollTop = Math.max(0, first.offsetTop - callList.offsetTop - 8);
    if (focus) tab.focus();
  }
  const current = () => tabs.findIndex((t) => t.getAttribute("aria-selected") === "true");
  document.getElementById("tabPrev")?.addEventListener("click", () => select(tabs[(current() - 1 + tabs.length) % tabs.length]));
  document.getElementById("tabNext")?.addEventListener("click", () => select(tabs[(current() + 1) % tabs.length]));
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (e) => {
      const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (next === undefined) return;
      e.preventDefault();
      select(tabs[(next + tabs.length) % tabs.length], { focus: true });
    });
  });
  if (tabs.length) select(tabs[0], { scroll: false });

  // ---------- steps: stack while scrolling; a card widens when it reaches its place ----------
  const steps = [...document.querySelectorAll(".step")];
  if (steps.length && "IntersectionObserver" in window) {
    document.documentElement.classList.add("js-motion");
    steps.forEach((s, i) => s.style.setProperty("--i", String(i)));
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) if (e.isIntersecting) e.target.classList.add("on");
    }, { rootMargin: "0px 0px -45% 0px" });
    steps.forEach((s) => io.observe(s));
  }


  // ---------- the demo call ----------
  const lines = [...document.querySelectorAll("#callLines li")];
  const list = document.getElementById("callLines");
  const btn = document.getElementById("playBtn");
  const label = document.getElementById("playLabel");
  if (!btn || !lines.length) return;
  btn.hidden = false;
  let audio = null;
  let next = 0;
  let token = 0;

  function mark(i) {
    lines.forEach((l, j) => l.classList.toggle("now", j === i));
    const tab = lines[i] && tabs.find((t) => t.dataset.lang === lines[i].dataset.lang);
    if (tab) select(tab, { scroll: false });
    const now = lines[i];
    if (now) list.scrollTop = Math.max(0, now.offsetTop - list.offsetTop - 60);
  }
  function setPlaying(on, text) {
    document.querySelector(".tabs")?.classList.toggle("playing", on);
    btn.setAttribute("aria-pressed", String(on));
    label.textContent = text;
  }
  function playLine(i) {
    return new Promise((resolve) => {
      audio = new Audio(`voice/demo/${lines[i].dataset.audio}`);
      audio.onended = audio.onerror = () => resolve();
      audio.play().catch(resolve);
    });
  }
  async function run() {
    const mine = ++token;
    if (next >= lines.length) next = 0;
    for (; next < lines.length; next++) {
      mark(next);
      await playLine(next);
      if (mine !== token) return;
      await new Promise((r) => setTimeout(r, 300));
      if (mine !== token) return;
    }
    mark(-1);
    setPlaying(false, "Play again");
  }
  btn.addEventListener("click", () => {
    if (btn.getAttribute("aria-pressed") === "true") {
      token++;
      audio?.pause();
      setPlaying(false, "Resume");
    } else {
      setPlaying(true, "Pause");
      run();
    }
  });
})();
