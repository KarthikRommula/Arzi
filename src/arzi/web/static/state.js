// The app's shared state and small helpers every screen uses. Imports nothing, so any module
// can use it while the others are still loading.

export const $ = (id) => document.getElementById(id);
export const store = {
  get(key, fallback) {
    try { const v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch { return fallback; }
  },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* full or blocked */ } },
  del(key) { try { localStorage.removeItem(key); } catch { /* ignore */ } },
};

// The last phone number is remembered between visits, but a reload (normal or hard: a page cannot
// tell them apart) forgets it, so a reload leaves both phone fields empty.
const reloaded = performance.getEntriesByType?.("navigation")?.[0]?.type === "reload";
if (reloaded) store.del("arzi.phone");

export const app = {
  lang: "en", // set in init() from the last choice (chip or call) or the browser language
  langChosen: false, // true once a chip or a call has chosen the language
  config: null,
  current: store.get("arzi.current", null), // { state, letter, ui, turns[] }
  phone: store.get("arzi.phone", ""),
  engine: null,
  screen: "home",
  orb: "idle",
};

export const icon = (id, cls = "") => `<svg class="${cls}"><use href="#${id}"/></svg>`;
export function save() { if (app.current) store.set("arzi.current", app.current); }
export function freshCurrent() {
  return { state: { language: app.lang }, letter: null, ui: {}, turns: [] };
}
export function setStatus(text, el = $("status")) { el.textContent = text || ""; }

/** A 10-digit Indian mobile number from what was typed (+91, a leading 0 and spaces allowed). */
export function cleanPhone(text) {
  let d = String(text || "").replace(/\D/g, "");
  if (d.length === 12 && d.startsWith("91")) d = d.slice(2);
  else if (d.length === 11 && d.startsWith("0")) d = d.slice(1);
  return /^[6-9]\d{9}$/.test(d) ? d : null;
}
export function rememberPhone(digits) {
  app.phone = digits;
  store.set("arzi.phone", digits);
  $("phoneInput").value = digits;
  $("lookupInput").value = digits;
}

/** Put the back button at the top left of a screen's card bar (one button, moved to where it is shown). */
export function placeBack(screen) {
  const bar = document.querySelector(`#screen-${screen} .card-bar`);
  const back = $("backBtn");
  if (bar && bar.firstElementChild !== back) bar.prepend(back);
}

/** True while a voice call with the agent is open. */
export function inCall() {
  return !!(app.engine && app.engine.connected);
}
