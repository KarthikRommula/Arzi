# How to start Arzi

Arzi has two parts:

| Part | Where it runs | What it does |
|---|---|---|
| **The voice agent** | Sarvam's Voice Agents platform | Hears, thinks and speaks on the phone number and the website call |
| **The Arzi server** (`arzi-web`) | Docker locally, AWS Lightsail in the cloud | Answers the agent's tools, keeps every call, serves the website and the history |

## 1. See it with no keys

```bash
docker compose up --build
```

Open http://localhost:8000 (the landing page) and http://localhost:8000/app.html (the app; its
History tab is http://localhost:8000/app.html#calls). The app's home screen shows a
"voice assistant not set up" notice; DynamoDB Local (started by compose) keeps the call history.

Without Docker: `uv sync` then `uv run arzi-web` (calls are then kept in memory until restart).

## 2. Settings (`.env`)

Copy `.env.example` to `.env` and fill in:

| Setting | Where it comes from |
|---|---|
| `SARVAM_API_KEY` | Sarvam dashboard → API Keys. Used for the guide's voice, signing website calls, and reading finished calls |
| `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID` | The Sarvam workspace (visible in the dashboard's Voice Agents addresses) |
| `SARVAM_APP_ID` | The Arzi agent's id |
| `SARVAM_AGENTS_API_KEY` | Voice Agents dashboard → Settings → API Key. Signs website calls and reads finished calls (a different key from `SARVAM_API_KEY`) |

Never commit `.env` or paste its values anywhere.

## 3. The Sarvam agent

The agent `Arzi` is built with the Voice Agents MCP and Sarvam's dashboard:

- **Prompt:** [`sarvam/prompt.txt`](../../sarvam/prompt.txt) (English; the platform
  translates). **Greeting:** [`sarvam/greeting.txt`](../../sarvam/greeting.txt) (the agent's
  intro message; saving the English text regenerates the other languages). Languages Telugu, Hindi, Tamil, Kannada and English; voice Kavitha (Bulbul v4); maximum call
  15 minutes; three silence prompts, then the call ends; a voicemail line.
- **Six API tools**, each `POST https://<server>/api/agent/<tool>`: `record_facts`,
  `confirm_details`, `mark_unknown`, `create_letter`, `edit_letter`, `read_letter`. On each tool
  the body field `caller_phone` is bound (in the dashboard) to the call-context variable
  **User Identifier**: the caller's number on a phone call, the typed number on the website. The
  reply's `say` field is what the agent says (`resp_template` `{{say}}`).
- **Who may call the tools:** only Sarvam's published addresses (`ARZI_SARVAM_TOOL_IPS`,
  default `4.213.167.70` and `35.154.84.150`). No key is stored on Sarvam.
- **Outputs after each call:** `call_outcome` (the call goal: `letter_created`), `issue_type`,
  `call_summary`.
- Commit a version after every change; the phone deployment is pinned to a committed version.

## 4. The phone number

Rent an 080 number from Sarvam (KYC first), then create an inbound deployment for the committed
agent version with no hours set, so it answers 24/7. Optionally point a webhook at
`https://<server>/api/sarvam/webhook`: it only makes the server read finished calls at once
(otherwise it reads them every minute).

## Troubleshooting

| Symptom | Fix |
|---|---|
| Home screen says "not set up" | `SARVAM_AGENTS_API_KEY` and `SARVAM_APP_ID` must both be set |
| The agent says "Sorry, I could not save that" | The tool request was refused: check Sarvam still calls from the addresses in `ARZI_SARVAM_TOOL_IPS`, and that `caller_phone` is bound to User Identifier |
| Calls stay "In progress" in the history | The server reads finished calls from Sarvam's analytics API: check the org, workspace and app ids and the key |
| `uv sync` fails with "being used by another process" | Stop the running `arzi-web`, then run `uv sync` again |
