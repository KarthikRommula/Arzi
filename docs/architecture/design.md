# Arzi: design

**Arzi, Your Voice, Your Rights.** A voice-first web app that turns everyday speech into a formal
complaint or application.

## Why

Millions of people in India can explain exactly what went wrong, but cannot write a formal
complaint. Examples are a daily-wage worker who has not been paid, a pensioner whose pension is
late, and a farmer denied a benefit. Today they pay a typist or a middleman, or give up. Arzi lets
them speak in their own language, mixed languages included, and gives them a letter ready to
submit.

Core principle: *"I may not know how to write a complaint, but I know how to explain what
happened."*

## Goals

- One real-time voice conversation, end to end:
  1. ask the preferred language;
  2. hear the story;
  3. ask only what is still missing;
  4. read every fact back in one spoken summary and get one yes;
  5. write the formal letter;
  6. read it back in the user's language;
  7. edit it by voice;
  8. save it as a PDF.
- Usable by people who cannot read: the call is voice only. The screen backs it up with icons,
  colour and sound; it is never the primary channel.
- Starts with `docker compose up`. With no keys it shows the home screen and a clear "not set up"
  notice.

## Non-goals

- Accounts, a server database, or filing the complaint with an authority.
- Legal advice, or choosing the government department for the user.
- A native app. A mobile-first web app is enough.

## Anti-goals (a failure even if it "works")

- **Invented facts.** The letter never contains a date, amount, address, department, law or piece
  of evidence the user did not give.
- **Asking twice.** A fact that was already given, confirmed or marked unknown is never asked
  again.
- **Silent guessing.** The model only proposes facts; the user's yes authorises them. Every fact
  heard by speech waits until it is read back in the summary and confirmed, and the letter
  cannot be drafted before that. Unclear speech is asked again, never guessed, and an
  unparseable amount is asked again.
- **Forms and reading.** Nothing in the main flow requires reading or typing.

## Constraints (hackathon Round 2, due 30 Nov 2026 23:59)

- Public GitHub repo.
- `docker-compose.yml` exposes the app port and shows the app with no `.env`.
- `.env.example` lists every variable.
- About 300 or more lines of the team's own code.
- YouTube demo of 3 minutes or less.
- PDF deck covering problem, users and market, dependencies and their risks, and launch plan.
- A live link is optional.

## Architecture

- **Two containers from one image.** `web` (FastAPI) serves the page, issues LiveKit room tokens
  that dispatch the agent, and synthesises the guide's voice. `agent` is a LiveKit Agents worker
  that runs the conversation.
- **One model for the call.** A real-time speech-to-speech model through LiveKit Inference
  (`openai/gpt-realtime-2.1` by default) hears and speaks directly. There is no separate
  speech-to-text or text-to-speech step.
- **Patient turn-taking.** The default is OpenAI semantic turn detection with "low" eagerness,
  which ends a turn on meaning rather than silence. It is combined with near-field noise
  reduction. No separate transcription model runs: only the realtime model hears the caller.
- **Code decides, the model phrases.** The agent's tools call `IntakeController`; the domain code
  decides what is stored, what must be confirmed and what to ask next. The tools are:
  - `set_language`
  - `record_facts`
  - `confirm_facts`
  - `mark_unknown`
  - `create_letter`
  - `edit_letter`
  - `translate_letter`
  - `read_letter_aloud`
  - `end_call`: LiveKit's prebuilt `EndCallTool` (goodbye, then the session closes and the
    room is deleted, which ends the call on the page). Code refuses it before the letter exists
    unless the caller clearly asked to stop. A 6-minute cap is the backstop.
- **State on the phone.** The agent pushes state and the letter to the page over LiveKit RPC
  (`arzi.state`). The page keeps the latest copy in `localStorage`, so a dropped call resumes
  with its facts.
- **Everything on LiveKit.** The only keys are the three LiveKit ones:
  - The call runs on the realtime model.
  - The guide voice and after-call read-aloud use `google/gemini-3.8-flash-tts`, cached per
    phrase.
  - On-screen letter translation uses `google/gemini-3.1-flash-lite`, and the reply is rejected
    unless it has exactly one paragraph per input paragraph.

## Conversation design (from the receptionist agent's tested voice rules)

- **Sound human:**
  - Short replies, one question per turn.
  - Brief, varied acknowledgements in the user's language instead of parroting them back.
  - No canned service lines, and one beat of empathy for real hardship.
  - Match the caller: slower and simpler for elderly or confused people.
  - Stop the moment they talk.
- **Language on the call.** The language is always asked at the start. A language chip picked
  on screen only decides the greeting language and the first option offered.
- **Read back only what must be exact.** Names, amounts (said in words), and phone numbers digit
  by digit.
- **Never mention tools or steps.** No coaching after a question, and no example values in the
  prompt.

## Interface

- **Home:**
  - language chips (English first and selected by default);
  - one big green mic;
  - "How to use" (a narrated picture guide) and "My letters" (two-tap delete).
- **Call:**
  - an orb shows whose turn it is (green = you, blue = Arzi, amber = thinking), with tones;
  - icon cards for the facts heard so far.
- **Letter:** two giant buttons, 🔊 Listen and ⬇ Download, then where to submit it.
- **Languages:** every screen word exists in all seven languages (en, te, hi, ta, kn, mr, bn).

## Cost controls

- **Time limit.** A call ends after `SESSION_MAX_MINUTES` (6 by default); everything collected
  is kept.
- **Rate limits.** Per-visitor limits on calls and guide phrases.
- **Cached guide audio.** Each guide phrase is synthesised once.

## Left to the builder

- The wording of the spoken questions in each language.
- Visual details within the brief: high contrast, large targets, mobile-first.
