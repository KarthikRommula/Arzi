// The letter screen: the letter on paper, reading it aloud, and the PDF.
import { t } from "./i18n.js";
import { speak, stopSpeaking, tone } from "./sound.js";
import { $, app, setStatus, inCall } from "./state.js";
import { busy } from "./loader.js";

function letterBlocks(letter) {
  return {
    to: letter.to_lines.join("\n"), date: letter.date,
    subject: letter.subject, salutation: letter.salutation,
    paragraphs: letter.paragraphs, closing: letter.closing.join("\n"),
  };
}
export function renderLetter() {
  const letter = app.current?.letter;
  const paper = $("paper");
  $("hangUpBtn").hidden = !inCall(); // only while the call is still on
  if (!letter) { paper.textContent = ""; return; }
  const b = letterBlocks(letter);
  paper.lang = letter.language;
  paper.innerHTML = "";
  const block = (text, cls = "") => {
    const p = document.createElement("p"); p.className = "block " + cls; p.textContent = text; paper.appendChild(p);
  };
  block(b.to); block(b.date); block(b.subject, "subject"); block(b.salutation);
  // A finished letter is read, not edited: the paragraphs are plain numbered text.
  b.paragraphs.forEach((para, i) => {
    const p = document.createElement("p");
    p.className = "para";
    p.dataset.n = String(i + 1);
    p.textContent = para.text;
    paper.appendChild(p);
  });
  block(b.closing);
  $("submitHint").textContent = letter.where_to_submit || "";
}
function letterPlainText() {
  const letter = app.current?.letter;
  if (!letter) return "";
  const b = letterBlocks(letter);
  return [b.to, b.date, b.subject, b.salutation, ...b.paragraphs.map((p) => p.text), b.closing].join("\n\n");
}
export async function listenToLetter() {
  const btn = $("listenBtn");
  if (btn.getAttribute("aria-busy") === "true" || !app.current?.letter) return;
  if (btn.classList.contains("playing")) { stopSpeaking(); btn.classList.remove("playing"); return; }
  tone("tap");
  if (inCall()) { app.engine.listen(); return; } // the agent reads it in the user's language
  // After the call: read the letter itself aloud. The voice is made first (a second or two):
  // the button shows the ring until it starts, then the playing pulse until it ends.
  let started;
  let heard = false;
  const begun = new Promise((resolve) => { started = () => { heard = true; resolve(); }; });
  const done = speak(letterPlainText(), $("paper").lang, { onStart: started, live: true });
  await busy(btn, () => Promise.race([begun, done]));
  if (!heard) { // the voice could not be made (unless the user has already left the letter)
    if (app.screen === "letter") setStatus(t(app.lang, "loadFailed"), $("letterStatus"));
    return;
  }
  btn.classList.add("playing");
  await done;
  btn.classList.remove("playing");
}

function buildPrintable() {
  const area = $("printArea");
  area.innerHTML = "";
  const div = document.createElement("div");
  div.className = "print-letter";
  div.lang = $("paper").lang;
  const b = letterBlocks(app.current.letter);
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
export async function downloadPdf() {
  const btn = $("pdfBtn");
  if (btn.getAttribute("aria-busy") === "true" || !app.current?.letter) return;
  tone("tap");
  let saved = false;
  await busy(btn, async () => { // making the PDF takes a moment on a phone
    await document.fonts.ready;
    await window.html2pdf().set({
      margin: 0, filename: pdfName(), image: { type: "jpeg", quality: 0.95 },
      html2canvas: { scale: 2, useCORS: true },
      jsPDF: { unit: "px", format: [794, 1123], orientation: "portrait" },
      pagebreak: { mode: ["css", "legacy"] },
    }).from(buildPrintable()).save();
    saved = true;
  }).catch((err) => console.warn("the PDF could not be made:", err));
  if (!saved) { setStatus(t(app.lang, "loadFailed"), $("letterStatus")); return; }
  tone("done");
  setStatus(t(app.lang, "saved"), $("letterStatus"));
  $("submitCard").hidden = !app.current.letter.where_to_submit;
}
