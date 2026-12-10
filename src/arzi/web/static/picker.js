// A drop-down in Arzi's own style, in place of the browser's (styles in company.css, .pick).
// picker({ label, value, options: [{ value, text, code, count }], onchange }) returns
//   { node, value (get and set), setOptions(options) }.
// Keyboard: arrows, Home, End and typing the first letters move; Enter or Space picks; Escape
// closes. The focus stays on the button, and a screen reader hears it as a list to choose from.

let made = 0;
const part = (tag, cls, text = "") => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.textContent = text;
  return node;
};
function sprite(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#lu-${name}`);
  svg.append(use);
  return svg;
}

export function picker({ label, value, options, onchange }) {
  const id = `pick-${++made}`;
  const node = part("div", "pick");
  const btn = part("button", "pick-btn");
  const said = part("span", "pick-said");
  const list = part("ul", "pick-list");
  btn.type = "button";
  btn.append(said, sprite("down"));
  for (const [k, v] of Object.entries({ role: "combobox", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-controls": id, "aria-label": label })) btn.setAttribute(k, v);
  list.id = id;
  list.hidden = true;
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", label);
  node.append(btn, list);

  let chosen = value;
  let drawn = "";
  let at = -1; // the option the keyboard is on
  let typed = "";
  let typedAt = 0;
  const index = () => options.findIndex((o) => o.value === chosen);

  function draw() {
    const key = JSON.stringify([options, chosen]);
    if (key === drawn) return;
    drawn = key;
    said.textContent = options[index()]?.text ?? "";
    list.replaceChildren(...options.map((o, i) => {
      const li = part("li", "pick-option");
      li.id = `${id}-${i}`;
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", String(o.value === chosen));
      if (o.code) li.append(part("span", "pick-code", o.code));
      li.append(part("span", "pick-text", o.text));
      if (o.count != null) li.append(part("span", "pick-count", String(o.count)));
      li.append(sprite("check"));
      return li;
    }));
    if (!list.hidden) mark(Math.min(at, options.length - 1));
  }
  function mark(i) {
    at = i;
    [...list.children].forEach((li, n) => li.classList.toggle("at", n === i));
    const li = list.children[i];
    if (!li) return;
    btn.setAttribute("aria-activedescendant", li.id);
    // within the list only: scrollIntoView would move the page as well
    if (li.offsetTop < list.scrollTop) list.scrollTop = li.offsetTop - 4;
    else if (li.offsetTop + li.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = li.offsetTop + li.offsetHeight - list.clientHeight + 4;
  }
  function open() {
    if (!list.hidden) return;
    list.hidden = false;
    btn.setAttribute("aria-expanded", "true");
    node.classList.remove("from-right", "upward");
    const r = list.getBoundingClientRect();
    if (r.right > document.documentElement.clientWidth - 8) node.classList.add("from-right");
    if (r.bottom > innerHeight - 8 && btn.getBoundingClientRect().top > r.height + 16) node.classList.add("upward");
    mark(Math.max(0, index()));
  }
  function close() {
    list.hidden = true;
    btn.setAttribute("aria-expanded", "false");
    btn.removeAttribute("aria-activedescendant");
  }
  function pick(i) {
    close();
    const o = options[i];
    if (!o || o.value === chosen) return;
    chosen = o.value;
    draw();
    onchange?.(chosen);
  }
  function find(letter) {
    const now = Date.now();
    typed = now - typedAt > 700 ? letter : typed + letter;
    typedAt = now;
    const i = options.findIndex((o) => `${o.text}`.toLowerCase().startsWith(typed) || o.code?.toLowerCase().startsWith(typed));
    if (i >= 0) { open(); mark(i); }
  }

  btn.addEventListener("click", () => (list.hidden ? open() : close()));
  btn.addEventListener("blur", close);
  btn.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const shut = list.hidden;
    const last = options.length - 1;
    const keys = {
      ArrowDown: () => (shut ? open() : mark(Math.min(last, at + 1))),
      ArrowUp: () => (shut ? open() : mark(Math.max(0, at - 1))),
      Home: () => { open(); mark(0); },
      End: () => { open(); mark(last); },
      Enter: () => (shut ? open() : pick(at)),
      " ": () => (shut ? open() : pick(at)),
      Escape: shut ? null : close,
    };
    if (keys[e.key]) { e.preventDefault(); keys[e.key](); } else if (e.key === "Tab" && !shut) pick(at);
    else if (e.key.length === 1) find(e.key.toLowerCase());
  });
  list.addEventListener("mousedown", (e) => e.preventDefault()); // the focus stays on the button
  list.addEventListener("click", (e) => { const li = e.target.closest("li"); if (li) pick([...list.children].indexOf(li)); });
  list.addEventListener("mousemove", (e) => { const li = e.target.closest("li"); if (li && !li.classList.contains("at")) mark([...list.children].indexOf(li)); });

  draw();
  return {
    node,
    get value() { return chosen; },
    set value(v) { chosen = v; draw(); },
    setOptions(next) { options = next; draw(); },
  };
}
