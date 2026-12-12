// A letter opened from its SMS link (/UP-111; /c_… for a letter without a complaint): read it,
// see where the complaint stands, and save it as a PDF or print it.
import { busy } from "./loader.js";

const $ = (id) => document.getElementById(id);
const ref = decodeURIComponent(location.pathname.replace(/^\/+|\/+$/g, ""));
const CHIP = { "Review": "review", "In progress": "progress", "Done": "done", "Not valid": "invalid" };
let letter = null;

function blocks(l) {
  return [
    [l.to_lines.join("\n")], [l.date], [l.subject, "subject"], [l.salutation],
    ...l.paragraphs.map((p) => [p.text, "para"]), [l.closing.join("\n")],
  ];
}
function fill(target, l, paraClass) {
  target.lang = l.language || "en";
  target.replaceChildren(...blocks(l).filter(([text]) => text).map(([text, cls]) => {
    const p = document.createElement("p");
    p.className = cls === "para" ? paraClass : `block ${cls || ""}`.trim();
    p.textContent = text;
    return p;
  }));
}
function printable() {
  const div = document.createElement("div");
  div.className = "print-letter";
  fill(div, letter, "block");
  $("printArea").replaceChildren(div);
  return div;
}
function say(text, error = false) {
  $("note").textContent = text;
  $("note").classList.toggle("error", error);
}

async function downloadPdf() {
  const btn = $("pdfBtn");
  if (btn.getAttribute("aria-busy") === "true" || !letter) return;
  let saved = false;
  await busy(btn, async () => {
    if (!window.html2pdf) throw new Error("the PDF maker has not loaded");
    await document.fonts.ready;
    await window.html2pdf().set({
      margin: 0, filename: `arzi-${ref.toLowerCase()}.pdf`, image: { type: "jpeg", quality: 0.95 },
      html2canvas: { scale: 2 }, jsPDF: { unit: "px", format: [794, 1123], orientation: "portrait" },
      pagebreak: { mode: ["css", "legacy"] },
    }).from(printable()).save();
    saved = true;
  }).catch((err) => console.warn("the PDF could not be made:", err));
  say(saved ? "Saved to your downloads." : "The PDF could not be made. Use Print and choose Save as PDF.", !saved);
}
function printLetter() {
  if (!letter) return;
  printable();
  window.print();
}

async function open() {
  let data = null;
  try {
    const res = await fetch(`/api/letters/${encodeURIComponent(ref)}`);
    if (res.ok) data = await res.json();
  } catch (err) {
    console.warn("the letter could not be loaded:", err);
  }
  $("loading").hidden = true;
  if (!data?.letter) { $("missing").hidden = false; return; }
  letter = data.letter;
  fill($("paper"), letter, "para");
  const c = data.complaint;
  if (c) {
    $("complaintId").textContent = `Complaint ${c.id}`;
    $("statusChip").textContent = c.status;
    $("statusChip").className = `chip ${CHIP[c.status] || "review"}`;
    $("statusSays").textContent = `Your complaint ${c.says}.`;
    $("statusCard").hidden = false;
    document.title = `Complaint ${c.id} · Arzi`;
  }
  $("content").hidden = false;
}

$("pdfBtn").addEventListener("click", downloadPdf);
$("printBtn").addEventListener("click", printLetter);
open();
