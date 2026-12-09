// Which screen shows, and the address that picks it (/app, /app/letters, /app/history/…).
// Tabs: Speak (home, and the call), My letters (the list and a letter), History (every call, calls.js).
import { t } from "./i18n.js";
import { stopSpeaking } from "./sound.js";
import { $, app, inCall, placeBack } from "./state.js";
import { renderChat, renderUi } from "./talk.js";
import { renderLetter } from "./letter.js";
import { renderHistory, openStoredLetter } from "./my-letters.js";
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
/** Where the app lives. Addresses follow the usual pattern: a plural collection, then an item's
 * opaque id (never a phone number):
 *   /app                              Home
 *   /app/letters                      My letters        /app/letters/c_3f9a1b2c4d5e    one letter
 *   /app/history                      History (callers) /app/history/callers/u_7d2c…  one caller
 *                                                       /app/history/calls/c_3f9a…    one call */
export const APP = "/app";

/** An old address (app.html, #letters, #calls…) as its new path, or null if it is not one. An old
 * link to one caller carried the phone number, which addresses no longer do: it opens History. */
function newPath() {
  const { pathname, hash } = location;
  if (!pathname.endsWith("/app.html") && !hash.startsWith("#letters") && !hash.startsWith("#calls")) return null;
  if (hash === "#letters") return `${APP}/letters`;
  const call = decodeURIComponent(hash).match(/^#calls\/call=(c_[0-9a-f]+)$/);
  if (call) return `${APP}/history/calls/${call[1]}`;
  return hash.startsWith("#calls") ? `${APP}/history` : APP;
}

/** The address picks the screen (see the list above); anything else under /app is Home. */
export function route() {
  if (inCall()) return; // the call keeps the screen; tabs are hidden during it
  const moved = newPath();
  if (moved) history.replaceState(null, "", moved + location.search);
  stopSpeaking();
  const path = location.pathname.replace(/\/+$/, "");
  if (path === `${APP}/history` || path.startsWith(`${APP}/history/`)) {
    show("calls");
    showCalls(path.slice(`${APP}/history`.length));
    return;
  }
  const letter = path.match(/^\/app\/letters\/(c_[0-9a-f]+)$/);
  if (letter) { openStoredLetter(letter[1]); return; }
  show(path === `${APP}/letters` ? "history" : "home");
}

/** Go to an app address without reloading the page. */
export function goTab(path) {
  if (location.pathname !== path) history.pushState(null, "", path);
  route();
}
