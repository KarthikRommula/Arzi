<p align="center">
  <img src="docs/images/banner.jpg" alt="Arzi, made for India: Telugu, Hindi, Tamil, Kannada and English. Call +91 80 6427 4500" width="100%">
</p>

<h1 align="center">Arzi: Voice-First AI Grievance Ecosystem</h1>

<p align="center"><b>Speak in your language. We listen, verify and follow through.</b></p>

<p align="center">
  <a href="tel:+918064274500"><b>Call +91 80 6427 4500</b></a> &nbsp;·&nbsp;
  <a href="https://www.arzi.online">Website</a> &nbsp;·&nbsp;
  <a href="https://www.arzi.online/?tour=1">Guided tour</a> &nbsp;·&nbsp;
  <a href="docs/pitch/arzi-finale.pdf">Pitch deck</a>
</p>

> *"I may not know how to write a complaint, but I know how to explain what happened."*

## The problem

A worker is promised ₹18,000 a month and is paid ₹15,000. They can explain it, but:

| Way to complain | Why it fails |
|---|---|
| Write a formal letter | They can say it, not write it |
| Use an employee portal | Logins, forms and English |
| Tell a supervisor | Fear of losing the job |

We met around 10 to 15 people. They told us filing a complaint is tough, they fear their seniors
and worry about privacy, language is a barrier, and they want to speak in their own.

Since 21 November 2025, industrial workplaces with 20 or more workers must have a grievance
committee ([Industrial Relations Code, 2020](https://www.taxmann.com/post/blog/analysis-the-industrial-relations-code)).
Arzi is a phone line that reaches it. It supports the committee and does not replace it.

## One phone call, three agents

| | Agent | What it does |
|---|---|---|
| 1 | **Suno** listens | Takes the call in Telugu, Hindi, Tamil, Kannada, English or a mix. Recognises an employee from the company's list, asks one question at a time, reads every detail back and writes the letter only after a yes. It asks before the caller's name is shared. |
| 2 | **Dharma** verifies | Reads the complaint against the company's rules and labour law, says what may be wrong and what is missing, and suggests the next step. Staff decide. |
| 3 | **Sandesh** follows up | Once staff approve, calls the employee back. Only the employee's own yes closes a complaint. |

```mermaid
flowchart LR
    W([Worker]) -->|phone call| S[Suno<br/>listens]
    S --> L[Letter and<br/>complaint number]
    L --> D[Dharma<br/>verifies]
    D --> P[Company portal<br/>staff decide]
    P -->|staff approve| C[Sandesh<br/>calls back]
    C -->|worker says yes| X([Closed])
    C -->|no, missed or unclear| P
```

## What makes it trustworthy

- **Money is worked out by code, never by the model.** For being underpaid it is
  (agreed - paid) x months, read back for a yes.
- **Nothing is written without a yes.** The model proposes; the intake code decides what is
  stored, confirmed and asked next.
- **No claim the caller did not make.** Dharma flags a rule only when their own words support it.
- **Only the worker closes it.** A no, a missed call or an unclear answer goes back to review.

## Try it

| | How |
|---|---|
| **Phone** (the product) | Call **+91 80 6427 4500** from any phone, at any hour. The demo company, Sitara Constructions, is made up. |
| **Guided tour** | [arzi.online/?tour=1](https://www.arzi.online/?tour=1) walks through the three agents in about a minute. |
| **Web demo** | [arzi.online/app](https://www.arzi.online/app): type a phone number and tap the mic. |

## How it works

```mermaid
flowchart LR
    Ph([Phone<br/>Indian 080 number]) --> V[Sarvam Voice Agents<br/>Suno]
    Web([Web demo<br/>Sarvam Web SDK]) --> V
    V -->|10 API tools| A[Arzi server<br/>FastAPI on AWS Lightsail]
    A --> DB[(DynamoDB)]
    A --> Dh[Dharma<br/>Sarvam 105B]
    A --> Sa[Sandesh<br/>outbound call]
    A --> CP[Company and admin portals]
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

## Tech stack

| Layer | Used |
|---|---|
| Voice | Sarvam Voice Agents, Saaras speech-to-text, Bulbul v4 voices, rented 080 number |
| Server | Python 3.14, FastAPI, Uvicorn, Pydantic v2, Sarvam 105B |
| Data and web | DynamoDB; plain HTML, CSS and JavaScript |
| Cloud and quality | AWS Lightsail, Docker, ECR, CloudFormation, GitHub Actions, pytest, Ruff |

## Project layout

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

## Status and roadmap

Arzi is a hackathon prototype. Use made-up data only: access control and a call recording notice
are not built yet.

| When | What |
|---|---|
| Before a real company | Sign-in for call history, protected letter links, role-based hiding of private names, a recording notice |
| Pilot | Automatic SMS, escalation when a complaint is ignored, one contractor with real workers |
| Next | Performance tracking (time to resolve, repeat issues), e-Shram and SAMADHAN portal links, more languages |

## Team

| | Role |
|---|---|
| [Karthik Rommula](https://www.linkedin.com/in/karthikrommula/) | AI engineer and UI/UX |
| Saubhagay Goyal | Full stack and testing |

## Documents

[Setup](docs/guides/setup.md) · [Deployment](docs/guides/deployment.md) ·
[Company portal](docs/plan/04-company-portal.md) · [Design system](docs/architecture/design-system.md) ·
[All docs](docs/README.md) · [Changelog](docs/CHANGELOG.md)

Built for the Scaler × Wispr Flow **Build for Bharat** hackathon.
