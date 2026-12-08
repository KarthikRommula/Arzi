# Changelog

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
