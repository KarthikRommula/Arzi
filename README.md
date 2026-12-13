# Arzi

> *"I may not know how to write a complaint, but I know how to explain what happened."*

Arzi is a voice-first complaint line for workers in India (daily-wage, contract and company
workers) who can explain a problem at work but cannot write a formal complaint. They **phone
their company's helpline** (or call from the website) and talk in Telugu, Hindi, Tamil, Kannada or
English, or a mix. Three agents take it from there:

- **Suno listens.** It recognises an employee from the company's list ("Am I speaking with ...?"),
  asks only for what is missing, one question at a time, and reads every detail back once; nothing
  is written until the caller says yes. It writes a formal complaint letter in English, gives a
  complaint number, and asks whether the caller's name may be shared with the company; without a
  clear yes it stays private.
- **Dharma verifies.** It reads each complaint against the company's own rules and the labour
  law, says what may be wrong and what is missing, and suggests the next step. Staff decide.
- **Sandesh follows up.** Once staff approve, it calls the employee back to ask for missing details
  or to check the problem is fixed. Only the employee's own yes closes a complaint.

Money is never added up by the model: an underpaid worker gives the monthly salary the company
agreed and the one it pays, and Arzi works out the total ((agreed - paid) x months) and reads it
back for a yes.

**Call the helpline:** +91 80 6427 4500 (any phone in India, any time; the demo company is the
made-up Sitara Constructions).

**Website:** https://arzi.online (type your phone number, tap the mic). A letter opens from its own
link, such as `arzi.online/UP-111`.

Built for the Scaler × Wispr Flow **Build for Bharat** hackathon.

## How it works

```
Caller ── Indian 080 number ──┐                                       ┌─► Dharma (Sarvam 105B)
                              ├─► Suno on Sarvam ── 10 API tools ─► Arzi server (Lightsail) ──┤
Website ── Sarvam Web SDK ────┘   (hears, thinks, speaks)             │ intake, letter, desk   └─► Sandesh (Sarvam outbound call)
   ▲                                                                   │
   └── live letter, My complaints, History, company portal ◄──────────┴──► DynamoDB
```

- **The voice agents run on Sarvam AI's hosted Voice Agents platform**: Saaras speech-to-text,
  Sarvam's model and Bulbul v4 voices, with an Indian phone number rented from Sarvam. Their
  prompts are in [`sarvam/suno/`](sarvam/suno/) and [`sarvam/sandesh/`](sarvam/sandesh/).
- **Our server answers Suno's tools** (`/api/agent/*`): it recognises the caller, records facts,
  takes the yes or no to the read-back, writes and edits the letter, and answers "what happened to
  my complaint?". The model only proposes; the intake code decides what is stored, confirmed and
  asked next, and works out every total, so a letter never contains anything the caller did not
  say and confirm.
- **Every call is filed under the caller's phone number** in DynamoDB. A company's calls, from the
  phone line or the website, become numbered complaints in its portal. Finished calls (length,
  transcript in the caller's language and English) are read from Sarvam's analytics API.
- **The website** starts a call with the typed phone number (it is the company's call too, so an
  employee's number is recognised), shows the details and letter as they are written (the transcript
  keeps each turn to one line, though Sarvam re-sends a caller's turn as it grows:
  `static/transcript.js`), lists a number's complaints under **My complaints**, and shows every
  call, transcript and letter under **History** (`/app/history`; numbers masked). The **company
  portal** (`/company`; password) is where staff work the complaints; the **Admin portal**
  (`/admin`; password) shows totals and spend for demos.
- **SMS:** Suno tells the caller the letter is sent by SMS. For now the text with the letter's
  link is sent by hand, once per complaint, with `scripts/send_letter_sms.py` (Fast2SMS).

Diagrams: [system architecture](docs/architecture/diagrams/system-architecture.html) and [tech stack](docs/architecture/diagrams/tech-stack.html).

| Part | What it does |
|---|---|
| `src/arzi/domain/` | Complaint types and their facts, the intake state machine (including worked-out totals), value parsing, the letter builder and edits. |
| `src/arzi/agent/` | The tool contract: request models, the controller, and the sentence Arzi says after each tool. |
| `src/arzi/calls/` | Calls: phone numbers, cost, the store (DynamoDB or memory), live updates, reading finished calls from Sarvam. |
| `src/arzi/company/` | The company desk: complaints, the employee list, Dharma's review, Sandesh's calls, the rules. |
| `src/arzi/web/` | FastAPI: the tools, the website call, the history, company and admin APIs, and the guide's voice. |
| `src/arzi/web/static/` | The landing page (`index.html`, with a recorded demo call in `voice/demo/`), the mobile-first app (`app.html`), the history, company and admin pages and the letter link page (plain HTML/CSS/JS). |
| `infra/` | CloudFormation for the calls table and the GitHub deploy role (set up once; deploys run in GitHub Actions). |
| `sarvam/` | The Sarvam agents' prompts and fixed lines, kept here so changes can be reviewed. |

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
- **Every call's cost is what Sarvam charged for it** (`usage_cost` and `telephony_cost` from its
  analytics; console test calls are free). Arzi has no price list or formula of its own. Since
  2026-12-13 Sarvam's reports no longer give a per-call cost, so newer calls show none until it
  does; the Admin portal's other spend (number rent, SMS, domain, AWS) is unaffected.
