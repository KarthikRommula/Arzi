# Arzi on Sarvam: build plan

**Goal:** Arzi answers an Indian 080 number and a website call through one Sarvam-hosted agent,
and the website shows every user, call, transcript, letter and cost.

**Architecture:** Sarvam runs the conversation. Our FastAPI app on Lightsail answers six agent
tools with the existing intake code, keyed by the caller's phone number, writes every call to a
DynamoDB table, closes calls from Sarvam's end-of-call webhook (phone) or analytics API (web),
and serves the website (live letter by server-sent events, history pages).

**Tech stack:** Python 3.14, FastAPI, Pydantic v2, aiohttp, boto3 (DynamoDB, run in a thread),
moto for tests, DynamoDB Local in docker compose, CloudFormation for the table, the Sarvam
Voice Agents MCP for the agent, the Sarvam Web SDK (`sarvam-conv-ai-sdk/browser`) in the page.

**Spec:** [01-sarvam-hosted-design.md](01-sarvam-hosted-design.md). Read it with this plan.

**How this plan is run (team decision, 2026-12-08):** build and deploy directly. Task 1 (the
paid spike), the failing-test steps and the paid `send_chat` runs are skipped; the free
research in Task 1 steps 4 and 5 is done while building, and the existing checks (Ruff and the
current test suite) still run before each deploy. The review-focus cases are handled in code.

## Global constraints

- `uv` only; Ruff format and check clean; `uv run pytest` green at the end of every task.
- `docker compose up` with no `.env` starts the site and shows "voice not set up".
- No secret in the repo, a log line or a page: the tool key, the webhook secret, the Sarvam key
  and the AWS access key live in `.env` locally and in the Lightsail environment.
- Nothing is committed or pushed without the team's explicit ask; "checkpoint" below means
  stage only (`git add`).
- Steps marked **(ask)** spend money or change a live system: stop and get a yes first.
- Prices are settings: `ARZI_PRICE_AGENT_MINUTE=3.50`, `ARZI_PRICE_PHONE_30S=0.20` (₹).
- Open calls expire after 30 minutes; one open call per phone number.
- Phone numbers are stored as `+91` plus 10 digits.
- Agent languages: Telugu, Hindi, English. Maximum call length 15 minutes.
- Frontend tasks consult the `apple-design` skills before changing the page (house style).

## Review focus

1. `caller_phone` arrives empty, garbled, or as the literal text `{{caller_phone}}` (an unbound
   variable): the tool answers 422 and logs it; no call is opened under a junk key.
2. The model sends `""` for every fact it did not hear, and `"true"`/`"false"` as strings for
   Booleans: empty facts are ignored, string Booleans are read correctly.
3. The end-of-call webhook arrives twice (retries) or before any tool call (the caller hung up
   at once): the second delivery changes nothing and the user's totals are not double-counted;
   a call with no tool requests is still stored, outcome `dropped`.
4. The app restarts mid-call: the next tool request resumes the open call from DynamoDB
   (started under 30 minutes ago, not ended) instead of starting a fresh complaint.
5. A tool request arrives after the call's webhook already closed it: it opens a new call
   rather than editing a closed one.

---

### Task 1: Spike: settle the five early checks (throwaway)

Nothing from this task ships except the findings. **(ask)** before step 3: it spends about ₹10.

**Files:**
- Create (outside the repo): a scratch FastAPI echo server that logs every request it receives.
- Modify: `docs/reference/sarvam-voice-agents.md` (a "Verified in the build" section).

- [ ] **Step 1:** Run the echo server locally and expose it with a free quick tunnel
  (`cloudflared tunnel --url http://localhost:8001`); note the https URL.
- [ ] **Step 2:** Through the MCP, create a draft agent `arzi-spike`: one input variable
  `caller_phone` (default `+919999999999`), languages Telugu/Hindi/English, and one API tool
  `echo` (POST to the tunnel; body `caller_phone` from the variable, `note` model-filled Text;
  `resp_template` `{{say}}`). The echo server replies `{"say": "Your note is saved. Then say:
  the test is complete."}`.
- [ ] **Step 3 (ask):** `send_chat` against the draft in English, then in Telugu. Record:
  (a) is `say` spoken word for word or rephrased; (b) is tool text translated into Telugu;
  (c) the exact request body and headers Sarvam sent (Text, Boolean and Number encodings).
- [ ] **Step 4:** Install `sarvam-conv-ai-sdk` in a scratch folder and read its browser build:
  record every HTTP and WebSocket path the `baseUrl` proxy must forward, the auth header the SDK
  expects the proxy to add, and the event that carries the interaction id.
- [ ] **Step 5:** Read `analytics` (MCP) for the spike interaction: record the field names for
  interaction id, start, end, duration, transcript messages, and the analytics REST path and
  header (`X-API-Key`).
- [ ] **Step 6:** Deploy nothing yet; check Lightsail SSE later in Task 9. Delete `arzi-spike`
  and stop the tunnel.
- [ ] **Step 7:** Write the findings into the reference doc under named headings that later
  tasks cite: **Tool request shape**, **Tool reply semantics**, **Web SDK proxy contract**,
  **Interaction record fields**. Check 2 (caller number on inbound calls) and the webhook
  payload stay open until Task 10.

### Task 2: Settings, phone numbers and cost

**Files:**
- Modify: `src/arzi/core/config.py`, `.env.example`
- Create: `src/arzi/calls/__init__.py`, `src/arzi/calls/phone.py`, `src/arzi/calls/cost.py`
- Test: `tests/unit/test_config.py`, `tests/unit/calls/test_phone.py`,
  `tests/unit/calls/test_cost.py`

**Interfaces:**
- Produces: `Settings` fields `arzi_tool_key: SecretStr | None` (`ARZI_TOOL_KEY`),
  `sarvam_webhook_secret: SecretStr | None` (`SARVAM_WEBHOOK_SECRET`),
  `sarvam_analytics_key: SecretStr | None` (`SARVAM_ANALYTICS_KEY`), `sarvam_org_id`,
  `sarvam_workspace_id`, `sarvam_app_id: str | None`, `dynamodb_table: str = "arzi-calls"`,
  `dynamodb_endpoint: str | None` (`ARZI_DYNAMODB_ENDPOINT`), `aws_region: str = "ap-south-1"`,
  `price_agent_minute: Decimal = Decimal("3.50")`, `price_phone_30s: Decimal = Decimal("0.20")`,
  property `web_call_ready: bool` (Sarvam key and app id set).
- Produces: `normalize_caller(raw: str | None) -> str | None` → `"+91XXXXXXXXXX"` (reuses
  `parse_phone`; `None` for empty, junk, or text containing `{{`).
- Produces: `Channel = Literal["phone", "web"]`; `CallCost(BaseModel)`: `agent: Decimal`,
  `phone: Decimal`, `total: Decimal`; `call_cost(seconds: int, channel: Channel, settings)
  -> CallCost`.

- [ ] **Step 1: Failing tests.** `normalize_caller("+91 90000 00000") == "+919000000000"`;
  same for `"09000000000"` and `"9000000000"`; `None` for `""`, `"{{caller_phone}}"`,
  `"12345"`. `call_cost(250, "phone")` → agent `17.50`, phone `1.80`, total `19.30`;
  `call_cost(250, "web")` → total `17.50`; `call_cost(0, "phone").total == 0`;
  `call_cost(60, "web").total == Decimal("3.50")`; `call_cost(61, "web").total == Decimal("7.00")`.
  Settings defaults: table `arzi-calls`, region `ap-south-1`, prices as above,
  `web_call_ready` False with no env.
- [ ] **Step 2:** Run, see them fail. **Step 3:** Implement (cost: ceil to whole minutes, phone
  ceil to 30 s). **Step 4:** Tests pass; add the new keys to `.env.example` as placeholders.
- [ ] **Step 5:** Checkpoint.

### Task 3: Controller changes and the spoken reply

**Files:**
- Modify: `src/arzi/agent/controller.py`, `src/arzi/domain/prompts.py` (the two Telugu strings
  sitting in the English `QUESTIONS` table become English)
- Create: `src/arzi/agent/say.py`
- Test: `tests/unit/test_controller.py`, `tests/unit/test_say.py`, `tests/unit/test_prompts.py`

**Interfaces:**
- Produces: `IntakeController.confirm_reply(correct: bool, wrong_fields: list[str]) ->
  dict[str, object]`: yes confirms all pending; no with fields clears only those; no without
  fields changes nothing and sets `"ask_which": True`.
- Produces: `IntakeController.prefill_phone(digits10: str) -> None` (fills `phone` as
  `pending_confirm`, so it is read back).
- Produces: `say_status(status: dict[str, object]) -> str`, `say_letter_created(result) -> str`,
  `say_edit(result) -> str`, `say_letter(letter_text: str) -> str` in `say.py`: one short English
  sentence (or the read-back summary, or the letter) per controller result.

- [ ] **Step 1: Failing tests.**
  `test_no_with_named_fields_clears_only_those`: after a full read-back, `confirm_reply(False,
  ["amount"])` → `amount` gone, `name` still `pending_confirm`.
  `test_no_without_fields_changes_nothing`: state unchanged, result `ask_which` True.
  `test_phone_prefill_is_read_back`: `prefill_phone("9000000000")` → `phone` pending.
  `say_status` with `next_question_hint` set → returns that question; with `read_back` →
  `"Let me read back what I have. Name: Ravi Kumar. Amount: ₹45,000. ... Is all of this
  correct?"` (values in order, `display_value` formatting); with `refused` → explains the
  detail is needed. `say_letter_created` contains the where-to-submit text.
  Every `QUESTIONS["en"]` value is ASCII.
- [ ] **Step 2:** Fail. **Step 3:** Implement. **Step 4:** Pass. **Step 5:** Checkpoint.

### Task 4: Call records and the store

**Files:**
- Create: `src/arzi/calls/models.py`, `src/arzi/calls/store.py`, `infra/arzi-calls.yaml`
- Modify: `pyproject.toml` (add `boto3`; dev `moto[dynamodb]`), `docker-compose.yml` (a
  `dynamodb` service from `amazon/dynamodb-local`, and `ARZI_DYNAMODB_ENDPOINT` on `web`)
- Test: `tests/unit/calls/test_store.py`

**Interfaces:**
- Produces: `CallRecord(BaseModel)`: `call_id: str` (`c_` + 12 hex), `phone: str`,
  `channel: Channel`, `started_at: datetime`, `ended_at: datetime | None`,
  `seconds: int | None`, `cost: CallCost | None`, `language: str | None`,
  `issue: str | None`, `outcome: Literal["letter_created", "details_collected", "dropped"] |
  None`, `interaction_id: str | None`, `state: IntakeState`, `letter: dict | None`,
  `transcript: list[TranscriptLine]`; `TranscriptLine`: `role: Literal["user", "agent"]`,
  `text: str`, `at: datetime | None`.
- Produces: `UserSummary(BaseModel)`: `phone`, `first_call_at`, `last_call_at`, `calls: int`,
  `total_cost: Decimal`.
- Produces: `class CallStore(Protocol)` with async `save_call(rec)`, `get_call(call_id) ->
  CallRecord | None`, `open_call_for(phone, since: datetime) -> CallRecord | None`,
  `calls_for(phone) -> list[CallRecord]` (newest first), `users() -> list[UserSummary]`
  (newest last call first), `close_call(rec) -> bool` (sets end fields and adds to the user's
  totals once; False if already closed). Implementations `MemoryCallStore` and
  `DynamoCallStore(settings)`; `make_store(settings) -> CallStore` picks Dynamo when a table is
  reachable by endpoint or credentials, else Memory (no-keys mode).
- Keys: `phone` (partition), `sk` = `USER` or `CALL#<started ISO>#<call_id>`; a GSI
  `call_id-index` on `call_id` for `get_call`. Money stored as strings.

- [ ] **Step 1: Failing tests**, run against both stores (parametrized; Dynamo under moto):
  save then `get_call` round-trips; `calls_for` newest first; `users` totals after two closed
  calls; `close_call` twice → second returns False and totals unchanged (review focus 3);
  `open_call_for` returns an unended call started 10 min ago and ignores one started 40 min
  ago (review focus 4).
- [ ] **Step 2:** Fail. **Step 3:** Implement; boto3 calls run in `asyncio.to_thread`; user
  totals updated with a conditional write keyed on the call not yet being closed.
- [ ] **Step 4:** Pass. Write `infra/arzi-calls.yaml`: the table (on-demand, the GSI,
  point-in-time recovery off), an IAM user `arzi-web` with a policy allowing only
  `GetItem/PutItem/UpdateItem/Query/Scan` on the table and its index. Validate with
  `aws cloudformation validate-template --profile intellioai-prod`.
- [ ] **Step 5:** `docker compose up`: the site starts with no `.env` and the store reaches
  DynamoDB Local. Checkpoint.

### Task 5: Open calls, tool service and live updates

**Files:**
- Create: `src/arzi/calls/service.py`, `src/arzi/calls/live.py`, `src/arzi/agent/tools.py`
- Test: `tests/unit/calls/test_service.py`, `tests/unit/test_tools.py`

**Interfaces:**
- Consumes: Task 2, 3, 4 interfaces.
- Produces: tool request models in `tools.py` (lax Pydantic, review focus 2):
  `RecordFactsIn` (`caller_phone`, `issue`, `story`, one optional `str` per fact name),
  `ConfirmIn` (`caller_phone`, `correct: bool`, `wrong_fields: str = ""`), `UnknownIn`
  (`field`), `CreateLetterIn` (`letter_language: Literal["en","hi"] = "en"`), `EditIn`
  (`kind`, `field`, `value`, `paragraph_number: int | None`, `text`), `ReadLetterIn`.
  Empty strings become `None`.
- Produces: `class CallService` with `async handle(tool: str, body: dict) -> ToolReply`
  (`ToolReply`: `say: str`, plus the controller result), `async start_web(phone) -> CallRecord`
  (raises `CallInProgressError` if one is open), `async end_call(event: CallEnded) -> None`,
  `payload(phone) -> dict | None`. Raises `BadCallerError` for an invalid `caller_phone`.
- Produces: `class LiveHub`: `subscribe(phone) -> AsyncIterator[dict]`, `publish(phone,
  payload)`; `CallEnded(BaseModel)`: `phone`, `channel`, `interaction_id`, `started_at`,
  `ended_at`, `seconds`, `transcript`, `outcome`, `issue`, `language`.

- [ ] **Step 1: Failing tests** (Memory store, fixed clock):
  first `record_facts` for a new number opens a call with `phone` prefilled and returns `say`;
  facts sent as `""` are ignored; `correct: "false"` is read as False;
  `caller_phone` `"{{caller_phone}}"` → `BadCallerError` (review focus 1);
  a request 31 minutes after the last opens a new call;
  after a restart (new `CallService`, same store) a request within 30 minutes resumes the open
  call's facts (review focus 4);
  a request after `end_call` opens a new call (review focus 5);
  `end_call` with no prior call stores a call with outcome `dropped` (review focus 3);
  `end_call` computes cost from `seconds` and channel;
  `start_web` for a number with an open call raises `CallInProgressError`;
  every handled request publishes the new `payload` to `LiveHub` subscribers.
- [ ] **Step 2:** Fail. **Step 3:** Implement; the service writes the call through to the
  store after every request. **Step 4:** Pass. **Step 5:** Checkpoint.

### Task 6: HTTP routes

**Files:**
- Create: `src/arzi/web/routes_agent.py`, `src/arzi/web/routes_history.py`,
  `src/arzi/calls/sarvam.py` (webhook signature check, webhook → `CallEnded`, analytics client)
- Modify: `src/arzi/web/app.py`
- Test: `tests/integration/test_agent_routes.py`, `tests/integration/test_history_routes.py`,
  `tests/unit/calls/test_sarvam.py`

**Interfaces:**
- Consumes: Task 5 `CallService`, `LiveHub`; findings **Tool request shape**, **Interaction
  record fields** (Task 1).
- Produces routes: `POST /api/agent/{tool}` (header `X-Arzi-Key` must equal
  `ARZI_TOOL_KEY`, else 401; unknown tool 404; `BadCallerError` 422; always JSON with `say`);
  `POST /api/sarvam/webhook` (signature over timestamp and body with `SARVAM_WEBHOOK_SECRET`,
  older than 5 minutes refused, 401 on mismatch); `POST /api/web/start {phone}` (409 when a
  call is open); `POST /api/web/end {phone, interaction_id}` (fetches the interaction from the
  analytics API, then `end_call`); `GET /api/live/{phone}` (server-sent events, payload on each
  change, a comment ping every 15 s); `GET /api/live/{phone}/now` (one payload, the polling
  fallback); `GET /api/users`; `GET /api/users/{phone}/calls`; `GET /api/calls/{call_id}`.
- `/api/config` gains `live` = `web_call_ready`.

- [ ] **Step 1: Failing tests**: tool request without or with a wrong key → 401; good key and a
  `record_facts` body → 200 with `say`; junk `caller_phone` → 422; webhook with a valid
  signature → call closed; same delivery again → 200 and totals unchanged; bad signature or
  stale timestamp → 401; `web/start` twice → second 409; history routes return the stored
  users, calls (newest first) and one call with transcript and cost.
- [ ] **Step 2:** Fail. **Step 3:** Implement; the analytics client uses aiohttp with the
  `X-API-Key` header and the path from the findings. **Step 4:** Pass. **Step 5:** Checkpoint.

### Task 7: Website call with the phone number and the live letter

Consult `apple-design` and `apple-design-interaction` first.

**Files:**
- Create: `src/arzi/web/static/sarvam.js` (the call engine), `src/arzi/web/routes_proxy.py`
  (the Web SDK proxy)
- Modify: `src/arzi/web/static/index.html`, `app.js`, `i18n.js`, `styles.css`,
  `src/arzi/web/app.py`
- Test: `tests/integration/test_proxy.py`

**Interfaces:**
- Consumes: finding **Web SDK proxy contract**; routes from Task 6.
- Produces: `SarvamEngine` in `sarvam.js` with the same surface `app.js` used before
  (`start({resume})`, `stop()`, `micTapped()`, `connected`, `live`), driven by
  `ConversationAgent` with `apiKey: ""`, `baseUrl: "/api/sarvam/"`, `agent_variables:
  {caller_phone}`, and page updates from `/api/live/{phone}` (falls back to polling
  `/now` every 2 s if the stream drops).

- [ ] **Step 1: Failing proxy tests**: the proxy adds the Sarvam key header server-side, never
  returns it, forwards only the paths in the contract (others 404), and refuses when
  `web_call_ready` is False.
- [ ] **Step 2:** Fail. **Step 3:** Implement the proxy, then the page: a phone-number field
  above the mic (validated with the same rules as `normalize_caller`, remembered on the
  device), `web/start` before connecting, `web/end` after, a clear message on 409.
- [ ] **Step 4:** Tests pass; manual check with `uv run arzi-web` against the draft agent: the
  letter appears and updates as facts are confirmed. Checkpoint.

### Task 8: History pages

Consult `apple-design` and `apple-design-foundations` first.

**Files:**
- Create: `src/arzi/web/static/history.html`, `history.js`
- Modify: `index.html` ("My letters" opens history filtered to the typed number), `styles.css`,
  `i18n.js`

- [ ] **Step 1:** Users table → calls → call detail exactly as sketched in the design (columns,
  newest first, ₹ to two decimals, cost split, transcript as a chat, the letter with print and
  PDF reusing the existing renderer). Deep links: `history.html#+91…` and `#call=c_…`.
- [ ] **Step 2:** Manual check against data saved by Task 7; an empty store shows "No calls
  yet". Checkpoint.

### Task 9: Cloud setup and deploy (ask)

- [ ] **Step 1 (ask):** Deploy `infra/arzi-calls.yaml` to `ap-south-1` with the
  `intellioai-prod` profile.
- [ ] **Step 2 (team):** Create the `arzi-web` access key in the console; generate the tool key
  with a command that writes it straight into `.env`; put `ARZI_TOOL_KEY`, the AWS key pair and
  the Sarvam values into the Lightsail service environment. Values are never printed.
- [ ] **Step 3 (ask):** Build the image and push a new Lightsail deployment of `arzi`; keep the
  previous deployment's image id to roll back. Check `/healthz`, `/api/config`, and that
  `/api/live/{phone}` stays open past 60 s through Lightsail (check 5; if it is cut, the page's
  polling fallback is the path and the design notes say so).

### Task 10: The Sarvam agent and the phone line

Follow `sarvam://playbooks/agents` in its build order.

**Files:**
- Create: `sarvam/prompt.txt` (the committed prompt, kept in the repo for review),
  `sarvam/agent.json` (variables, languages, voice, nudges, goal, tool definitions)

- [ ] **Step 1:** Create the agent `Arzi`: input `caller_phone`; outputs
  `call_outcome` (enum) and `issue_type`; the call goal (`call_outcome` equals
  `letter_created`); the six tools from the design pointing at the Lightsail URL, each with
  `resp_template` `{{say}}` and an `on_failure` line; languages Telugu/Hindi/English; one
  Bulbul v4 female voice from `list_voices`; max call 900 s.
- [ ] **Step 2:** Write the prompt in the playbook's seven sections, then the opening line,
  nudges (about 6 s and 12 s, then end) and voicemail. Save both files in `sarvam/`.
- [ ] **Step 3 (team):** In the dashboard, store the tool key as a credential and select it on
  each of the six tools.
- [ ] **Step 4 (ask):** `send_chat` runs on the draft (₹2 each): a full unpaid-wages complaint in
  English, a Telugu one, a "no, the amount is wrong" read-back, a skipped employee id, an edit.
  Fix the prompt with `prompt_edits` until each passes; then commit the version.
- [ ] **Step 5 (ask + team):** KYC and rent one 080 number (₹59).
- [ ] **Step 6 (ask):** The team creates the signed webhook in the dashboard (its secret goes
  straight into `.env` and Lightsail); create the inbound deployment through the MCP with no
  hours (24/7), the committed version and that webhook.
- [ ] **Step 7 (ask):** One real call from a team phone: confirm the caller's number reaches
  `caller_phone` (check 2), the webhook payload matches `CallEnded` (adjust the parser and its
  test with the real payload), and the call shows in history with its cost.

### Task 11: Docs and diagrams

- [ ] **Step 1:** Rewrite `README.md` (call the 080 number, the website, history, quick start
  with no keys) and `docs/guides/setup.md` (keys, DynamoDB Local, Sarvam agent setup from
  `sarvam/`, Lightsail deploy and rollback); add `docs/guides/demo-script.md` for the
  new flow; update `docs/CHANGELOG.md` and `docs/README.md`.
- [ ] **Step 2:** With archify, build `docs/architecture/diagrams/system-architecture` and
  `tech-stack` from the code, plus `docs/architecture/tech-stack.md`; validate, deliver,
  visual-check, delete the receipts.
- [ ] **Step 3:** Final gate: `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run pytest`, `docker compose up` with no `.env`. Report to the team; they decide the
  commit.
