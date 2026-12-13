# Tech stack

Diagram: [tech-stack.html](diagrams/tech-stack.html). How the parts work together at runtime:
[system-architecture.html](diagrams/system-architecture.html).

| Technology | What it does in Arzi | Where |
|---|---|---|
| **Sarvam Voice Agents** | Runs the conversation: hears (speech-to-text), thinks (Sarvam's model) and speaks (Bulbul v4, voice Kavitha) in Telugu, Hindi, Tamil, Kannada and English | Inbound agent Suno (`Suno` on Sarvam), `sarvam/suno/`; calling agent Sandesh, `sarvam/sandesh/` |
| **Sarvam instant outbound API** | Calls an employee back for the company portal, once staff approve | `src/arzi/company/caller.py` |
| **Sarvam 105B** (chat, JSON schema) | Reads each complaint against the company's rules, and an employee's answers from a call | `src/arzi/services/sarvam_chat.py`, `src/arzi/company/reviewer.py` |
| **Sarvam-rented 080 number** | The Indian phone line callers dial | Sarvam dashboard (inbound deployment, 24/7) |
| **Sarvam Web SDK** (`sarvam-conv-ai-sdk` 0.0.42) | The website's voice call, loaded from esm.sh | `src/arzi/web/static/sarvam.js` |
| **Sarvam REST APIs** | Bulbul text-to-speech for the guide, transliteration (names and places said in Telugu, Hindi, Tamil or Kannada script kept in English letters for the letter), the analytics list of finished calls, signed website sessions | `src/arzi/services/sarvam_voice.py`, `src/arzi/services/sarvam_text.py`, `src/arzi/calls/sarvam.py`, `src/arzi/web/routes_agent.py` |
| **Python 3.14** | The server's language | `pyproject.toml`, `.python-version` |
| **FastAPI + uvicorn** | The web server: agent tools, website API, history, static pages | `src/arzi/web/` |
| **Pydantic v2, pydantic-settings** | Tool requests, call records, settings from the environment | `src/arzi/agent/tools.py`, `src/arzi/calls/models.py`, `src/arzi/core/config.py` |
| **aiohttp** | Outbound HTTPS to Sarvam | `src/arzi/services/`, `src/arzi/calls/sarvam.py`, `src/arzi/web/routes_agent.py` |
| **DynamoDB** (via **boto3**) | Users and calls, keyed by phone number; a company's complaints under `COMPANY#<id>` | `src/arzi/calls/store.py`, table from `infra/arzi-calls.yaml` |
| **HTML, CSS, JavaScript** | The landing page, the app and the history pages, no framework | `src/arzi/web/static/` |
| **Geist and Noto Sans (Google Fonts)** | Geist for all Latin text; Noto Sans for Telugu, Hindi, Tamil and Kannada | `landing.css`, `styles.css` |
| **Bulbul demo recordings** | The landing page's demo (20 MP3 lines from Suno's call and Sandesh's call back: Suno in Kavitha's voice, Sandesh in Shubh's, Ramesh in Tarun's; `scripts/generate_demo_voice.py`) | `src/arzi/web/static/voice/demo/` |
| **html2pdf.js** | Saves a letter as a PDF in the browser | `src/arzi/web/static/app.html` (the letter screen and History) |
| **ApexCharts 8.10** | The Admin portal's charts (plain JavaScript, from jsDelivr with an integrity hash) | `src/arzi/web/static/admin.html`, `admin.js` |
| **Recorded voice** | The guide, language names and spoken error lines as MP3 files (Sarvam Bulbul, recorded once); only a letter is spoken live (never these phrases) | `src/arzi/web/static/voice/ui`, `scripts/generate_ui_voice.py`, `sound.js` |
| **Fast2SMS** | The "letter is ready" SMS; the Admin portal reads what each SMS cost from its SMS Logs API (3-day windows, cached) | `src/arzi/services/sms_costs.py`, `scripts/test_fast2sms.py` |
| **AWS Cost Explorer** | The Admin portal reads Arzi's AWS bill (resources tagged `project=arzi`), read-only, cached six hours | `src/arzi/services/aws_costs.py` |
| **AWS Lightsail container service** | Runs the server (nano, Mumbai) | Service `arzi`; rolled out by the deploy workflow |
| **Docker** | The server's image (`python:3.14-slim`) | `Dockerfile` |
| **Amazon ECR** | Stores the images (`arzi-web:<commit>`) | Pushed by the deploy workflow |
| **GitHub Actions** | Every deployment: checks, image, Lightsail rollout | `.github/workflows/deploy.yml` |
| **AWS CloudFormation + IAM (OIDC)** | The table, the table-only user, and GitHub's deploy role | `infra/` |
| **uv, Ruff, pytest** (with moto, httpx2) | Environment, lint and format, tests | `pyproject.toml`, `tests/` |
| **docker compose + DynamoDB Local** | Runs everything locally with no keys | `docker-compose.yml` |
