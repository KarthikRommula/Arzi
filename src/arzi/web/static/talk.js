// The call screen: starting a call with the Arzi agent on Sarvam (sarvam.js), the orb, the
// running transcript, the facts heard so far, and the call timer.
import { t, label, spoken } from "./i18n.js";
import { SarvamEngine, CallInProgress, BadNumber } from "./sarvam.js";
import { speak, stopSpeaking, tone } from "./sound.js";
import { $, app, store, icon, save, freshCurrent, setStatus, cleanPhone, rememberPhone } from "./state.js";
import { setLanguage } from "./language.js";
import { show } from "./screens.js";
import { renderLetter } from "./letter.js";

const FIELD_ICONS = {
  name: "i-person", employer: "i-building", against: "i-building", pension_office: "i-building",
  employee_id: "i-id",
  amount: "i-rupee", monthly_salary: "i-rupee", agreed_salary: "i-rupee", paid_salary: "i-rupee",
  period: "i-calendar", since: "i-calendar", location: "i-pin", phone: "i-phone",
  scheme: "i-building", problem: "i-info",
};
const MONEY = new Set(["amount", "monthly_salary", "agreed_salary", "paid_salary"]);
function fmtValue(key, value) {
  if (MONEY.has(key) && typeof value === "number") return "₹" + value.toLocaleString("en-IN");
  if (key === "period" || key === "complaints_made") return `${value} ${label(app.lang, key)}`;
  return String(value);
}

function setOrb(mode) {
  const prev = app.orb;
  app.orb = mode;
  $("orb").dataset.state = mode;
  const words = { listening: "yourTurn", speaking: "speaking", thinking: "thinking", connecting: "connecting", muted: "mute" };
  setStatus(words[mode] ? t(app.lang, words[mode]) : "");
  if (mode === "listening" && prev !== "listening" && prev !== "muted") tone("listen");
  if (app.screen === "letter" && mode !== "idle") setStatus(t(app.lang, words[mode] || ""), $("letterStatus"));
}

/** What was said, without the speech engine's markers ("<um>", "<interruption>"). */
function spokenText(text) {
  return String(text || "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").replace(/\s+([,.?!])/g, "$1").replace(/([,.]\s*)(?=[,.])/g, "").replace(/^[\s,.;]+/, "").trim();
}

/** What sits under the orb: a long line (the read-back, the letter-ready line) shows only its
 *  last sentence, the question the caller answers; the whole line is in the details and the
 *  transcript. Sentence ends: . ? ! and the Devanagari danda. */
function captionOf(text) {
  if (text.length <= 120) return text;
  const sentences = text.split(/(?<=[.?!\u0964])\s+/).filter(Boolean);
  return sentences[sentences.length - 1] || text;
}

function addTurn(role, raw, { interim = false, id = null } = {}) {
  const text = spokenText(raw);
  if (!text || !app.current) return;
  if (role === "arzi") $("caption").textContent = captionOf(text);
  if (role === "user" && !interim) {
    $("youSaid").textContent = `${t(app.lang, "you")}: ${text}`;
    $("caption").textContent = ""; // the question is answered; Arzi is thinking about the reply
  }
  const chat = $("chat");
  let li = id ? chat.querySelector(`[data-id="${CSS.escape(id)}"]`) : null;
  if (!li) { li = document.createElement("li"); if (id) li.dataset.id = id; chat.appendChild(li); }
  li.className = role + (interim ? " interim" : "");
  li.textContent = text;
  if (!chat.hidden) chat.scrollTop = chat.scrollHeight; // follow the latest line
  if (interim) return;
  const turns = (app.current.turns = app.current.turns || []);
  const existing = id ? turns.find((x) => x.id === id) : null;
  if (existing) existing.text = text; else turns.push({ role, text, id });
  save();
}
export function renderChat() {
  const chat = $("chat");
  chat.innerHTML = "";
  let lastArzi = "";
  for (const turn of app.current?.turns || []) {
    const li = document.createElement("li");
    li.className = turn.role; li.textContent = spokenText(turn.text);
    chat.appendChild(li);
    if (turn.role === "arzi") lastArzi = spokenText(turn.text);
  }
  $("caption").textContent = captionOf(lastArzi);
  chat.scrollTop = chat.scrollHeight; // open at the latest line
}
// Details shown so far in this call: a new one slides in once, then just updates in place.
let seenFacts = new Set();
let factsOf = null;
export function renderFacts() {
  if (factsOf !== app.current) { seenFacts = new Set(); factsOf = app.current; }
  const fields = app.current?.state?.fields || {};
  const list = $("facts");
  list.innerHTML = "";
  let shown = 0;
  for (const [key, fv] of Object.entries(fields)) {
    if (key === "phone") continue; // it came with the call and is never said aloud
    shown += 1;
    const li = document.createElement("li");
    li.className = (fv.status === "pending_confirm" ? "pending" : fv.status) + (seenFacts.has(key) ? "" : " new");
    seenFacts.add(key);
    li.innerHTML = icon(FIELD_ICONS[key] || "i-info");
    const text = document.createElement("span");
    text.className = "fact-text";
    const name = document.createElement("span");
    name.className = "fact-label";
    name.textContent = label(app.lang, key);
    const value = document.createElement("span");
    value.className = "fact-value";
    value.textContent = fv.status === "unknown" ? "—" : fmtValue(key, fv.value); // the chip says Skipped
    text.append(name, value);
    const chip = document.createElement("span");
    chip.className = "fact-chip";
    // from the company (its helpline, its employee list) is not the caller's yes: say where it came from
    const chipKey = { pending_confirm: "stHeard", unknown: "stSkipped", on_record: "stOnRecord" }[fv.status] || "stConfirmed";
    chip.textContent = t(app.lang, chipKey);
    li.append(text, chip);
    list.appendChild(li);
  }
  $("heardEmpty").hidden = shown > 0;
}
// Confirmation is voice only: Arzi reads details back and the person answers aloud.
// The facts list just shows what was heard, with pending ones highlighted.
export function renderUi() {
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
  // nothing still says "your turn" when no one is listening. An ended call cannot be continued:
  // a call that produced a letter goes into My letters; one that did not is let go.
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
    } else {
      app.current = null;
      store.del("arzi.current");
    }
    // Never leave the person on a dead call screen: go to the letter, or home.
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

/** Start a new call. */
export async function startConversation() {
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
  app.current = freshCurrent();
  app.current.state.language = app.lang;
  app.current.done = false; // back in a call: not finished until it ends
  $("letterStatus").classList.remove("done");
  save();
  show("talk");
  $("youSaid").textContent = "";
  $("callTime").textContent = "00:00";
  setOrb("connecting");
  await app.engine?.stop?.();
  app.engine = new SarvamEngine(hooks);
  try {
    await app.engine.start();
    startCallTimer();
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
