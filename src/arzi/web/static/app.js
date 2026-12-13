// Arzi web app: the entry point. It wires the buttons and starts the app; each screen lives in
// its own module:
//   state.js       shared state and helpers        language.js   language chips and labels
//   screens.js     which screen shows, the address  talk.js       the voice call (sarvam.js)
//   letter.js      the letter, reading it, the PDF  my-letters.js letters filed under a phone
//   guide.js       the picture guide               calls.js      History (every call)
// The conversation itself is a voice call with the Arzi agent hosted on Sarvam (sarvam.js),
// filed under the phone number typed on the home screen; transcript.js keeps the caller's
// re-sent, growing turn to one line in the transcript.
import { stopSpeaking, tone, enableServerTts } from "./sound.js";
import { $, app, store, inCall } from "./state.js";
import { initialLanguage, applyLanguage } from "./language.js";
import { APP, show, route, goTab } from "./screens.js";
import { startConversation } from "./talk.js";
import { renderLetter, listenToLetter, downloadPdf } from "./letter.js";
import { renderHistory } from "./my-letters.js";
import { wireGuide } from "./guide.js";
import { initCards } from "./cards.js";
import { busy } from "./loader.js";

function wire() {
  // The wordmark goes to the landing page, except during a call (leaving would cut it off).
  $("brand").addEventListener("click", (e) => { if (inCall()) e.preventDefault(); });
  // Links to app addresses (the tabs, History's rows) switch screens in place; a modified click
  // (new tab, new window) is left to the browser.
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.('a[href="/app"], a[href^="/app/"]');
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    goTab(a.getAttribute("href"));
  });
  $("backBtn").addEventListener("click", () => {
    // inside History the button walks back up its own levels (calls.js sets where to)
    if (app.screen === "calls") { goTab($("backBtn").dataset.href || `${APP}/history`); return; }
    stopSpeaking();
    if (app.screen === "letter" && app.engine?.live && app.engine.connected) show("talk");
    else if (app.screen === "letter") goTab(`${APP}/letters`); // a letter belongs in My letters
    else show("home");
  });
  window.addEventListener("popstate", route); // the browser's back and forward buttons
  $("startBtn").addEventListener("click", () => { tone("tap"); startConversation(); });
  $("lookupForm").addEventListener("submit", (e) => { e.preventDefault(); tone("tap"); renderHistory(); });
  $("phoneForm").addEventListener("submit", (e) => { e.preventDefault(); tone("tap"); startConversation(); });
  $("phoneInput").addEventListener("input", () => { $("phoneForm").classList.remove("invalid"); $("phoneError").hidden = true; });
  wireGuide();
  // The conversation shows under the details only when switched on (remembered on this phone).
  const transcript = $("transcriptToggle");
  const showTranscript = (on) => {
    transcript.setAttribute("aria-checked", String(on));
    $("chat").hidden = !on;
    store.set("arzi.transcript", on);
    if (on) $("chat").scrollTop = $("chat").scrollHeight;
  };
  showTranscript(store.get("arzi.transcript", false) === true);
  transcript.addEventListener("click", () => showTranscript(transcript.getAttribute("aria-checked") !== "true"));
  initCards();

  $("micBtn").addEventListener("click", () => app.engine?.micTapped());
  $("endBtn").addEventListener("click", () => busy($("endBtn"), async () => { tone("no"); await app.engine?.stop(); show(app.current?.letter ? "letter" : "home"); }));
  $("listenBtn").addEventListener("click", listenToLetter);
  $("pdfBtn").addEventListener("click", downloadPdf);
  // Hang up from the letter screen and stay on the letter (a new letter starts from home).
  $("hangUpBtn").addEventListener("click", () => busy($("hangUpBtn"), async () => {
    tone("no"); await app.engine?.stop(); renderLetter();
  }));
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
  $("boot").remove();
  route();
}
init();

// the header gains a soft shadow once the page scrolls
addEventListener("scroll", () => document.querySelector(".topbar")?.classList.toggle("scrolled", scrollY > 4), { passive: true });
