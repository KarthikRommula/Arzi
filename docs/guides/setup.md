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

Open http://localhost:8000 (the landing page) and http://localhost:8000/app (the app; its
History tab is http://localhost:8000/app/history). The app's home screen shows a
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
| `ARZI_AWS_COSTS`, `ARZI_USD_INR` | Optional: show Arzi's AWS bill (Cost Explorer, resources tagged `project=arzi`) on the Admin portal, in rupees at `ARZI_USD_INR` (default 95.00; set today's rate). On in the cloud |
| `FAST2SMS_API_KEY` | Fast2SMS Dev API key: the "letter is ready" SMS test script, and the Admin portal's SMS line (read from Fast2SMS's logs). In the cloud it comes from the GitHub secret of the same name; without it the receipt has no SMS line. |
| `ARZI_SPENDING_SINCE` | Optional: the first day counted on the Admin portal (default 2026-12-01, before AWS's first charge). The portal shows everything spent since then, with no period filter. |
| `ARZI_NUMBER_RENT_MONTH`, `ARZI_NUMBER_SINCE`, `ARZI_DOMAIN_YEAR`, `ARZI_DOMAIN_SINCE`, `ARZI_PRICE_TTS_1K_CHARS`, `ARZI_PRICE_TRANSLITERATE_1K_CHARS` | Optional: the Admin portal's fixed fees, each in full on its charge day (₹59 every 30 days from 2026-12-08, as Sarvam renews numbers; ₹109.19 on 7 Dec each year) and Sarvam API prices outside calls (₹2.00 per 1,000 characters). |
| `ARZI_USE_DYNAMODB`, `AWS_PROFILE` | `true` keeps calls, complaints and employees in the AWS table. On a laptop, `AWS_PROFILE` names the AWS SSO profile to sign in with (`intellioai-prod`; refresh it with `aws sso login --profile intellioai-prod`), so `uv run arzi-web` needs nothing else. Leave it unset in the cloud, where the server's own key pair is used |
| `ARZI_ADMIN_PASSWORD`, `ARZI_COMPANY_PASSWORD` | The passwords of the Admin portal (`/admin`) and the company portal (`/company`). Without one, that portal stays closed. In the cloud they come from the GitHub secrets of the same names (`scripts/set-github-secrets.ps1` copies them) |
| `ARZI_COMPANY_PORTAL` | Optional: `false` switches off the company portal at `/company`; the phone line is then an ordinary Arzi line |
| `SARVAM_CALLER_APP_ID`, `SARVAM_CALLER_VERSION`, `SARVAM_CONNECTION_ID` | The calling agent (Sandesh), its committed version, and the phone connection. Until all three are set, staff cannot book a call |

Never commit `.env` or paste its values anywhere.

## 3. The Sarvam agent

The inbound agent, Suno (named `Suno` on Sarvam), is built with the Voice Agents MCP and Sarvam's dashboard:

- **Prompt:** [`sarvam/suno/prompt.txt`](../../sarvam/suno/prompt.txt) (English; the platform
  translates). **Greeting:** [`sarvam/suno/greeting.txt`](../../sarvam/suno/greeting.txt) (the agent's
  intro message; saving the English text regenerates the other languages). Languages Telugu, Hindi, Tamil, Kannada and English, with language detection set to run once
  (`language_config.language_identification.lid_mode: once`: the call stays in the language the
  caller chose, and a short answer such as a company's name no longer flips it to English; a
  caller who asks for another language is switched by the agent's language tool); voice Kavitha (Bulbul v4); maximum call
  15 minutes; three silence prompts, then the call ends; a voicemail line.
- **Before uploading the prompt,** replace `{{farewell}}` with the lines of
  [`farewell.txt`](../../sarvam/suno/farewell.txt) and `{{privacy}}` with the lines of
  [`privacy.txt`](../../sarvam/suno/privacy.txt), each line written as `Language: "sentence"`
  and separated by `; `. They are fixed words, never agent variables.
- **Ten API tools**, each `POST https://<server>/api/agent/<tool>`: `record_facts`,
  `confirm_details`, `mark_unknown`, `create_letter`, `edit_letter`, `read_letter`, `check_status`,
  `confirm_identity` (Boolean `is_them`: the caller's answer to "Am I speaking with …?"),
  `set_privacy` (Boolean `share`: whether their name and details may be shared) and
  `identify_caller`. `identify_caller` runs on its own as the call starts (lifecycle "start", no
  spoken reply) and saves the reply's `caller_name` into the agent variable `caller_name`
  (`save_to_variables`; the variable's default is empty). Each sends two fields:
  `user_identifier`, the call-context variable **User Identifier** (the caller's number on a phone
  call), and `caller_phone`, the agent variable that only the website fills in. Its default
  must be empty: on the phone line a value there would stand in for the caller's own number. The
  reply's `say` field is what the agent says (`resp_template` `{{say}}`).
- **The details each tool may send:** `record_facts` declares one optional field per detail the
  server accepts (`ALL_FIELDS` in `src/arzi/domain/issues.py`): `name`, `employer`,
  `employee_id`, `amount`, `monthly_salary`, `agreed_salary`, `paid_salary`, `period`, `location`,
  `work_type`, `complaints_made`, `pension_office`, `ppo_number`, `problem`, `since`, `scheme`,
  `against`, `phone`, plus `issue` and `story`. `confirm_details` (`wrong_fields`), `mark_unknown`
  (`field`) and `edit_letter` (`field`) name the same details. A detail added in code must be
  added to these four tools on Sarvam too, or the agent has nowhere to put it. Amounts are never
  added up by the agent: for underpaid it sends the agreed and paid monthly salaries, and the
  server works out the total. A word for the company rather than its name ("company", "my
  company", "employer", "office") counts as no name given, so it never replaces the helpline's
  company on record (`_NOT_A_NAME` in `src/arzi/agent/tools.py`).
- **Who may call the tools:** only Sarvam's published addresses (`ARZI_SARVAM_TOOL_IPS`,
  default `4.213.167.70` and `35.154.84.150`). No key is stored on Sarvam.
- **Outputs after each call:** `call_outcome` (the call goal: `letter_created`), `issue_type`,
  `call_summary`.
- Commit a version after every change; the phone deployment is pinned to a committed version.

### Sandesh, the calling agent

Built the same way: [prompt](../../sarvam/sandesh/prompt.txt) and
[greeting](../../sarvam/sandesh/greeting.txt), no tools. What it must declare, and how a call
works, is in [the company portal](../plan/04-company-portal.md). It needs no deployment: the
server names its committed version in `SARVAM_CALLER_VERSION`.

To try it for nothing, use Sarvam's test agent or a text chat with sample values in its variables
(clear them afterwards). A real outbound call is charged.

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
