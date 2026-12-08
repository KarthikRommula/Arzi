// All calls: Users -> one user's calls -> one call (metrics, transcript, letter).
// Routes live in the hash: #  |  #+919876543210  |  #call=c_3f9a1b2c4d5e
const $ = (id) => document.getElementById(id);
const view = $("view");

const OUTCOME = { letter_created: "Letter made", details_collected: "Details only", dropped: "Dropped" };
const LANGUAGE = { en: "English", hi: "Hindi", te: "Telugu", ta: "Tamil", kn: "Kannada" };
const ISSUE = {
  unpaid_wages: "Unpaid wages", pension_delay: "Pension delay", electricity: "Electricity",
  gov_benefit: "Government scheme", public_service: "Public service", other: "Other",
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
const rupees = (v) => "₹" + Number(v || 0).toFixed(2);
const when = (iso) => (iso ? new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "");
const length = (s) => (s == null ? "" : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`);
const maskless = (phone) => phone.replace(/^\+91(\d{5})(\d{5})$/, "+91 $1 $2");
async function getJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status}`);
  return res.json();
}
function crumbs(...items) {
  $("crumbs").replaceChildren(...items.flatMap((item, i) => [
    i ? el("span", { "aria-hidden": "true" }, "›") : null,
    item.href ? el("a", { href: item.href }, item.text) : el("span", {}, item.text),
  ]));
}
function rowLink(tr, href) {
  tr.tabIndex = 0;
  tr.addEventListener("click", () => { location.hash = href; });
  tr.addEventListener("keydown", (e) => { if (e.key === "Enter") location.hash = href; });
  return tr;
}
function table(headers, rows) {
  return el("div", { class: "table-wrap" },
    el("table", { class: "calls" },
      el("thead", {}, el("tr", {}, headers.map(([text, cls]) => el("th", { class: cls || "" }, text)))),
      el("tbody", {}, rows)));
}

async function showUsers() {
  crumbs({ text: "All calls" });
  $("title").textContent = "All calls";
  const users = await getJson("/api/users");
  const calls = users.reduce((n, u) => n + u.calls, 0);
  const total = users.reduce((n, u) => n + Number(u.total_cost), 0);
  $("subtitle").textContent = `${users.length} callers · ${calls} calls · ${rupees(total)} spent`;
  if (!users.length) { view.replaceChildren(el("p", { class: "empty" }, "No calls yet.")); return; }
  view.replaceChildren(table(
    [["Phone"], ["Calls", "num"], ["First call"], ["Last call"], ["Total cost", "num"]],
    users.map((u) => rowLink(el("tr", {},
      el("td", { class: "mono" }, maskless(u.phone)),
      el("td", { class: "num" }, u.calls),
      el("td", {}, when(u.first_call_at)),
      el("td", {}, when(u.last_call_at)),
      el("td", { class: "num" }, rupees(u.total_cost))), encodeURIComponent(u.phone))),
  ));
}

async function showUser(phone) {
  crumbs({ text: "All calls", href: "#" }, { text: maskless(phone) });
  $("title").textContent = maskless(phone);
  const calls = await getJson(`/api/users/${encodeURIComponent(phone)}/calls`);
  const total = calls.reduce((n, c) => n + Number(c.cost?.total || 0), 0);
  $("subtitle").textContent = `${calls.length} calls · ${rupees(total)}`;
  if (!calls.length) { view.replaceChildren(el("p", { class: "empty" }, "No calls yet.")); return; }
  view.replaceChildren(table(
    [["Call ID"], ["Channel"], ["Started"], ["Length", "num"], ["Cost", "num"], ["Issue"], ["Outcome"]],
    calls.map((c) => rowLink(el("tr", {},
      el("td", { class: "mono" }, c.call_id),
      el("td", {}, c.channel === "phone" ? "Phone" : "Website"),
      el("td", {}, when(c.started_at)),
      el("td", { class: "num" }, length(c.seconds)),
      el("td", { class: "num" }, c.cost ? rupees(c.cost.total) : ""),
      el("td", {}, ISSUE[c.issue] || ""),
      el("td", {}, c.in_progress
        ? el("span", { class: "tag live" }, "In progress")
        : el("span", { class: `tag ${c.outcome || "dropped"}` }, OUTCOME[c.outcome] || "Dropped"))),
    `call=${c.call_id}`)),
  ));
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
  crumbs({ text: "All calls", href: "#" }, { text: maskless(c.phone), href: `#${encodeURIComponent(c.phone)}` }, { text: c.call_id });
  $("title").textContent = c.call_id;
  $("subtitle").textContent = `${c.channel === "phone" ? "Phone call" : "Website call"} · ${when(c.started_at)}`;
  const metric = (label, value, note) => el("div", { class: "metric" }, el("dt", {}, label), el("dd", {}, value || "–", note ? el("small", {}, note) : null));
  const cost = c.cost;
  const metrics = el("dl", { class: "metrics" },
    metric("Length", length(c.seconds)),
    metric("Cost", cost ? rupees(cost.total) : "", cost ? `agent ${rupees(cost.agent)} · line ${rupees(cost.phone)}` : null),
    metric("Outcome", c.ended_at ? OUTCOME[c.outcome] || "Dropped" : "In progress"),
    metric("Issue", ISSUE[c.issue] || ""),
    metric("Language", LANGUAGE[c.language] || c.language || ""),
    metric("Ended", when(c.ended_at)),
    metric("Sarvam ID", c.interaction_id ? c.interaction_id.split("/").pop().slice(0, 8) + "…" : ""),
  );
  const transcript = c.transcript?.length
    ? el("ol", { class: "transcript" }, c.transcript.map((t) => el("li", { class: t.role }, t.text, t.text_en ? el("span", { class: "en", lang: "en" }, t.text_en) : null)))
    : el("p", { class: "empty" }, c.ended_at ? "No transcript." : "The transcript appears when the call ends.");
  let letterPart = el("p", { class: "empty" }, "No letter in this call.");
  if (c.letter) {
    const paper = letterNode(c.letter);
    letterPart = el("div", {},
      el("div", { class: "letter-tools" },
        el("button", { onclick: () => { printable(paper); window.print(); } }, "Print"),
        el("button", { onclick: () => savePdf(paper, c.call_id) }, "Save PDF")),
      c.where_to_submit ? el("p", { class: "muted" }, c.where_to_submit) : null,
      paper);
  }
  view.replaceChildren(metrics, el("div", { class: "detail" },
    el("section", {}, el("h2", { class: "section-title" }, "Transcript"), transcript),
    el("section", {}, el("h2", { class: "section-title" }, "Letter"), letterPart)));
}

async function route() {
  const hash = decodeURIComponent(location.hash.slice(1));
  try {
    if (hash.startsWith("call=")) await showCall(hash.slice(5));
    else if (hash.startsWith("+")) await showUser(hash);
    else await showUsers();
  } catch (err) {
    console.warn(err);
    view.replaceChildren(el("p", { class: "empty" }, "Could not load this page. Please try again."));
  }
  window.scrollTo({ top: 0 });
}
window.addEventListener("hashchange", route);
route();
