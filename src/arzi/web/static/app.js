// Arzi web app: screens, the picture guide, the letter, the PDF, and "My letters".
// The conversation itself is a voice call with the Arzi agent hosted on Sarvam (sarvam.js),
// filed under the phone number typed on the home screen.
import { t, label, GUIDE, spoken } from "./i18n.js";
import { SarvamEngine, CallInProgress, BadNumber } from "./sarvam.js";
import { speak, stopSpeaking, tone, enableServerTts } from "./sound.js";

const $ = (id) => document.getElementById(id);
const store = {
  get(key, fallback) {
    try { const v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch { return fallback; }
  },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* full or blocked */ } },
  del(key) { try { localStorage.removeItem(key); } catch { /* ignore */ } },
};

const FIELD_ICONS = {
  name: "i-person", employer: "i-building", against: "i-building", pension_office: "i-building",
  employee_id: "i-id",
  amount: "i-rupee", period: "i-calendar", since: "i-calendar", location: "i-pin", phone: "i-phone",
};

const app = {
  lang: "en", // set in init() from the last choice (chip or call) or the browser language
  langChosen: false, // true once a chip or a call has chosen the language
  config: null,
  current: store.get("arzi.current", null), // { state, letter, translation, ui, turns[] }
  phone: store.get("arzi.phone", ""),
  engine: null,
  screen: "home",
  selected: null,
  view: "letter",
  orb: "idle",
};

const icon = (id, cls = "") => `<svg class="${cls}"><use href="#${id}"/></svg>`;
function save() { if (app.current) store.set("arzi.current", app.current); }
function fmtValue(key, value) {
  if (key === "amount" && typeof value === "number") return "₹" + value.toLocaleString("en-IN");
  if (key === "period" || key === "complaints_made") return `${value} ${label(app.lang, key)}`;
  return String(value);
}
function freshCurrent() {
  return { state: { language: app.lang }, letter: null, translation: null, ui: {}, turns: [] };
}
function setStatus(text, el = $("status")) { el.textContent = text || ""; }

/** A 10-digit Indian mobile number from what was typed (+91, a leading 0 and spaces allowed). */
function cleanPhone(text) {
  let d = String(text || "").replace(/\D/g, "");
  if (d.length === 12 && d.startsWith("91")) d = d.slice(2);
  else if (d.length === 11 && d.startsWith("0")) d = d.slice(1);
  return /^[6-9]\d{9}$/.test(d) ? d : null;
}
function rememberPhone(digits) {
  app.phone = digits;
  store.set("arzi.phone", digits);
  $("phoneInput").value = digits;
  $("lookupInput").value = digits;
}

// ---------- language ----------
// Language chips on the home screen set the screen's language (and the guide's). The call
// still asks the preferred language every time; a chosen chip only decides how Arzi greets.
// Until someone picks a chip (or a call picks for them), home labels show in three scripts.
// English is the default; the last chip (or call) choice is remembered on this phone.
function initialLanguage(languages) {
  const saved = store.get("arzi.lang", null);
  return saved && languages.some((l) => l.code === saved) ? saved : "en";
}
const HOME_LANGS = ["te", "hi", "en"];
function homeLangs() {
  if (app.langChosen) return [app.lang];
  return HOME_LANGS.includes(app.lang) ? [app.lang, ...HOME_LANGS.filter((l) => l !== app.lang)] : HOME_LANGS;
}
// A segmented control: each language shows the first letter of its own alphabet, large, with
// its own name small underneath; the chosen segment is lifted.
const LANG_LETTER = { en: "A", te: "అ", hi: "अ", ta: "அ", kn: "ಅ" };
function renderChips() {
  const box = $("langChips");
  // Keyboard: a radio group is one Tab stop; arrow keys (and Home/End) move and choose, and focus
  // stays on the chosen language after the chips are rebuilt.
  if (!box.dataset.keys) {
    box.dataset.keys = "1";
    box.addEventListener("keydown", (e) => {
      const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: "first", End: "last" };
      if (!(e.key in keys)) return;
      const btns = [...box.querySelectorAll("button")];
      const i = btns.indexOf(document.activeElement);
      if (i < 0 || !btns.length) return;
      e.preventDefault();
      const step = keys[e.key];
      const next = step === "first" ? 0 : step === "last" ? btns.length - 1 : (i + step + btns.length) % btns.length;
      btns[next].click();
      box.querySelector('[aria-checked="true"]')?.focus();
    });
  }
  box.innerHTML = "";
  for (const l of app.config?.languages || []) {
    const b = document.createElement("button");
    b.type = "button";
    b.lang = l.code;
    const glyph = document.createElement("span");
    glyph.className = "glyph";
    glyph.textContent = LANG_LETTER[l.code] || l.label.slice(0, 1);
    const name = document.createElement("span");
    name.className = "lname";
    name.textContent = l.label;
    b.append(glyph, name);
    b.setAttribute("aria-label", l.label);
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(app.langChosen && l.code === app.lang));
    b.addEventListener("click", () => {
      tone("tap");
      setLanguage(l.code, { force: true });
      speak(l.label, l.code);
    });
    box.appendChild(b);
  }
  // roving tabindex: only the chosen language (or the first, before any choice) takes Tab
  const btns = [...box.querySelectorAll("button")];
  const chosen = btns.find((b) => b.getAttribute("aria-checked") === "true") || btns[0];
  btns.forEach((b) => { b.tabIndex = b === chosen ? 0 : -1; });
}
function renderMulti(el, key) {
  el.innerHTML = "";
  const seen = new Set();
  for (const lang of homeLangs()) {
    const text = t(lang, key);
    if (seen.has(text)) continue;
    seen.add(text);
    const span = document.createElement("span");
    span.className = "ml"; span.lang = lang; span.textContent = text;
    el.appendChild(span);
  }
}
function applyLanguage() {
  document.documentElement.lang = app.lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(app.lang, el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-multi]").forEach((el) => renderMulti(el, el.dataset.i18nMulti));
  renderChips();
  renderNotice();
  if (app.screen === "talk") renderFacts();
}
function setLanguage(code, { force = false } = {}) {
  if (!code || (code === app.lang && app.langChosen && !force)) return;
  app.lang = code;
  app.langChosen = true;
  store.set("arzi.lang", code);
  if (app.current?.state) app.current.state.language = code;
  applyLanguage();
}
function renderNotice() {
  if (!app.config) return;
  $("foot").textContent = app.config.live ? "" : t(app.lang, "notSetUpNote");
}

// ---------- screens ----------
// Tabs: Speak (home, and the call), My letters (the list and a letter), All calls (its own page).
const TAB_OF = { home: "speak", talk: "speak", history: "letters", letter: "letters" };
function show(name) {
  app.screen = name;
  for (const s of document.querySelectorAll(".screen")) s.hidden = s.id !== `screen-${name}`;
  // Back only when there is a level above: a letter. The call is a focused mode with no tabs.
  const back = name === "letter";
  $("backBtn").hidden = !back;
  $("brand").hidden = back;
  if (back) {
    const inCallNow = app.engine?.live && app.engine.connected;
    const label = inCallNow ? t(app.lang, "backToCall") : location.hash === "#letters" ? t(app.lang, "myLetters") : t(app.lang, "tabSpeak");
    $("backLabel").textContent = label;
    $("backBtn").setAttribute("aria-label", `${t(app.lang, "back")}: ${label}`);
  }
  document.body.classList.toggle("in-call", name === "talk");
  for (const a of document.querySelectorAll(".tab-item")) {
    if (a.dataset.tab === TAB_OF[name]) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (name === "home") renderHome();
  if (name === "talk") { renderChat(); renderUi(); }
  if (name === "letter") renderLetter();
  if (name === "history") renderHistory();
  window.scrollTo({ top: 0 });
}
function renderHome() {
  const c = app.current;
  const unfinished = !!(c?.state && !c.done && (c.state.issue || c.turns?.length));
  $("resumeCard").hidden = !unfinished;
  if (unfinished) {
    const name = c.state.fields?.name?.value;
    $("resumeSummary").textContent = [name, c.letter ? "✓" : ""].filter(Boolean).join(" ");
  }
}

// ---------- call screen ----------
function setOrb(mode) {
  const prev = app.orb;
  app.orb = mode;
  $("orb").dataset.state = mode;
  const words = { listening: "yourTurn", speaking: "speaking", thinking: "thinking", connecting: "connecting", muted: "mute" };
  setStatus(words[mode] ? t(app.lang, words[mode]) : "");
  if (mode === "listening" && prev !== "listening" && prev !== "muted") tone("listen");
  if (app.screen === "letter" && mode !== "idle") setStatus(t(app.lang, words[mode] || ""), $("letterStatus"));
}

function addTurn(role, text, { interim = false, id = null } = {}) {
  if (!text || !app.current) return;
  if (role === "arzi") $("caption").textContent = text;
  if (role === "user" && !interim) $("youSaid").textContent = `${t(app.lang, "you")}: ${text}`;
  const chat = $("chat");
  let li = id ? chat.querySelector(`[data-id="${CSS.escape(id)}"]`) : null;
  if (!li) { li = document.createElement("li"); if (id) li.dataset.id = id; chat.appendChild(li); }
  li.className = role + (interim ? " interim" : "");
  li.textContent = text;
  if (interim) return;
  const turns = (app.current.turns = app.current.turns || []);
  const existing = id ? turns.find((x) => x.id === id) : null;
  if (existing) existing.text = text; else turns.push({ role, text, id });
  save();
}
function renderChat() {
  const chat = $("chat");
  chat.innerHTML = "";
  let lastArzi = "";
  for (const turn of app.current?.turns || []) {
    const li = document.createElement("li");
    li.className = turn.role; li.textContent = turn.text;
    chat.appendChild(li);
    if (turn.role === "arzi") lastArzi = turn.text;
  }
  $("caption").textContent = lastArzi;
}
function renderFacts() {
  const fields = app.current?.state?.fields || {};
  const list = $("facts");
  list.innerHTML = "";
  for (const [key, fv] of Object.entries(fields)) {
    const li = document.createElement("li");
    li.className = fv.status === "pending_confirm" ? "pending" : fv.status;
    li.innerHTML = icon(FIELD_ICONS[key] || "i-info");
    const span = document.createElement("span");
    span.textContent = fv.status === "unknown"
      ? `${label(app.lang, key)}: ${t(app.lang, "unknown")}`
      : fmtValue(key, fv.value);
    span.title = label(app.lang, key);
    li.appendChild(span);
    if (fv.status === "confirmed" || fv.status === "filled") li.insertAdjacentHTML("beforeend", icon("i-check", "tick"));
    list.appendChild(li);
  }
}
// Confirmation is voice only: Arzi reads details back and the person answers aloud.
// The facts list just shows what was heard, with pending ones highlighted.
function renderUi() {
  renderFacts();
}

/** Called by both engines whenever Arzi's understanding changes. */
function onUpdate(update) {
  if (!app.current) return; // the user already left this Arzi
  if (update.state) {
    app.current.state = { ...update.state, turns: undefined };
    if (update.state.language) setLanguage(update.state.language);
  }
  if ("letter" in update) app.current.letter = update.letter;
  if ("translation" in update) app.current.translation = update.translation;
  if (update.ui) app.current.ui = update.ui;
  save();
  if (app.screen === "talk") renderUi();
  if (app.current.letter && (update.ui?.ready || app.screen === "letter")) {
    if (app.screen !== "letter") { tone("done"); show("letter"); } else renderLetter();
  }
}

const hooks = {
  lang: () => app.lang,
  langChosen: () => app.langChosen,
  current: () => app.current,
  phone: () => app.phone,
  say: (key) => t(app.lang, key),
  onUpdate, addTurn, setStatus,
  setMic: setOrb,
  // The call is over (hung up, time limit, or the line dropped): say so on both screens, so
  // nothing still says "your turn" when no one is listening. A call that produced a letter
  // is complete: it goes into My letters and is no longer offered as "unfinished".
  onEnded() {
    stopCallTimer();
    setOrb("idle");
    setStatus(t(app.lang, "ended"));
    setStatus(t(app.lang, "ended"), $("letterStatus"));
    $("hangUpBtn").hidden = true;
    if (app.current?.letter) {
      app.current.done = true;
      save();
      setStatus("✓ " + t(app.lang, "ended"), $("letterStatus"));
      $("letterStatus").classList.add("done");
    }
    // Never leave the person on a dead call screen: go to the letter, or home (where the
    // "unfinished" card lets them carry on later).
    if (app.screen === "talk") {
      if (app.current?.letter) { tone("done"); show("letter"); } else show("home");
    }
  },
};

/** Tell the person (in words and aloud) that the voice assistant cannot start right now. */
function explainUnavailable(key) {
  show("home");
  const note = t(app.lang, key);
  $("foot").textContent = note;
  tone("no");
  speak(spoken(app.lang, key), app.lang);
}

/** Start a call. `stay` keeps the current screen (changing a finished letter by voice keeps
 *  the letter in view, so the person sees each change land). */
async function startConversation({ resume = false, stay = false } = {}) {
  stopSpeaking();
  if (!app.config?.live) { explainUnavailable("notSetUpNote"); return; }
  const digits = cleanPhone($("phoneInput").value || app.phone);
  if (!digits) {
    show("home");
    $("phoneForm").classList.add("invalid");
    $("phoneError").hidden = false;
    $("phoneInput").focus();
    tone("no");
    speak(spoken(app.lang, "phoneInvalid"), app.lang);
    return;
  }
  $("phoneForm").classList.remove("invalid");
  $("phoneError").hidden = true;
  rememberPhone(digits);
  if (!resume || !app.current) app.current = freshCurrent();
  app.current.state.language = app.lang;
  app.current.done = false; // back in a call: not finished until it ends
  $("letterStatus").classList.remove("done");
  save();
  if (!stay) show("talk");
  $("youSaid").textContent = "";
  $("callTime").textContent = "00:00";
  setOrb("connecting");
  await app.engine?.stop?.();
  app.engine = new SarvamEngine(hooks);
  try {
    await app.engine.start({ resume });
    startCallTimer();
    if (app.screen === "letter") renderLetter(); // shows the End call button
  } catch (err) {
    console.warn("voice call failed to start", err);
    const engine = app.engine;
    app.engine = null;
    engine.ended = true; // do not report a call that never started as ended
    await engine.stop().catch(() => {});
    if (err instanceof CallInProgress) explainUnavailable("onCallNow");
    else if (err instanceof BadNumber) explainUnavailable("phoneInvalid");
    else explainUnavailable("couldNotConnect");
  }
}

// The call timer and red dot: always visible while Arzi can hear, so no one wonders.
let callTimer = null;
function startCallTimer() {
  stopCallTimer();
  const started = Date.now();
  $("callTimer").classList.add("live");
  const tick = () => {
    const s = Math.floor((Date.now() - started) / 1000);
    $("callTime").textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  };
  tick();
  callTimer = setInterval(tick, 1000);
}
function stopCallTimer() {
  clearInterval(callTimer);
  callTimer = null;
  $("callTimer").classList.remove("live");
}

/** True while a voice call with the agent is open. */
function inCall() {
  return !!(app.engine && app.engine.connected);
}

// ---------- letter ----------
function letterBlocks(letter, translation) {
  const useTr = app.view === "translation" && translation;
  const paragraphs = useTr ? translation.paragraphs.map((text, i) => ({ id: "t" + i, text })) : letter.paragraphs;
  return {
    to: letter.to_lines.join("\n"), date: letter.date,
    subject: useTr ? translation.subject : letter.subject, salutation: letter.salutation,
    paragraphs, closing: letter.closing.join("\n"),
  };
}
function renderLetter() {
  const letter = app.current?.letter;
  const paper = $("paper");
  $("hangUpBtn").hidden = !inCall(); // only while the call is still on
  if (!letter) { paper.textContent = ""; return; }
  const tr = app.current.translation;
  $("letterTabs").hidden = !tr;
  for (const tab of document.querySelectorAll(".tab")) tab.classList.toggle("active", tab.dataset.view === app.view);
  const b = letterBlocks(letter, tr);
  paper.lang = app.view === "translation" && tr ? tr.language : letter.language;
  paper.innerHTML = "";
  const block = (text, cls = "") => {
    const p = document.createElement("p"); p.className = "block " + cls; p.textContent = text; paper.appendChild(p);
  };
  block(b.to); block(b.date); block(b.subject, "subject"); block(b.salutation);
  b.paragraphs.forEach((para, i) => {
    const p = document.createElement("p");
    p.className = "para" + (app.selected === i ? " selected" : "");
    p.dataset.n = String(i + 1);
    p.textContent = para.text;
    p.tabIndex = 0;
    p.setAttribute("role", "button");
    p.setAttribute("aria-pressed", String(app.selected === i));
    const select = () => {
      tone("tap");
      app.selected = app.selected === i ? null : i;
      app.engine?.selectParagraph?.(app.selected);
      renderLetter();
    };
    p.addEventListener("click", select);
    p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(); } });
    paper.appendChild(p);
  });
  block(b.closing);
  $("submitHint").textContent = letter.where_to_submit || "";
}
function letterPlainText() {
  const letter = app.current?.letter;
  if (!letter) return "";
  const b = letterBlocks(letter, app.current.translation);
  return [b.to, b.date, b.subject, b.salutation, ...b.paragraphs.map((p) => p.text), b.closing].join("\n\n");
}
async function listenToLetter() {
  const btn = $("listenBtn");
  if (btn.classList.contains("playing")) { stopSpeaking(); btn.classList.remove("playing"); return; }
  tone("tap");
  if (inCall()) { app.engine.listen(); return; } // the agent reads it in the user's language
  // After the call: read the letter itself aloud (server voice if the browser has none).
  btn.classList.add("playing");
  await speak(letterPlainText(), $("paper").lang);
  btn.classList.remove("playing");
}

function buildPrintable() {
  const area = $("printArea");
  area.innerHTML = "";
  const div = document.createElement("div");
  div.className = "print-letter";
  div.lang = $("paper").lang;
  const b = letterBlocks(app.current.letter, app.current.translation);
  for (const [text, cls] of [[b.to], [b.date], [b.subject, "subject"], [b.salutation], ...b.paragraphs.map((p) => [p.text]), [b.closing]]) {
    const p = document.createElement("p"); p.className = "block " + (cls || ""); p.textContent = text; div.appendChild(p);
  }
  area.appendChild(div);
  return div;
}
function pdfName() {
  const d = new Date();
  return `arzi-${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}.pdf`;
}
async function downloadPdf() {
  tone("tap");
  await document.fonts.ready;
  await window.html2pdf().set({
    margin: 0, filename: pdfName(), image: { type: "jpeg", quality: 0.95 },
    html2canvas: { scale: 2, useCORS: true },
    jsPDF: { unit: "px", format: [794, 1123], orientation: "portrait" },
    pagebreak: { mode: ["css", "legacy"] },
  }).from(buildPrintable()).save();
  tone("done");
  setStatus(t(app.lang, "saved"), $("letterStatus"));
  $("submitCard").hidden = !app.current.letter.where_to_submit;
}
/** "My letters": the calls filed under a phone number, from the server. */
async function renderHistory() {
  const list = $("historyList");
  list.innerHTML = "";
  const digits = cleanPhone($("lookupInput").value || app.phone);
  const empty = $("historyEmpty");
  empty.hidden = true;
  if (!digits) {
    $("historyEmptyTitle").textContent = t(app.lang, "lookupHint");
    $("historyEmptySub").textContent = "";
    empty.hidden = false;
    return;
  }
  $("historyEmptyTitle").textContent = t(app.lang, "noHistory");
  $("historyEmptySub").textContent = t(app.lang, "emptyLetters");
  rememberPhone(digits);
  let calls = [];
  try {
    const res = await fetch(`/api/users/${encodeURIComponent("+91" + digits)}/calls`);
    if (res.ok) calls = await res.json();
  } catch { /* offline: show nothing */ }
  const withLetters = calls.filter((c) => c.subject);
  $("historyEmpty").hidden = withLetters.length > 0;
  list.className = "rows";
  for (const c of withLetters) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.className = "row";
    btn.innerHTML = `<span class="tile t-lilac" aria-hidden="true">${icon("d-letter", "icon")}</span>`;
    const main = document.createElement("span");
    main.className = "row-main";
    const title = document.createElement("span");
    title.className = "row-title";
    title.textContent = c.subject.replace(/^(Subject|विषय):\s*/, "");
    const sub = document.createElement("span");
    sub.className = "row-sub";
    sub.textContent = [new Date(c.started_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }),
      c.channel === "phone" ? "Phone call" : "Website"].join(" · ");
    main.append(title, sub);
    btn.appendChild(main);
    btn.insertAdjacentHTML("beforeend", '<span class="chev"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></span>');
    btn.addEventListener("click", () => openStoredLetter(c.call_id));
    li.append(btn);
    list.appendChild(li);
  }
}
async function openStoredLetter(callId) {
  tone("tap");
  const res = await fetch(`/api/calls/${encodeURIComponent(callId)}`);
  if (!res.ok) return;
  const call = await res.json();
  if (!call.letter) return;
  app.current = {
    state: { language: app.lang }, letter: { ...call.letter, where_to_submit: call.where_to_submit },
    translation: null, ui: {}, turns: [], done: true,
  };
  app.view = "letter"; app.selected = null;
  setStatus("", $("letterStatus")); // an old letter: no call, so no turn line
  show("letter");
}

// ---------- picture guide ----------
const SCENES = [
  `<div class="pict go pulse">${icon("d-speak")}</div>`,
  `<div class="scene-row"><div class="pict talk">${icon("d-speaker")}</div><div class="pict go">${icon("d-speak")}</div></div>`,
  `<div class="scene-row"><div class="pict go">${icon("d-check")}</div><div class="pict stop">${icon("i-x")}</div></div>`,
  `<div class="scene-row"><div class="pict talk">${icon("d-speaker")}</div><div class="pict go">${icon("d-download")}</div></div>`,
];
const guide = { step: -1, token: 0, lang: "en" };
const GUIDE_NAMES = { en: "English", te: "తెలుగు", hi: "हिन्दी", ta: "தமிழ்", kn: "ಕನ್ನಡ" };
function guideLines() { return GUIDE[guide.lang] || GUIDE.en; }
async function showGuideStep(i) {
  const lines = guideLines();
  guide.step = Math.max(0, Math.min(lines.length - 1, i));
  const token = ++guide.token;
  $("guideScene").innerHTML = SCENES[guide.step];
  $("guideText").textContent = lines[guide.step];
  $("guideText").lang = guide.lang;
  $("guideDots").innerHTML = lines.map((_, n) => `<i class="${n === guide.step ? "on" : ""}"></i>`).join("");
  $("guideNav").hidden = false;
  $("guidePrev").style.visibility = guide.step === 0 ? "hidden" : "visible";
  await speak(lines[guide.step], guide.lang);
  if (token !== guide.token || $("guide").hidden) return;
  if (guide.step < lines.length - 1) setTimeout(() => { if (token === guide.token && !$("guide").hidden) showGuideStep(guide.step + 1); }, 1200);
}
/** First screen of the guide: three big buttons, one per language, each in its own script. */
function showGuideLanguages() {
  guide.step = -1;
  guide.token++;
  $("guideNav").hidden = true;
  $("guideText").textContent = "";
  const scene = $("guideScene");
  scene.innerHTML = `<div class="pict soft">${icon("d-speaker")}</div>`;
  const row = document.createElement("div");
  row.className = "lang-pick";
  for (const lang of homeLangs()) {
    const b = document.createElement("button");
    b.lang = lang;
    b.textContent = GUIDE_NAMES[lang];
    b.addEventListener("click", () => { tone("tap"); guide.lang = lang; showGuideStep(0); });
    row.appendChild(b);
  }
  scene.appendChild(row);
}
function openGuide() {
  tone("tap");
  $("guide").hidden = false;
  // A chosen chip already says the language; otherwise ask with three big buttons.
  if (app.langChosen && GUIDE[app.lang]) { guide.lang = app.lang; showGuideStep(0); } else showGuideLanguages();
}
function closeGuide() { guide.token++; stopSpeaking(); $("guide").hidden = true; }

// ---------- wiring ----------
function wire() {
  $("brand").addEventListener("click", (e) => { e.preventDefault(); goTab("#"); });
  $("backBtn").addEventListener("click", () => {
    stopSpeaking();
    if (app.screen === "letter" && app.engine?.live && app.engine.connected) show("talk");
    else if (location.hash === "#letters") show("history");
    else show("home");
  });
  window.addEventListener("hashchange", route);
  $("startBtn").addEventListener("click", () => { tone("tap"); startConversation(); });
  $("resumeBtn").addEventListener("click", () => { if (app.current?.letter) show("letter"); else startConversation({ resume: true }); });
  $("discardBtn").addEventListener("click", () => { app.current = null; store.del("arzi.current"); renderHome(); });
  $("lookupForm").addEventListener("submit", (e) => { e.preventDefault(); tone("tap"); renderHistory(); });
  $("phoneForm").addEventListener("submit", (e) => { e.preventDefault(); tone("tap"); startConversation(); });
  $("phoneInput").addEventListener("input", () => { $("phoneForm").classList.remove("invalid"); $("phoneError").hidden = true; });
  $("guideBtn").addEventListener("click", openGuide);
  $("guideClose").addEventListener("click", closeGuide);
  $("guideNext").addEventListener("click", () => {
    if (guide.step >= guideLines().length - 1) { closeGuide(); tone("tap"); startConversation(); }
    else showGuideStep(guide.step + 1);
  });
  $("guidePrev").addEventListener("click", () => showGuideStep(guide.step - 1));

  $("micBtn").addEventListener("click", () => app.engine?.micTapped());
  $("endBtn").addEventListener("click", async () => { tone("no"); await app.engine?.stop(); show(app.current?.letter ? "letter" : "home"); });
  for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => { app.view = tab.dataset.view; app.selected = null; renderLetter(); });
  }
  $("listenBtn").addEventListener("click", listenToLetter);
  $("pdfBtn").addEventListener("click", downloadPdf);
  // Changing the letter is a conversation: back to the call (reconnecting with saved progress).
  $("editBtn").addEventListener("click", () => {
    tone("tap");
    // Stay on the letter either way: Arzi asks what to change and the paper updates in place.
    if (inCall()) { app.engine.editByVoice(app.selected); return; }
    startConversation({ resume: true, stay: true });
  });
  // Hang up from the letter screen and stay on the letter (a new letter starts from home).
  $("hangUpBtn").addEventListener("click", async () => {
    tone("no"); await app.engine?.stop(); renderLetter();
  });
}

async function init() {
  wire();
  try { app.config = await (await fetch("/api/config")).json(); } catch {
    app.config = { live: false, tts: false, reason: "offline", languages: [{ code: "en", label: "English" }] };
  }
  enableServerTts(app.config.tts);
  $("phoneInput").value = app.phone;
  $("lookupInput").value = app.phone;
  app.lang = initialLanguage(app.config.languages);
  app.langChosen = true; // a chip is always selected (English until someone picks another)
  applyLanguage();
  route();
}

/** The address picks the tab: "#letters" is My letters, anything else is Speak. */
function route() {
  if (inCall()) return; // the call keeps the screen; tabs are hidden during it
  stopSpeaking();
  show(location.hash === "#letters" ? "history" : "home");
}
function goTab(hash) {
  if (location.hash === hash || (hash === "#" && !location.hash)) route();
  else location.hash = hash;
}
init();

// the header gains a soft shadow once the page scrolls
addEventListener("scroll", () => document.querySelector(".topbar")?.classList.toggle("scrolled", scrollY > 4), { passive: true });
