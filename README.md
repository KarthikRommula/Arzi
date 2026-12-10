# Arzi

> *"I may not know how to write a complaint, but I know how to explain what happened."*

Arzi is a voice-first assistant for people in India who can explain a problem but cannot write a
formal complaint: daily-wage workers, farmers, domestic workers, pensioners. They **phone Arzi**
(or tap the mic on the website) and talk in Telugu, Hindi, Tamil, Kannada or English, or a mix. Arzi:

- understands the story and asks only for what is missing, one question at a time;
- reads every detail back once and writes nothing until the person says yes;
- writes a formal complaint in English or Hindi and says where to hand it in;
- reads the letter aloud and changes it when asked, by voice;
- files every call and letter under the caller's phone number, so the letter can be opened,
  printed or saved as a PDF on the website later.

**Call Arzi:** +91 80 6427 4500 (any phone in India, any time).

**Website:** https://arzi.online (type your phone number, tap the mic).

Built for the Scaler × Wispr Flow **Build for Bharat** hackathon.

## How it works

```
Caller ── Indian 080 number ──┐
                              ├─► Arzi agent on Sarvam ── 6 API tools ─► Arzi server (Lightsail)
Website ── Sarvam Web SDK ────┘   (hears, thinks, speaks)                 │ intake + letter code
   ▲                                                                       │ call history
   └──────────── live letter, history pages ◄─────────────────────────────┘──► DynamoDB
```

- **The voice agent runs on Sarvam AI's hosted Voice Agents platform**: Saaras speech-to-text,
  Sarvam's model and Bulbul v4 voices, with an Indian phone number rented from Sarvam. Its prompt
  is in [`sarvam/suno/prompt.txt`](sarvam/suno/prompt.txt).
- **Our server answers the agent's tools** (`/api/agent/*`): it records facts, takes the yes or no
  to the read-back, writes and edits the letter. The model only proposes; the intake code decides
  what is stored, confirmed and asked next, so a letter never contains anything the caller did
  not say and confirm.
- **Every call is filed under the caller's phone number** in DynamoDB. Finished calls (length,
  transcript in the caller's language and English) are read from Sarvam's analytics API, and the
  cost of each call is what Sarvam charged for it (its `usage_cost` and `telephony_cost`).
- **The website** starts a call with the typed phone number, shows the letter as it is written,
  lists a number's letters under **My letters**, and shows every user, call, transcript, letter
  and cost under **History** (`/app/history`; no login). The **Admin portal** (`/admin`; no login)
  shows the totals, costs and stack for demos.

Diagrams: [system architecture](docs/architecture/diagrams/system-architecture.html) and [tech stack](docs/architecture/diagrams/tech-stack.html).

| Part | What it does |
|---|---|
| `src/arzi/domain/` | Complaint types and their facts, the intake state machine, value parsing, the letter builder and edits. |
| `src/arzi/agent/` | The tool contract: request models, the controller, and the sentence Arzi says after each tool. |
| `src/arzi/calls/` | Calls: phone numbers, cost, the store (DynamoDB or memory), live updates, reading finished calls from Sarvam. |
| `src/arzi/web/` | FastAPI: the tools, the website call, the history API, and the guide's voice. |
| `src/arzi/web/static/` | The landing page (`index.html`, with a recorded demo call in `voice/demo/`), the mobile-first app (`app.html`) and the history pages (plain HTML/CSS/JS). |
| `infra/` | CloudFormation for the calls table and the GitHub deploy role (set up once; deploys run in GitHub Actions). |
| `sarvam/` | The Sarvam agent's prompt, kept here so changes can be reviewed. |

## Quick start

```bash
git clone https://github.com/KarthikRommula/Arzi.git
cd Arzi
docker compose up --build  # no keys needed to see the app
```

Open **http://localhost:8000** for the landing page and **/app** for the app (its History tab,
`/app/history`, is the call history). Without keys you see the full app home screen
with a "voice assistant not set up" notice; docker compose also starts DynamoDB Local for the
call history. To talk to Arzi, copy `.env.example` to `.env` and add the Sarvam settings. Step by
step: [docs/guides/setup.md](docs/guides/setup.md).

## The company portal

A company can use Arzi as its complaint line: each letter becomes a numbered complaint at
**/company**, staff approve calls back to the employee, and only the employee's yes closes it. Try
it with made-up complaints, with nobody called: `uv run python scripts/demo_company_portal.py`. How
it works: [docs/plan/04-company-portal.md](docs/plan/04-company-portal.md).

## Development

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run arzi-web               # http://localhost:8000
```

## Deployment

Every deployment goes through GitHub Actions (`.github/workflows/deploy.yml`): a push to `main`
runs the checks, builds the image, and rolls out a new Lightsail deployment. See
[docs/guides/deployment.md](docs/guides/deployment.md).

## Cost controls

- **Calls end after 15 minutes** (the agent's maximum call length) and after three unanswered
  silence prompts.
- **Rate limits.** Each visitor gets at most 30 website calls and 80 guide phrases per hour.
- **Guide audio is cached.** Each guide phrase is synthesised once, then replayed for free.
- **Every call's cost is recorded exactly as Sarvam charged it** (`usage_cost` and `telephony_cost` from its analytics; console test calls are free). Arzi has no price list or formula of its own: a call Sarvam gave no figure for has no cost.
