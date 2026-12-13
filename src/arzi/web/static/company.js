// The company portal (/company), laid out like an issue tracker: staff see their employees'
// complaints on a board or in a list, open one as a full page, approve calls to employees, and set
// the rules complaints are reviewed against. Addresses: /company (board), /company/list,
// /company/complaints/UP-101, /company/employees (the employee list), /company/settings (the rules).
// Text from the server goes in with textContent.

import { busy, loadError, loadingBlock } from "./loader.js";
import { picker } from "./picker.js";
import { onSignedOut, signedIn, signOut } from "./signin.js";

const $ = (id) => document.getElementById(id);
const REFRESH_MS = 5000;
const ISSUE = {
  unpaid_wages: "Unpaid wages", fired_without_notice: "Fired without notice",
  pf_esi_not_deposited: "PF or ESI not deposited", injury_at_work: "Injury at work",
  underpaid: "Underpaid", pension_delay: "Pension delay", other: "Other problem at work",
};
const FACT = {
  employer: "Employer", employee_id: "Employee ID", amount: "Amount", period: "Months",
  location: "Lives in", work_type: "Work", complaints_made: "Times asked before",
  pension_office: "Pension office", ppo_number: "PPO number", problem: "What happened",
  since: "Since", scheme: "Scheme", against: "Against",
  monthly_salary: "Monthly salary", agreed_salary: "Agreed salary", paid_salary: "Salary paid",
};
const MONEY = new Set(["monthly_salary", "agreed_salary", "paid_salary"]);
// The letters a complaint's id starts with (the server gives the id; this labels the type list).
const CODE = { unpaid_wages: "UP", fired_without_notice: "FN", pf_esi_not_deposited: "PF", injury_at_work: "IN", underpaid: "LP", pension_delay: "PN", other: "OT" };
const LANGUAGE = { en: "English", hi: "Hindi", te: "Telugu", ta: "Tamil", kn: "Kannada" };
// The AI agents: Suno answers the helpline, Dharma reviews, Sandesh calls back. Arzi is the product.
const AGENT = { inbound: "Suno", reviewer: "Dharma", outbound: "Sandesh" };

const KIND = {
  unpaid_wages: "rupee", fired_without_notice: "out", pf_esi_not_deposited: "doc", injury_at_work: "cross",
  underpaid: "rupee", pension_delay: "clock", other: "alert",
};
// The board's columns, each with its own colour.
const COLUMNS = [
  { key: "review", title: "Review", look: "amber", holds: ["new", "approval", "ready", "reopened"] },
  { key: "waiting", title: "In progress", look: "lilac", holds: ["calling", "confirming"] },
  { key: "done", title: "Done", look: "green", holds: ["closed"] },
  { key: "invalid", title: "Not valid", look: "", holds: ["not_valid"] },
];
// What is happening to it there, in a few words.
const NEXT = {
  new: [`${AGENT.reviewer} is checking`, ""], approval: ["Approve a call", "amber"], ready: ["Fix and close", "amber"],
  reopened: ["Reopened", "red"], calling: ["Asking for details", "lilac"], confirming: ["Asking to confirm", "lilac"],
  closed: ["Fixed", "green"], not_valid: ["Not valid", ""],
};
const STEPS = ["Registered", "Review", "Employee confirms", "Done"];
const STEP = { new: 1, approval: 1, ready: 1, reopened: 1, calling: 1, confirming: 2, closed: 4 };
const columnOf = (c) => COLUMNS.find((k) => k.holds.includes(c.status)) || COLUMNS[0];
const UNREACHED = { no_answer: "Didn't pick up", failed: "Call didn't go through", unclear: "Answer not clear" };
const nextOf = (c) => (c.unreached ? [UNREACHED[c.unreached] + (c.unreached === "no_answer" && c.missed > 1 ? ` (${c.missed} times)` : ""), "red"] : NEXT[c.status]);
// In Review, what went wrong comes first, then what waits for a yes, then the rest.
const urgency = (c) => (c.status === "reopened" ? 0 : c.unreached ? 1 : c.status === "approval" ? 2 : c.status === "ready" ? 3 : 4);
const isOver = (c) => c.status === "closed" || c.status === "not_valid";
const needsYou = (c) => Boolean(c.unreached) || ["approval", "ready", "reopened"].includes(c.status);

// ---------- small helpers ----------
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "value") node.value = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(3)) if (c != null && c !== false) node.append(c instanceof Node ? c : String(c));
  return node;
}
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#lu-${name}`);
  svg.append(use);
  return svg;
}
const link = (href, attrs, ...children) => el("a", { href, "data-link": true, ...attrs }, ...children);
const button = (cls, text, onclick) => el("button", { class: cls, type: "button", onclick }, text);
const rupees = (n) => (n == null ? "" : "₹" + Number(n).toLocaleString("en-IN"));
const day = (iso) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
const clock = (iso) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
const moment = (iso) => `${day(iso)}, ${clock(iso)}`;
const brief = (iso) => (new Date(iso).toDateString() === new Date().toDateString() ? clock(iso) : day(iso));
const phoneDisplay = (p) => {
  const d = String(p || "").replace(/^\+91/, "");
  if (!/^\d{10}$/.test(d)) return p || "–";
  return d.startsWith("80") ? `+91 80 ${d.slice(2, 6)} ${d.slice(6)}` : `+91 ${d.slice(0, 5)} ${d.slice(5)}`;
};
const named = (c) => c.name || "the employee";
const pathOf = (c) => `/company/complaints/${c.complaint_id}`;

class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
async function api(path, method = "GET", body) {
  let res;
  try {
    res = await fetch(`/api/company${path}`, {
      method, headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch { throw new ApiError(0, "Could not reach the server. Check the connection."); }
  if (res.status === 401) onSignedOut(); // the session ran out: back to the password card
  if (!res.ok) {
    const detail = (await res.json().catch(() => ({}))).detail;
    throw new ApiError(res.status, typeof detail === "string" ? detail : "That did not work. Try again.");
  }
  return res.status === 204 ? null : res.json();
}

// ---------- where we are ----------
const state = { list: null, detail: null, rules: null, people: null, form: null, part: "summary", find: "", findPeople: "", type: "", mine: false, dirty: false, drawn: {}, run: 0 };
const fresh = () => Object.assign(state, { form: null, part: "summary", dirty: false, drawn: {} });
function place() {
  const parts = location.pathname.replace(/\/+$/, "").split("/").slice(2);
  if (parts[0] === "settings" || parts[0] === "rules") return { page: "settings" };
  if (parts[0] === "list") return { page: "list" };
  if (parts[0] === "employees") return { page: "employees" };
  if (parts[0] === "complaints" && parts[1]) return { page: "complaint", id: decodeURIComponent(parts[1]) };
  return { page: "board" };
}
/** Ask before doing something that can't be undone. The safe choice is the filled button; Escape,
 * or anywhere outside, means the safe choice too. Resolves true only for `yes`. */
function sureTo(title, text, safe, yes) {
  return new Promise((resolve) => {
    const box = el("dialog", { class: "ask", "aria-labelledby": "askTitle" },
      el("h2", { id: "askTitle" }, title), el("p", {}, text),
      el("div", { class: "actions" }, el("button", { class: "btn-primary", type: "button", onclick: () => box.close() }, safe),
        el("button", { class: "btn", type: "button", onclick: () => box.close("yes") }, yes)));
    box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
    box.addEventListener("close", () => { box.remove(); resolve(box.returnValue === "yes"); });
    document.body.append(box);
    box.showModal();
  });
}
const sureToLeave = () => sureTo("Leave without saving?", "What you typed will be lost.", "Stay", "Leave");
async function go(href) {
  if (state.dirty && !(await sureToLeave())) return;
  history.pushState(null, "", href);
  open();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest?.("a[data-link]");
  if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  go(a.getAttribute("href"));
});
addEventListener("popstate", () => open());
addEventListener("beforeunload", (e) => { if (state.dirty) e.preventDefault(); });

async function start() {
  const company = await api("/about").then((a) => a.company).catch(() => document.title);
  document.title = company;
  for (const n of document.querySelectorAll("[data-company]")) n.textContent = company;
  $("boot").hidden = true;
  await signedIn("/api/company", company);
  $("dash").hidden = false;
  $("signOut").addEventListener("click", () => signOut("/api/company"));
  await open();
}

// ---------- opening a page, and keeping it up to date ----------
async function open() {
  fresh();
  const at = place();
  const tab = at.page === "complaint" ? "board" : at.page;
  for (const a of document.querySelectorAll("[data-view]")) {
    if (a.dataset.view === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  const known = state.list && (at.page === "board" || at.page === "list"); // shown at once, then refreshed
  const wait = (label) => loadingBlock(label);
  if (at.page === "complaint") $("main").replaceChildren(el("div", { id: "case" }, wait("Loading the complaint")));
  else if (at.page === "settings") $("main").replaceChildren(wait("Loading settings"));
  else if (at.page === "employees") $("main").replaceChildren(wait("Loading employees"));
  else $("main").replaceChildren(tools(), el("div", { id: "items" }, known ? null : wait("Loading complaints")));
  if (known) drawItems();
  scrollTo(0, 0);
  await load(!known);
}
async function load(first) {
  const run = ++state.run;
  const at = place();
  try {
    state.list = await api("/complaints");
    if (at.page === "complaint") state.detail = await api(`/complaints/${encodeURIComponent(at.id)}`);
    if (at.page === "settings" && first) state.rules = await api("/rules");
    if (at.page === "employees" && first) state.people = await api("/employees");
    if (run !== state.run) return;
    $("lineNumber").textContent = phoneDisplay(state.list.helpline);
    $("sideLine").href = `tel:${state.list.helpline}`;
    draw(first);
    if (at.page === "complaint" && state.detail.unread) api(`/complaints/${at.id}/seen`, "POST").catch(() => {});
  } catch (err) {
    if (run !== state.run || !first) return; // a missed refresh: keep what is shown
    const text = err.status === 404 ? "There is no complaint with that number." : err.message;
    $("main").replaceChildren(loadError(text, "Try again", () => open(), "btn"));
  }
}
setInterval(() => { if (!document.hidden && state.list) load(false); }, REFRESH_MS);

function draw(first) {
  const { page } = place();
  if (page === "settings") {
    if (first) $("main").replaceChildren(rulesPage());
  } else if (page === "employees") {
    if (first) { $("main").replaceChildren(...employeesPage()); drawPeople(); } // the list changes only when staff change it
  } else if (page === "complaint") {
    if (first || (!state.dirty && !state.form)) drawCase(); // a form being written in is never redrawn
  } else drawItems();
}
/** Redraw one part only when what it shows has changed, keeping the keyboard's place. */
function redrawn(part, key, node, build) {
  if (state.drawn[part] === key) return false;
  const before = state.drawn[part];
  state.drawn[part] = key;
  const focused = node.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  const opened = [...node.querySelectorAll("details[open]")].map((d) => d.dataset.key);
  node.replaceChildren(...[build()].flat());
  for (const d of node.querySelectorAll("details")) if (opened.includes(d.dataset.key)) d.open = true;
  if (focused) node.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus();
  return before !== undefined;
}
function drawItems() {
  const rows = state.list.complaints.filter((c) => (!state.mine || needsYou(c)) && (!state.type || c.issue === state.type) && found(c));
  const key = JSON.stringify([place().page, rows, state.find, state.type, state.mine]);
  const build = () => (!state.list.complaints.length ? nothing("No complaints yet")
    : !rows.length ? nothing("Nothing found", "Try another search, type or filter.") : place().page === "list" ? listView(rows) : boardView(rows));
  if (redrawn("items", key, $("items"), build)) $("announce").textContent = "Complaints updated";
  const all = state.list.complaints;
  const count = (key) => all.filter((c) => columnOf(c).key === key).length;
  const waiting = all.filter(needsYou).length;
  $("needsN").textContent = String(waiting);
  $("needsN").hidden = !waiting;
  $("sum").replaceChildren(el("strong", {}, waiting ? `${waiting} need${waiting === 1 ? "s" : ""} you` : "Nothing needs you"),
    ` · ${count("waiting")} in progress · ${count("done")} done · ${count("invalid")} not valid`);
  typePick.setOptions(typeOptions());
}
function drawCase() {
  const c = state.detail;
  redrawn("case", JSON.stringify([{ ...c, unread: null, updated_at: null }, state.form, state.part]), $("case"), () => issuePage(c));
}
const nothing = (title, text) => el("div", { class: "none" }, el("h2", {}, title), text ? el("p", {}, text) : null);

// ---------- the board and the list ----------
let typePick;
const typeOptions = () => {
  const all = state.list?.complaints ?? [];
  return [{ value: "", text: "All types", count: all.length },
    ...Object.entries(ISSUE).map(([k, text]) => ({ value: k, text, code: CODE[k], count: all.filter((c) => c.issue === k).length }))];
};
function tools() {
  const find = el("input", { type: "search", placeholder: "Search", "aria-label": "Search complaints", value: state.find, oninput: (e) => { state.find = e.target.value; drawItems(); } });
  const needs = el("button", { class: "chip", type: "button", "aria-pressed": String(state.mine), onclick: () => { state.mine = !state.mine; needs.setAttribute("aria-pressed", String(state.mine)); drawItems(); } }, "Needs you", el("span", { class: "n", id: "needsN", hidden: true }));
  const clear = el("button", { class: "clear", type: "button", "aria-label": "Clear the search", hidden: !state.find, onclick: () => { find.value = state.find = ""; clear.hidden = true; find.focus(); drawItems(); } }, icon("x"));
  find.addEventListener("input", () => { clear.hidden = !find.value; });
  typePick = picker({ label: "Complaint type", value: state.type, options: typeOptions(), onchange: (v) => { state.type = v; drawItems(); } });
  return el("header", { class: "page-head" },
    el("div", {}, el("h1", {}, "Complaints"), el("p", { class: "sum", id: "sum" }, "\u00a0")),
    el("div", { class: "tools" }, el("div", { class: "search" }, icon("search"), find, clear), typePick.node, needs));
}
function found(c) {
  const words = state.find.toLowerCase().split(/\s+/).filter(Boolean);
  const text = [c.complaint_id, c.name, ISSUE[c.issue], c.amount].join(" ").toLowerCase();
  return words.every((w) => text.includes(w));
}
const flag = ([word, look]) => el("span", { class: `flag ${look}` }, word);
const kind = (c, size = "") => el("span", { class: `kind ${size}`, "aria-hidden": "true" }, icon(KIND[c.issue] || "alert"));
const initials = (name) => name.split(/\s+/).slice(0, 2).map((w) => w[0] || "").join("").toUpperCase() || "?";
const face = (name, size = "") => el("span", { class: `face ${size}`, "aria-hidden": "true" }, initials(name || ""));

function boardView(rows) {
  return el("div", { class: "board" }, COLUMNS.map((k) => {
    const held = rows.filter((c) => columnOf(c) === k);
    if (k.key === "review") held.sort((a, b) => urgency(a) - urgency(b));
    return el("section", { class: `col ${k.key}${held.length ? "" : " bare"}`, "aria-label": k.title },
      el("div", { class: "col-head" }, el("h2", {}, k.title, el("span", { class: "n" }, String(held.length)))),
      held.length ? el("ul", {}, held.map((c) => el("li", {}, ticket(c)))) : el("p", { class: "empty" }, "Nothing here"));
  }));
}
// Facts about who it is from, not where it is: so neutral, each with a word and an icon.
const MARK = { private: ["lock", "Private"], unidentified: ["alert", "Unidentified"] };
function marks(c) {
  const shown = [c.privacy === "private" && "private", c.identity === "unidentified" && "unidentified"].filter(Boolean);
  return shown.length ? el("span", { class: "marks" }, shown.map((k) => el("span", { class: "mark" }, icon(MARK[k][0]), MARK[k][1]))) : null;
}
const who = (c) => el("span", { class: "t-top" }, kind(c), el("span", { class: "t-text" }, el("strong", {}, ISSUE[c.issue] || "Complaint"), el("span", {}, c.name || "No name"), marks(c)));
const idLabel = (c) => el("span", { class: "id-label" }, c.complaint_id);
const key = (c) => el("span", { class: "t-key" }, c.unread ? el("span", { class: "new" }, "New") : null, idLabel(c));
function ticket(c) {
  return link(pathOf(c), { class: "ticket", "data-key": c.complaint_id }, who(c),
    c.amount ? el("span", { class: "t-amount" }, rupees(c.amount)) : null,
    el("span", { class: "t-foot" }, flag(nextOf(c)), key(c)));
}
function listView(rows) {
  return el("ul", { class: "sheet rows" }, rows.map((c) => el("li", {}, link(pathOf(c), { class: "row-link", "data-key": c.complaint_id },
    who(c), flag(nextOf(c)), key(c), el("span", { class: "num" }, rupees(c.amount)), el("span", { class: "ago" }, brief(c.updated_at)), icon("right")))));
}

// ---------- one complaint, full page ----------
function issuePage(c) {
  return [
    link("/company", { class: "back" }, icon("left"), "All complaints"),
    el("div", { class: "issue" },
      el("div", { class: "main-col" },
        el("header", { class: "issue-head" }, kind(c, "big"), el("div", {}, el("h1", {}, ISSUE[c.issue] || "Complaint"), el("p", {}, idLabel(c), `${c.name || "No name"} · ${moment(c.created_at)}`)), statusPill(c)),
        nowBox(c), progress(c), parts(c)),
      el("aside", { class: "side", "aria-label": "The employee" }, person(c))),
  ];
}
function progress(c) {
  if (c.status === "not_valid") return null;
  const at = STEP[c.status] ?? 0;
  return el("ol", { class: "sheet steps", "aria-label": "Progress" }, STEPS.map((word, i) => el("li", { class: i < at ? "past" : i === at ? "now" : "", "aria-current": i === at ? "step" : null },
    el("span", { class: "ball", "aria-hidden": "true" }, i < at ? icon("check") : String(i + 1)), word)));
}
/** What there is to read, one part at a time. */
const PARTS = { summary: ["Summary", summaryPart], letter: ["Letter", letterPart], calls: ["Calls", callsPart], history: ["History", historyPart] };
function parts(c) {
  const keys = Object.keys(PARTS);
  const pick = (k) => { state.part = k; drawCase(); $(`tab-${k}`).focus(); };
  return el("section", {},
    el("div", { class: "parts", role: "tablist", "aria-label": "About this complaint" }, keys.map((k) => el("button", {
      type: "button", role: "tab", id: `tab-${k}`, "data-key": `tab-${k}`, "aria-selected": String(k === state.part), "aria-controls": "part", tabindex: k === state.part ? "0" : "-1",
      onclick: () => pick(k),
      onkeydown: (e) => { const move = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (move) pick(keys[(keys.indexOf(k) + move + keys.length) % keys.length]); },
    }, PARTS[k][0]))),
    el("div", { class: "sheet part", id: "part", role: "tabpanel", "aria-labelledby": `tab-${state.part}` }, PARTS[state.part][1](c)));
}
/** Every question Sandesh asked on a call, with the employee's own answer, newest call first. */
function answersBlock(c) {
  const asked = [...c.tasks].reverse().flatMap((t) => t.answers);
  if (!asked.length) return null;
  return el("div", { class: "block" }, el("h3", {}, "Answers from the employee"),
    el("ul", { class: "qa" }, asked.map((a) => el("li", {}, el("span", { class: "q" }, a.question), a.answer || el("span", { class: "muted" }, "Not answered")))));
}
function summaryPart(c) {
  const r = c.review;
  if (!r) return [el("p", { class: "muted" }, "The summary appears here in a few seconds."), answersBlock(c)];
  if (r.failed) return [el("p", {}, "Dharma could not review this one. Please read the letter and the call yourself."), answersBlock(c)];
  const list = (name, items) => el("ul", { class: "points" }, items.map(([text, sub]) => el("li", {}, icon(name), el("span", {}, text, sub ? el("span", { class: "sub" }, sub) : null))));
  return [
    el("p", { class: "read" }, r.summary),
    answersBlock(c),
    el("div", { class: "block" }, el("h3", {}, "Rules this may break"), r.findings.length ? list("shield", r.findings.map((f) => [f.rule, f.view])) : el("p", {}, "No rule found. Please check it yourself.")),
    r.missing.length && !isOver(c) ? el("div", { class: "block" }, el("h3", {}, "Missing details"), list("ring", r.missing.map((m) => [m]))) : null,
    el("p", { class: "foot-note" }, `Written by ${AGENT.reviewer}, our AI, from the employee's side only. You decide.`),
  ];
}
function letterPart(c) {
  const l = c.letter;
  return !l ? el("p", { class: "muted" }, "The letter could not be loaded.")
    : el("div", { class: "letter" }, el("p", {}, l.to_lines.join("\n")), el("p", {}, l.date), el("p", { class: "subject" }, l.subject), el("p", {}, l.salutation),
      l.paragraphs.map((x) => el("p", {}, x.text)), el("p", {}, l.closing.join("\n")));
}
function talk(turns, c, key, agent = AGENT.outbound) {
  if (!turns.length) return null;
  return el("details", { class: "call", "data-key": key }, el("summary", {}, "Read the conversation"), el("div", { class: "talk-lines" }, turns.map((t) => el("div", { class: `turn ${t.role}` },
    el("span", { class: "who" }, t.role === "agent" ? agent : c.name || "Employee"), t.text, t.text_en ? el("span", { class: "en" }, t.text_en) : null))));
}
const actItem = (badge, title, at, ...more) => el("li", {}, badge, el("div", {}, el("p", { class: "head-line" }, title), el("p", { class: "at" }, moment(at)), ...more));
function callsPart(c) {
  const result = (t) => (t.state === "no_answer" ? "Didn't pick up" : t.state === "failed" ? "Call not placed"
    : t.kind === "decline" ? { yes: "Employee agreed to close it", no: "Employee did not agree", unclear: "The answer was not clear" }[t.confirmed]
    : t.kind === "confirm" ? { yes: "Employee said it is fixed", no: "Employee said it is not fixed", unclear: "The answer was not clear" }[t.confirmed] : "We asked for details");
  const ball = () => el("span", { class: "face small", "aria-hidden": "true" }, icon("phone"));
  const made = c.tasks.filter((t) => ["done", "no_answer", "failed"].includes(t.state)).reverse();
  return el("ul", { class: "acts" },
    made.map((t) => actItem(ball(), result(t), t.ended_at || t.dialed_at,
      t.answers.length ? el("ul", { class: "qa" }, t.answers.map((a) => el("li", {}, el("span", { class: "q" }, a.question), a.answer || "Not answered"))) : null, talk(t.transcript, c, t.task_id))),
    actItem(ball(), `${c.name || "The employee"} called the helpline`, c.created_at, c.transcript.length ? talk(c.transcript, c, "first", AGENT.inbound) : el("p", { class: "muted" }, "The conversation appears when the call ends.")));
}
function historyPart(c) {
  const badge = (by) => (by === "worker" ? face(c.name, "small") : el("span", { class: `face small ${by === "staff" ? "ink" : ""}`, title: { staff: "Your team", reviewer: AGENT.reviewer, arzi: AGENT.outbound }[by], "aria-hidden": "true" }, { staff: "You", reviewer: AGENT.reviewer[0], arzi: AGENT.outbound[0] }[by]));
  return el("ul", { class: "acts" }, [...c.timeline].reverse().map((e) => actItem(badge(e.who), `${{ worker: c.name || "Employee", staff: "Your team", reviewer: AGENT.reviewer, arzi: AGENT.outbound }[e.who]}: ${e.text}`, e.at)));
}
/** Where the complaint is. Only shown: it moves by itself as staff and the employee act. */
const statusPill = (c) => el("span", { class: "status-pill" }, el("span", { class: "visually-hidden" }, "Status: "), flag([columnOf(c).title, columnOf(c).look]));

const joinedOn = (iso) => new Date(`${iso}T00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
const CHECKED = { caller: "Confirmed it on the call" }; // linked by staff: nothing more to say

/** The employee, and what they said, beside the complaint. */
function person(c) {
  const e = c.employee;
  const profile = e ? [["Employee ID", e.employee_id], ["Role", e.role], ["Site", e.site], ["Lives in", e.address], ["Joined", e.joined && joinedOn(e.joined)]] : [];
  const fromList = e ? ["employee_id", ...(e.address ? ["location"] : [])] : [];
  const said = Object.entries(c.facts).filter(([k]) => FACT[k] && k !== "amount" && !fromList.includes(k)).map(([k, v]) => [FACT[k], MONEY.has(k) && /^\d+$/.test(v) ? rupees(Number(v)) : v]);
  const rows = [...profile, ...said].filter(([, v]) => v);
  return el("section", { class: "sheet person" },
    el("div", { class: "person-top" }, face(c.name), el("div", {}, el("strong", {}, c.name || "No name"), el("span", {}, [c.phone, LANGUAGE[c.language]].filter(Boolean).join(" · ")))),
    whoTheyAre(c), privacyNote(c),
    c.amount ? el("div", { class: "owed" }, el("span", {}, "Amount"), el("strong", {}, rupees(c.amount))) : null,
    rows.length ? el("dl", { class: "pairs" }, rows.map(([k, v]) => el("div", {}, el("dt", {}, k), el("dd", {}, v)))) : null,
    c.identity === "unidentified" ? addToList(c) : null);
}
/** Whether the complaint is from someone on the employee list. */
function whoTheyAre(c) {
  if (c.employee) return el("p", { class: "who-said" }, icon("check"), `On your employee list. ${CHECKED[c.verified_by] || ""}`.trim());
  if (c.identity === "unidentified") return el("p", { class: "who-said" }, icon("alert"), "Not on your employee list");
  return null;
}
/** The employee's own answer to "May I share your name and details?". */
function privacyNote(c) {
  if (c.privacy === "private") {
    return el("p", { class: "privacy-note" }, icon("lock"), el("span", {}, el("strong", {}, "Private. "),
      `${c.name || "The employee"} asked to keep their name and details private. Only admins see them.`));
  }
  if (c.privacy === "shared") return el("p", { class: "privacy-note" }, icon("check"), el("span", {}, el("strong", {}, "Shared. "), "They agreed to share their name and details with your team."));
  return null;
}
/** An unidentified caller: once staff have checked who it is, they go on the list. */
function addToList(c) {
  if (state.form !== "employee") {
    return el("button", { class: "btn wide", type: "button", onclick: () => { Object.assign(state, { form: "employee", dirty: false }); drawCase(); $("emp-employee_id")?.focus(); } }, icon("plus"), "Add to employee list");
  }
  return personForm({
    title: "Add to employee list", lead: "Check who they are first. They are added with the number they called from.",
    values: { name: c.name, employee_id: c.facts.employee_id || "", address: c.facts.location || "" }, phone: false, submit: "Add to list",
    send: async (body) => {
      state.detail = await api(`/complaints/${c.complaint_id}/employee`, "POST", body);
      Object.assign(state, { form: null, dirty: false });
      drawCase();
      toast("Added to the employee list");
    },
    cancel: () => openForm(null),
  });
}

/** An employee's details: on the Employees page (with their number) or from a complaint (without). */
function personForm({ title, lead, values = {}, phone = true, submit, send, cancel: onCancel }) {
  const field = (key, label, attrs = {}) => el("div", { class: "field" }, el("label", { for: `emp-${key}` }, label),
    el("input", { class: "input", id: `emp-${key}`, name: key, value: values[key] ?? "", autocomplete: "off", oninput: () => { state.dirty = true; }, ...attrs }));
  const error = el("p", { class: "error", role: "alert", hidden: true });
  const form = el("form", {
    class: "form person-form", novalidate: true,
    onsubmit: (e) => {
      e.preventDefault();
      error.hidden = true;
      busy(form.querySelector(".btn-primary"), async () => {
        try { await send(Object.fromEntries(new FormData(form))); } catch (err) { error.textContent = err.message; error.hidden = false; }
      });
    },
  },
  el("div", {}, el("h2", {}, title), lead ? el("p", { class: "lead" }, lead) : null),
  el("div", { class: "field-grid" },
    field("employee_id", "Employee ID", { placeholder: "SC-1042" }),
    field("name", "Full name", { placeholder: "Ramesh Kumar" }),
    phone ? field("phone", "Mobile number", { type: "tel", inputmode: "numeric", placeholder: "98765 43210" }) : null,
    field("role", "Role", { placeholder: "Mason" }),
    field("site", "Site", { placeholder: "Kukatpally" }),
    field("address", "Lives in", { placeholder: "Miyapur, Hyderabad" }),
    field("joined", "Joined on", { type: "date" })),
  error,
  el("div", { class: "actions" }, el("button", { class: "btn-primary", type: "submit" }, submit), button("btn", "Cancel", onCancel)));
  return form;
}

let toastTimer;
function toast(text) {
  clearTimeout(toastTimer);
  $("toast").textContent = text;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 2600);
}

async function act(target, c, path, body, after) {
  await busy(target, async () => {
    const error = $("case").querySelector(".act-error");
    if (error) error.hidden = true;
    try {
      state.detail = await api(`/complaints/${c.complaint_id}${path}`, "POST", body ?? {});
      Object.assign(state, { form: null, dirty: false });
      drawCase();
      toast(after);
      load(false);
    } catch (err) {
      if (error) { error.textContent = err.message; error.hidden = false; }
    }
  });
}
const actError = () => el("p", { class: "error act-error", role: "alert", hidden: true });
const openForm = (form) => {
  Object.assign(state, { form, dirty: false });
  drawCase();
  $("case").querySelector(".now-box .input")?.focus();
};
const cancel = () => button("btn", "Cancel", () => openForm(null));

/** The one box with actions: what staff can do now. */
function nowBox(c) {
  const draft = c.tasks.find((t) => t.state === "draft");
  const active = c.tasks.find((t) => ["scheduled", "dialing"].includes(t.state));
  const last = [...c.tasks].reverse().find((t) => !["rejected", "draft"].includes(t.state));
  let look = "";
  const box = (title, lead, ...rest) => el("section", { class: `now-box ${look}`, "aria-label": "What to do now" },
    el("div", {}, el("p", { class: "eyebrow" }, isOver(c) ? columnOf(c).title : c.status === "new" || active ? "Happening now" : "Next step"), el("h2", {}, title), lead ? el("p", { class: "lead" }, lead) : null), ...rest);

  if (c.status === "closed") {
    look = "good";
    const said = c.tasks.some((t) => t.kind === "confirm" && t.confirmed === "yes");
    return box("Fixed", said ? `${c.name || "The employee"} confirmed it on a call.` : "An older complaint, marked as done when it was moved here.");
  }
  if (c.status === "not_valid") {
    look = "calm";
    return box("This complaint is not valid", `${c.closed_reason} ${c.name || "The employee"} agreed on a call.`);
  }
  if (active) {
    look = "calm";
    if (active.state === "dialing") return box(`${AGENT.outbound} is calling ${named(c)}`, "The answer appears under Calls when the call ends.");
    const now = new Date(active.due_at) <= new Date(Date.now() + 60000);
    return box(now ? `${AGENT.outbound} is about to call ${named(c)}` : `Call booked for ${moment(active.due_at)}`,
      { confirm: "We'll ask if the problem is fixed. It closes only if they say yes.", decline: "We'll explain why it isn't valid. It closes only if they agree.", ask: "We'll ask for the missing details." }[active.kind], actError(),
      el("div", { class: "actions" }, el("button", { class: "btn", type: "button", onclick: (e) => act(e.currentTarget, c, `/calls/${active.task_id}/reject`, {}, "Call cancelled") }, "Cancel call")));
  }
  if (draft) {
    return box(`Call ${named(c)}?`, draft.questions.length === 1 ? "One detail is missing. Nobody is called until you approve." : "Some details are missing. Nobody is called until you approve.",
      callForm({ questions: draft.questions, send: (b, body) => act(b, c, `/calls/${draft.task_id}/approve`, body, "Call approved"),
        other: el("button", { class: "btn", type: "button", onclick: (e) => act(e.currentTarget, c, `/calls/${draft.task_id}/reject`, {}, "Call skipped") }, "Skip") }));
  }
  if (state.form === "ask") {
    return box(`Ask ${named(c)}`, `The call is in ${LANGUAGE[c.language] || "the employee's language"}.`, callForm({ questions: [""], send: (b, body) => act(b, c, "/ask", body, "Call approved"), other: cancel() }));
  }
  if (state.form === "again") {
    const when = whenField();
    return box(`Call ${named(c)} again`, "We'll ask the same thing as last time.", el("form", { class: "form", novalidate: true, onsubmit: (e) => { e.preventDefault(); act(e.currentTarget.querySelector(".btn-primary"), c, `/calls/${last.task_id}/again`, { when: when.read() }, "Call approved"); } },
      when.node, actError(), el("div", { class: "actions" }, el("button", { class: "btn-primary", type: "submit" }, "Approve call"), cancel())));
  }
  if (state.form === "fixed") return box(`Call ${named(c)} to confirm`, "It closes only if they say it's fixed. If not, it comes back to you.", settleForm(c, "/resolve", "message", "What did you do? They will hear this.", "₹4,00,000 was paid into the bank account on 11 December"));
  if (state.form === "decline") return box(`Call ${named(c)} to explain`, "It closes only if they agree. If not, it comes back to you.", settleForm(c, "/decline", "reason", "Why isn't it valid? They will hear this.", "The October salary was paid on 5 November"));

  look = "calm";
  if (c.status === "new") return box(`${AGENT.reviewer} is checking this`, "It takes a few seconds after the employee's call ends.");
  look = c.status === "reopened" ? "bad" : "";
  let title = "Fix this, then close it";
  let lead = `When you close it, we call ${named(c)} to check. It's done only if they say yes.`;
  if (c.status === "reopened") {
    title = "Reopened";
    lead = last?.kind === "decline" ? `${c.name || "The employee"} doesn't agree that it isn't valid. You decide what to do next.` : `${c.name || "The employee"} says it isn't fixed yet. You decide what to do next.`;
  }
  if (c.unreached) {
    look = "bad";
    title = { no_answer: `${c.name || "The employee"} didn't pick up`, failed: "The call didn't go through", unclear: "The answer wasn't clear" }[c.unreached];
    lead = c.unreached === "no_answer" ? `${c.missed > 1 ? `Missed ${c.missed} calls. The last was` : "We called"} on ${moment(last.ended_at)}. You decide what to do next.` : "You decide what to do next.";
  }
  if (!c.can_call) lead = "Calls to employees are not set up yet.";
  else if (!c.on_list) lead = `Add ${named(c)} to your employee list to call them. Calls go only to people on the list.`;
  return box(title, lead, actError(), el("div", { class: "actions" }, c.can_call && c.on_list && [
    c.unreached && button("btn-primary", "Call again", () => openForm("again")),
    button(c.unreached ? "btn" : "btn-primary", "Close complaint", () => openForm("fixed")),
    (c.status === "reopened" || c.unreached === "unclear") && button("btn", "See what they said", () => { state.part = "calls"; drawCase(); $("part").scrollIntoView({ block: "center" }); }),
    button("btn", "Ask employee", () => openForm("ask")),
    button("btn quiet", "Not valid", () => openForm("decline")),
  ]));
}

// The times a call can be booked for: every half hour, when people can reasonably be rung.
const CALL_TIMES = Array.from({ length: 24 }, (_, i) => `${String(9 + Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`); // 9:00 am to 8:30 pm
const BOOKABLE_DAYS = 30;
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const at = (dayIso, time) => new Date(`${dayIso}T${time}`);
const timesOn = (dayIso) => CALL_TIMES.filter((time) => at(dayIso, time) > Date.now());
function bookableDays() {
  return Array.from({ length: BOOKABLE_DAYS }, (_, n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    const text = n === 0 ? "Today" : n === 1 ? "Tomorrow" : d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
    return { value: isoDay(d), text };
  }).filter((o) => timesOn(o.value).length);
}
const timeOptions = (dayIso) => timesOn(dayIso).map((time) => ({ value: time, text: at(dayIso, time).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" }) }));

/** Now, or at a day and time staff pick. */
function whenField() {
  const days = bookableDays();
  const times = timeOptions(days[0].value);
  const time = picker({ label: "Time", value: times[0].value, options: times });
  const date = picker({ label: "Day", value: days[0].value, options: days, onchange: (v) => {
    const left = timeOptions(v);
    time.setOptions(left);
    if (!left.some((o) => o.value === time.value)) time.value = left[0].value;
  } });
  const pickers = el("div", { class: "when-at", hidden: true }, date.node, time.node);
  const now = el("input", { type: "radio", name: "when", value: "now", checked: true });
  const later = el("input", { type: "radio", name: "when", value: "later" });
  const sync = () => { pickers.hidden = !later.checked; };
  now.addEventListener("change", sync);
  later.addEventListener("change", sync);
  return {
    node: el("fieldset", { class: "when" }, el("legend", { class: "visually-hidden" }, "When to call"),
      el("div", { class: "parts" }, el("label", {}, now, el("span", {}, "Call now")), el("label", {}, later, el("span", {}, "Pick a time"))), pickers),
    read: () => (later.checked ? at(date.value, time.value).toISOString() : null),
  };
}
/** Lines of text that can be added to and taken from. */
function lines(values, { label, add, max }) {
  const box = el("div", { class: "lines" });
  const inputs = () => [...box.querySelectorAll("textarea")];
  const tidy = () => {
    const rows = box.querySelectorAll(".line");
    rows.forEach((r) => r.classList.toggle("only", rows.length === 1));
    more.hidden = rows.length >= max;
  };
  const changed = () => { state.dirty = true; box.dispatchEvent(new Event("change", { bubbles: true })); };
  const addLine = (value, focus) => {
    const input = el("textarea", { class: "input", rows: 1, "aria-label": label, value, oninput: () => { changed(); fit(input); }, onkeydown: (e) => { if (e.key === "Enter") e.preventDefault(); } });
    const line = el("div", { class: "line" }, input, el("button", { class: "btn-x", type: "button", "aria-label": "Remove", onclick: () => { line.remove(); changed(); tidy(); (inputs().at(-1) || more).focus(); } }, icon("x")));
    box.append(line);
    if (focus) input.focus();
    requestAnimationFrame(() => fit(input));
  };
  const more = el("button", { class: "link-btn", type: "button", onclick: () => { addLine("", true); changed(); tidy(); } }, icon("plus"), add);
  values.forEach((v) => addLine(v));
  tidy();
  return { node: el("div", {}, box, more), fit: () => inputs().forEach(fit), read: () => inputs().map((i) => i.value.trim()).filter(Boolean) };
}
function fit(area) { if (area.offsetParent) { area.style.height = "auto"; area.style.height = `${area.scrollHeight + 2}px`; } }

function callForm({ questions, send, other }) {
  const list = lines(questions, { label: "Question", add: "Add a question", max: 6 });
  const when = whenField();
  return el("form", { class: "form", novalidate: true, onsubmit: (e) => { e.preventDefault(); send(e.currentTarget.querySelector(".btn-primary"), { questions: list.read(), when: when.read() }); } },
    list.node, when.node, actError(), el("div", { class: "actions" }, el("button", { class: "btn-primary", type: "submit" }, "Approve call"), other));
}
const note = (id, label, placeholder) => el("div", { class: "field" }, el("label", { for: id }, label),
  el("textarea", { class: "input tall", id, rows: 3, placeholder, oninput: () => { state.dirty = true; } }));
/** Staff's answer for the employee: the call that may close the complaint. */
function settleForm(c, path, key, label, example) {
  const when = whenField();
  return el("form", { class: "form", novalidate: true, onsubmit: (e) => { e.preventDefault(); act(e.currentTarget.querySelector(".btn-primary"), c, path, { [key]: $("settleNote").value, when: when.read() }, "Call approved"); } },
    note("settleNote", label, example), when.node, actError(), el("div", { class: "actions" }, el("button", { class: "btn-primary", type: "submit" }, "Approve call"), cancel()));
}

// ---------- the employee list ----------
const CSV_COLUMNS = "employee_id, name, phone, role, site, address, joined";
function employeesPage() {
  const find = el("input", { type: "search", placeholder: "Search", "aria-label": "Search employees", value: state.findPeople, oninput: (e) => { state.findPeople = e.target.value; drawPeople(); } });
  const file = el("input", { type: "file", accept: ".csv,text/csv", hidden: true, onchange: (e) => upload(e.currentTarget) });
  return [
    el("header", { class: "page-head" },
      el("div", {}, el("h1", {}, "Employees")),
      el("div", { class: "tools" }, el("div", { class: "search" }, icon("search"), find),
        el("button", { class: "btn", type: "button", onclick: () => file.click() }, icon("upload"), "Upload CSV"), file,
        el("button", { class: "btn-primary", type: "button", id: "addPerson", onclick: () => { Object.assign(state, { form: "employee", dirty: false }); drawPeople(); $("emp-employee_id").focus(); } }, icon("plus"), "Add employee"))),
    el("div", { id: "peopleSaid", "aria-live": "polite" }),
    el("div", { id: "people" }),
  ];
}
function drawPeople() {
  const all = state.people?.employees ?? [];
  const words = state.findPeople.toLowerCase().split(/\s+/).filter(Boolean);
  const rows = all.filter((e) => words.every((w) => [e.name, e.employee_id, e.role, e.site].join(" ").toLowerCase().includes(w)));
  $("addPerson").hidden = state.form === "employee";
  const form = state.form === "employee" && personForm({
    title: "Add employee", lead: "An employee ID already on the list is replaced.", submit: "Add employee",
    send: async (body) => {
      await api("/employees", "POST", body);
      state.people = await api("/employees");
      Object.assign(state, { form: null, dirty: false });
      drawPeople();
      toast("Employee added");
    },
    cancel: () => { Object.assign(state, { form: null, dirty: false }); drawPeople(); $("addPerson").focus(); },
  });
  $("people").replaceChildren(...[
    form && el("section", { class: "sheet people-add" }, form),
    !all.length ? nothing("No employees yet", `Add them one by one, or upload a CSV file with the columns ${CSV_COLUMNS}.`)
      : !rows.length ? nothing("Nothing found", "Try another search.")
        : el("ul", { class: "sheet rows" }, rows.map(personRow)),
  ].filter(Boolean));
}
const personRow = (e) => el("li", { class: "person-row" },
  el("span", { class: "t-top" }, face(e.name, "small"), el("span", { class: "t-text" }, el("strong", {}, e.name), el("span", {}, e.employee_id))),
  el("span", { class: "muted" }, [e.role, e.site].filter(Boolean).join(" · ") || "–", e.address ? el("span", { class: "sub" }, `Lives in ${e.address}`) : null),
  el("span", { class: "num" }, e.phone),
  el("span", { class: "ago" }, e.joined ? `Joined ${joinedOn(e.joined)}` : ""),
  el("button", { class: "btn-x", type: "button", "aria-label": `Remove ${e.name}`, onclick: (ev) => removePerson(e, ev.currentTarget) }, icon("x")));

async function removePerson(e, target) {
  if (!(await sureTo(`Remove ${e.name}?`, "Suno will no longer know their number. Their complaints stay as they are.", "Keep", "Remove"))) return;
  await busy(target, async () => {
    try {
      await api(`/employees/${encodeURIComponent(e.employee_id)}`, "DELETE");
      state.people = await api("/employees");
      drawPeople();
      toast(`${e.name} removed`);
    } catch (err) { $("peopleSaid").replaceChildren(el("p", { class: "error", role: "alert" }, err.message)); }
  });
}
async function upload(input) {
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  const said = $("peopleSaid");
  said.replaceChildren(loadingBlock("Reading the file"));
  try {
    const out = await api("/employees/upload", "POST", { csv: await file.text() });
    state.people = { employees: out.employees };
    drawPeople();
    said.replaceChildren(el("section", { class: "sheet upload-said" },
      el("p", {}, el("strong", {}, `${out.kept} employee${out.kept === 1 ? "" : "s"} added or updated.`), out.problems.length ? " These rows were left out:" : ""),
      out.problems.length ? el("ul", { class: "points" }, out.problems.map((p) => el("li", {}, icon("alert"), el("span", {}, p)))) : null));
  } catch (err) {
    said.replaceChildren(el("p", { class: "error", role: "alert" }, err.status === 422 && err.message === "That did not work. Try again." ? "That file could not be read. Save it as CSV and try again." : err.message));
  }
}

// ---------- the rules ----------
function rulesPage() {
  const { rules, laws } = state.rules;
  const policies = lines(rules.policies, { label: "Policy", add: "Add a policy", max: 30 });
  const details = Object.fromEntries(Object.keys(ISSUE).map((k) => [k, lines(rules.details[k] || [], { label: `Detail for ${ISSUE[k]}`, add: "Add a detail", max: 10 })]));
  const said = el("p", { class: "muted small", role: "status" });
  const error = el("p", { class: "error", role: "alert", hidden: true });
  const save = el("button", { class: "btn-primary", type: "submit" }, "Save");
  const bar = el("div", { class: "save-bar", hidden: true }, save, error, said);
  return el("form", {
    class: "rules", novalidate: true,
    onchange: () => { if (state.dirty) { bar.hidden = false; save.hidden = false; said.textContent = ""; } },
    onsubmit: (e) => {
      e.preventDefault();
      busy(save, async () => {
        error.hidden = true;
        try {
          state.rules = await api("/rules", "PUT", { policies: policies.read(), details: Object.fromEntries(Object.entries(details).map(([k, d]) => [k, d.read()])) });
          state.dirty = false;
          save.hidden = true;
          said.textContent = "Saved. New complaints are checked against these.";
        } catch (err) { error.textContent = err.message; error.hidden = false; }
      });
    },
  },
  el("div", {}, el("h1", {}, "Settings"), el("p", {}, "The rules every new complaint is checked against.")),
  el("section", {}, el("h2", {}, "Company policies"), policies.node),
  el("section", {}, el("h2", {}, "Details you need"), el("p", { class: "muted" }, "If one is missing, you're asked to approve a call."),
    el("div", { class: "kinds" }, Object.entries(details).map(([k, d]) => el("details", { "data-key": k, ontoggle: () => d.fit() }, el("summary", {}, kind({ issue: k }), ISSUE[k], el("span", { class: "muted" }, String((rules.details[k] || []).length))), el("div", { class: "inside" }, d.node))))),
  el("section", {}, el("h2", {}, "Labour law"), el("p", { class: "muted" }, "Already included. Ask your lawyer to check these before you rely on them."),
    el("ul", { class: "points" }, laws.map((l) => el("li", {}, icon("shield"), el("span", {}, l.text, el("span", { class: "sub" }, l.source)))))),
  bar);
}

start();
