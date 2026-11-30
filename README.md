<p align="center">
  <img src="src/arzi/web/static/logo-512.png" alt="Arzi logo" width="128" height="128">
</p>

# Arzi – Your Voice, Your Rights

> *"I may not know how to write a complaint, but I know how to explain what happened."*

Arzi is a voice-first assistant for people in India who can explain a problem but cannot write a
formal complaint: daily-wage workers, farmers, domestic workers, pensioners. They tap one big
button and talk, in Telugu, Hindi, English, Tamil, Kannada, Marathi or Bengali, or a mix. Arzi:

- asks which language they prefer;
- understands the story and asks only for what is missing;
- reads every detail back once, out loud, and writes nothing until the person says yes;
- writes a formal complaint in English or Hindi;
- reads the letter back in their language;
- changes it when they ask, by voice;
- saves it as a PDF.

**Live demo:** https://arzi.x6v3mqbst7ws2.ap-south-1.cs.amazonlightsail.com/ (allow the
microphone, tap the green mic and talk).

**Or call Arzi:** +1 484 404 3032 (a US number from LiveKit Phone Numbers). On the phone
Arzi speaks everything, reads the letter aloud and tells you where to give it; the letter is
not kept after the call.

Built for the Scaler × Wispr Flow **Build for Bharat** hackathon (theme: *Livelihoods and small
business*; also fits *Public infrastructure and civic services*).

## Quick start

```bash
git clone https://github.com/KarthikRommula/Arzi.git
cd Arzi
docker compose up --build  # no keys needed to see the app
```

Open **http://localhost:8000**. Without keys you see the full home screen with a "not set up"
notice. To talk to Arzi, copy `.env.example` to `.env`, add your LiveKit Cloud keys (the free
plan is enough), run `docker compose up --build` again and tap the green mic. For step-by-step setup (keys, Docker or
uv, phone testing, troubleshooting), see [docs/guides/setup.md](docs/guides/setup.md).

The keys go in `.env`:

| Variable | Where to find it |
|---|---|
| `LIVEKIT_URL` | LiveKit Cloud → your project → Settings |
| `LIVEKIT_API_KEY` | LiveKit Cloud → Settings → Keys |
| `LIVEKIT_API_SECRET` | LiveKit Cloud → Settings → Keys |

Those three LiveKit keys are the only ones Arzi needs. Without them the app still starts and
shows its home screen, with a "voice assistant not set up" notice.

## Using it

- **One big button.** Language chips sit on top, English by default. Tap one to change the screen
  language; the call still asks which language you prefer.
- **A real conversation.** One real-time speech-to-speech model hears and answers you directly. It
  waits until you have finished your thought, so a pause to remember an amount doesn't get you
  cut off.
- **Voice-only confirmation.** Arzi reads names, amounts and numbers back and you answer yes or no
  out loud. Spoken amounts such as "45 thousand", "₹45k", "1.5 lakh" or "pachis hazaar" are
  parsed exactly. If one cannot be parsed, Arzi asks again instead of guessing.
- **No invented facts.** The letter is built only from what you said. A missing fact drops its
  clause; it never becomes a placeholder or a made-up date, amount, law or department.
- **Listen, change, download.** 🔊 reads the whole letter to you in your language. "Change the
  amount to 60,000", "add that I complained twice" or "translate it into Telugu" all work by
  voice. ⬇ saves a PDF, and the screen shows where to submit it.
- **For people who cannot read.**
  - **Icons and sounds:** a big orb shows whose turn it is (green = you, blue = Arzi), and
    tones mark your turn.
  - **A narrated picture guide** explains the app in the chosen language.
  - **My letters** keeps your letters on this phone only, with two-tap delete.

## How it works

| Part | What it does |
|---|---|
| `src/arzi/domain/` | Pure logic: complaint types and their facts, the intake state machine, value parsing, the letter builder and edits, prompts. |
| `src/arzi/agent/` | The **LiveKit voice agent**. The model talks; its tools call `IntakeController`, so code decides what is stored, confirmed and asked next. It pushes state to the page over LiveKit RPC (never to a phone caller). Every caller's audio goes through LiveKit's enhanced noise cancellation (ai-coustics Quail L). |
| `src/arzi/services/` | LiveKit Inference helpers: the guide's voice (TTS) and letter translation (LLM). |
| `src/arzi/web/` | **FastAPI**: serves the mobile web app, issues room tokens that dispatch the agent, and the cached guide voice. |
| `src/arzi/web/static/` | The mobile-first web app (plain HTML/CSS/JS). |

**Models (all through LiveKit Inference, on the same LiveKit keys)**

| Job | Model |
|---|---|
| The call (hearing and speaking) | `openai/gpt-realtime-2.1`, voice `marin`, semantic turn detection with "low" eagerness |
| Guide voice and reading the letter after a call | `google/gemini-3.8-flash-tts`, voice `Kore` |
| Translating a letter for the screen | `google/gemini-3.1-flash-lite` |

`ARZI_REALTIME_MODEL=google/gemini-3.8-live` (with `ARZI_REALTIME_VOICE=Kore`) switches the call
to Gemini Live. See `.env.example` for every setting.

More detail is in [`docs/`](docs/README.md).

## Development

```bash
uv sync
uv run pytest                 # tests
uv run ruff check . && uv run ruff format --check .
uv run arzi-web               # http://localhost:8000
uv run arzi-agent dev         # the voice agent
```

## Cost controls

- **Time limit.** Each call ends after `SESSION_MAX_MINUTES` (default 6). On the web everything
  collected is kept, and the call can be resumed; a phone call keeps nothing.
- **Rate limits.** Each visitor gets at most 30 calls and 80 guide phrases per hour.
- **Guide audio is cached.** Each guide phrase is synthesised once, then replayed for free.
