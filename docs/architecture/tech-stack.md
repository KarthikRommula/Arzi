# Tech stack

Diagram: [tech-stack.html](diagrams/tech-stack.html) · System view:
[system-architecture.html](diagrams/system-architecture.html)

| Technology | Version | Where it is used |
|------------|---------|------------------|
| Python | 3.14 | Web service and voice agent (`src/arzi`) |
| uv | 0.12 | Environment, dependencies, running, Docker build |
| FastAPI + uvicorn | 0.165 / 0.55 | `arzi.web.app`: the page, room tokens, guide voice |
| Pydantic v2 + pydantic-settings | 2.14 / 2.16 | API models and intake state; config from env / `.env` |
| LiveKit Agents | 1.9 | `arzi.agent.worker`: the realtime call, function tools, RPC to the page |
| LiveKit Cloud | Build (free) plan | WebRTC rooms between the phone and the agent |
| LiveKit Inference: `openai/gpt-realtime-2.1` | n/a | The call: one speech-to-speech model (voice `marin`) |
| LiveKit Inference: `google/gemini-3.8-flash-tts` | n/a | Guide narration and reading the letter after a call (`arzi.services.livekit_tts`) |
| LiveKit Inference: `google/gemini-3.1-flash-lite` | n/a | Letter translation for the screen (`arzi.services.livekit_llm`) |
| livekit-plugins-ai-coustics | 0.3 | `arzi.agent.worker.room_options`: enhanced noise cancellation (Quail L) on every caller's audio |
| LiveKit Phone Numbers + SIP dispatch rule | n/a | Phone callers: number `+14845182047`, rule `arzi-phone` dispatches agent `arzi` into an `arzi-call-` room |
| livekit-api | 1.2 | `arzi.web.livekit_token`: room JWT with agent dispatch |
| livekit-client | 2.24 | Browser: room connection, microphone, RPC, live transcripts |
| html2pdf.js | 0.14 | Browser: letter to PDF |
| Noto fonts | Google Fonts | Telugu, Devanagari, Tamil, Kannada and Bengali, on screen and in the PDF |
| pytest + pytest-asyncio | 9.2 / 1.5 | Tests: domain, agent tool logic, prompt, HTTP API |
| Ruff | 0.17 | Lint and format gate |
| Docker + Compose | python:3.14-slim | One image, two services (`web`, `agent`), `arzi-data` volume for the voice cache |
