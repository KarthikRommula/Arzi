// History, a screen of the app: every caller -> one caller's calls -> one call (metrics, letter,
// transcript). Addresses: /app/history  |  /app/history/callers/u_7d2c9e41a0b3  |
// /app/history/calls/c_3f9a1b2c4d5e. A caller is named by an opaque id, never the phone number.
// screens.js shows the screen and calls showCalls() with the part after /app/history.
import { $, placeBack } from "./state.js";
import { busy, loadError, loadingBlock } from "./loader.js";

const view = () => $("callsView");

const OUTCOME = { letter_created: "Complaint made", details_collected: "Details only", dropped: "Dropped" };
// Where a call came from, in the usual terms: the website, the phone line (telephony), or the
// Sarvam console's test agent. The address filter uses the same words: ?channel=telephony.
const CHANNEL = { web: "Web", phone: "Telephony", test: "Test" };
const FILTER = { web: "web", telephony: "phone", test: "test" }; // ?channel= value -> stored channel
const channelTag = (c) => el("span", { class: "tag channel" }, CHANNEL[c.channel] || "Unknown");
const LANGUAGE = { en: "English", hi: "Hindi", te: "Telugu", ta: "Tamil", kn: "Kannada" };
const ISSUE = {
  unpaid_wages: "Unpaid wages", fired_without_notice: "Fired without notice",
  pf_esi_not_deposited: "PF / ESI not deposited", injury_at_work: "Injury at work",
  underpaid: "Underpaid / no overtime", pension_delay: "Pension delay", other: "Other (work)",
  // kinds Arzi no longer takes, so older calls in History still show a name
  electricity: "Electricity", gov_benefit: "Government scheme", public_service: "Public service",
};

const el = (tag, attrs = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null) node.append(c instanceof Node ? c : String(c));
  return node;
};
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// the speech engine marks pauses and interruptions ("<um>", "<interruption>"): show only the words
const spoken = (text) => String(text || "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").replace(/\s+([,.?!])/g, "$1").replace(/([,.]\s*)(?=[,.])/g, "").replace(/^[\s,.;]+/, "").trim();
const when = (iso) => (iso ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "");
const length = (s) => (s == null ? "" : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`);
const loads = { n: 0 };
/** The answer, or never, when the user has moved to another page while it was on its way. */
async function getJson(url) {
  const mine = loads.n;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status}`);
  const data = await res.json();
  return mine === loads.n ? data : new Promise(() => {});
}
// History's addresses
const HISTORY = "/app/history";
const callerPath = (callerId) => `${HISTORY}/callers/${encodeURIComponent(callerId)}`;
const callPath = (callId) => `${HISTORY}/calls/${encodeURIComponent(callId)}`;
const CHEVRON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>';
/** One tappable row: the same component as "My letters" in the app. */
function row(href, title, sub, end) {
  const a = el("a", { class: "row", href },
    el("span", { class: "row-main" }, el("span", { class: "row-title" }, title), sub ? el("span", { class: "row-sub" }, sub) : null),
    end != null ? el("span", { class: "row-end" }, end) : null);
  a.insertAdjacentHTML("beforeend", `<span class="chev">${CHEVRON}</span>`);
  return el("li", {}, a);
}
const outcomeTag = (c) => c.in_progress
  ? el("span", { class: "tag live" }, "In progress")
  : el("span", { class: `tag ${c.outcome || "dropped"}` }, OUTCOME[c.outcome] || "Dropped");
function stat(label, value) {
  return el("div", { class: "stat" }, el("dt", {}, label), el("dd", {}, value));
}
// The app's back button names where it goes ("‹ History"), at the top left of the History card;
// the top level has none.
function setBack(href, label) {
  const back = $("backBtn");
  back.hidden = !href;
  back.dataset.href = href || "";
  if (href) {
    placeBack("calls");
    $("backLabel").textContent = label;
    back.setAttribute("aria-label", `Back to ${label}`);
  }
}

async function showUsers() {
  setBack(null);
  $("callsTitle").textContent = "History";
  $("callsSub").textContent = "Every caller, newest first";
  const users = await getJson("/api/users");
  const calls = users.reduce((n, u) => n + u.calls, 0);
  const stats = el("dl", { class: "stats two" },
    stat("Callers", String(users.length)), stat("Calls", String(calls)));
  if (!users.length) { view().replaceChildren(stats, el("p", { class: "empty" }, "No calls yet.")); return; }
  view().replaceChildren(stats, el("ul", { class: "rows ledger" }, users.map((u) =>
    row(callerPath(u.caller_id), u.phone,
      `${plural(u.calls, "call")} · last ${when(u.last_call_at)}`))));
}

/** The channel filter above a caller's calls: All, Web, Telephony, Test, each with its count. It
 * is a row of links (?channel=…), so a filtered list has its own address. */
function channelFilter(callerId, calls, chosen) {
  const count = (stored) => calls.filter((c) => !stored || c.channel === stored).length;
  const option = (value, label) => {
    const href = callerPath(callerId) + (value ? `?channel=${value}` : "");
    const a = el("a", { class: "seg-item", href }, label, el("span", { class: "seg-count" }, String(count(FILTER[value]))));
    if (value === chosen) a.setAttribute("aria-current", "true");
    return a;
  };
  return el("nav", { class: "seg-filter", "aria-label": "Filter by channel" },
    option("", "All"), option("web", "Web"), option("telephony", "Telephony"), option("test", "Test"));
}

async function showUser(callerId) {
  setBack(HISTORY, "History");
  const { phone, calls: all } = await getJson(`/api/callers/${encodeURIComponent(callerId)}/calls`);
  const asked = new URLSearchParams(location.search).get("channel") || "";
  const chosen = asked in FILTER ? asked : "";
  const calls = chosen ? all.filter((c) => c.channel === FILTER[chosen]) : all;
  const filter = channelFilter(callerId, all, chosen);
  $("callsTitle").textContent = phone;
  $("callsSub").textContent = plural(calls.length, "call");
  if (!calls.length) {
    const none = chosen ? `No ${CHANNEL[FILTER[chosen]].toLowerCase()} calls.` : "No calls yet.";
    view().replaceChildren(filter, el("p", { class: "empty" }, none));
    return;
  }
  view().replaceChildren(filter, el("ul", { class: "rows ledger" }, calls.map((c) => {
    const sub = [channelTag(c), " ", [length(c.seconds), ISSUE[c.issue]].filter(Boolean).join(" · ")];
    return row(callPath(c.call_id), when(c.started_at), sub, outcomeTag(c));
  })));
}

function letterNode(letter) {
  const paper = el("article", { class: "paper", lang: letter.language });
  const block = (text, cls = "") => paper.append(el("p", { class: `block ${cls}` }, text));
  block(letter.to_lines.join("\n")); block(letter.date); block(letter.subject, "subject");
  block(letter.salutation);
  for (const p of letter.paragraphs) paper.append(el("p", { class: "para" }, p.text));
  block(letter.closing.join("\n"));
  return paper;
}
function printable(paper) {
  const copy = paper.cloneNode(true);
  copy.className = "print-letter";
  for (const p of copy.querySelectorAll(".para")) p.className = "block";
  $("printArea").replaceChildren(copy);
  return copy;
}
function printLetter(paper) {
  printable(paper);
  document.body.classList.add("printing-letter");
  addEventListener("afterprint", () => document.body.classList.remove("printing-letter"), { once: true });
  window.print();
}
async function savePdf(paper, callId) {
  const copy = printable(paper);
  await document.fonts.ready;
  await window.html2pdf().set({
    margin: 0, filename: `arzi-${callId}.pdf`, image: { type: "jpeg", quality: 0.95 },
    html2canvas: { scale: 2 }, jsPDF: { unit: "px", format: [794, 1123], orientation: "portrait" },
  }).from(copy).save();
}

async function showCall(callId) {
  const c = await getJson(`/api/calls/${encodeURIComponent(callId)}`);
  setBack(c.caller_id ? callerPath(c.caller_id) : HISTORY, c.caller_id ? c.phone : "History");
  $("callsTitle").textContent = when(c.started_at);
  $("callsSub").textContent = `${CHANNEL[c.channel] || "Unknown"} call · ${c.phone}`;
  const metrics = el("dl", { class: "stats five" },
    stat("Length", length(c.seconds) || "–"),
    stat("Outcome", c.ended_at ? OUTCOME[c.outcome] || "Dropped" : "In progress"),
    stat("Issue", ISSUE[c.issue] || "–"),
    stat("Language", LANGUAGE[c.language] || c.language || "–"),
    stat("Ended", c.ended_at ? when(c.ended_at) : "–"),
  );
  const idNote = el("p", { class: "note" }, `Call ${c.call_id}`);
  const transcript = c.transcript?.length
    ? el("ol", { class: "transcript" }, c.transcript.map((t) => el("li", { class: t.role }, spoken(t.text), t.text_en && t.text_en.trim() !== (t.text || "").trim() ? el("span", { class: "en", lang: "en" }, spoken(t.text_en)) : null)))
    : el("p", { class: "empty" }, c.ended_at ? "No transcript." : "The transcript appears when the call ends.");
  let letterPart = el("p", { class: "empty" }, "No complaint in this call.");
  if (c.letter) {
    const paper = letterNode(c.letter);
    letterPart = el("div", {},
      c.where_to_submit ? el("p", { class: "note" }, c.where_to_submit) : null,
      paper,
      el("div", { class: "letter-tools" },
        el("button", { class: "pill", onclick: () => printLetter(paper) }, "Print"),
        el("button", { class: "pill", onclick: (e) => {
          const failed = e.currentTarget.parentElement.querySelector("[role=alert]");
          failed.textContent = "";
          busy(e.currentTarget, () => savePdf(paper, c.call_id)).catch((err) => { console.warn(err); failed.textContent = "Could not make the PDF. Try again."; });
        } }, "Save PDF"),
        el("span", { class: "note", role: "alert" })));
  }
  view().replaceChildren(metrics, idNote,
    el("section", { class: "section" }, el("h2", { class: "section-title" }, "Complaint"), letterPart),
    el("section", { class: "section" }, el("h2", { class: "section-title" }, "Transcript"), transcript));
}

/** Show one level of History. `rest` is the address after /app/history: "", "/callers/u_…" or
 * "/calls/c_…"; anything else is not a page. */
export async function showCalls(rest = "") {
  const [kind = "", id = "", extra] = rest.split("/").filter(Boolean).map(decodeURIComponent);
  const mine = ++loads.n;
  view().replaceChildren(loadingBlock("Loading")); // in the card's body, where the page will be
  try {
    if (kind === "calls" && id && !extra) await showCall(id);
    else if (kind === "callers" && id && !extra) await showUser(id);
    else if (!kind) await showUsers();
    else throw new Error(`no such page: ${rest}`);
  } catch (err) {
    console.warn(err);
    if (mine !== loads.n) return; // the user has already moved on
    view().replaceChildren(loadError("Could not load this page. Check the connection.", "Try again", () => showCalls(rest)));
  }
  window.scrollTo({ top: 0 });
}