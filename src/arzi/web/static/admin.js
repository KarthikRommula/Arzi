// Arzi Admin portal (/admin): the password sign-in, then three sections, each with its own
// address: Overview (/admin), Costs (/admin/costs) and System (/admin/system). On Costs a source
// filter (?source=) is in the address. Every figure appears once, in one section. All figures are
// aggregated by the server; nothing here names a caller. Server text goes in with textContent.

import { busy, loadError, loadingBlock, startBusy } from "./loader.js";

const $ = (id) => document.getElementById(id);
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const CHANNELS = [
  { key: "web", label: "Web", color: () => css("--chart-web") },
  { key: "phone", label: "Telephony", color: () => css("--chart-phone") },
  { key: "test", label: "Test", color: () => css("--chart-test") },
];
const ISSUE = {
  unpaid_wages: "Unpaid wages", fired_without_notice: "Fired without notice",
  pf_esi_not_deposited: "PF / ESI not deposited", injury_at_work: "Injury at work",
  underpaid: "Underpaid / no overtime", pension_delay: "Pension delay", other: "Other (work)",
  electricity: "Electricity", gov_benefit: "Government scheme", public_service: "Public service",
};
const LANGUAGE = { en: "English", hi: "Hindi", te: "Telugu", ta: "Tamil", kn: "Kannada" };
const VIEWS = {
  overview: { path: "/admin", title: "Overview" },
  costs: { path: "/admin/costs", title: "Costs" },
  system: { path: "/admin/system", title: "System" },
};

const num = (n) => Number(n || 0).toLocaleString("en-IN");
const rupees = (v) => "₹" + Number(v || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const wholeRupees = (v) => "₹" + Math.round(Number(v || 0)).toLocaleString("en-IN");
const shortRupees = (v) => (Number(v) >= 100 ? wholeRupees(v) : rupees(v));
const pct = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0) + "%";
const plural = (n, word) => `${num(n)} ${word}${n === 1 ? "" : "s"}`;
const duration = (s) => (s == null ? "–" : s < 60 ? `${Math.round(s)}s` : `${Math.floor(s / 60)}m ${String(Math.round(s % 60)).padStart(2, "0")}s`);
const dayLabel = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
const phoneDisplay = (p) => {
  const d = String(p || "").replace(/^\+91/, "");
  if (!/^\d{10}$/.test(d)) return p || "–";
  return d.startsWith("80") ? `+91 80 ${d.slice(2, 6)} ${d.slice(6)}` : `+91 ${d.slice(0, 5)} ${d.slice(5)}`;
};
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null) node.append(c instanceof Node ? c : String(c));
  return node;
}

// ---------- where we are: the section from the path, the source filter from ?source= ----------
const state = { data: null };
function currentView() {
  const name = location.pathname.replace(/\/+$/, "").split("/")[2] || "overview";
  return VIEWS[name] ? name : "overview";
}
function currentSource() {
  const s = new URLSearchParams(location.search).get("source");
  return ["sarvam", "aws"].includes(s) ? s : null;
}
function go(view, source = view === "costs" ? currentSource() : null) {
  const q = new URLSearchParams();
  if (source && view === "costs") q.set("source", source);
  const url = VIEWS[view].path + (q.size ? `?${q}` : "");
  if (location.pathname + location.search !== url) history.pushState(null, "", url);
  route();
}
addEventListener("popstate", () => route());

// ---------- sign in ----------
function show(which) {
  $("boot").hidden = true;
  $("signin").hidden = which !== "signin";
  $("dash").hidden = which !== "dash";
}
async function start() {
  let session = { signed_in: false, set_up: true };
  try { session = await (await fetch("/api/admin/session")).json(); } catch { /* offline: show sign in */ }
  if (session.signed_in) { show("dash"); await route(); return; }
  show("signin");
  if (!session.set_up) {
    $("signinLead").textContent = "The portal is not set up yet: its password (ARZI_ADMIN_PASSWORD) is not set on the server.";
    $("signinLead").hidden = false;
    $("password").disabled = true;
    $("signinBtn").disabled = true;
    return;
  }
  $("password").focus();
}
$("signinForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const error = $("signinError");
  busy($("signinBtn"), async () => { // a second Enter while it works does nothing
    error.hidden = true;
    try {
      const res = await fetch("/api/admin/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: $("password").value }),
      });
      if (res.ok) { $("password").value = ""; show("dash"); state.loadedFor = undefined; route(); return; }
      error.textContent = { 401: "That password is not right.", 429: "Too many tries. Wait 15 minutes and try again.", 503: "The portal is not set up yet." }[res.status] || "Could not sign in. Try again.";
    } catch {
      error.textContent = "Could not reach the server. Check the connection.";
    }
    error.hidden = false;
    $("password").select();
  });
});
$("signOut").addEventListener("click", async () => {
  await fetch("/api/admin/logout", { method: "POST" }).catch(() => {});
  destroyCharts();
  state.data = null;
  show("signin");
  $("password").focus();
});

// ---------- the shell: sidebar links, the source filter, refresh ----------
for (const a of document.querySelectorAll(".side-nav a")) {
  a.addEventListener("click", (e) => {
    if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // a new tab is the browser's
    e.preventDefault();
    go(a.dataset.view);
  });
}
for (const b of document.querySelectorAll("#sources button")) {
  b.addEventListener("click", () => go("costs", b.dataset.source || null));
}
$("refresh").addEventListener("click", () => { state.loadedFor = undefined; route(); });

async function route() {
  if ($("dash").hidden) return;
  const view = currentView();
  for (const a of document.querySelectorAll(".side-nav a")) {
    if (a.dataset.view === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  $("sources").hidden = view !== "costs";
  for (const b of document.querySelectorAll("#sources button")) b.setAttribute("aria-pressed", String(b.dataset.source === (currentSource() ?? "")));
  for (const section of document.querySelectorAll(".view")) section.hidden = section.dataset.view !== view;
  $("viewTitle").textContent = VIEWS[view].title;
  document.title = `${VIEWS[view].title} · Arzi Admin portal`;
  if (!state.loadedFor) {
    if (!(await load(view))) return;
  }
  render(view);
}

// Fetch the figures. The first load shows a loading block where the section will be;
// a later one keeps the figures in place, dimmed, while the refresh icon turns. A failure says so
// and offers Try again (older figures stay visible under it).
const ticket = { n: 0 };
async function load(view) {
  const mine = ++ticket.n;
  const first = !state.data;
  const slot = $("viewState");
  if (first) {
    for (const section of document.querySelectorAll(".view")) section.hidden = true;
    slot.replaceChildren(loadingBlock("Loading the figures"));
    slot.hidden = false;
  } else {
    slot.hidden = true;
    $("dash").classList.add("loading");
  }
  // with figures on screen, the refresh button shows the ring while a load is on its way
  ticket.stop?.();
  ticket.stop = first ? () => {} : startBusy($("refresh"));
  let outcome;
  try {
    const res = await fetch("/api/admin/analytics");
    outcome = res.status === 401 ? "signed-out" : res.ok ? { data: await res.json() } : "failed";
  } catch { outcome = "failed"; }
  if (mine !== ticket.n) return false; // a newer request is on its way; it finishes the job
  ticket.stop();
  $("dash").classList.remove("loading");
  if (outcome === "signed-out") { show("signin"); $("password").focus(); return false; }
  if (outcome === "failed") {
    const note = loadError(first ? "Could not load the figures. Check the connection." : "Could not refresh the figures. These are from before.",
      "Try again", () => { state.loadedFor = undefined; route(); }, "btn-primary");
    note.classList.toggle("compact", !first); // above figures already on screen: one quiet row
    slot.replaceChildren(note);
    slot.hidden = false;
    if (!first) for (const section of document.querySelectorAll(".view")) section.hidden = section.dataset.view !== view;
    return false;
  }
  slot.hidden = true;
  state.data = outcome.data;
  state.loadedFor = true;
  for (const section of document.querySelectorAll(".view")) section.hidden = section.dataset.view !== view;
  return true;
}

function render(view) {
  const data = state.data;
  if (!data) return;
  const a = data.analytics;
  $("lineNumber").textContent = phoneDisplay(data.helpline);
  $("sideLine").href = "tel:" + data.helpline;
  $("updated").textContent = "Updated " + new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
  destroyCharts(); // charts draw only in the visible section (a hidden one has no width)
  if (view === "overview") renderOverview(a, data);
  else if (view === "costs") renderCosts(a, data);
  else renderSystem(a, data);
}

function stat(label, value, extra) {
  return el("div", { class: "stat" }, el("dt", {}, label), el("dd", {}, value), extra ? el("dd", { class: "stat-extra" }, extra) : null);
}

// ---------- Overview ----------
// AWS's service names, said as what each does for Arzi
const AWS_NAMES = {
  "Amazon Lightsail": "Lightsail · website and server",
  "Amazon EC2 Container Registry (ECR)": "ECR · release images",
  "Amazon DynamoDB": "DynamoDB · call records",
};
const awsName = (service) => AWS_NAMES[service] || service.replace(/^Amazon /, "");

// what each source cost: Sarvam (the calls, the number's rent, API use outside calls), AWS (from
// Cost Explorer, 0 when it could not be read) and other (the domain, and the SMS as Fast2SMS
// debited them).
function sources(spend, extras, aws, sms) {
  if (!spend || !extras) return null;
  return {
    sarvam: Number(spend.total) + Number(extras.sarvam),
    aws: aws ? Number(aws.inr) : 0,
    other: Number(extras.other) + (sms ? Number(sms.inr) : 0),
  };
}
function sum(s, { sarvam = true, aws = true, other = true } = {}) {
  return s ? (sarvam ? s.sarvam : 0) + (aws ? s.aws : 0) + (other ? s.other : 0) : null;
}
function renderOverview(a, data) {
  const now = sources(a.spend, data.extras, data.aws, data.sms);
  $("ledgerFigure").textContent = rupees(sum(now));
  $("ledgerNote").textContent = `Everything spent since ${dayLabel(data.since)}`;
  $("ledgerParts").replaceChildren(
    el("span", {}, `Sarvam ${rupees(now.sarvam)}`),
    el("span", {}, data.aws ? `AWS ${rupees(now.aws)}` : "AWS not available"),
    el("span", {}, `Other ${rupees(now.other)}`),
  );
  $("overviewStats").replaceChildren(
    stat("Calls", num(a.calls), `from ${plural(a.callers, "caller")}`),
    stat("Letters written", num(a.letters)),
    stat("Talk time", `${num(Math.round(a.seconds / 60))} min`, `${duration(a.avg_seconds)} a call on average`),
  );
  renderDayTable(a.by_day);
  if (window.ApexCharts) renderDays(a.by_day); else empty("dayChart", "The chart could not load. Check the connection and refresh.");
  const ch = a.channels;
  rank("channelList", CHANNELS.map((c) => ({ name: c.label, value: ch[c.key].calls, dot: c.key })), { keepOrder: true });
  const o = a.outcomes;
  const finished = o.letter_created + o.details_collected + o.dropped;
  rank("outcomeList", [
    { name: "Letter written", value: o.letter_created }, { name: "Details only", value: o.details_collected }, { name: "Dropped", value: o.dropped },
  ], { keepOrder: true, share: finished, emptyText: "No finished calls" });
  rank("kindList", a.issues.map((i) => ({ name: ISSUE[i.key] || i.key, value: i.calls })), { emptyText: "None recorded" });
  rank("langList", a.languages.map((l) => ({ name: LANGUAGE[l.key] || l.key, value: l.calls })), { emptyText: "None recorded" });
}

// a ranked list: the name, a thin bar in ink, one number at the end (a share where asked)
function rank(id, rows, { keepOrder = false, share = 0, emptyText = "Nothing yet" } = {}) {
  const list = keepOrder ? rows : [...rows].sort((x, y) => y.value - x.value);
  if (!list.some((r) => r.value)) { $(id).replaceChildren(el("li", { class: "rank-empty" }, emptyText)); return; }
  const max = Math.max(...list.map((r) => r.value));
  $(id).replaceChildren(...list.map((r) => el("li", {},
    el("span", { class: "rank-name" }, r.dot ? el("i", { class: `dot ${r.dot}`, "aria-hidden": "true" }) : null, r.name),
    el("span", { class: "rank-value" }, share ? pct(r.value, share) : num(r.value)),
    el("span", { class: "rank-track", "aria-hidden": "true" }, el("span", { class: "rank-fill", style: `width:${max ? (r.value / max) * 100 : 0}%` })))));
}

// ---------- Costs ----------
function renderCosts(a, data) {
  const source = currentSource(); // null = all, "sarvam" or "aws"
  const withSarvam = source !== "aws", withAws = source !== "sarvam";
  const aws = data.aws;
  const pick = { sarvam: withSarvam, aws: withAws, other: source === null }; // the domain and SMS: All only
  const total = sum(sources(a.spend, data.extras, aws, data.sms), pick);
  const extra = Object.fromEntries(data.extras.lines.map((x) => [x.key, x]));
  const per1k = (x) => `${num(x.count)} characters × ${rupees(x.price)} per 1,000`;
  // a fee is taken in full on its charge day: say when, or when it is next due
  const fee = (x, every) => `${rupees(x.price)} a ${every} · ${x.charged.length ? "charged " + x.charged.map(dayLabel).join(", ") : x.next_charge ? "next on " + dayLabel(x.next_charge) : "not charged"}`;
  const agent = Number(a.spend.agent), phone = Number(a.spend.phone);
  $("receiptPeriod").textContent = `Since ${dayLabel(data.since)}`;
  const line = (what, detail, amount) => el("tr", {}, el("th", { scope: "row" }, what, el("span", {}, detail)), el("td", {}, rupees(amount)));
  const group = (name) => el("tr", { class: "receipt-group" }, el("th", { scope: "rowgroup", colspan: "2" }, name));
  const sarvamLines = [
    group("Sarvam"),
    line("AI agent", `${plural(a.calls - a.uncosted - a.in_progress, "call")} · ${num(Math.round(a.seconds / 60))} min of talk, as Sarvam charged${a.uncosted ? ` · ${plural(a.uncosted, "call")} waiting for Sarvam's cost` : ""}`, agent),
    line("Phone line", `${plural(a.channels.phone.calls, "phone call")}, as Sarvam charged`, phone),
    line("Phone number rent", fee(extra.number, "month"), extra.number.inr),
    line("Voice on the website", per1k(extra.tts), extra.tts.inr),
    line("Transliterate", per1k(extra.transliterate), extra.transliterate.inr),
  ];
  const otherLines = [
    group("Other"),
    line("Domain arzi.online", fee(extra.domain, "year"), extra.domain.inr),
    data.sms
      ? line("SMS · Fast2SMS", `${num(data.sms.messages)} sent · ${num(data.sms.delivered)} delivered`, data.sms.inr)
      : el("tr", {}, el("th", { scope: "row", colspan: "2", class: "receipt-missing" }, "SMS could not be read from Fast2SMS")),
  ];
  const awsLines = [
    group("AWS"),
    ...(aws
      ? (aws.services.length
        ? aws.services.map((s) => line(awsName(s.service), Number(s.usd) > 0 ? `$${Number(s.usd).toFixed(2)}` : "under $0.01", s.inr))
        : [line("No AWS cost yet", "", 0)])
      : [el("tr", {}, el("th", { scope: "row", colspan: "2", class: "receipt-missing" }, "Could not be read from AWS Cost Explorer"))]),
  ];
  $("receiptLines").replaceChildren(...(withSarvam ? sarvamLines : []), ...(withAws ? awsLines : []), ...(pick.other ? otherLines : []));
  $("receiptTitle").textContent = { sarvam: "Sarvam spend", aws: "AWS spend" }[source] || "Spend";
  // the Sarvam unit costs and the projection do not apply to AWS alone
  $("costStats").hidden = !withSarvam;
  $("projPanel").hidden = !withSarvam;

  $("receiptTotal").textContent = rupees(total);
  $("receiptChange").replaceChildren(
    (!withAws ? "Sarvam's published prices, before GST" : aws ? `AWS in rupees at ₹${Number(aws.rate).toFixed(2)} per $, from Cost Explorer (up to a day late)` : "The AWS cost could not be read"));
  const talk = a.seconds / 60;
  const perMinute = talk ? Number(a.spend.total) / talk : null;
  $("costStats").replaceChildren(
    stat("Cost per letter", a.cost_per_letter != null ? rupees(a.cost_per_letter) : "–", a.cost_per_letter == null ? "No letters yet" : null),
    stat("Cost per call", a.cost_per_call != null ? rupees(a.cost_per_call) : "–"),
    stat("Cost per talk minute", perMinute != null ? rupees(perMinute) : "–"),
  );
  renderProjection(a);
  if (window.ApexCharts) renderSpend(a.by_day, withSarvam ? data.extras.by_day : null, withAws ? aws : null, pick.other ? { extras: data.extras.by_day, sms: data.sms?.by_day || [] } : null); else empty("spendChart", "The chart could not load. Check the connection and refresh.");
}

// ---------- projection: the averages so far at a chosen monthly volume ----------
function renderProjection(a) {
  const input = $("projCalls");
  const drawStats = () => {
    const n = Math.max(0, Math.round(Number(input.value) || 0));
    const perCall = a.cost_per_call != null ? Number(a.cost_per_call) : null;
    const rate = a.calls ? a.letters / a.calls : 0;
    const hours = a.avg_seconds != null ? Math.round((n * a.avg_seconds) / 3600) : null;
    $("projStats").replaceChildren(
      stat("Spend a month", perCall != null ? wholeRupees(n * perCall) : "–"),
      stat("Spend a year", perCall != null ? wholeRupees(n * perCall * 12) : "–"),
      stat("Letters a month", num(Math.round(n * rate))),
      stat("Talk time a month", hours != null ? `${num(hours)} hours` : "–"),
    );
  };
  input.oninput = drawStats;
  drawStats();
}// ---------- System ----------
function renderSystem(a, data) {
  $("stackRows").replaceChildren(...data.stack.map((item, i, all) => el("tr", {},
    el("th", { scope: "row" }, i === 0 || all[i - 1].area !== item.area ? item.area : ""),
    el("td", {}, item.name), el("td", {}, item.role))));
}

// ---------- charts (ApexCharts), styled with Arzi's tokens ----------
const charts = [];
function destroyCharts() { while (charts.length) charts.pop().destroy(); }
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
function base(type, height) {
  return {
    chart: {
      type, height, fontFamily: css("--font-sans"), foreColor: css("--color-muted"),
      toolbar: { show: false }, zoom: { enabled: false }, parentHeightOffset: 0,
      animations: { enabled: !reduceMotion, speed: 400 },
    },
    grid: { borderColor: css("--chart-grid"), strokeDashArray: 0, padding: { left: 8, right: 8 } },
    dataLabels: { enabled: false },
    legend: { fontSize: "14px", labels: { colors: css("--color-ink-2") }, markers: { size: 5, shape: "circle" }, itemMargin: { horizontal: 8, vertical: 4 } },
    tooltip: { theme: "dark", style: { fontSize: "14px", fontFamily: css("--font-sans") } },
    states: { hover: { filter: { type: "lighten" } }, active: { filter: { type: "none" } } },
  };
}
function draw(id, options, summary) {
  const node = $(id);
  node.replaceChildren();
  node.setAttribute("aria-label", summary); // what a screen reader hears for the whole chart
  const chart = new window.ApexCharts(node, options);
  charts.push(chart);
  chart.render();
}
// a total on each bar's cap only when every bar has room for it (else they run into each other)
const roomFor = (id, bars, px) => bars <= 14 && $(id).clientWidth / Math.max(1, bars) >= px;
function empty(id, text) { $(id).replaceChildren(el("p", { class: "empty" }, text)); }

// calls per day: columns stacked by channel (the one place several hues are needed, to tell the
// channels apart), a 2px surface gap, 4px rounded tops, the day's total on the cap
function renderDays(days) {
  if (!days.length) { empty("dayChart", "No calls yet"); return; }
  const opts = base("bar", 300);
  Object.assign(opts.chart, { stacked: true });
  draw("dayChart", {
    ...opts,
    series: CHANNELS.map((c) => ({ name: c.label, data: days.map((d) => d[c.key]) })),
    colors: CHANNELS.map((c) => c.color()),
    fill: { opacity: 1 },
    stroke: { show: true, width: 2, colors: [css("--color-surface")] },
    plotOptions: { bar: {
      columnWidth: days.length < 4 ? "12%" : "44%", borderRadius: 4, borderRadiusApplication: "end", borderRadiusWhenStacked: "last",
      dataLabels: { total: { enabled: roomFor("dayChart", days.length, 32), offsetY: -6, formatter: (v) => num(v), style: { fontSize: "13px", fontWeight: 500, color: css("--color-ink") } } },
    } },
    xaxis: { categories: days.map((d) => dayLabel(d.day)), axisBorder: { show: false }, axisTicks: { show: false } },
    yaxis: { min: 0, forceNiceScale: true, labels: { formatter: (v) => num(Math.round(v)) } },
    legend: { ...opts.legend, position: "top", horizontalAlign: "right" },
    tooltip: { ...opts.tooltip, shared: true, intersect: false, y: { formatter: (v) => plural(v, "call") } },
  }, `Calls per day by channel: ${days.map((d) => `${dayLabel(d.day)} ${d.web + d.phone + d.test}`).join(", ")}.`);
}

// spend per day: Sarvam (navy, it leads: the calls, plus the number's rent on the day it is taken and
// the API use outside calls), AWS (a quiet grey) and Other (clay: the domain and the SMS, in All
// only) stacked by day, the day's total on the cap. The source filter leaves the rest out.
function renderSpend(days, sarvamExtras, aws, other) {
  const withSarvam = sarvamExtras !== null;
  const sarvam = new Map(withSarvam ? (sarvamExtras || []).map((d) => [d.day, Number(d.sarvam)]) : []);
  if (withSarvam) for (const d of days) sarvam.set(d.day, (sarvam.get(d.day) || 0) + Number(d.spend));
  const cloud = new Map((aws?.by_day || []).map((d) => [d.day, Number(d.inr)]));
  const rest = new Map(other ? other.extras.map((d) => [d.day, Number(d.other)]) : []);
  if (other) for (const d of other.sms) rest.set(d.day, (rest.get(d.day) || 0) + Number(d.inr));
  const all = [...new Set([...sarvam.keys(), ...cloud.keys(), ...rest.keys()])].sort();
  if (!all.length) { empty("spendChart", "No spend yet"); return; }
  const series = [];
  const colors = [];
  if (withSarvam) { series.push({ name: "Sarvam", data: all.map((d) => sarvam.get(d) || 0) }); colors.push(css("--chart-bar")); }
  if (aws) { series.push({ name: "AWS", data: all.map((d) => cloud.get(d) || 0) }); colors.push(css("--color-line-strong")); }
  if (other) { series.push({ name: "Other", data: all.map((d) => rest.get(d) || 0) }); colors.push(css("--chart-other")); }
  const opts = base("bar", 280);
  Object.assign(opts.chart, { stacked: true });
  draw("spendChart", {
    ...opts,
    series, colors,
    fill: { opacity: 1 },
    stroke: { show: true, width: 2, colors: [css("--color-surface")] },
    plotOptions: { bar: {
      columnWidth: all.length < 4 ? "12%" : "44%", borderRadius: 4, borderRadiusApplication: "end", borderRadiusWhenStacked: "last",
      dataLabels: { total: { enabled: roomFor("spendChart", all.length, 56), offsetY: -6, formatter: (v) => shortRupees(v), style: { fontSize: "13px", fontWeight: 500, color: css("--color-ink") } } },
    } },
    xaxis: { categories: all.map(dayLabel), axisBorder: { show: false }, axisTicks: { show: false } },
    yaxis: { min: 0, forceNiceScale: true, labels: { formatter: (v) => wholeRupees(v) } },
    legend: { ...opts.legend, show: series.length > 1, position: "top", horizontalAlign: "right" },
    tooltip: { ...opts.tooltip, shared: true, intersect: false, y: { formatter: (v) => rupees(v) } },
  }, `Spend per day: ${all.map((d) => `${dayLabel(d)} ${rupees((sarvam.get(d) || 0) + (cloud.get(d) || 0) + (rest.get(d) || 0))}`).join(", ")}.`);
}

// the accessible twin of the calls-per-day chart
function renderDayTable(days) {
  const table = el("table", {},
    el("thead", {}, el("tr", {}, ["Day", "Web", "Telephony", "Test", "Total", "Spend"].map((h) => el("th", { scope: "col" }, h)))),
    el("tbody", {}, days.map((d) => el("tr", {}, el("th", { scope: "row" }, dayLabel(d.day)),
      el("td", {}, num(d.web)), el("td", {}, num(d.phone)), el("td", {}, num(d.test)),
      el("td", {}, num(d.web + d.phone + d.test)), el("td", {}, rupees(d.spend))))));
  $("dayTable").replaceChildren(table);
}
$("tableToggle").addEventListener("click", (e) => {
  const on = e.currentTarget.getAttribute("aria-pressed") !== "true";
  e.currentTarget.setAttribute("aria-pressed", String(on));
  e.currentTarget.setAttribute("aria-label", on ? "Show as a chart" : "Show as a table");
  $("dayTable").hidden = !on;
  $("dayChart").hidden = on;
});

start();
