// Arzi landing page: the header shadow on scroll, the agent tabs (arrow keys, Home/End), and
// the recorded demo: Ramesh's complaint from Suno's call, through Dharma's review, to Sandesh's
// call back. Without this file Suno's panel shows and the page still reads; the tabs do nothing.
(() => {
  // ---------- header shadow once the page scrolls ----------
  const header = document.getElementById("siteHeader");
  const onScroll = () => header?.classList.toggle("scrolled", scrollY > 4);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ---------- agent tabs: show that agent's part of the story ----------
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  const callLines = [...document.querySelectorAll("#callLines li")];
  const callList = document.getElementById("callLines");
  const copies = [...document.querySelectorAll(".panel-copy[data-agent]")];
  // Dharma's part is the portal's review, shown in place of the call lines
  const review = document.getElementById("dharmaView");
  const reviewSteps = [...document.querySelectorAll("#dharmaView [data-step]")];
  const reviewStatus = document.getElementById("reviewStatus");
  // how far the review has got: every step up to `upTo` shown; -1 = all (the finished review)
  function showReview(upTo) {
    const all = upTo < 0;
    review?.classList.toggle("playing", !all);
    reviewSteps.forEach((s, k) => s.classList.toggle("shown", all || k <= upTo));
    const approved = all || reviewSteps[upTo]?.hasAttribute("data-approve");
    if (reviewStatus) {
      reviewStatus.textContent = approved ? "In progress" : "Review";
      reviewStatus.classList.toggle("moving", approved);
    }
  }
  function select(tab, { focus = false, scroll = true } = {}) {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
    }
    const agent = tab.dataset.agent;
    callLines.forEach((l) => l.classList.toggle("sel", l.dataset.agent === agent));
    copies.forEach((c) => { c.hidden = c.dataset.agent !== agent; });
    if (review && callList) {
      review.hidden = agent !== "dharma";
      callList.hidden = agent === "dharma";
      if (agent === "dharma") showReview(-1);
    }
    document.getElementById("panel-call")?.setAttribute("aria-labelledby", tab.id);
    const first = callLines.find((l) => l.dataset.agent === agent);
    if (scroll && first && callList) callList.scrollTop = Math.max(0, first.offsetTop - callList.offsetTop - 8);
    if (focus) tab.focus();
  }
  const current = () => tabs.findIndex((t) => t.getAttribute("aria-selected") === "true");
  // An agent the visitor picks (not the demo moving on by itself) is where Play starts.
  let onPick = null;
  const pick = (tab, opts) => { select(tab, opts); onPick?.(tab.dataset.agent); };
  document.getElementById("tabPrev")?.addEventListener("click", () => pick(tabs[(current() - 1 + tabs.length) % tabs.length]));
  document.getElementById("tabNext")?.addEventListener("click", () => pick(tabs[(current() + 1) % tabs.length]));
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => pick(tab));
    tab.addEventListener("keydown", (e) => {
      const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (next === undefined) return;
      e.preventDefault();
      pick(tabs[(next + tabs.length) % tabs.length], { focus: true });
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


  // ---------- the company portal's copy: Board and List switch the view ----------
  const views = [...document.querySelectorAll(".portal-views [data-view]")];
  views.forEach((b) => b.addEventListener("click", () => {
    for (const v of views) {
      const on = v === b;
      v.classList.toggle("on", on);
      v.setAttribute("aria-pressed", String(on));
      const pane = document.querySelector(`.portal [data-pane="${v.dataset.view}"]`);
      if (pane) pane.hidden = !on;
    }
  }));

  // ---------- full screen buttons (only where the browser can do it) ----------
  // The demo (its tabs and card) and the closing card, which doubles as a screensaver: there the
  // button and the cursor fade out after a few still seconds and come back when the mouse moves.
  const fsOn = () => document.fullscreenElement || document.webkitFullscreenElement;
  const canFs = document.fullscreenEnabled || document.webkitFullscreenEnabled;
  function fullScreen(target, button, { idleMs = 0 } = {}) {
    if (!target || !button || !canFs) return;
    button.hidden = false;
    button.addEventListener("click", () => {
      // a browser may still refuse (a policy, an embedded frame): then nothing changes
      const go = fsOn() ? (document.exitFullscreen || document.webkitExitFullscreen).call(document)
        : (target.requestFullscreen || target.webkitRequestFullscreen).call(target);
      go?.catch?.(() => {});
    });
    let idle = 0;
    const wake = () => {
      target.classList.remove("idle");
      clearTimeout(idle);
      if (idleMs && fsOn() === target) idle = setTimeout(() => target.classList.add("idle"), idleMs);
    };
    if (idleMs) {
      target.addEventListener("pointermove", wake);
      target.addEventListener("keydown", wake);
    }
    const sync = () => {
      const on = fsOn() === target;
      button.setAttribute("aria-label", on ? "Exit full screen" : "Full screen");
      button.querySelector("use")?.setAttribute("href", on ? "#i-collapse" : "#i-expand");
      wake();
    };
    document.addEventListener("fullscreenchange", sync);
    document.addEventListener("webkitfullscreenchange", sync);
  }
  fullScreen(document.getElementById("demo"), document.getElementById("fsBtn"));
  fullScreen(document.getElementById("closing"), document.getElementById("closingFsBtn"), { idleMs: 3000 });

  // ---------- the demo call ----------
  // the whole story in order: Suno's call, Dharma's review, Sandesh's call
  const lines = [
    ...document.querySelectorAll('#callLines li[data-agent="suno"]'),
    ...reviewSteps,
    ...document.querySelectorAll('#callLines li[data-agent="sandesh"]'),
  ];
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
    const tab = lines[i] && tabs.find((t) => t.dataset.agent === lines[i].dataset.agent);
    if (tab && tab.getAttribute("aria-selected") !== "true") select(tab, { scroll: false });
    const now = lines[i];
    const step = reviewSteps.indexOf(now);
    if (step >= 0) showReview(step);
    else if (now) list.scrollTop = Math.max(0, now.offsetTop - list.offsetTop - 60);
  }
  function setPlaying(on, text) {
    document.querySelector(".tabs")?.classList.toggle("playing", on);
    btn.setAttribute("aria-pressed", String(on));
    label.textContent = text;
  }
  // While a line's audio downloads the button is busy; past half a second its icon becomes the
  // ring (loader.css), and goes back the moment the voice starts.
  let ringTimer = 0;
  function loading(on) {
    clearTimeout(ringTimer);
    if (on) {
      btn.setAttribute("aria-busy", "true");
      ringTimer = setTimeout(() => btn.setAttribute("data-ring", ""), 500);
    } else {
      btn.removeAttribute("aria-busy");
      btn.removeAttribute("data-ring");
    }
  }
  // A step of Dharma's review, or a status note, has no voice: it stays on screen for its own
  // data-ms, long enough to read.
  function playLine(i) {
    return new Promise((resolve) => {
      if (!lines[i].dataset.audio) { setTimeout(resolve, Number(lines[i].dataset.ms) || 2500); return; }
      audio = new Audio(`voice/demo/${lines[i].dataset.audio}`);
      loading(true);
      audio.addEventListener("playing", () => loading(false), { once: true });
      audio.onended = audio.onerror = () => { loading(false); resolve(); };
      audio.play().catch(() => { loading(false); resolve(); });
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
  // Picking an agent moves the demo to that agent's first line: while it plays it jumps there;
  // while it is paused or stopped, Play starts there.
  onPick = (agent) => {
    const i = lines.findIndex((l) => l.dataset.agent === agent);
    if (i < 0) return;
    const playing = btn.getAttribute("aria-pressed") === "true";
    token++;
    audio?.pause(); loading(false);
    next = i;
    if (playing) { run(); return; }
    lines.forEach((l) => l.classList.remove("now"));
    label.textContent = "Play";
  };
  btn.addEventListener("click", () => {
    if (btn.getAttribute("aria-pressed") === "true") {
      token++;
      audio?.pause(); loading(false);
      setPlaying(false, "Resume");
    } else {
      setPlaying(true, "Pause");
      run();
    }
  });
})();
