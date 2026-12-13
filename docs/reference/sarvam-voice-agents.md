# Sarvam AI: Voice Agents platform and model APIs (reference)

What Sarvam offers, as checked on 2026-12-08 against docs.sarvam.ai, the pricing pages and the
team's Sarvam dashboard (Free plan). "Not stated" means the docs do not say.

## 1. Two products

| Product | What it is | How we would use it |
|---|---|---|
| **Model APIs** | Speech-to-text (Saaras v4), text-to-speech (Bulbul v4 Flash), translation (Sarvam Translate, Mayura), chat models (Sarvam 105B), all pay-per-use | Called from our own code |
| **Voice Agents ("Samvaad")** | A hosted voice agent: Sarvam runs listening, thinking and speaking, configured in the dashboard or through the Voice Agents MCP; phone numbers, web SDK, analytics | The agent itself runs on Sarvam; our server only answers its tools |

## 2. Model APIs

| API | Model | Price (pay as you go) | Notes |
|---|---|---|---|
| Speech-to-text | `saaras:v4` (realtime WebSocket, REST, batch) | ₹0.49 / min | 22 Indian languages + English; modes `transcribe`, `codemix`, `translate`, `verbatim`, `translit`; 8 kHz or 16 kHz |
| Text-to-speech | `bulbul:v4-flash` (224 persona voices, `<name>_<lang>_<style>`); `bulbul:v3` (30 voices) | ₹2.00 / 1,000 chars (v4 Flash), ₹3.00 (v3) | 2,500 chars per request; Malayalam and Odia have no v4 Flash personas |
| Translation | `sarvam-translate:v1` (23 languages, formal only, 2,000 chars), `mayura:v1` (11 languages, 4 modes, 1,000 chars) | ₹2.00 / 1,000 chars | `numerals_format` international or native |
| Chat | `sarvam-105b`, `sarvam-105b-conversations`, `gemma4`, `glm5.2` (in the LiveKit plugin) | ₹10 / ₹25 per 1M input / output tokens (105B) | Tool calling and JSON output supported |

- Auth header: `api-subscription-key`. The API runs in AWS Mumbai (`api.sarvam.ai` resolves to
  `ap-south-1`).
- ₹100 free credit for a verified user on signup; credits never expire.
- Official MCP for the model APIs: `uvx sarvam-mcp` (PyPI, by Sarvam AI).

## 3. Voice Agents (Samvaad)

### Building an agent

- **Instruction = Greeting + Instructions.** The greeting is played word for word (per-language
  translations); the instructions drive the model.
- **States** (named phases with their own instructions, tools and next states) are being
  replaced by a "multi-agent" design; a one-agent design is the safe choice.
- **Models:** speech-to-text is Saaras v4 (no picker); the language model has no picker; model
  temperature 0.1–0.9 (default 0.3); no bring-your-own models.
- **Voice:** Bulbul **v4 only** for agents since 30 Nov 2026 (v3 retired); 176 voices; speed
  0.5×–2.0×; pitch; volume 0.7–2.0; pronunciation dictionary JSON up to 5 MB per language.
- **Languages:** 11 Indian languages + English (Hindi, Tamil, Telugu, Bengali, Marathi,
  Gujarati, Kannada, Malayalam, Punjabi, Odia, Assamese); code-mixed speech handled; switching
  language during a call (manual or auto-detected); per-language voices.
- **Conversation settings:** let callers interrupt; sound sensitivity Low/Medium/High; eagerness
  Patient/Normal/Eager; nudges and hang-up after unanswered nudges; max call length up to
  60 minutes.

### Tools

| Tool | What it does |
|---|---|
| End call | Always available |
| Call transfer | Phone number (E.164) or SIP URI, static or from a variable; phone calls only; works with Vobiz, Plivo, Exotel, custom SIP (needs SIP REFER) |
| Knowledge base | Upload PDF/DOC/CSV/TXT/MD; the model queries it (≈500-token chunks) |
| **API tool (HTTPS)** | Calls our server: method, URL, path, params, headers, body, auth (none, bearer, api_key, basic; secrets stored masked); "max wait" up to 30 s; spoken fallback "if it fails"; a response template; "save reply into variables". Runs during the conversation, or as an **on-start** / **on-end** hook |
| Data validator / verifier | Alpha |
| **Code tool** | A Python `tools.py` using `sarvam-conv-ai-sdk` (`SarvamTool`, Pydantic fields as model-filled inputs, `context.set_agent_variable`). **Enterprise / on request** |

**Model-filled tool arguments are supported** (confirmed in the Voice Agents MCP's
`create_api_tool` schema; the public docs do not show it). Each header, query parameter and
body field of an API tool is one of:

- a fixed value (`static`, typed Text / Number / Boolean / JSON);
- an agent variable (`agent_variable`, `{{variable}}`);
- **"let the agent decide"** (`llm_prompt`): the model fills it from the conversation, with a
  `description`, a type (Text, Number, Boolean, "One of a list" with `enum`) and `required`;
- for on-start and on-end hooks, a system variable (call data).

What the agent says after the call is `resp_template`, a Jinja template over the HTTP JSON
reply (`{{field.path}}`); `on_failure` is said when the call fails; without them the call is
silent. Timeout 1–30 s (default 8 s). `save_to_variables` copies reply fields into agent
variables for later turns. The prompt invokes a tool as `call tool:<name>`. Sarvam calls our
server from `4.213.167.70` and `35.154.84.150`; credentials are chosen on the tool in the
dashboard (the MCP will not attach them).

### Variables

- System (read-only): `current_date`, `current_time`, `current_datetime`, `current_day`,
  `start_datetime`, `language_name`.
- Agent variables: input (default value; set by the web SDK's `agent_variables`, the caller's
  number, an on-start hook, or a campaign CSV) and output (String or Enum, with an extraction
  prompt; extracted **after** the call). Tools can read and write variables mid-call ("save
  reply into variables"). Inserted with `@` in the editor.

### Versions

Draft → committed (immutable) → deployed. Deployments, campaigns and tests use committed
versions only. "Revert to this version" exists.

### Phone numbers

- **Rent from Sarvam** (connection "Sarvam Vobiz"): KYC first (Individual or Corporate), then
  buy from a catalogue (Karnataka 080 numbers seen). **₹59/month launch offer; standard
  ₹159/month, and renewals revert to the standard price when the offer ends.** Billed from the
  wallet every 30 days; if credits run short, the number is released at once and its
  deployments are cancelled.
- **Bring your own:** Exotel, Smartflo, Plivo, Twilio, Vobiz, InTalk, Pulse, custom SIP (free on
  Sarvam; the provider bills). Vobiz: auth id/token, and a Vobiz voice application whose answer
  and hangup URLs point at `https://apps.sarvam.ai/api/app-runtime/v1/channels/vobiz`.
- **Inbound:** Deploy → Inbound calls → pick agent + version (locked) + numbers; allowed days and
  hours (default 09:00–18:00 IST, so widen it).
- **Outbound:** campaigns (CSV) or an instant-call API.
- Calls to a Sarvam-rented number can only reach a **Sarvam agent**; that agent may then
  transfer the call to a SIP address (₹0.35 per 30 s).

### Website

- **Web SDK** `sarvam-conv-ai-sdk/browser` (`ConversationAgent`): `app_id`, `agent_variables`,
  `initial_language_name`, `user_identifier`, sample rates. Keep the API key on our server: set
  `baseUrl` to our proxy and leave `apiKey` empty. Each session URL is single-use.
- The page receives **live transcripts** (user and agent), audio level, state and session
  events; it does **not** receive tool calls.
- An embeddable widget (snippet from the dashboard) also exists.

### After a call

- Webhook (signed with HMAC-SHA256 when a stored webhook is used): interaction id, numbers,
  duration, final and extracted variables, transcript (English and Indic text).
- Analytics API (`X-API-Key`): list interactions, transcript, recording (stereo WAV), trace.
- Data retention: indefinite until an owner sets 1 day–24 months.

### Limits on our workspace (Free plan, from the Voice Agents MCP)

- **One state only**, single-prompt mode; **no model selection** (the agent keeps its model).
- **No in-call variable updates**: values learned during the call are extracted afterwards
  (`update_post_interaction` with a `post_interaction_prompt`). Tool replies can still be saved
  into variables with `save_to_variables`.
- Speech-to-text model: `saarika-v3` or `saarika-v4`. Temperature 0–1. Pace 0.9–1.4, pitch
  −0.2 to 0.2. Call length 60–1,500 s (25 minutes). Silence before answering: 4, 6, 9 or 12
  frames. Languages by name (e.g. `Telugu`), any except Sanskrit.
- Memory of recent conversations (`memory_config.episodic_memory_config`) is available.
- Sarvam's own authoring rules (playbook): prompts are written in English and translated by the
  platform; sections Persona, Environment, Objective, Speaking style, Facts, Conversation
  guidelines, Guardrails; `##` headings only; no language-switching instructions in the prompt
  (the platform switches by detected speech); voicemail, silence nudges and the call's goal are
  configured, not written; tools are created before the prompt names them.

### Management by MCP

- **Voice Agents MCP:** `https://mcp.sarvam.ai/voice-agents` (OAuth through Sarvam SSO, one
  workspace, sign-in again every 24 h, 120 calls per minute).
- Tools include `configure_agent` (create, update, clone), `create_http_tool`, `agents`
  (list, commit), `configure_connection`, `configure_deployment`, `verify_phone_number`,
  `place_test_call`, `configure_kb`, `analytics` (transcripts), evals and campaigns.
  `upload_agent_code` and workflows are Enterprise.
- The full agent config schema is served by the MCP as `sarvam://schemas/agent-config`.
- Editing a tool's fields: `configure_app_tool` writes the stored row whole, including fields fed
  by a system variable (Arzi's `user_identifier`). `create_api_tool` can only set fixed values,
  agent variables and model-filled fields, so updating a tool through it would drop
  `user_identifier`. Either way a tool's body list is replaced whole: send every field.

### Prices and limits

| Item | Pay as you go |
|---|---|
| Agent minute (all models included, 60-s pulses) | ₹4.50 (seen in Sarvam's `usage_cost`; console test calls are ₹0) |
| Phone (Sarvam Vobiz) | ₹0.20 per 30 s |
| Number | ₹59/month (offer), ₹159 standard |
| Transfer to phone / SIP | ₹0.40 / ₹0.35 per 30 s |
| Test run (simulated) | ₹2 |
| Calls at once / started per minute | 4 / 20 |
| Higher plans | Pro ₹9,999/month (10 calls at once), Growth ₹49,999, Business ₹1,99,999 |

Free plan: Workflows and code tools are not available.

Per-call cost: until 2026-12-12 the MCP `analytics` interactions report gave each call's
`usage_cost` and `telephony_cost`. Checked on 2026-12-13, it no longer does (nor do `attempts` or an
interaction's trace), and the console's Usage page and its CSV give only totals per period.

## Sources

- https://docs.sarvam.ai/voice-agents/overview and its build, deploy, monitor and API pages
- https://docs.sarvam.ai/voice-agents/build/tools/https-tool
- https://docs.sarvam.ai/voice-agents/build/tools/code-tools
- https://docs.sarvam.ai/voice-agents/build/variables-personalization
- https://docs.sarvam.ai/voice-agents/deploy/sdks/web
- https://docs.sarvam.ai/voice-agents/deploy/telephony/rent-from-sarvam
- https://docs.sarvam.ai/voice-agents/mcp
- https://www.sarvam.ai/products/voice-agents/pricing, https://www.sarvam.ai/api-pricing
- The Sarvam dashboard (Voice Agents, Free plan), viewed 2026-12-08
