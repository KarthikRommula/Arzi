// Language chips on the home screen set the screen's language (and the guide's). The call
// still asks the preferred language every time; a chosen chip only decides how Arzi greets.
// Until someone picks a chip (or a call picks for them), home labels show in three scripts.
// English is the default; the last chip (or call) choice is remembered on this phone.
import { t } from "./i18n.js";
import { speak, tone } from "./sound.js";
import { $, app, store } from "./state.js";
import { renderFacts } from "./talk.js";
import { labelCards } from "./cards.js";

export function initialLanguage(languages) {
  const saved = store.get("arzi.lang", null);
  return saved && languages.some((l) => l.code === saved) ? saved : "en";
}
const HOME_LANGS = ["te", "hi", "en"];
export function homeLangs() {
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
export function applyLanguage() {
  document.documentElement.lang = app.lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(app.lang, el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-multi]").forEach((el) => renderMulti(el, el.dataset.i18nMulti));
  renderChips();
  renderNotice();
  labelCards();
  if (app.screen === "talk") renderFacts();
}
export function setLanguage(code, { force = false } = {}) {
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
