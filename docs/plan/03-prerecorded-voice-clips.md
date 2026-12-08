# Pre-recorded voice clips for the website

Status: agreed on 2026-12-08, **to be built last**: after the agent updates are done and its
wording has settled, because every change to a fixed line means recording it again.

## Why

Everything the website says out loud is the same for every visitor, except reading a person's own
letter back. Today each line is made by Sarvam's text-to-speech (`/api/tts`, Bulbul v4-flash)
the first time it is played and saved on the server's disk. That copy is lost on every deploy or
restart, and the browser downloads the audio from the server each time it plays.

Recording the fixed lines once and serving them as files:

- **No waiting.** A clip is a small static file; the browser keeps it, so after the first play it
  starts at once. Today the first play of a line waits for Sarvam (about a second or two).
- **Works when Sarvam does not**: no API key, no credit, or the rate limit reached.
- **Costs nothing after one recording run.** About 3,000 characters at ₹2 per 1,000 characters
  (Bulbul v4-flash, pay as you go, excluding GST) is about ₹6, once. Today that is paid again
  after every deploy.

## What gets recorded (45 clips)

| Lines | Where they are | Count |
|---|---|---|
| The "How to use" guide | `GUIDE` in `src/arzi/web/static/i18n.js` | 4 lines × 5 languages |
| Spoken notices (`say_onCallNow`, `say_couldNotConnect`, `say_notSetUpNote`, `say_phoneInvalid`) | `UI` in `i18n.js` | 4 × 5 |
| A language's own name, said when its button is tapped | the language list in `app.js` / `/api/config` | 5 |

**Not recorded:** reading the letter back (each letter is different). It keeps using `/api/tts`
and the server's disk cache, as now.

Languages: English, Telugu, Hindi, Tamil, Kannada, each in the voice the website already uses
(`DEFAULT_VOICES` in `src/arzi/core/config.py`) at the same pace.

## How

1. **`scripts/make_voice_clips.py`** (run by hand, with `SARVAM_API_KEY` from `.env`):
   - reads every fixed line from `i18n.js` (via `node`, so the JavaScript stays the one source);
   - records each one with the existing `synthesize()` in `src/arzi/services/sarvam_voice.py`;
   - converts it to a small MP3 with ffmpeg (about 10 KB per clip, about 0.5 MB in all);
   - writes `src/arzi/web/static/voice/<lang>/<id>.mp3` and `voice/index.json`, which maps each
     line (by a hash of its language and exact text) to its file;
   - only records lines that are new or changed, so a re-run costs only what changed;
   - `--check` lists lines that have no clip, without calling Sarvam.
2. **`sound.js`**: `speak(text, lang)` loads `voice/index.json` once; if the line has a clip it
   plays the file, otherwise it falls back to `/api/tts` (the letter, or any line whose wording
   changed since the last recording run). Nothing breaks if a clip is missing.
3. **Caching**: the clips are plain static files; the browser keeps them and revalidates cheaply.
4. **Docs**: the setup guide says when to re-run the script (after changing any spoken line);
   the changelog and tech-stack doc mention the clips.

## Checks

- `python scripts/make_voice_clips.py --check` reports no missing clips.
- On the website: open "How to use" in each language and tap each language button; the network
  panel shows `voice/...mp3` files and no `/api/tts` requests. Reading a letter still uses
  `/api/tts`.
- ruff and pytest pass.

## When wording changes

Change the line in `i18n.js`, then run `uv run python scripts/make_voice_clips.py` and commit
the new clips with the text change. Until then, that line is spoken through `/api/tts`.
