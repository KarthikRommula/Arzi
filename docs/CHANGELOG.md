# Changelog

## Unreleased

- **Tidy-ups.** The README no longer shows the old logo, and the unused `logo.svg`,
  `logo-192.png` and `logo-512.png` are gone (the brand is the wordmark; the app icons are
  `icon-192.png` and `icon-512.png`). The letter screen's hidden "Letter / Translation" switch is
  gone, with its words in all five languages and the always-empty `translation` field the server
  sent. On screens 360px wide or less, the cards and the phone field use smaller side padding, so
  a whole 10-digit number fits beside the My letters button at 320px.
- **The deploy workflow runs on Node 24:** `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2`
  (setup-uv no longer publishes major tags) and `aws-actions/configure-aws-credentials@v6`, which
  ends GitHub's Node 20 deprecation warnings.
- **History is part of the app.** It is the app's third tab (`/app.html#calls`): every caller,
  one caller's calls, one call, with the app's own back button between the levels. `/history.html`
  forwards old links, deep links included; `history.js` and `history.css` are folded into
  `calls.js` and `styles.css`.
- **The app uses the landing page's design system, in its own colours and art.** Each screen's
  band takes one of the landing page's "How it works" panels (its gradient and faint motif) and
  its own pair of drawings, none of them the landing page's: Home is green with stamp rings (a
  microphone and a speech bubble), the call is sky blue with voice bars (a handset and Arzi's
  reply), the letter is lilac with ruled lines (a pen nib and an "Approved" seal), My letters is
  lilac (a folder and pages), and History is peach with a lattice (an hourglass and a clock). The
  drawings are OpenClipart via FreeSVG (CC0), recoloured in Arzi tones. Titles sit on the band in
  ink, status lines in a white chip, and the content floats in the landing feature card's colour,
  corners and shadow. Phones get a shorter band and no art.
- **The app is on the design system.** The app and history pages now share the landing page's
  look through one token file, `tokens.css`, and a rewritten `styles.css` where every rule appears
  once. Text that was too faint now passes WCAG AA: the green Download button, the mic label, the
  "letter created" tag, the phone placeholder and the field edges. The keyboard focus ring is now
  midnight instead of light blue. The language picker works like a proper radio group: one Tab
  stop, arrow keys to choose, and focus stays on the chosen language. The landing page is
  unchanged.
- **One design system for the landing page and the app.**
  [`docs/architecture/design-system.md`](architecture/design-system.md) sets Arzi's brand,
  colour meanings, type scale, spacing, radii, shadows, motion, components, illustration style,
  accessibility floor and voice, plus the steps to move the app onto it.
  The [landing page audit](reference/landing-design-audit.md) records what breaks it today (four
  WCAG contrast failures, broken markup in the demo card, no phone number on the page, two token
  vocabularies), each with a measured fix.
- **The brand is the wordmark alone.** No logo mark anywhere: the header on every page shows
  "Arzi" in heavy Montserrat. The site has no favicon (an empty icon link, so browsers show their
  default and do not ask for one); the Apple touch icon and app icons are that wordmark
  in white on midnight (`apple-touch-icon.png`, `icon-192.png`, `icon-512.png`).
- **A landing page at `/`.** A gradient hero ("Your complaint, written as a formal petition.").
  The header stays secondary: a compact "Try Arzi" and a plain "How it works" link. Below it,
  a recorded demo call: Ramesh asks for unpaid wages and switches between Telugu, Hindi,
  Tamil, Kannada and English; five language tabs show each language's part and follow the call
  as it plays. Around the headline and the card, drawn figures tell the
  story in line drawings placed loosely, each with its own tilt and a slow drift: a mobile tower
  (OpenClipart via FreeSVG, CC0) and a woman with her phone (Open Peeps by Pablo Stanley, CC0, in
  Arzi's navy ink on off-white) top left; a dotted trail from her phone over the headline to the
  petition page and on to the roof of a government office, drawn upright and mirrored about its
  centre (six evenly spaced fluted columns, a wheel emblem, three steps) top right; a bullhorn
  (left) and an envelope (right) beside the card, loose pages drifting about, and a factory below
  it. The petition, bullhorn and envelope are OpenClipart drawings via FreeSVG (CC0), recoloured
  as ink on paper in Arzi tones (navy, orange, teal). On phones the tower and
  the office stand below the card.
  The hero goes straight from the headline to the language tabs; the way in is
  "Try Arzi" in the header. Then "How it works"
  in four steps (speak, confirm, write, hand it in) and a
  closing band: a heavy white "Arzi" set like the logo, the tagline "Made for india" (the india
  wordmark traced to an inline vector, filled saffron-white-green like the flag), and the five languages in their own scripts (తెలుగు,
  हिन्दी, தமிழ், ಕನ್ನಡ, English), on the card's blue-to-peach gradient, over our own SVG skyline of Indian monuments (Gateway of India, Charminar, Taj Mahal, Lotus Temple, India Gate)
  drawn as white silhouettes in layers of mist, so the gradient shows through and it stays sharp
  at any size (`img/india-skyline.svg`, under 5 KB). The header has only "How it works" and "Try Arzi".
- **The app moved to `/app.html`** and, with History, takes the same system: Geist, warm
  off-white surfaces, midnight text, cobalt for Arzi talking, larger radii, the wordmark in the
  header (heavy Montserrat, the same type as the landing page's "Arzi") and, on desktop, the section links in the header (the bottom tab bar stays on phones).
- **Arzi's own artwork, drawn in code:** a two-tone icon set (speak, stamp, petition, office,
  call, languages, history, shield) in coloured tiles, and four feature artworks with motifs from
  Arzi's world (voice-wave bars, stamp rings, ruled paper, a jali lattice) behind floating cards,
  seals and language chips.
- **A new logo:** a violet and orange "A" with voice bars, kept as one vector file (`logo.svg`) for
  the page headers, the browser tab and the README. The home-screen icons (`logo-192.png`,
  `logo-512.png`) are drawn from it; the old logo and `logo-96.png` are gone.
- **Motion across the site:** buttons that fill or tint on hover, arrows that slide, cards and
  rows that lift, feature tabs that grow, panels and screens that fade in, step cards that stack
  and widen as you scroll, and a header shadow once the page scrolls. All of it stops when the
  device asks for reduced motion.
- **The app uses the landing page's two-tone icon tiles:** a letter tile on My letters rows, the
  letter-in-progress card and the empty state; glass tiles on Listen and Download; an office tile
  on the "where to hand it in" note; a small tile on "Change by voice"; and soft green, blue and
  red tiles in the picture guide.
- **The unused letter-translation module is gone** (`services/sarvam_translate.py`, its test and
  the `ARZI_TRANSLATE_MODEL` setting). Nothing called it.

## 0.4.0 – 2026-12-08

- **Arzi now runs on Sarvam AI's hosted Voice Agents platform.** Sarvam hears, thinks and speaks
  in Telugu, Hindi, Tamil, Kannada and English; LiveKit, the LiveKit agent worker and the US phone number are
  gone. The agent's prompt is kept in `sarvam/prompt.txt`.
- **An Indian phone number** (a Sarvam-rented 080 number) answers 24/7.
- **Six API tools** on our server (`/api/agent/*`) keep the intake and letter logic: the model
  proposes facts, the code decides what is stored and asked next, and nothing is written before
  the caller says yes to the read-back. A "no" now clears only the details named as wrong.
- **Every call is filed under the caller's phone number** in DynamoDB, with its transcript (in the
  caller's language and English), letter, outcome and cost (from Sarvam's published prices).
- **The website** asks for a phone number before a call, shows the letter live, lists a number's
  letters under My letters, and shows every user, call and cost under All calls
  (`/history.html`).
- **Deployments go through GitHub Actions** (checks, image to ECR, Lightsail), signing in to AWS
  with OIDC.
- Removed: the LiveKit agent, the planned ECS stack (`infra/`) and the settings admin console
  (Sarvam's dashboard holds prompts, voices and versions).

## 0.3.0 – 2026-11-30

- **Call Arzi by phone.** A US number from LiveKit Phone Numbers (+1 484 404 3032) is routed by
  the dispatch rule `arzi-phone` to the same `arzi` agent, one room per caller. A phone caller
  has no page, so Arzi never sends it screen updates (they would only wait for a timeout after
  every step), never promises a download or a saved copy, offers to read the letter aloud,
  and says where to give it. The time-limit line on a call no longer says anything is saved.
- **Enhanced noise cancellation for every caller**, web and phone: LiveKit Cloud's ai-coustics
  Quail L filter (no extra cost) runs on the incoming audio. The realtime model's own
  near-field noise reduction is switched off, so the audio is not filtered twice.
- **Fixed: Arzi skipped the language question when the greeting was interrupted** (a caller's
  "hello" on the phone cut it short, and Arzi carried on in English). Until a language is
  chosen, its standing instructions now say to ask it first.
- **The deck is now a PowerPoint file** (`docs/pitch/arzi-deck.pptx`, the team's revised
  version), replacing the HTML deck; the PDF is exported from it.
- **Demo script and deck carry the phone number.** The script checks the line before recording
  and closes on the number; the deck adds phone calls to how it works, the dependencies, the
  launch plan and what is built (149 tests).

## 0.2.0 – 2026-11-30

- **Fixed: after Arzi hangs up, the page leaves the call screen** for the letter (marked
  completed) or, with no letter yet, the home screen. Arzi's goodbye now matches what exists
  (it never claims a letter that was not written) and names the real office to submit to.
- **Diagrams pinned** to the pushed commit: every box links to its source lines on GitHub.
  The demo script and deck are updated for the current flow and the live link.
- **Live demo deployment.** The web app runs on AWS Lightsail (Mumbai, HTTPS) and the voice
  agent on LiveKit Cloud (`ap-south`, config in `livekit.toml`). The image now starts the voice
  agent by default and runs as a non-root user, as LiveKit Cloud requires; `docker-compose.yml`
  runs the web app with `arzi-web`, so `docker compose up` works as before.
- **One summary confirmation instead of a yes/no after every fact.** Arzi asks only for the
  required facts that are still missing (optional ones are kept when said, never asked), then
  reads everything back in one summary and gets one yes. Every spoken fact, including the
  period and who the letter goes to, waits for that yes, and the letter cannot be drafted
  before it. Shorter calls, and no fact reaches the letter unconfirmed.
- **Clearer listening rules.** Unclear speech is asked again rather than recorded, and "hmm" or
  silence never counts as yes. Arzi never asks people to spell names or say them in English,
  never describes buttons or the screen, and says where to give the letter.
- **The letter is read in the caller's language from a faithful written translation**, so the
  reading no longer mixes in English words.
- **No separate transcription model:** only `openai/gpt-realtime-2.1` hears the caller.
- **Arzi hangs up by itself** once the letter is ready and the caller says they are done
  (LiveKit's `EndCallTool`); never earlier unless the caller asks to stop. The letter is then
  marked completed and saved to My letters.
- **Name and phone number are mandatory; the employee ID is optional.** Arzi always asks for a
  phone number and cannot skip it or the name (they identify the sender). For unpaid wages it
  asks for the employee ID once; without one, full name and phone are enough. Both go in the
  letter's sign-off.
- **Arzi always speaks first:** the greeting cannot be cut off by background noise.
- **Change by voice works after a call:** the letter is rebuilt from the saved facts and edits,
  and the letter stays on screen while it changes.
- Setup guide: `docs/guides/setup.md`, covering how to start the web server and voice agent
  (Docker or uv), verify it, test on a phone and fix common problems.
- **The call runs on one real-time speech-to-speech model**, `openai/gpt-realtime-2.1` via
  LiveKit Inference. It waits for the speaker to finish (semantic turn detection, low eagerness)
  and filters background noise.
- **Voice rules adapted from the receptionist agent:**
  - short, varied acknowledgements and no canned lines;
  - read back only exact details;
  - match the caller;
  - stop when interrupted.
- **The language is asked on every call.** Language chips on the home screen (English by
  default) set the screen and greeting language. All seven languages are fully translated.
- **Confirmations are voice only.**
- **Interface for people who cannot read:**
  - a turn orb with tones;
  - icon fact cards;
  - a narrated picture guide;
  - giant Listen and Download buttons;
  - delete in My letters.
- **Everything runs on LiveKit.** The guide voice is Gemini TTS, and letter translation uses a
  Gemini LLM, both through LiveKit Inference.
- **Removed:**
  - the Sarvam integration and its spend ledger;
  - the speech-to-text → LLM → text-to-speech pipeline;
  - the browser-only demo mode;
  - typing and the on-screen yes/no buttons.

## 0.1.0 – 2026-11-29

First working prototype for Build for Bharat, Round 2: spoken intake, fact confirmation, formal
letter in English or Hindi, voice edits, PDF export and Docker Compose setup.
