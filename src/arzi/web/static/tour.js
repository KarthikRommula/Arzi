// The guided tour for someone reviewing Arzi (driver.js, vendored in vendor/driver): what each
// part is, why it matters and what to try. It never starts unasked: a first visit (or /?tour=1)
// gets a question, "Show me" or "No thanks", and "Take the tour" starts it directly. Its last step
// carries on into the app (/app?tour=1).
//
// What is remembered, in this browser only (no cookie, nothing sent to the server):
//   localStorage  "arzi.tour" = "1"        the question was answered: never ask again
//   sessionStorage "arzi.tour.at" = step   a tour is running in this tab: a refresh resumes it
// So: refresh with the question unanswered asks again; refresh mid-tour comes back to the same
// step; refresh after closing shows nothing. A new browser, a private window or cleared site data
// counts as a first visit.
(() => {
  const driver = window.driver?.js?.driver;
  if (!driver) return;

  const SEEN = "arzi.tour";
  // where storage is blocked nothing could be remembered, so the question is never asked unasked
  const seen = () => { try { return localStorage.getItem(SEEN) === "1"; } catch { return true; } };
  const remember = () => { try { localStorage.setItem(SEEN, "1"); } catch { /* storage blocked */ } };

  const home = document.getElementById("screen-home"); // only the app page has it
  const AT = home ? "arzi.tour.at.app" : "arzi.tour.at";
  const savedStep = () => { try { const i = sessionStorage.getItem(AT); return i === null ? null : Number(i); } catch { return null; } };
  const saveStep = (i) => { try { sessionStorage.setItem(AT, String(i)); } catch { /* storage blocked */ } };
  const forgetStep = () => { try { sessionStorage.removeItem(AT); } catch { /* storage blocked */ } };

  const url = new URL(location.href);
  const asked = url.searchParams.has("tour");
  if (asked) { // used once: taken out of the address, so a refresh does not start it all over
    url.searchParams.delete("tour");
    history.replaceState(history.state, "", url);
  }
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const step = (element, title, description, more = {}) => ({ element, popover: { title, description }, ...more });
  // the app has each tab twice (top bar and phone tab bar): point at the one on screen
  const onScreen = (selector) => () =>
    [...document.querySelectorAll(selector)].find((n) => n.getClientRects().length) || document.body;

  // the look and behaviour the question and the tour share
  const options = {
    popoverClass: "arzi-tour",
    animate: !still,
    // on a short screen the target is brought to the bottom, leaving the room above it to the card
    ...(matchMedia("(max-height: 600px)").matches ? { scrollIntoView: { block: "end" } } : {}),
    stagePadding: 8,
    stageRadius: 16,
    overlayColor: "#071a31",
    overlayOpacity: 0.6,
    overlayClickBehavior: "none", // a stray tap must not end the tour
    closeBtnLabel: "Close the tour",
    onDestroyed: remember,
  };

  function run(steps, from = 0) {
    const tour = driver({
      ...options,
      steps,
      onHighlighted: () => saveStep(tour.getActiveIndex()),
      onDestroyed: () => { remember(); forgetStep(); },
      showProgress: true,
      progressText: "{{current}} of {{total}}",
      nextBtnText: "Next",
      prevBtnText: "Back",
      doneBtnText: "Done",
      smoothScroll: !still,
    });
    saveStep(from);
    tour.drive(from > 0 && from < steps.length ? from : 0);
    return tour;
  }

  // the viewer chooses: nothing is walked through until they say so
  function ask(steps) {
    const question = driver(options);
    question.highlight({
      popover: {
        title: "Want a quick tour?",
        description: "A one-minute look at what Arzi does, why it matters and what to try. You can also start it later with \"Take the tour\".",
        showButtons: ["previous", "next", "close"],
        disableButtons: [],
        prevBtnText: "No thanks",
        nextBtnText: "Show me",
        onPrevClick: () => question.destroy(),
        onNextClick: () => { question.destroy(); run(steps()); },
      },
    });
  }

  const landing = () => {
    // Suno's panel holds the Play button and the helpline number
    const showAgent = (agent) => () => document.getElementById(`tab-${agent}`)?.click();
    const showSuno = showAgent("suno");
    // one stop per agent: Next switches the tab and shows that agent's part of Ramesh's complaint.
    // Where the card stacks there is no room beside that part, so the tabs are pointed at instead.
    const stacked = matchMedia("(max-width: 960px)").matches;
    const agent = (name, title, description) => {
      const s = step(stacked ? ".tabs" : ".panel-visual", title, description, { onHighlightStarted: showAgent(name) });
      s.popover.side = stacked ? "bottom" : "left";
      return s;
    };
    const steps = [
      step(undefined, "Why Arzi",
        "Many employees cannot write a formal complaint, or do not know whom to tell. Arzi makes it one phone call, in their own language. This tour takes about a minute."),
      agent("suno", "Suno listens",
        "The first of three AI agents. Suno answers the employee's call, asks one question at a time, reads every detail back and writes the complaint letter."),
      agent("dharma", "Dharma verifies",
        "Dharma reads the complaint against the company's rules, says what is missing and suggests the next step. The support team decides."),
      agent("sandesh", "Sandesh follows up",
        "Sandesh calls the employee back to check the problem is fixed. Only the employee's yes closes a complaint."),
      step("#playBtn", "Hear it happen",
        "Press Play to follow one complaint from the first call to closed, across five languages. This is the fastest way to judge the product.",
        { onHighlightStarted: showSuno }),
      step('.panel-copy[data-agent="suno"] .link-arrow', "Then call it yourself",
        "This is the real helpline, and it works from any phone. Say a work problem in Telugu, Hindi, Tamil, Kannada or English.",
        { onHighlightStarted: showSuno }),
      step("#companies .section-head", "The company's side",
        "Each company gets its own number, rules and support portal. The board below is a sample; the live portal is for staff and needs a sign-in."),
      step(".site-header .btn-primary", "Try it in the browser",
        "No phone to hand? The web app runs the same conversation with your microphone."),
    ];
    // the three agents count as one step: 1, 2.1, 2.2, 2.3, 3 ... 6
    const numbers = ["1", "2.1", "2.2", "2.3", "3", "4", "5", "6"];
    steps.forEach((s, i) => { s.popover.progressText = `${numbers[i]} of ${numbers.at(-1)}`; });
    Object.assign(steps.at(-1).popover, {
      doneBtnText: "Open the app",
      // closed before leaving, so "back" from the app does not return to an open tour
      onDoneClick: (_element, _step, { driver: tour }) => { tour.destroy(); location.href = "/app?tour=1"; },
    });
    return steps;
  };

  const app = () => [
    step("#startBtn", "Start talking",
      "After the tour, add your number, tap here and describe a work problem in your language.",
      { disableActiveInteraction: true }),
    step(onScreen('[data-tab="letters"]'), "My complaints",
      "The complaint letters for your number: listen to one or download it.", { disableActiveInteraction: true }),
    step(onScreen('[data-tab="calls"]'), "History",
      "Every call with its outcome, letter and transcript. Use it to check what Arzi really did.", { disableActiveInteraction: true }),
  ];

  if (home) { // the app: only when the landing page's tour, a shared link or a refresh asks for it
    if (asked && savedStep() === null) saveStep(0); // kept even if refreshed while loading
    const from = savedStep();
    if (from === null) return;
    const wait = setInterval(() => {
      if (home.hidden || document.getElementById("boot")) return;
      clearInterval(wait);
      run(app(), from);
    }, 100);
    setTimeout(() => clearInterval(wait), 10000);
    return;
  }

  const button = document.getElementById("tourBtn");
  if (!button) return;
  button.hidden = false;
  button.addEventListener("click", () => run(landing()));
  // a tour cut short by a refresh carries on; otherwise ask once on a first visit (a link to a
  // section is left alone)
  const from = savedStep();
  const start = from !== null ? () => run(landing(), from)
    : asked || (!seen() && !location.hash) ? () => ask(landing) : null;
  if (start) addEventListener("load", start, { once: true });
})();
