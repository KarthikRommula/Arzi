// "My letters": the calls filed under a phone number, from the server, and opening one of them.
// Each letter is a link to its own address, /app/letters/<call id> (screens.js routes it here).
import { t } from "./i18n.js";
import { $, app, icon, setStatus, cleanPhone, rememberPhone } from "./state.js";
import { show } from "./screens.js";
import { loadError, loadingBlock } from "./loader.js";

// a loading or error state in the list's own place
function listState(node) {
  const li = document.createElement("li");
  li.className = "list-state";
  li.append(node);
  $("historyList").replaceChildren(li);
}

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
  list.className = "rows";
  listState(loadingBlock(t(app.lang, "loading"), { quiet: true }));
  let calls;
  try {
    const res = await fetch(`/api/users/${encodeURIComponent("+91" + digits)}/calls`);
    if (res.ok) calls = await res.json();
    else if (res.status === 404) calls = []; // a number with no calls yet
  } catch { /* offline: say so below */ }
  if (!calls) { listState(loadError(t(app.lang, "loadFailed"), t(app.lang, "tryAgain"), renderHistory)); return; }
  list.replaceChildren();
  const withLetters = calls.filter((c) => c.subject);
  $("historyEmpty").hidden = withLetters.length > 0;
  list.className = "rows";
  for (const c of withLetters) {
    const li = document.createElement("li");
    const btn = document.createElement("a");
    btn.className = "row";
    btn.href = `/app/letters/${encodeURIComponent(c.call_id)}`;
    btn.innerHTML = `<span class="tile t-lilac" aria-hidden="true">${icon("d-letter", "icon")}</span>`;
    const main = document.createElement("span");
    main.className = "row-main";
    const title = document.createElement("span");
    title.className = "row-title";
    title.textContent = c.subject.replace(/^(Subject|विषय):\s*/, "");
    const sub = document.createElement("span");
    sub.className = "row-sub";
    sub.textContent = [new Date(c.started_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }),
      `${{ web: "Web", phone: "Telephony", test: "Test" }[c.channel] || "Unknown"} call`].join(" · ");
    main.append(title, sub);
    btn.appendChild(main);
    btn.insertAdjacentHTML("beforeend", '<span class="chev"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></span>');
    li.append(btn);
    list.appendChild(li);
  }
}
/** Open one letter by its call id (its address is /app/letters/<call id>). A call without a
 * letter, or one that cannot be found, falls back to the My letters list; one that could not be
 * loaded says so and can be tried again. */
export async function openStoredLetter(callId) {
  // the letter screen opens at once with the ring on the paper; the letter fills it when it comes
  app.current = null;
  show("letter");
  $("paper").replaceChildren(loadingBlock(t(app.lang, "loading"), { quiet: true }));
  let call = null;
  let failed = false;
  const digits = cleanPhone(app.phone); // the number typed on My letters proves the letter is theirs
  try {
    const res = digits ? await fetch(`/api/users/${encodeURIComponent("+91" + digits)}/calls/${encodeURIComponent(callId)}`) : null;
    if (res?.ok) call = await res.json();
    else if (res && res.status !== 404) failed = true;
  } catch { failed = true; }
  if (app.screen !== "letter" || !location.pathname.endsWith(`/${callId}`)) return; // already left
  if (failed) {
    $("paper").replaceChildren(loadError(t(app.lang, "loadFailed"), t(app.lang, "tryAgain"), () => openStoredLetter(callId)));
    return;
  }
  if (!call?.letter) {
    history.replaceState(null, "", "/app/letters");
    show("history");
    return;
  }
  app.current = {
    state: { language: app.lang }, letter: { ...call.letter, where_to_submit: call.where_to_submit },
    ui: {}, turns: [], done: true,
  };
  setStatus("", $("letterStatus")); // an old letter: no call, so no turn line
  show("letter");
}
