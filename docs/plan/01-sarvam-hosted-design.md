# Design: Arzi on Sarvam's hosted voice agent, with a call history on the website

Status: agreed in discussion on 2026-12-08; this document records it.

## Intent

Arzi turns a spoken complaint into a formal letter. Until now the voice agent ran on LiveKit
(Cloud, then a planned AWS ECS service) with a US phone number. Arzi now runs on **Sarvam's hosted
Voice Agents platform** with a **Sarvam-rented Indian 080 number**: Sarvam listens, thinks and
speaks; our own code only answers the agent's tools, stores every call, and serves the website.

The phone is the **primary** channel: a caller with any phone dials the number. The website is
**secondary**: the same agent, plus the letter appearing on screen as it is written, and a history
of every call.

## Goals

- **Phone:** an Indian caller dials the 080 number at any hour, talks in Telugu, Hindi or English,
  confirms their details once, hears the letter, and is told where to hand it in.
- **Website call:** the person types their phone number, taps the mic, talks to the same agent,
  and watches the letter appear and change live.
- **Letters by phone number:** anyone who called can type their number on the website and see,
  print or save (PDF) their letters.
- **History:** a Users table (one row per phone number) → that user's calls → one call with its
  call id, channel, start and end, length, cost, language, issue type, outcome, transcript and
  the letter.
- **Cost per call** is shown for every call and summed per user.
- Budget: about ₹400 of Sarvam credit plus the ₹100 signup credit; no new monthly AWS cost.

## Non-goals

- **No login, no codes.** Anyone with the link can see every call. Accepted for demos with test
  calls; a password can be added later if real people use it.
- **No settings admin page.** Prompts, voices, languages and timing are edited in Sarvam's
  dashboard, which has drafts, committed versions and rollback.
- No SMS or WhatsApp delivery of the letter.
- No outbound calls (campaigns).
- No more languages than Telugu, Hindi, Tamil, Kannada and English on the agent for now (the website's screen
  text keeps its seven languages).

## Anti-goals (failures even if it works)

- A letter that contains a fact the caller did not say, or a letter written before the caller
  said yes to the read-back. (Kept from the original design; enforced by the intake code.)
- A tool request from anyone but Sarvam changing a call.
- Calls that are stored without their cost, or a cost that cannot be explained from the call
  length and the published prices.
- A Sarvam credential or AWS key in the browser, the repo, or a log.

## Constraints

- **Sarvam Free plan** (from the Voice Agents MCP): one prompt (single state); no model choice;
  no in-call variable updates (output variables are extracted after the call; tool replies may
  be saved into variables); 4 calls at once; calls up to 25 minutes; API tools with
  model-filled arguments of type Text, Number, Boolean or one-of-a-list (no lists or objects).
- Tool requests carry only fixed values, agent variables and model-filled values. **They do not
  carry the call's id.**
- Prices: agent ₹3.50 per started minute (models included); phone ₹0.20 per started 30 s; number
  ₹59/month (launch offer), then ₹159.
- Sarvam calls our tools from `4.213.167.70` and `35.154.84.150`, over HTTPS, with up to 30 s per
  request (8 s default).
- The repo must still start with `docker compose up` and no `.env` (hackathon rule).

## Approaches considered

**Where our server runs.** (1) The existing Lightsail container service `arzi` (Mumbai, nano):
free HTTPS address, already paid from AWS credit, one container. (2) AWS ECS Fargate (the CDK in
the paused plan): more moving parts and cost for no gain now. (3) A new VPS with a domain: ₹100
plus TLS work. **Chosen: Lightsail.** The domain is optional.

**Storage.** (1) DynamoDB, one table, on-demand: each user and each call is a single lookup;
free at this size. (2) S3 JSON files: listing and totals would need our own code. (3) Lightsail
managed database: $15/month. **Chosen: DynamoDB.** Lightsail containers cannot take an IAM role,
so the app gets an access key for an IAM user limited to this one table, stored in the Lightsail
service's environment.

**Linking a tool request to its call.** (1) By the caller's phone number: every tool request
sends the number (an agent variable); our server keeps one open call per number. (2) An on-start
hook that mints a call id and returns it as an agent variable: depends on a Free-plan behaviour
not yet tested. **Chosen: (1)**, with (2) as the fallback.

**Filling in the call record.** (1) Our server stores the intake state and the letter on every
tool request; Sarvam's end-of-call webhook adds the call id, length, transcript and outcome.
(2) Poll Sarvam's analytics API for each call. **Chosen: (1)**; (2) is the fallback if web calls
do not fire the webhook.

## Design

### The pieces

```
Caller ── 080 number ──┐
                       ├─► Sarvam agent "Arzi" ──── API tools (HTTPS + key) ───┐
Website ── Web SDK ────┘     (Telugu/Hindi/English, Bulbul v4)                 ▼
   ▲  ▲                                                     Lightsail "arzi" (FastAPI)
   │  └──── Web SDK session via our proxy (key stays on the server) ◄──┤ intake + letter
   └─────── live letter (server-sent events) ◄─────────────────────────┤ history pages
                         Sarvam end-of-call webhook ──────────────────►│
                                                                        ▼
                                                              DynamoDB "arzi-calls"
```

### The Sarvam agent

Built through the Voice Agents MCP in the playbook's order, then committed.

- **Agent variables (input):** `caller_phone`. On a phone call it is filled from the caller's
  number; on the website the page passes it in `agent_variables`.
- **Agent variables (output, after the call):** `call_outcome`, one of `letter_created`,
  `details_collected`, `dropped`; `issue_type`.
- **Call goal:** success when `call_outcome` equals `letter_created`.
- **Languages:** Telugu, Hindi, Tamil, Kannada, English (Tamil and Kannada added 2026-12-08); starts in English and switches by the caller's speech
  (platform behaviour, never written in the prompt).
- **Voice:** one Bulbul v4 female voice from `list_voices`; pace 1.0.
- **Prompt:** English, the playbook's seven sections (Persona, Environment, Objective, Speaking
  style, Facts, Conversation guidelines, Guardrails). The flow: welcome; hear the story; call the
  record tool; ask only what the server says is missing, one question at a time; read back the
  summary the server returns and wait for yes or no; create the letter; read it; say where to
  submit it; offer changes; close.
- **Opening line:** welcomes the caller, says it is Arzi, asks what happened (under 25 words).
- **Silence nudges:** two (about 6 s and 12 s), then end the call.
- **Voicemail:** a short static line (required by the playbook even on an inbound agent).
- **Maximum call length:** 15 minutes (caps the cost of one call at about ₹58).

### Tools (all answered by our server, `POST /api/agent/<tool>`)

Every request carries `caller_phone`, bound to Sarvam's call-context User Identifier. Only
requests from Sarvam's published addresses are accepted (no credential is stored on Sarvam). Every reply includes `say`: one short English
sentence for the agent (the platform translates it), and `resp_template` is `{{say}}`. The
controller already returns facts rather than prose; a small phrasing layer turns its result into
`say`.

| Tool | Model-filled arguments | Server action (existing code) |
|---|---|---|
| `record_facts` | `issue` (one of the six issue types), `story` (Text), and each fact as its own optional Text field: `name`, `phone`, `employer`, `employee_id`, `amount`, `period`, `location`, `work_type`, `addressee`, `complaints_made`, `pension_office`, `ppo_number`, `consumer_number`, `problem`, `since`, `scheme`, `service`, `against` | `IntakeController.record` |
| `confirm_details` | `correct` (Boolean), `wrong_fields` (Text, optional: the fact names the caller said were wrong, comma-separated) | yes: confirm every pending fact. No with `wrong_fields`: clear only those, keep the rest pending. No without it: change nothing, and `say` asks which detail is wrong. Corrected values come back through `record_facts` |
| `mark_unknown` | `field` (one of the fact names) | `IntakeController.unknown` |
| `create_letter` | `letter_language` (`en` or `hi`) | `IntakeController.create_letter`; `say` includes where to submit it |
| `edit_letter` | `kind` (one of the four edit kinds), `field`, `value`, `paragraph_number`, `text` | `IntakeController.edit` |
| `read_letter` | none | returns the letter text (English or Hindi, as written) in `say`; the platform speaks it in the caller's language. If check 1 shows tool text is not translated, it returns our own Sarvam Translate version for Telugu callers instead |

The caller's own number fills the `phone` fact as soon as a call opens (still read back like any
other fact).

### Our server (the existing FastAPI app on Lightsail)

- **Calls in progress:** a map from phone number to an open call (`IntakeController` plus call
  metadata) held in memory and written through to DynamoDB on every change. A tool request for a
  number with no open call, or whose open call is older than 30 minutes, opens a new call.
- **Every call is a new complaint.** A returning caller starts fresh; their earlier letters stay
  in their history. Resuming an unfinished complaint is out of scope.
- **One call per number at a time.** `POST /api/web/start` refuses a number that already has an
  open call ("this number is on a call now"), so a second tab or a typed-in number cannot join a
  live call. Accepted limit: a phone call that starts while a website call with the same number
  is open joins it (rare in demos).
- **End of call:** the server reads Sarvam's analytics list of finished interactions (with
  transcripts) every minute, and at once when the phone deployment's webhook or the page says a
  call ended. It matches each interaction to the open call by phone number, adds the interaction
  id, start, end, length, transcript and outcome, computes the cost, closes the call and updates
  the user's totals. The webhook body is never trusted, so a forged webhook cannot plant data.
  (Built this way instead of parsing a signed webhook: one path for phone and website calls, and
  no webhook secret to handle.)
- **Caller number on a phone call:** each tool also sends Sarvam's call-context **User
  Identifier** (the caller's number on inbound calls), bound in the dashboard; the server uses
  `caller_phone` or `user_identifier`, whichever is a valid number.
- **Cost:** `ceil(seconds / 60) × ₹3.50`, plus `ceil(seconds / 30) × ₹0.20` for phone calls. The
  prices are settings, so a price change is a config change.
- **Website call:** `POST /api/web/start` (phone number) opens the call with channel `web` and
  returns what the Web SDK needs; the SDK talks to Sarvam through our proxy so the Sarvam key
  never reaches the browser.
- **Live letter:** `GET /api/live/<phone>` streams the controller's `payload()` (server-sent
  events) after every tool request; the page renders it as today. Falls back to polling every
  2 s if the stream is cut.
- **History:** `GET /api/users`, `GET /api/users/<phone>/calls`, `GET /api/calls/<call_id>`.
- **Speech for the guide** (`/api/tts`) and **letter translation** for the on-screen "my
  language" view stay as they are.

### Storage: DynamoDB table `arzi-calls` (ap-south-1, on-demand)

| Partition key `phone` | Sort key `sk` | Holds |
|---|---|---|
| `+9198…` | `USER` | first and last call time, number of calls, total cost |
| `+9198…` | `CALL#<start ISO time>#<call id>` | channel, Sarvam interaction id, start, end, seconds, cost, language, issue, outcome, intake state, letter, transcript |

The Users list is a scan for `sk = USER` (fine at demo size). The table and the IAM user's policy
are defined in a small CloudFormation template in the repo; the access key itself is created once
and pasted into the Lightsail environment, never committed. Locally, docker compose runs
DynamoDB Local, so `docker compose up` still needs no keys.

### Website

- Home: a phone-number field above the mic. Tapping the mic starts a Web SDK session with
  `caller_phone`, then shows the conversation and the live letter.
- "My letters": type a number to see that number's calls and letters (print or PDF as today).
- History: Users table → calls → call detail, newest first:

```
Users                                   (newest last call first)
 Phone        │ Calls │ Last call │ Total ₹
 +91 98xxx…21 │   3   │ 08 Dec    │ ₹42.10     ← row opens the user's calls

Calls for +91 98xxx…21
 Call ID │ Channel │ Started      │ Length │ Cost   │ Issue        │ Outcome
 c_7f3a… │ phone   │ 08 Dec 14:02 │ 4m 10s │ ₹17.40 │ unpaid wages │ letter created   ← opens

Call c_7f3a…: transcript (as Sarvam returns it) · the letter (print / PDF) · language ·
issue · start and end · length · cost split (agent minutes, phone) · outcome
```

### Phone

Rent one Karnataka 080 number from Sarvam (KYC in the dashboard by the user, then ₹59). Create
the inbound deployment through the MCP with no hours set, so it answers 24/7, pinned to the
committed agent version, with the webhook pointing at our server.

## Cost

| Item | Cost |
|---|---|
| Phone minute | ₹3.50 + ₹0.40 = ₹3.90 |
| Website minute | ₹3.50 |
| Number | ₹59 for the first 30 days |
| A 5-minute phone demo | about ₹19.50 |

₹400 of credit less the number leaves about ₹340: about 87 phone minutes, or about 17 five-minute
phone demos. Each Sarvam test run costs ₹2.

## Checked early in the build (each decides a fallback)

1. Whether `resp_template` is spoken word for word or handed to the model, and whether tool text
   is translated into the caller's language (the `say` field works either way; `read_letter`
   switches to our own translation if it is not).
2. How the caller's number reaches `caller_phone` on a phone call.
3. Whether a website call fires the end-of-call webhook; if not, the server fetches the
   interaction from the analytics API when the page reports the call ended.
4. What the Web SDK proxy must forward.
5. Whether Lightsail's load balancer keeps a server-sent-events stream open.

## Who does what

- **The team, in Sarvam's dashboard:** KYC and buying the number; storing the tool credential
  and selecting it on each tool; topping up credit.
- **The team, in AWS:** approving the CloudFormation stack, creating the IAM user's access key
  and putting it in the Lightsail environment.
- **The builder:** everything else, through the repo, the Voice Agents MCP and the
  `intellioai-prod` AWS profile; asking before any step that spends money or changes a live
  system.

## Left to the builder

Module layout inside `src/arzi/`, the exact `say` sentences, the page's styling of the history
screens (following the existing design), and the test split.
