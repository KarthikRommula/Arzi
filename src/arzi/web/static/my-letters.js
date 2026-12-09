// "My letters": the calls filed under a phone number, from the server, and opening one of them.
import { t } from "./i18n.js";
import { tone } from "./sound.js";
import { $, app, icon, setStatus, cleanPhone, rememberPhone } from "./state.js";
import { show } from "./screens.js";

export async function renderHistory() {
  const list = $("historyList");
  list.innerHTML = "";
  const digits = cleanPhone($("lookupInput").value || app.phone);
  const empty = $("historyEmpty");
  empty.hidden = true;
  if (!digits) {
    $("historyEmptyTitle").textContent = t(app.lang, "lookupHint");
    $("historyEmptySub").textContent = "";
    empty.hidden = false;
    return;
  }
  $("historyEmptyTitle").textContent = t(app.lang, "noHistory");
  $("historyEmptySub").textContent = t(app.lang, "emptyLetters");
  rememberPhone(digits);
  let calls = [];
  try {
    const res = await fetch(`/api/users/${encodeURIComponent("+91" + digits)}/calls`);
    if (res.ok) calls = await res.json();
  } catch { /* offline: show nothing */ }
  const withLetters = calls.filter((c) => c.subject);
  $("historyEmpty").hidden = withLetters.length > 0;
  list.className = "rows";
  for (const c of withLetters) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.className = "row";
    btn.innerHTML = `<span class="tile t-lilac" aria-hidden="true">${icon("d-letter", "icon")}</span>`;
    const main = document.createElement("span");
    main.className = "row-main";
    const title = document.createElement("span");
    title.className = "row-title";
    title.textContent = c.subject.replace(/^(Subject|विषय):\s*/, "");
    const sub = document.createElement("span");
    sub.className = "row-sub";
    sub.textContent = [new Date(c.started_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }),
      c.channel === "phone" ? "Phone call" : "Website"].join(" · ");
    main.append(title, sub);
    btn.appendChild(main);
    btn.insertAdjacentHTML("beforeend", '<span class="chev"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></span>');
    btn.addEventListener("click", () => openStoredLetter(c.call_id));
    li.append(btn);
    list.appendChild(li);
  }
}
async function openStoredLetter(callId) {
  tone("tap");
  const res = await fetch(`/api/calls/${encodeURIComponent(callId)}`);
  if (!res.ok) return;
  const call = await res.json();
  if (!call.letter) return;
  app.current = {
    state: { language: app.lang }, letter: { ...call.letter, where_to_submit: call.where_to_submit },
    ui: {}, turns: [], done: true,
  };
  setStatus("", $("letterStatus")); // an old letter: no call, so no turn line
  show("letter");
}
