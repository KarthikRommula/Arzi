// Which screen shows, and the address bar that picks it.
// Tabs: Speak (home, and the call), My letters (the list and a letter), History (every call, calls.js).
import { t } from "./i18n.js";
import { stopSpeaking } from "./sound.js";
import { $, app, inCall, placeBack } from "./state.js";
import { renderChat, renderUi } from "./talk.js";
import { renderLetter } from "./letter.js";
import { renderHistory } from "./my-letters.js";
import { showCalls } from "./calls.js";
import { closeCards, fitCards } from "./cards.js";

const TAB_OF = { home: "speak", talk: "speak", history: "letters", letter: "letters", calls: "calls" };
export function show(name) {
  const sameScreen = app.screen === name; // e.g. History's levels: every caller -> one caller -> one call
  app.screen = name;
  for (const s of document.querySelectorAll(".screen")) s.hidden = s.id !== `screen-${name}`;
  document.querySelector(".app-band")?.setAttribute("data-screen", name); // each screen's own panel colour and art
  // Back only when there is a level above: a letter (History's levels set their own in calls.js).
  // It sits at the top left of the screen's card; the wordmark stays in the header.
  const back = name === "letter";
  $("backBtn").hidden = !back;
  if (back) {
    placeBack(name);
    const inCallNow = app.engine?.live && app.engine.connected;
    // a letter belongs in My letters: back goes there (or back to the call while it is on)
    const label = inCallNow ? t(app.lang, "backToCall") : t(app.lang, "myLetters");
    $("backLabel").textContent = label;
    $("backBtn").setAttribute("aria-label", `${t(app.lang, "back")}: ${label}`);
  }
  document.body.classList.toggle("in-call", name === "talk");
  document.body.classList.toggle("full", name === "talk" || name === "letter"); // full-screen screens
  for (const a of document.querySelectorAll(".tab-item")) {
    if (a.dataset.tab === TAB_OF[name]) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (name === "talk") { renderChat(); renderUi(); }
  if (name === "letter") renderLetter();
  if (name === "history") renderHistory();
  window.scrollTo({ top: 0 });
  // Full screen stays while moving within one screen (History's levels) and closes on leaving
  // it, so a card left full screen does not follow to another screen. Each new level starts at
  // the top of the card.
  if (!sameScreen) closeCards();
  const body = document.querySelector(`#screen-${name} .card-body`);
  if (body) body.scrollTop = 0;
  requestAnimationFrame(fitCards);
}
/** The address picks the tab: "#letters" is My letters, "#calls…" is History, anything else is Speak. */
export function route() {
  if (inCall()) return; // the call keeps the screen; tabs are hidden during it
  // an old "app.html#" link: drop the empty "#" from the address
  if (location.href.endsWith("#")) history.replaceState(null, "", location.pathname + location.search);
  stopSpeaking();
  if (location.hash.startsWith("#calls")) { show("calls"); showCalls(location.hash.slice(6)); return; }
  show(location.hash === "#letters" ? "history" : "home");
}
/** Go to a tab; "" is Home, whose address is plain app.html (no "#"). */
export function goTab(hash) {
  if (location.hash === hash) { route(); return; }
  if (hash) { location.hash = hash; return; } // hashchange routes
  history.pushState(null, "", location.pathname + location.search); // no hashchange, so route here
  route();
}
