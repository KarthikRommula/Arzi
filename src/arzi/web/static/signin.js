// The password card both portals open with (styles in signin.css).
//   signedIn(api, title)  resolves once this browser is signed in to the portal whose API is `api`
//                         ("/api/admin" or "/api/company"), showing the card until it is
//   signOut(api)          ends the session and shows the card again
//   onSignedOut()         what a page does when its API answers 401 (the session ran out)

import { busy } from "./loader.js";

function node(tag, attrs = {}, ...children) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) n.setAttribute(k, v === true ? "" : v);
  n.append(...children.filter((c) => c != null));
  return n;
}

export async function signedIn(api, title) {
  let session = { signed_in: false, set_up: true };
  try { session = await (await fetch(`${api}/session`)).json(); } catch { /* offline: show the card */ }
  if (session.signed_in) return;
  await new Promise((done) => card(api, title, session.set_up, done));
}

function card(api, title, setUp, done) {
  const password = node("input", { id: "signinPassword", name: "password", type: "password", autocomplete: "current-password", required: true, disabled: !setUp });
  const error = node("p", { class: "signin-error", role: "alert", hidden: true });
  const button = node("button", { class: "signin-btn", type: "submit", disabled: !setUp }, "Sign in");
  const form = node("form", { class: "signin-card", novalidate: true },
    node("p", { class: "signin-name" }, title),
    node("h1", { class: "signin-title" }, "Sign in"),
    node("p", { class: "signin-lead" }, setUp ? "Enter the portal's password." : "This portal has no password yet, so it stays closed."),
    node("label", { for: "signinPassword" }, "Password"), password, error, button);
  const screen = node("main", { class: "signin", id: "signin" }, form);
  document.body.prepend(screen);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (!password.value) { error.textContent = "Enter the password."; error.hidden = false; password.focus(); return; }
    busy(button, async () => { // a second Enter while it works does nothing
      error.hidden = true;
      let res;
      try {
        res = await fetch(`${api}/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: password.value }) });
      } catch { res = null; }
      if (res?.ok) { screen.remove(); done(); return; }
      error.textContent = { 401: "That password is not right.", 429: "Too many tries. Wait 15 minutes and try again.", 503: "This portal has no password yet." }[res?.status] || "Could not sign in. Check the connection.";
      error.hidden = false;
      password.select();
    });
  });
  if (setUp) password.focus();
}

export async function signOut(api) {
  await fetch(`${api}/logout`, { method: "POST" }).catch(() => {});
  location.reload(); // the page opens again at its card
}

export const onSignedOut = () => location.reload();
