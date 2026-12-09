// The picture guide ("How to use"): four scenes, read aloud in the chosen language.
import { GUIDE } from "./i18n.js";
import { speak, stopSpeaking, tone } from "./sound.js";
import { $, app, icon } from "./state.js";
import { homeLangs } from "./language.js";
import { startConversation } from "./talk.js";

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
  const voice = $("guideVoice");
  voice.hidden = false; // until the voice starts (it shows only if that takes over half a second)
  await speak(lines[guide.step], guide.lang, { onStart: () => { if (token === guide.token) voice.hidden = true; } });
  if (token === guide.token) voice.hidden = true;
  if (token !== guide.token || $("guide").hidden) return;
  if (guide.step < lines.length - 1) setTimeout(() => { if (token === guide.token && !$("guide").hidden) showGuideStep(guide.step + 1); }, 1200);
}
/** First screen of the guide: three big buttons, one per language, each in its own script. */
function showGuideLanguages() {
  guide.step = -1;
  guide.token++;
  $("guideVoice").hidden = true;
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
function closeGuide() { guide.token++; stopSpeaking(); $("guide").hidden = true; $("guideVoice").hidden = true; }

/** The guide's buttons; the last step's Next starts a call. */
export function wireGuide() {
  $("guideBtn").addEventListener("click", openGuide);
  $("guideClose").addEventListener("click", closeGuide);
  $("guideNext").addEventListener("click", () => {
    if (guide.step >= guideLines().length - 1) { closeGuide(); tone("tap"); startConversation(); }
    else showGuideStep(guide.step + 1);
  });
  $("guidePrev").addEventListener("click", () => showGuideStep(guide.step - 1));
}
