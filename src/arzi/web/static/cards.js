// The content cards (a letter, My letters, History): a fixed panel that fits the window below
// its title, so the page itself does not grow long; the card's body scrolls inside it. The
// button at the top right opens the card full screen (Esc or the same button closes it).
import { t } from "./i18n.js";
import { app } from "./state.js";

const MIN_HEIGHT = 320; // never squeeze a card smaller than this: the page scrolls instead

/** Size the card of the screen on show so it ends just above the window's bottom edge.
 *  The space kept below it is main's own bottom padding (which already clears the phone's tab
 *  bar), so the card and that padding together fill the window exactly: no page scroll. */
export function fitCards() {
  const main = document.querySelector("main");
  const gap = main ? parseFloat(getComputedStyle(main).paddingBottom) || 0 : 0;
  for (const card of document.querySelectorAll(".screen:not([hidden]) .screen-card")) {
    if (card.classList.contains("expanded")) continue;
    const top = card.getBoundingClientRect().top + window.scrollY;
    card.style.setProperty("--card-max", `${Math.max(MIN_HEIGHT, Math.floor(innerHeight - top - gap))}px`);
  }
}

function label(btn, open) {
  const key = open ? "exitFullScreen" : "fullScreen";
  btn.setAttribute("aria-label", t(app.lang, key));
  btn.title = t(app.lang, key);
  btn.setAttribute("aria-pressed", String(open));
  btn.querySelector("use")?.setAttribute("href", open ? "#i-collapse" : "#i-expand");
}

/** Open or close a card full screen. */
function setExpanded(card, open) {
  card.classList.toggle("expanded", open);
  document.body.classList.toggle("card-open", open);
  const btn = card.querySelector(".expand-btn");
  if (btn) label(btn, open);
  if (!open) fitCards();
}

/** Close any card left full screen (leaving a screen, or Esc). */
export function closeCards() {
  for (const card of document.querySelectorAll(".screen-card.expanded")) setExpanded(card, false);
}

/** The buttons' words in the current language. */
export function labelCards() {
  for (const card of document.querySelectorAll(".screen-card")) {
    const btn = card.querySelector(".expand-btn");
    if (btn) label(btn, card.classList.contains("expanded"));
  }
}

export function initCards() {
  for (const card of document.querySelectorAll(".screen-card")) {
    card.querySelector(".expand-btn")?.addEventListener("click", () => {
      setExpanded(card, !card.classList.contains("expanded"));
    });
  }
  addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.querySelector(".expanded")) {
      const btn = document.querySelector(".expanded .expand-btn");
      closeCards();
      btn?.focus();
    }
  });
  addEventListener("resize", fitCards, { passive: true });
  // a title that wraps, or a status line that appears, moves the card: fit it again
  const ro = new ResizeObserver(() => fitCards());
  for (const head of document.querySelectorAll(".screen > .page-head")) ro.observe(head);
  labelCards();
}
