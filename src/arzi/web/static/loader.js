// Arzi's loading states (styles in loader.css), shared by the app and the Admin portal.
//   loadingBlock(label, { quiet })  the ring where content is coming; label is heard (and shown
//                                   unless quiet: the app's own screens speak in icons)
//   loadError(text, retryLabel, retry)  a wait that failed, with a way to try again
//   busy(button, work)              runs work() with the button marked busy; a second press while
//                                   it works does nothing. Returns work()'s result.

export function loadingBlock(label, { quiet = false } = {}) {
  const block = document.createElement("div");
  block.className = "loading-block";
  block.setAttribute("role", "status");
  const ring = document.createElement("span");
  ring.className = "loader";
  ring.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = quiet ? "loading-label quiet" : "loading-label";
  text.textContent = label;
  block.append(ring, text);
  return block;
}

export function loadError(text, retryLabel, retry, buttonClass = "pill") {
  const box = document.createElement("div");
  box.className = "load-error";
  box.setAttribute("role", "alert");
  const p = document.createElement("p");
  p.textContent = text;
  const again = document.createElement("button");
  again.type = "button";
  again.className = buttonClass;
  again.textContent = retryLabel;
  again.addEventListener("click", retry);
  box.append(p, again);
  return box;
}

const RING_AFTER_MS = 500; // --dur-slow: a quicker answer never shows the ring

/** Mark a button busy now and show its ring if the work is still going after half a second.
 * Returns the function that ends it. */
export function startBusy(button) {
  if (!button.querySelector(":scope > .loader")) {
    const ring = document.createElement("span");
    ring.className = "loader";
    ring.setAttribute("aria-hidden", "true");
    button.prepend(ring);
  }
  button.setAttribute("aria-busy", "true");
  const timer = setTimeout(() => button.setAttribute("data-ring", ""), RING_AFTER_MS);
  return () => {
    clearTimeout(timer);
    button.removeAttribute("aria-busy");
    button.removeAttribute("data-ring");
  };
}

export async function busy(button, work) {
  if (!button || button.getAttribute("aria-busy") === "true") return undefined;
  const stop = startBusy(button);
  try {
    return await work();
  } finally {
    stop();
  }
}
