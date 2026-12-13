# Changelog

## Unreleased

- **A caller is not asked who they are twice.** Giving your own name to check an old complaint
  now counts, so a new complaint on the same call does not ask "Am I speaking with ...?".
- **Long company names stay whole** on the call screen: the "From your company" label moves below
  instead of splitting the word.

- **New README:** a banner, the problem, the three agents, two diagrams, ways to try it, the tech
  stack, roadmap and team.

- **New pitch deck** (`docs/pitch/arzi-finale.pptx` and `.pdf`): thirteen slides in the landing page's
  design, with the three agents, tech stack, competitors, market, business model, risks, team and field
  photos (faces blurred). It replaces the old `arzi-deck` files.

- **Guided tour for reviewers.** The landing page has "Take the tour": why Arzi exists, the three
  agents (2.1 to 2.3, switching the tab), the recorded demo, the helpline number, the company side and
  the web app, then three stops in `/app`. A first visit (or `/?tour=1`) is asked first ("Show me" or
  "No thanks") and is not asked again; a refresh mid-tour resumes on the same step.
  On phones the card keeps 16px from both sides; on short screens it is tighter and sits above its target.
  Built on driver.js 1.14.0 (MIT), vendored in `web/static/vendor/driver`; the tour is in
  `tour.js` and `tour.css`.

- **Docs caught up with the last changes:** the design system describes the landing page's two
  full screen views (the demo, and the closing card as a screensaver); the setup guide says generic
  words for a company are not taken as its name; the README says the website transcript keeps each
  turn to one line.

- **The landing page says "complaint letter" and shows a real one.** "How it works": the step is
  now "Complaint letter" ("Suno writes a formal complaint letter from only what you said ..."),
  its sample matches Arzi's letter ("Subject: Complaint regarding non-payment of wages",
  "Respected Sir/Madam, I, Ramesh Kumar, wish to bring the following matter to your kind
  notice ..."), the intro says "Four steps, starting with one phone call" (Sandesh's follow-up
  is a later call), Confirm reads back "your details" (an employee's name comes from the list),
  and "Why we built Arzi" says Suno writes "the complaint letter".

- **No scrollbar in the full screen demo.** The call's lines were sized so the whole card came out
  about 2px taller than the screen, which showed a scrollbar; they now leave room, and neither full
  screen view shows a bar (checked at 1920x1080, 1536x864, 1440x900 and 1366x768).

- **"My company" is not a company's name.** In a text test (13 December), "My company promised me
  ..." reached the server as employer "company" and replaced the helpline's company on record,
  so the read-back said "You worked for company". Words such as company, my company, employer
  and office are now treated as no name given for the company, the pension office and who a
  complaint is against (`agent/tools.py`).

- **The landing page's headline and tab say "Voice-First AI Grievance Ecosystem".** The hero
  reads "Voice-First AI / Grievance Ecosystem" (was "Every Voice Heard. Every Complaint
  Resolved."), and the tab "Arzi · Voice-First AI Grievance Ecosystem". On phones the headline
  now grows with the screen (`min(40px, 10vw - 6px)`), so each half stays on one line from 320px.

- **The closing card has a full screen button too, as a screensaver.** The "Arzi, Made for india"
  card gets the demo's round button (a light pill with a midnight icon on the gradient; shown on
  hover, always on touch screens). Full screen shows it as a floating window, like the demo's: the
  card, rounded and lifted, fills the screen inside a margin of the page's magnolia, the words
  centred and larger above the skyline (a `.closing-wrap` around the card is what goes full screen). After three still seconds the button and the cursor fade
  out, and come back when the mouse moves; the button or Esc closes it. One script serves both
  buttons (`fullScreen()` in `landing.js`). On phones, where the button always shows, the card has
  64px of room at the top so the button never covers "Arzi".

- **A short answer no longer switches the call to English.** On the 10:53 call, the caller was
  speaking Hindi and answered "Ah Sitara."; Sarvam's language detection, run on every sentence,
  labelled that 1.6-second name as English (99.99%) and Suno went on in English, although the
  prompt says to stay in the caller's language and the platform's 3-second minimum for detection
  was already set. Suno's detection now runs once (`lid_mode: once`): the call keeps the language
  the caller chose, and changes only when they ask, through the agent's language tool. Verified
  only by a voice call: text chats do not go through speech recognition.

- **A recognised employee is no longer asked for their company.** On a website call (13 December,
  10:53) Suno recognised the caller from the employee list and filled in their name, ID and
  address, but the read-back left out the helpline's company (on record, so never read back).
  The agent took it as missing, asked "what is the name of your company?" itself, and the
  answer "Sitara" replaced "Sitara Constructions". Now the read-back names the company first
  ("You worked for Sitara Constructions and ...") though it needs no yes, and the caller can still
  say it is wrong (then it is asked); a shorter or same name said for the company on record
  ("Sitara") keeps the full name; and Suno's prompt (repo and Sarvam draft 16) says it never asks
  for a company no reply asked for.

- **Arzi works out the money; the model never does.** On a reviewed call (agreed ₹1,00,000 a
  month, paid ₹50,000, six months) the agent said "in total they owe you fifty thousand". Now an
  underpaid complaint asks two questions instead of one free-text one: "What monthly salary did
  the company agree to pay you?" and "And how much do they actually pay you each month?", then
  the months. The server works out the total, (agreed - paid) x months (₹3,00,000 there), and
  reads it back with both salaries for the caller's yes; an amount the model sends itself is
  ignored. If the total is wrong, both salaries are asked again; if what is paid is not less than
  what was agreed, both are asked again. Unpaid wages may now be given as a monthly salary, and
  the total is that salary x the months. The letter says how it adds up ("agreed to pay me
  ₹1,00,000 a month but has paid me only ₹50,000 a month for 6 months. ... The total amount due to
  me is ₹3,00,000."). New details: `agreed_salary`, `paid_salary`, `monthly_salary`
  (`domain/issues.py`, `domain/intake.py`).
- **Suno checks the salary was agreed, not a market rate.** Its prompt now says what an agreed
  salary is (one the company agreed or promised, or the minimum wage, never what others earn); when
  a caller compares their pay with the market, Suno asks once whether the company agreed to pay
  that, and does not file a market-rate grievance as underpayment. On Sarvam, the draft (version
  16) has the new prompt and the three new details on `record_facts`, `confirm_details`,
  `mark_unknown` and `edit_letter` (the stale `addressee`, `consumer_number` and `service` names
  removed). Not live until shipped: the phone line and the website still run earlier versions.
- **"From your company", not "Confirmed".** The helpline's company and the details from the
  employee list (name, employee ID, address) were shown on the call screen as Confirmed, though
  the caller never said them. They now have their own status, `on_record`, and a neutral chip,
  "From your company", in all five languages; Confirmed is only ever the caller's yes. The caller
  saying the same company changes nothing; a different one is read back as before.
- **Docs brought up to date:** README (the three agents, workers only, letters always in English,
  10 tools, My complaints, the company portal, the SMS sent by hand, worked-out totals, per-call
  costs no longer reported by Sarvam), the company portal and employee list specs (deployed),
  the setup guide (the details each Sarvam tool declares), the tech stack and the design system
  (details chips, My complaints), and the Sarvam reference (per-call cost, editing tools).

- **The call's transcript no longer repeats the caller.** While a caller keeps talking, Sarvam's
  browser SDK re-sends their whole turn, each time longer (and re-heard: "Hi, you know" then "hi
  Snom"), with no id or "final" flag; if Suno answers in between, the next message still starts
  from the beginning of the turn. Each message was a new bubble, so one turn showed as four
  growing copies. Now the caller's line is updated in place while they talk, and after Suno speaks
  only the new words start a new line (`static/transcript.js`, used by `sarvam.js`; a short reply
  such as "Yes." is never mistaken for a repeat). The letter was never affected: it is written
  from the confirmed details, not the transcript. Tested with the real call's messages
  (`tests/unit/test_transcript_merge.py`, run with Node).

- **The landing page's demo has a full screen button.** A round button at the card's top right
  shows while the pointer is on the card (always on touch screens; only where the browser offers
  full screen). Full screen shows the agent tabs and the same floating card, larger (up to 1440px
  wide, filling the height, the call showing as many lines as fit), on the hero's gradient; the
  button or Esc closes it. The tabs and card are wrapped in `#demo`, the element that goes full
  screen.

- **Phones: a mobile pass over every page** (laptop layout unchanged; every rule is under 560px or
  narrower, or only in full screen).
  - The company portal's and admin's sign-in card no longer runs 32px off a 320px screen (the
    password field's own minimum width widened the grid column).
  - The hero headline keeps each sentence on one line: 36px under 414px, 32px from 360px down
    (40px broke "Every Voice / Heard." on 360–389px phones).
  - Landing tap targets on phones are 44px (header wordmark and button, Play, the helpline link,
    Board/List, the agent tabs on small phones), as in the app; the design system says so now.
  - Checked at 320, 360, 375 and 390px: no sideways scroll on the landing page, app, letter link
    or sign-in pages, no text under 12px.

- **The landing page's Suno card says what happens to the complaint.** It now reads: Suno "reads
  every detail back and writes the complaint letter, keeping his name private unless he says yes.
  Then it hands the complaint to Dharma and texts him the link." Copy only, in `index.html`.

- **The app says "complaint" where it said "letter".** "My letters" is now "My complaints" (నా
  ఫిర్యాదులు, मेरी शिकायतें, என் புகார்கள், ನನ್ನ ದೂರುಗಳು), and the same in its empty and look-up
  lines, "Your complaint is ready", "Delete this complaint", the guide's last step (recorded again in
  all five languages, ₹0.97; the five old recordings removed) and History's "Complaint made" and
  "Complaint" heading. The formal document Suno writes keeps its name, the letter.

- **The website works like the phone line.** A website call is now the company's, as a phone call
  is: the typed number is looked up on the employee list ("Am I speaking with ...?"), the name, ID
  and address come from the list, the letter becomes a numbered complaint in the portal (with the
  SMS line), and "what happened to my complaint?" answers for that number. The page that made the
  call still shows its details and letter live; a phone-line call is still never shown live on a
  page. Company calls and their letters, phone or website, are now listed in History and My
  letters like any other (a letter is the complaint), with numbers masked as before. Console test calls never reach the
  company. The website now trusts the number typed into it: anyone who types an employee's number
  is recognised as them (the owner's choice).

- **The call's transcript no longer stretches.** With the transcript switched on, two messages
  were each drawn half the panel tall (299px for one line). The conversation list fills the panel
  and, being a grid, shared the spare height among its rows; it now packs them at the top
  (`align-content: start` on `.chat` in `styles.css`), so each message is as tall as its text.

- **The landing page tells the whole story: Suno, Dharma and Sandesh.** The hero reads "Every
  Voice Heard. Every Complaint Resolved." (one sentence per line), "Speak in your language. We
  listen, verify, and follow through." and "Suno listens. Dharma verifies. Sandesh follows up."
  The language tabs became three agent tabs, and the demo is a new recording of Ramesh Kumar, a
  mason at a construction site with two months of unpaid salary (no company is named), who switches between all five
  languages and is answered in each (the English shows under every other line). Suno's call
  includes the SMS line; Sandesh's call back ends with the complaint closed on his yes. Dharma's
  part is the support team's portal view: the complaint card, then its review step by step (reading
  the company's rules, a rule that may be broken, details complete, the suggested next step, the
  support team's approval, the status moving to In progress), driven by the same Play button.
  Twenty lines recorded with `scripts/generate_demo_voice.py` (Suno in Kavitha's voice, Sandesh in
  Shubh's, Ramesh in Tarun's); the ten old ones are gone.
  "What Arzi helps with" is now "What employees say / What Arzi files": each kind of complaint as
  an employee would say it, in one of the five scripts with its English, beside the complaint it
  becomes. "One helpline for every company" shows a small copy of the company portal (no real company's
  data: "Your company", made-up complaints, the helpline masked as 080 •••• 4500) whose Board and
  List buttons switch between the four status columns and a list, then three numbered points and "Next: government grievance portals". "Why we built
  Arzi" has three problems, each with an Open Peeps figure in navy ink given one of the library's
  own worried faces (`img/peeps/why-*.svg`, CC0), then "So we made it one phone call". The four
  steps are phone-only, the first now says "Your name stays private unless you say yes", and the
  last is "Follow up" (its badge sits bottom right like the others); "worker" is now "employee"
  throughout. Responsive pass at 320, 360, 390, 414, 768, 1024, 1280, 1440 and 1920px: no sideways
  scroll, no art over text (a loose page hides under 1180px), no text under 12px, every link and
  button at least 40px. The hero gradient's 30% stop is deepened to `#3a70c4` so the lines under
  the headline reach 4.5:1 (4.81:1 or better at every width).

- **Suno says the letter went by SMS on the company helpline too.** On the phone line it said only
  "Your letter is ready. Your complaint number is UP 112."; the "I have sent the letter to your
  number via SMS" sentence was said on the website's calls alone. It now comes between the two
  (`say_complaint_registered`). The SMS itself is still not sent during a call.

- **Sandesh's goodbye is heard again.** On a real call (UP-112) Sandesh spoke "I will send your
  answer to the support team" and hung up without the farewell: it had put a sentence in its reply
  and the farewell only in the end call's `end_message`, and Sarvam speaks the reply and drops the
  `end_message` when a turn has both. Its last turn now carries the same words in both places (what
  happens now, then the farewell line), so the farewell is heard whichever Sarvam speaks; the busy,
  wrong-person and safety endings say so in their own paths too (the wrong-person ending used to
  speak a Telugu "sorry" with no farewell). Checked in text chats against the chat trace: Telugu
  and Hindi answers, English and Telugu busy users, and Telugu and Hindi wrong persons each ended
  with the spoken text and the `end_message` identical, the farewell in the call's language.

- **The agents call themselves Suno and Sandesh only, and never say "Arzi".** Callers reach them on
  their company's helpline, so a brand name only confused them. Suno's farewell in all five
  languages is now "Thank you for calling. Take care. Goodbye!"; its prompt no longer mentions the
  service by name (when a problem is not about work, or the caller asks about something else, it
  says "I only help…"), its voicemail message is "This is Suno…", and both prompts say the agent
  names no service, website or brand, not even to deny being one the caller named. Sandesh now
  greets like Suno: "Namaste, I am Sandesh, calling from {{company_name}}", the five languages it
  speaks, then whether it is speaking with the employee. Checked in text chats in English, Hindi
  and Telugu, including callers who ask "is this Arzi?".

- **Sandesh speaks with a man's voice.** Its Sarvam voice is now "Shubh, Expressive Banking Agent"
  (warm and soft-spoken), and its prompt asks it to speak of itself in the masculine form in Hindi
  and the other languages whose words change with gender ("मैं पूछ रहा हूँ"). Suno keeps its voice.

- **A letter opens from its own link** (`routes_letters.py`, `letter-link.html`). A letter from
  the helpline opens at its complaint's number, e.g. `arzi.online/UP-111`. Any other letter opens
  at its call's id (`/c_…`). No sign-in is needed. The page shows the complaint's number, its
  status (Review, In progress, Done, Not valid) in a word and a colour, the letter on the app's
  paper, **Download PDF** and **Print**. Phone numbers show only their last four digits. A wrong
  link says so. The agent is unchanged: Suno still says it has sent the letter by SMS, and no SMS
  goes out on a call. `scripts/send_letter_sms.py --complaint UP-111 --send` sends one real SMS with
  the approved Fast2SMS wording to the complaint's number. `--refresh-letter` first rewrites the
  letter with the employee's details from the list, for a complaint linked after the call. The
  script sends nothing until the live site opens the link. New pairs: status chips 4.7–5.9:1, the
  status text 9.6:1. No new tokens.

- **The pitch deck now looks like the landing page** (`docs/pitch/arzi-deck.pptx`, PDF re-exported
  from it). Magnolia background, midnight text, white cards with a hairline edge and rounded
  corners, and cobalt in place of orange; "Working now" is green. The orange side stripes are gone.
  The title slide keeps the "Arzi" wordmark in Montserrat 800, and the orange panel is replaced by
  the closing card's cobalt-to-lavender sky with the India skyline. Text is in Segoe UI, Geist's
  fallback in the design system, since Geist isn't installed on Windows. A few sizes came down half
  a point to a point where Segoe UI set wider than Calibri (the flow bar, the system slide, the
  cost table). The words did not change.

- **The company portal no longer says "Added by your team".** A complaint that staff linked to an
  employee shows no extra line; only "Confirmed it on the call" is shown, when the caller said so.

- **Sandesh's goodbye is heard.** On two live calls Sandesh spoke a sentence and ended the call in
  the same turn; the platform then speaks only that sentence, and the end message with the
  farewell was lost. Its prompt asked it to "say the answers go to the support team and go to
  phase 4". Now that sentence lives inside the end message, and the closing turn has no text of its
  own (checked in text chat: the closing turn is the end call alone).

- **A complaint's Summary shows what the employee answered.** Under Dharma's summary, "Answers
  from the employee" lists each question Sandesh asked on a call with the employee's answer (or
  "Not answered"), newest call first, so staff do not have to open the Calls tab.

- **"Am I speaking with …?" is asked until it is answered.** On a live call the caller kept
  talking, Sarvam merged the two parts into one turn and dropped the reply that asked, and the next
  reply went on to the name. Every reply now asks again until the caller answers, three times at
  most; after that the call goes on as for a stranger.

- **Staff can link a complaint to the employee who owns its number.** "Add to employee list"
  refused such a complaint because the number was already on the list; it now links it to that
  employee (enter their employee ID), changing nothing on the list.

- **Whole calls are tested end to end** (`tests/integration/test_end_to_end.py`): a registered
  employee from the first ring to the closed complaint, a stranger, a relative on the employee's
  phone, a correction at the read-back, a change to the letter, a website call, and the portals'
  locks, over the same HTTP routes Sarvam and the portal use, with a made-up phone line and
  reviewer, so nothing is charged.

- **The call-start lookup never makes a website call the company's.** On the website it may run
  before the page's number reaches the agent and look like the phone line; it would then have
  asked a visitor "Am I speaking with …?" and put their letter in the company's portal.

- **Sandesh never asks a bank, card, OTP or Aadhaar question, and says goodbye in the call's
  language.** In a text-chat test it asked a bank account number that was written into its
  questions (the server already refuses such questions, so none could reach a real call), and it
  once ended a Hindi call with the English farewell.

- **A registered employee is asked "Am I speaking with …?" again.** On a live call Suno saved the
  problem first and skipped the question its `caller_name` variable invited, and the server, told
  the question was already asked, did not ask it either: the caller was asked their full name. The
  server now always asks it in its first reply after the problem, unless the caller has already
  answered it.

- **Copying the deploy settings to GitHub no longer corrupts them.** Windows PowerShell put an
  invisible byte-order mark in front of every value it piped to `gh`, so Sandesh's version reached
  the server as "﻿1" and the new server would not start (Lightsail kept the old one). The
  work is now done in Python (`scripts/set_github_secrets.py`); `scripts/set-github-secrets.ps1`
  only runs it.

- **`uv run arzi-web` signs in to AWS by itself.** `AWS_PROFILE` in `.env` (an SSO profile) is used
  for the table and the AWS bill, so no profile has to be set in the terminal first. The cloud keeps
  using the server's own key pair.

- **The portals have passwords again.** The Admin portal (`ARZI_ADMIN_PASSWORD`) and the company
  portal (`ARZI_COMPANY_PASSWORD`) each open with their own password card; signing in lasts 12 hours,
  ten tries per address in 15 minutes. Without its password a portal stays closed. Sign out is in
  each portal's bar. The company portal's webhook and the company's name stay open.

- **Sandesh is switched on, and calls only the employee list.** Sandesh version 1 is committed on
  Sarvam, and a call is placed only to a number on the company's employee list: checked when staff
  approve it and again before it is dialled. A complaint from someone not on the list says to add
  them first.

- **Suno knows the company's employees.** The company portal has an Employees tab: staff add
  people one by one or upload a CSV file (`employee_id,name,phone,role,site,address,joined`). As a
  call starts, Suno looks the caller's number up, and its first reply after the greeting asks "Am I
  speaking with Karthik Rommula?"; a yes fills in their name, employee ID and address, which are
  then not asked or read back, so only the problem is asked, and links the complaint to them. A
  caller who is not on the list is still helped, never asked for an employee ID, and their
  complaint is marked **Unidentified**; staff can add them to the list from the complaint, with the
  number they called from. Three new agent tools: `identify_caller` (runs as the call starts),
  `confirm_identity` and `set_privacy`. Plan: `docs/plan/05-employee-list-and-privacy.md`.

- **The caller decides whether they are named.** After the complaint number, Suno asks one fixed
  sentence in the caller's language (`sarvam/suno/privacy.txt`): may it share their name and details
  with the company's support team? Only a clear yes is Shared; a no, an unclear answer or a call
  that ends first is Private, marked on the complaint. Suno no longer says "the support team can see
  your letter and this call". For now the portal's admin still sees everything; role-based access
  will decide who else may.

- **A helpline complaint is never lost.** A website call left open on the same number used to take
  over the phone call's record, so its letter reached neither the portal nor History. The call is now
  the company's as soon as the phone line uses a tool, and a letter that could not be registered
  during the call is registered when it ends.

- **Numbers are hidden everywhere in the portal**, also in details, questions, answers and history,
  however they are spaced ("987 654 3210"). Rate limits can no longer be dodged with a made-up address.

- **No browser-default controls.** The portal's type filter and the day and time of a call are Arzi's
  own drop-downs (`picker.js`: full keyboard use, screen-reader labels), "Leave without saving?" is a
  dialog in the portal's style, the search box has its own clear button, and the Admin portal's
  number box has no browser arrows. A call is booked for a half hour between 9:00 am and 8:30 pm.

- **The Admin portal says "Admin"** where it said Arzi, and clicking it reloads the portal instead of
  leaving for the landing page.

- **Every page shows the loading ring while it waits.** It now comes almost at once (it used to leave
  the page blank for half a second); the company portal uses it instead of grey boxes, and Board and
  List switch without waiting. Opening a History or My letters address no longer flashes Home, and a
  page left while it was loading no longer comes back over the next one. Ending a call shows it is
  working, and a letter, its voice or its PDF that fails now says so. The app no longer waits for the
  PDF maker before it opens.

- **The portal's empty board says only "No complaints yet".**

- **The Admin portal has a Clients tab** (`/admin/clients`): the companies that use Arzi, each with its
  helpline number and a link to its portal. The phone number card in the sidebar is gone.

- **The portal's company name is lettered like Arzi's wordmark** (Montserrat 800), and the
  black "S" square beside it is gone. Board and List are in the middle of the header.

- **No passwords.** The Admin portal and the company portal open without signing in, by the owner's
  decision; the sign-in pages, sessions and `ARZI_ADMIN_PASSWORD` are gone.

- **The company portal.** A company's complaints at `/company`: each letter written on its helpline
  becomes a numbered complaint (`UP-101`), is checked against the company's rules and the labour
  law, and is closed only by the employee's own yes on a call that staff approved. See `docs/plan/04-company-portal.md`.

- **Sandesh, the agent that calls employees back** (`sarvam/sandesh/`): asks for missing details, or
  whether a complaint may be closed. It says nothing about a complaint to anyone but the
  employee, asks twice before closing one, and accepts a no at once.

- **Suno says the complaint number and answers "what happened to my complaint?"** (`check_status`).
  The status is told only to the phone the complaint was made from; on the website, where anyone
  can type a number, or from another phone, the complaint number and full name must both match
  and only the status is said.

- **In an emergency the agent says 112, not goodbye.** The rule that every call ends with one fixed
  farewell also replaced the sentence telling a caller in danger to call 112.

- **A detail the caller never gave no longer reaches the letter.** The agent sometimes sent words
  such as "not mentioned" or "unknown" as a detail, and the letter printed them ("Employee ID:
  unknown"). They now count as no answer: the detail is asked, or skipped if the caller has none.

- **A correction in the same breath is saved at once.** "No, it is 54 thousand" used to be answered
  with "how much do they owe you?".

- **Each voice agent has its own folder, and the phone agent is called Suno.** The inbound agent's
  files moved from `sarvam/` to `sarvam/suno/`; the calling agent's are in `sarvam/sandesh/`. The
  greeting says "I am Suno" instead of "I am Arzi", and the agent gives that name when asked who
  it is: Arzi is the product's name, not an agent's.

- **A call stays in the language the caller chose, and ends in it.** On a real call the language
  detector flipped the whole session to English after a short answer ("Uh Kartik."), so the
  read-back and the farewell came out in English. The agent now ignores the detector for answers
  under 3 seconds (`min_audio_duration_for_language_lid`), the prompt says to stay in the chosen
  language until the caller asks for another, and `sarvam/farewell.txt` holds one fixed farewell
  line per language (English, Hindi, Telugu, Tamil, Kannada), which shipping writes into the
  prompt. The letter is also written straight after the caller's "yes": the server's reply used to
  be a sentence to speak ("I'll write your letter now"), so the agent spoke it and stopped; it is
  now an instruction to call `create_letter` first.

- **The farewell is one fixed line, kept in its own file.** The agent used to word its goodbye
  itself, so every call ended differently. `sarvam/farewell.txt` now holds the line ("Thank you
  for calling Arzi. Take care. Goodbye!"), like `greeting.txt` holds the greeting. `sarvam/prompt.txt`
  holds the placeholder `{{farewell}}`, and shipping writes the file's text into the agent's prompt
  (not an agent variable, which would show as an extra box in Sarvam's test panel). Every call ends
  with that line, said in the caller's language with the same meaning; a busy caller gets the same
  line, and the 112 emergency message is unchanged. The edit tool's description no longer offers an English to Hindi
  switch, which the letter never does.

- **A caller's phone number shows only its last four digits.** History's user list, caller page and
  call page show `+91 ******0000`, and the server no longer sends the whole number: `/api/users`,
  `/api/callers/{id}/calls` and `/api/calls/{id}` mask it, and any number written inside a letter's
  closing or a transcript line is masked too (`mask_phone`, `mask_numbers_in`). The Admin portal
  shows no caller numbers (only counts). My letters opens a letter through a new
  `/api/users/{phone}/calls/{call_id}` that returns it whole, with the real number, only when the
  call is filed under the number typed; another number gets "not found". After a reload, which
  forgets the typed number, a letter's own address opens the My letters list instead. The phone boxes
  show `***** *****` as their example, not a number.

- **The agent's `edit_letter` tool now finds the caller in console tests.** It sent only Sarvam's
  user identifier (the tester's email in the console), so the server answered 422 and a change to
  a written letter never went through. It now sends `caller_phone` as well, like the other tools,
  and its field list covers every detail an edit can change (`since`, `problem` and the rest).
  The prompt tells the agent to ask once more and retry when a change fails.

- **Transcripts: no doubled lines, no stray commas.** A line whose original text only differed
  from its English copy by trailing newlines (the agent's farewell) was shown twice, as if
  translated; text is now compared trimmed, in `Interaction.transcript()` and on the History
  page, so calls already saved read right too. Removing the speech engine's `<um>` marker also
  left a leading or doubled comma (`, nothing, thanks`); the History and talk pages now clean
  those up.

- **A written letter can be changed during the same call, and the agent waits longer.** Asking
  to change a detail (a name, an amount) after the letter is written used to be refused as
  "final". The agent now has `edit_letter` switched on, and `CallService` applies it to the same
  letter (a value in another script is saved in English letters); the next call still writes a
  new letter. The agent also waits longer before deciding the caller has finished speaking
  (`silence_duration_frames` 6 to 12) and its prompt says never to cut in.

- **Call costs come only from Sarvam; the formula is gone.** Sarvam's analytics report what
  each call cost (`usage_cost` for the agent, `telephony_cost` for the phone line), and they
  showed our own figure was wrong: the agent minute is ₹4.50, not ₹3.50 (a 199 s web call is
  ₹18.00, not ₹14.00). Arzi now stores Sarvam's numbers and nothing else: `call_cost`, the
  settings `ARZI_PRICE_AGENT_MINUTE` and `ARZI_PRICE_PHONE_30S`, and the analytics `prices` are
  removed. Console test calls are ₹0 at Sarvam, so they cost nothing here. A call Sarvam gave no
  figure for has no cost (it is left out of the totals, never guessed). The Admin receipt's
  agent and phone lines show calls and talk time "as Sarvam charged" instead of "minutes ×
  price". Calls stored before this keep their old ₹3.50-based cost until they are read again.
- **Letters carry India's date.** The date was the server's UTC date, so a letter made between
  midnight and 5:30 am in India was dated the day before.
- **Unpaid wages asks one thing per question.** "Which company…, and how long has your salary
  not been paid?" is now two questions (company, then months) in English, Hindi and Telugu.

- **The Admin portal's receipt is the whole bill.** Besides the calls and AWS it now carries:
  the Sarvam phone number's rent (₹59, taken in full from the Sarvam credits every 30 days from
  8 Dec 2026, as Sarvam renews numbers) and the arzi.online domain (₹109.19, paid in full on 7 Dec each year),
  each counted in the period that holds its charge day, with the day shown ("charged 7 Dec", or
  "next on 7 Jan") (`ARZI_NUMBER_RENT_MONTH`, `ARZI_NUMBER_SINCE`, `ARZI_DOMAIN_YEAR`,
  `ARZI_DOMAIN_SINCE`); Sarvam's model APIs used
  outside calls, the website's voice (Bulbul) and Transliterate, counted per day by the server
  as it sends the characters (a cached replay is free and not counted) and priced at ₹2.00 per
  1,000 characters (`ARZI_PRICE_TTS_1K_CHARS`, `ARZI_PRICE_TRANSLITERATE_1K_CHARS`; kept in the
  calls table under `USAGE` / `DAY#<date>`); and the SMS, read live from Fast2SMS's own logs (what
  each SMS took from the wallet, sent and delivered counts) with the `FAST2SMS_API_KEY` already
  used by the test script (GitHub secret of the same name in the cloud), read in 3-day windows
  and cached. The receipt groups Sarvam, AWS and Other (domain, SMS); the total card splits
  Sarvam · AWS · Other; spend per day stacks Sarvam, AWS and Other. Unit costs and the
  projection stay the calls' Sarvam usage. `GET /api/admin/analytics` adds `extras`,
  `previous_extras`, `sms` and `previous_sms`. System lists Fast2SMS.
- **Admin portal layout, every tab and filter.** On Costs the spend chart sits beside the
  receipt under the unit costs and projection, so no filter leaves an empty column (AWS alone
  used to); the unit costs drop their repeated small print; totals on chart bars show only
  when each bar has room; at 400px and below the header keeps the wordmark, the number and
  Sign out on one row; the receipt's padding narrows on phones; talk time under a minute reads
  "56s".
- **Loading states across the site.** One loader (`loader.css`, `loader.js`): a thin ring in the
  colour of the text around it, shown only when a wait passes half a second, still under
  reduced motion. A press reacts at once (the button is busy and cannot be pressed twice) and
  its icon becomes the ring if the work takes longer: Listen (until the voice starts), Download
  and Save PDF, Sign in, the Admin portal's refresh, the landing page's Play. Content waits show
  the ring where the content will be: History's levels, My letters, a stored letter (the
  letter screen opens at once), the Admin portal's first figures and the portal while it
  checks the session. The guide shows a small ring while its voice loads. A failed load says so
  with Try again (My letters used to show "no letters" when it was offline; the Admin portal
  stayed silent); a failed refresh keeps the old figures under a one-row notice. New strings in
  all five languages: loading, could not load, try again.
- **The Admin portal shows what was spent, in total.** No period picker (7, 30, 90 days or all
  time), no "vs previous period" lines, no balances or top-ups: every figure is everything spent
  since 1 Dec 2026 (`ARZI_SPENDING_SINCE`, the first day anything cost money, so AWS from before
  the first call counts). `GET /api/admin/analytics` takes no period; a leftover `?days=` in an
  old link is ignored. The calls, AWS and SMS reads now run at the same time.
- **No costs in History.** The caller list, a caller's calls and a single call no longer show any
  rupee figure (the "Spent" total, each row's cost, the call's Cost and its agent + phone-line note);
  costs live only on the Admin portal. A call shows its length, outcome, issue, language and end time.
- **No silent gaps in the total.** A finished call Sarvam has given no cost for yet (the API-key
  endpoint does not return it) is left out of the totals, never guessed, and the receipt's AI agent
  line now says so: "2 calls waiting for Sarvam's cost". GET /api/admin/analytics has
  `analytics.uncosted`.
- **Fixed phrases are recordings, not live calls.** The guide's four steps, the language names
  on the chips and the two spoken error lines ("voice assistant not available", "type your
  number first"), in all five languages (35 phrases, 1.2 MB of MP3), are now played from
  `static/voice/ui` instead of being spoken through Sarvam each time. Faster (one small file, no
  wait, no loading ring), free after the one-off recording (₹5.70), and they no longer vanish
  with the container's disk on each deploy. `sound.js` plays a recording when the phrase has
  one (named by a hash of "<lang>|<text>", listed in `index.json`) and never falls back to a
  live call for these phrases (with no recording it stays silent and says so in the console);
  reading a letter aloud (different every time) asks for live speech and is unchanged. `scripts/export_voice_phrases.mjs`
  and `scripts/generate_ui_voice.py` (dry run by default, `--apply` records the missing) rebuild
  them; a test fails when a phrase changes without a new recording. A recording run adds its
  characters to the day's speech count (with a database configured), so what recording cost shows
  in the Admin portal's "Website voice" line.
- **Landing heading:** "Tell it in your own language" is now "Speak in your native language".
- **No tagline.** "Your Voice, Your Rights" is gone from the app's title, the home-screen name,
  the README and the package description.
- **Arzi Admin portal at `/admin`, behind a password.** For investor demos, laid out like an admin
  console with a quiet chrome (magnolia and linen, hairlines, Lucide icons in ink only) and every
  figure shown once: a sidebar of three sections, each with its own address, with Arzi's phone
  line (compact) and Sign out at its foot; a refresh button. **Overview**
  (`/admin`): total spend (Sarvam plus AWS, split beneath) on a midnight card, then calls,
  letters written and talk time; calls per day stacked by channel (with a table view); a
  breakdown of channels, how calls ended, complaint kinds and languages as ranked lists.
  **Costs** (`/admin/costs`): a source filter (All, Sarvam, AWS; `?source=`); the spend as an
  itemised paper receipt (Sarvam's agent minutes and phone-line pulses at its prices; AWS by
  service) whose lines always add up to its total; cost per letter, per call and per talk minute
  (Sarvam usage); a projection (labelled as not actuals); spend per day stacked Sarvam and AWS.
  **System** (`/admin/system`): the stack as a table. **AWS costs** come from Cost Explorer for
  resources tagged `project=arzi` (Lightsail, ECR, and DynamoDB, which the stack now tags too),
  day by day, cached six hours (Cost Explorer charges $0.01 a read), in rupees at `ARZI_USD_INR`
  (default 95.00, shown beside the figure); `ARZI_AWS_COSTS` turns it on (on in the cloud); the
  `arzi-web` user gains a read-only `ce:GetCostAndUsage` policy (`infra/arzi-calls.yaml`). Charts
  are ApexCharts (pinned 8.10.0 with an integrity hash). Test calls are left out of every figure;
  only totals are shown, never a caller's number, transcript or letter. Signing in sets a
  12-hour HttpOnly, SameSite=Strict cookie scoped to `/api/admin`, signed with the password;
  ten tries per 15 minutes per address. The password is `ARZI_ADMIN_PASSWORD` (GitHub secret of
  the same name in the cloud); without it the portal stays closed. New API:
  `GET /api/admin/session`, `POST /api/admin/login`, `POST /api/admin/logout`,
  `GET /api/admin/analytics` (everything so far, with the AWS bill).
- **The demo call starts from the language you pick.** On the landing page, picking a language
  (tap, the arrows beside the picker, or arrow keys) moves the recorded call to that language's
  first line: Play starts there (the button says "Play", not "Resume"), and if the call is
  already playing it jumps there. English starts from the beginning.
- **Every call is tagged with its channel: Web, Telephony or Test.** Web is the website,
  Telephony the phone line, and Test the Sarvam console's test agent (Sarvam marks those calls
  `is_debug_call`; they were counted as website calls). Only Telephony pays the phone-line fee.
  History shows the channel as a label on each call card and in a call's title ("Telephony
  call"), and My letters uses the same words.
- **History has a channel filter.** Above a caller's calls: All, Web, Telephony, Test, each with
  its count. Each option is a link (`?channel=web`, `?channel=telephony`, `?channel=test`), so a
  filtered list has its own address, and the count and spend under the title follow the filter.
- **Console test calls can save details and write letters.** The agent's tools now send the
  `caller_phone` variable as well as Sarvam's user identifier (in the console the identifier is
  the tester's login email, which the server cannot file a call under); the server uses whichever
  is a phone number. Set `caller_phone` in the console's test panel.
- **A reload forgets the phone number.** Reloading the app (normal or hard: a page cannot tell
  them apart) clears the remembered number from the home and My letters fields; opening the app
  from a link or bookmark still fills it in.
- **The app has proper addresses**, in the usual pattern (a plural collection, then an item's id;
  lowercase; no personal data): Home `/app`, My letters `/app/letters`, one letter
  `/app/letters/c_…`, History `/app/history`, one caller `/app/history/callers/u_…` and one call
  `/app/history/calls/c_…` (they were `app.html`, `#letters` and `#calls…`). A caller is named by
  a random id (`u_…`, stored with the caller and given to existing callers the first time they are
  listed), so History's addresses and the browser's history no longer carry phone numbers; the
  History API gains `GET /api/callers/{caller_id}/calls`, and a call's details carry its
  `caller_id`. Each address opens its screen directly, a letter in My letters is now a link of
  its own, switching screens does not reload the page, and the browser's back and forward buttons
  work. Old links still work: `/app.html` redirects to `/app`; `#letters` and an old link to one
  call open the same page; an old link to one caller (which carried the number) opens History.
- **Phone calls are no longer lost when the agent did not note the number.** On the phone line
  Sarvam puts a hash where the caller's id goes and the number in the contact field; Arzi took
  the hash, could not read it as a number and skipped the call. It now uses the first value that
  is a phone number.
- **The letter is full screen too.** "Your letter is ready", the call-ended chip, the lilac ruled
  paper and the nib and "Approved" seal now sit inside one rounded window on the same dimmed
  surround, with the letter card rising from the bottom; there is no full-screen button. Its
  back button says "My letters" and goes there (it said "Home").
- **Calmer call screen.** A long line from Arzi (the read-back, the letter-ready line) shows only
  its last sentence under the orb, the question the caller answers; when the caller finishes
  speaking, Arzi's previous question clears. A skipped detail shows "—" with its Skipped chip
  (it said "Not known" as well). New details slide in from just above, so the details list no
  longer flashes a scrollbar as each one arrives.
- **The call screen shows what Arzi heard, live.** On a computer the call is one wide card: the
  call on the left (timer, orb, question, call buttons) and "What Arzi heard" across the rest,
  each detail a card with its label and status (Heard, then Confirmed after the read-back, or
  Skipped) that slides in as it is heard. A Transcript switch (off unless turned on, remembered
  on this phone) shows the conversation below the details, which stay in view. The call is
  always full screen: a rounded window just inside the screen's edges on the same dimmed
  surround as an opened card (My letters, History), with nothing of the page showing behind it (and no button to switch it). On phones the orb and call bar are more compact and the details sit one to a row,
  scrolling when there are more. The handset and speech-bubble art is gone from the
  call screen (and its two image files).
- **A cleaner call screen.** The phone number is no longer listed with the facts Arzi heard (it
  came with the call), and the speech engine's markers ("<um>", "<interruption>") no longer
  show in "You: …", the caption, or History's transcripts.
- **No "your details are saved, continue later".** When a caller stops or is busy, Arzi thanks
  them and says goodbye; it no longer says details are saved or that they can carry on later
  (an ended call cannot be continued).
- **The landing page says what Arzi helps with.** A new section after the demo, "What Arzi
  helps with", shows the seven kinds of complaint as cards (an icon, a name and one line each), plus a
  dashed "More coming soon" card for the kinds still to come. "How it works" no longer promises
  a letter in Hindi (it is always English), reads the letter aloud only if asked, and says the
  letter page names the office. A stray `</span>` in the demo card is gone.
- **Arzi is for workers.** It handles seven kinds of complaint, all about work: unpaid wages,
  **fired without notice**, **PF/ESI cut but not deposited**, **injury at work**, **underpaid or
  no overtime** (new), pension delay (for retired workers) and other problems at work.
  Electricity, government scheme and public service complaints are gone; a caller with a
  problem that is not about work is told kindly that Arzi helps workers with problems at work.
  Each new kind has its own must-have facts, questions (English, Hindi, Telugu), read-back
  wording and letter (subject, opening and request), and where to submit it (the Labour
  Office; EPFO or ESIC for PF/ESI). They reuse the facts the agent's `record_facts` tool already
  sends, so the tool's parameters do not change. History still names the old kinds on older
  calls.
- **A shorter, simpler call.**
  - The greeting: "Namaste, I am Arzi. How can I help? You can speak in your comfortable
    language, that is Telugu, Hindi, English, Kannada, or Tamil." Arzi switches as soon as one
    is named (`sarvam/greeting.txt`).
  - The problem comes first: for unpaid wages, "Which company do you work for, and how long has
    your salary not been paid?", then the amount, the full name, the employee ID (asked once:
    "Can you please tell your employee ID?", skipped quietly if they have none) and where the
    caller lives. Every kind of complaint now asks the name after the problem.
  - Who the letter goes to is gone: it is not asked, not kept if said, and not read back. Every
    letter is addressed "To, The Concerned Officer".
  - The phone number is never asked and never read back: it comes with the call.
  - The facts a complaint is about cannot be skipped. For unpaid wages: the company, the
    months unpaid and the amount (also the pension office, months and amount for a pension;
    the problem for the others). "I don't know" gets "I'll need the amount to write this
    letter. A rough answer is fine." and the same question again. The employee ID and the
    village or town can still be skipped.
  - Once the caller agrees to the summary, Arzi writes the letter straight away, always in
    English, without asking which language.
  - Then: "Your letter is ready. I have sent the letter to your number via SMS. Is there
    anything else you'd like to talk about?" (wording only: no SMS is sent yet). When the caller
    has nothing else, Arzi gives a short farewell and ends the call. Where to submit the letter
    is no longer spoken; the website still has it.
- **Calmer letter buttons.** Listen keeps its blue and Download its green, in light shades: a
  pale fill with the label and icon in the deep shade, and no square behind the icons. While a
  letter is read aloud, Listen's edge breathes inside the button, so the glow is even all round
  (the old green glow spread outside it and was cut off by the card).
- **An ended call cannot be continued.** The "You have a letter in progress" card and its
  continue and discard buttons are gone from Home; a call that ends without a letter is let go,
  and one that made a letter is in My letters.
- **A finished letter is final: "Change by voice" is gone** from the letter screen, with the
  tap-a-paragraph selection that went with it; the paragraphs are plain numbered text. It is
  final in the call too: the `edit_letter` tool now refuses every change and Arzi says the letter
  is final and that a new call makes a new letter; reading the letter aloud no longer ends with
  "Would you like to change anything?". Arzi's instructions say the same (Phase 5).
- **History shows the kind of complaint** even when Arzi's tools did not record one on this
  server (or the call ended first): it falls back to the issue Sarvam classified from the
  transcript, as the outcome already did. "Other" on a dropped call still means none.
- **Full screen stays on while moving through History** (every caller, one caller, one call,
  back); it closes only when you leave for another tab, and each level opens at the top.
- **Cards that don't make the page long, and a full-screen view.** The letter, My letters and
  History cards end just above the bottom of the window and scroll inside, so a long letter or a
  long list no longer stretches the page. A button at the card's top right opens it full screen
  (Esc or the same button closes it); its label is in the caller's language. New: `cards.js`.
- **The back button sits in the card.** On a letter and on History's caller and call pages,
  "‹ History" (or wherever it goes) is now the first thing in the screen's card, top left,
  instead of replacing the wordmark in the header; the wordmark always stays.
- **Amounts are read back in words.** The read-back now says "fifty thousand rupees (₹50,000)"
  instead of "₹50,000": given digits, the agent once turned ₹50,000 into "five thousand" in
  Telugu, and the caller agreed to a figure they never said. The stored amount was always right.
- **Names and places stay in English letters.** A detail said in Telugu, Hindi, Tamil or Kannada
  script ("బిర్లా కన్స్ట్రక్షన్స్") is saved in Latin letters ("Birla Constructions") through
  Sarvam's transliteration API, so an English letter no longer carries another script. Numbers
  are never sent; if Sarvam cannot answer, the detail is kept as it was said.
- **A website call is billed as a website call.** Sarvam reports website calls with the provider
  `realtime`, which Arzi read as a phone line, adding ₹0.20 per 30 seconds to every website call
  (₹15.40 instead of ₹14.00). The finished call's provider now settles the channel and the cost.
- **Live updates no longer break after a quiet spell.** The page's update stream ended itself
  the first time nothing happened for a while (a timeout closed the update source), and the page
  fell back to polling; the error showed in the server log on every call.
- **"You have a letter in progress" only when a complaint was started.** A call that was only a
  greeting or a goodbye no longer leaves that card on Home.
- **Arzi's instructions** (`sarvam/prompt.txt`): amounts said exactly as the reply words them;
  phone numbers in two groups of five, never digit by digit; no repeated "noted"; no mention of
  technical problems; reassurance first when a caller asks for the letter straight away; and a
  letter addressed to someone the caller named is described as going to them, with the office
  as another place to submit it.
- **Home's card is evenly spaced.** The mic sits lower, clear of the phone field (its breathing
  ring no longer brushes it), with more room above "Tap to start speaking". On desktop the card
  hugs its content (32px above and below) instead of leaving a gap at the bottom; on phones the
  mic and its label sit in the middle of the space left in the card.
- **The landing page header has one button:** "Try Arzi". The "How it works" link is gone; the
  section it jumped to ("From your words to a petition") stays where it is, just below the demo.
- **Clearer app tabs.** On desktop, Home, My letters and History sit in the middle of the header
  as the same segmented control as the language picker, each with its icon; the current one is
  raised on white, so it no longer looks the same as a hovered one. On phones, the current tab's
  icon sits in a soft midnight pill and its label turns ink. The tabs step aside during a call on
  desktop too. New token: `--color-ink-tint`.
- **No stray "#" in the address.** Home is plain `/app.html`; an old `/app.html#` link is
  cleaned up when it opens, and the browser's Back button still walks between tabs.
- **The "Arzi" wordmark in the app links to the landing page** (`/`), except during a call,
  where leaving would cut the call off.
- **`app.js` is split into modules**, one per part of the app: `state.js` (shared state and
  helpers), `language.js`, `screens.js` (which screen shows, the address), `talk.js` (the call),
  `letter.js` (the letter and the PDF), `my-letters.js` and `guide.js`. `app.js` only wires the
  buttons and starts the app. Nothing behaves differently.
- **Tidy-ups.** The README no longer shows the old logo, and the unused `logo.svg`,
  `logo-192.png` and `logo-512.png` are gone (the brand is the wordmark; the app icons are
  `icon-192.png` and `icon-512.png`). The letter screen's hidden "Letter / Translation" switch is
  gone, with its words in all five languages and the always-empty `translation` field the server
  sent. On screens 360px wide or less, the cards and the phone field use smaller side padding, so
  a whole 10-digit number fits beside the My letters button at 320px.
- **The deploy workflow runs on Node 24:** `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2`
  (setup-uv no longer publishes major tags) and `aws-actions/configure-aws-credentials@v6`, which
  ends GitHub's Node 20 deprecation warnings.
- **History is part of the app.** It is the app's third tab (`/app.html#calls`): every caller,
  one caller's calls, one call, with the app's own back button between the levels. `/history.html`
  forwards old links, deep links included; `history.js` and `history.css` are folded into
  `calls.js` and `styles.css`.
- **The app uses the landing page's design system, in its own colours and art.** Each screen's
  band takes one of the landing page's "How it works" panels (its gradient and faint motif) and
  its own pair of drawings, none of them the landing page's: Home is green with stamp rings (a
  microphone and a speech bubble), the call is sky blue with voice bars (a handset and Arzi's
  reply), the letter is lilac with ruled lines (a pen nib and an "Approved" seal), My letters is
  lilac (a folder and pages), and History is peach with a lattice (an hourglass and a clock). The
  drawings are OpenClipart via FreeSVG (CC0), recoloured in Arzi tones. Titles sit on the band in
  ink, status lines in a white chip, and the content floats in the landing feature card's colour,
  corners and shadow. Phones get a shorter band and no art.
- **The app is on the design system.** The app and history pages now share the landing page's
  look through one token file, `tokens.css`, and a rewritten `styles.css` where every rule appears
  once. Text that was too faint now passes WCAG AA: the green Download button, the mic label, the
  "letter created" tag, the phone placeholder and the field edges. The keyboard focus ring is now
  midnight instead of light blue. The language picker works like a proper radio group: one Tab
  stop, arrow keys to choose, and focus stays on the chosen language. The landing page is
  unchanged.
- **One design system for the landing page and the app.**
  [`docs/architecture/design-system.md`](architecture/design-system.md) sets Arzi's brand,
  colour meanings, type scale, spacing, radii, shadows, motion, components, illustration style,
  accessibility floor and voice, plus the steps to move the app onto it.
  The [landing page audit](reference/landing-design-audit.md) records what breaks it today (four
  WCAG contrast failures, broken markup in the demo card, no phone number on the page, two token
  vocabularies), each with a measured fix.
- **The brand is the wordmark alone.** No logo mark anywhere: the header on every page shows
  "Arzi" in heavy Montserrat. The site has no favicon (an empty icon link, so browsers show their
  default and do not ask for one); the Apple touch icon and app icons are that wordmark
  in white on midnight (`apple-touch-icon.png`, `icon-192.png`, `icon-512.png`).
- **A landing page at `/`.** A gradient hero ("Your complaint, written as a formal petition.").
  The header stays secondary: a compact "Try Arzi" and a plain "How it works" link. Below it,
  a recorded demo call: Ramesh asks for unpaid wages and switches between Telugu, Hindi,
  Tamil, Kannada and English; five language tabs show each language's part and follow the call
  as it plays. Around the headline and the card, drawn figures tell the
  story in line drawings placed loosely, each with its own tilt and a slow drift: a mobile tower
  (OpenClipart via FreeSVG, CC0) and a woman with her phone (Open Peeps by Pablo Stanley, CC0, in
  Arzi's navy ink on off-white) top left; a dotted trail from her phone over the headline to the
  petition page and on to the roof of a government office, drawn upright and mirrored about its
  centre (six evenly spaced fluted columns, a wheel emblem, three steps) top right; a bullhorn
  (left) and an envelope (right) beside the card, loose pages drifting about, and a factory below
  it. The petition, bullhorn and envelope are OpenClipart drawings via FreeSVG (CC0), recoloured
  as ink on paper in Arzi tones (navy, orange, teal). On phones the tower and
  the office stand below the card.
  The hero goes straight from the headline to the language tabs; the way in is
  "Try Arzi" in the header. Then "How it works"
  in four steps (speak, confirm, write, hand it in) and a
  closing band: a heavy white "Arzi" set like the logo, the tagline "Made for india" (the india
  wordmark traced to an inline vector, filled saffron-white-green like the flag), and the five languages in their own scripts (తెలుగు,
  हिन्दी, தமிழ், ಕನ್ನಡ, English), on the card's blue-to-peach gradient, over our own SVG skyline of Indian monuments (Gateway of India, Charminar, Taj Mahal, Lotus Temple, India Gate)
  drawn as white silhouettes in layers of mist, so the gradient shows through and it stays sharp
  at any size (`img/india-skyline.svg`, under 5 KB). The header has only "How it works" and "Try Arzi".
- **The app moved to `/app.html`** and, with History, takes the same system: Geist, warm
  off-white surfaces, midnight text, cobalt for Arzi talking, larger radii, the wordmark in the
  header (heavy Montserrat, the same type as the landing page's "Arzi") and, on desktop, the section links in the header (the bottom tab bar stays on phones).
- **Arzi's own artwork, drawn in code:** a two-tone icon set (speak, stamp, petition, office,
  call, languages, history, shield) in coloured tiles, and four feature artworks with motifs from
  Arzi's world (voice-wave bars, stamp rings, ruled paper, a jali lattice) behind floating cards,
  seals and language chips.
- **A new logo:** a violet and orange "A" with voice bars, kept as one vector file (`logo.svg`) for
  the page headers, the browser tab and the README. The home-screen icons (`logo-192.png`,
  `logo-512.png`) are drawn from it; the old logo and `logo-96.png` are gone.
- **Motion across the site:** buttons that fill or tint on hover, arrows that slide, cards and
  rows that lift, feature tabs that grow, panels and screens that fade in, step cards that stack
  and widen as you scroll, and a header shadow once the page scrolls. All of it stops when the
  device asks for reduced motion.
- **The app uses the landing page's two-tone icon tiles:** a letter tile on My letters rows, the
  letter-in-progress card and the empty state; glass tiles on Listen and Download; an office tile
  on the "where to hand it in" note; a small tile on "Change by voice"; and soft green, blue and
  red tiles in the picture guide.
- **The unused letter-translation module is gone** (`services/sarvam_translate.py`, its test and
  the `ARZI_TRANSLATE_MODEL` setting). Nothing called it.

## 0.4.0 – 2026-12-08

- **Arzi now runs on Sarvam AI's hosted Voice Agents platform.** Sarvam hears, thinks and speaks
  in Telugu, Hindi, Tamil, Kannada and English; LiveKit, the LiveKit agent worker and the US phone number are
  gone. The agent's prompt is kept in `sarvam/prompt.txt`.
- **An Indian phone number** (a Sarvam-rented 080 number) answers 24/7.
- **Six API tools** on our server (`/api/agent/*`) keep the intake and letter logic: the model
  proposes facts, the code decides what is stored and asked next, and nothing is written before
  the caller says yes to the read-back. A "no" now clears only the details named as wrong.
- **Every call is filed under the caller's phone number** in DynamoDB, with its transcript (in the
  caller's language and English), letter, outcome and cost (from Sarvam's published prices).
- **The website** asks for a phone number before a call, shows the letter live, lists a number's
  letters under My letters, and shows every user, call and cost under All calls
  (`/history.html`).
- **Deployments go through GitHub Actions** (checks, image to ECR, Lightsail), signing in to AWS
  with OIDC.
- Removed: the LiveKit agent, the planned ECS stack (`infra/`) and the settings admin console
  (Sarvam's dashboard holds prompts, voices and versions).

## 0.3.0 – 2026-11-30

- **Call Arzi by phone.** A US number from LiveKit Phone Numbers (+1 484 404 3032) is routed by
  the dispatch rule `arzi-phone` to the same `arzi` agent, one room per caller. A phone caller
  has no page, so Arzi never sends it screen updates (they would only wait for a timeout after
  every step), never promises a download or a saved copy, offers to read the letter aloud,
  and says where to give it. The time-limit line on a call no longer says anything is saved.
- **Enhanced noise cancellation for every caller**, web and phone: LiveKit Cloud's ai-coustics
  Quail L filter (no extra cost) runs on the incoming audio. The realtime model's own
  near-field noise reduction is switched off, so the audio is not filtered twice.
- **Fixed: Arzi skipped the language question when the greeting was interrupted** (a caller's
  "hello" on the phone cut it short, and Arzi carried on in English). Until a language is
  chosen, its standing instructions now say to ask it first.
- **The deck is now a PowerPoint file** (`docs/pitch/arzi-deck.pptx`, the team's revised
  version), replacing the HTML deck; the PDF is exported from it.
- **Demo script and deck carry the phone number.** The script checks the line before recording
  and closes on the number; the deck adds phone calls to how it works, the dependencies, the
  launch plan and what is built (149 tests).

## 0.2.0 – 2026-11-30

- **Fixed: after Arzi hangs up, the page leaves the call screen** for the letter (marked
  completed) or, with no letter yet, the home screen. Arzi's goodbye now matches what exists
  (it never claims a letter that was not written) and names the real office to submit to.
- **Diagrams pinned** to the pushed commit: every box links to its source lines on GitHub.
  The demo script and deck are updated for the current flow and the live link.
- **Live demo deployment.** The web app runs on AWS Lightsail (Mumbai, HTTPS) and the voice
  agent on LiveKit Cloud (`ap-south`, config in `livekit.toml`). The image now starts the voice
  agent by default and runs as a non-root user, as LiveKit Cloud requires; `docker-compose.yml`
  runs the web app with `arzi-web`, so `docker compose up` works as before.
- **One summary confirmation instead of a yes/no after every fact.** Arzi asks only for the
  required facts that are still missing (optional ones are kept when said, never asked), then
  reads everything back in one summary and gets one yes. Every spoken fact, including the
  period and who the letter goes to, waits for that yes, and the letter cannot be drafted
  before it. Shorter calls, and no fact reaches the letter unconfirmed.
- **Clearer listening rules.** Unclear speech is asked again rather than recorded, and "hmm" or
  silence never counts as yes. Arzi never asks people to spell names or say them in English,
  never describes buttons or the screen, and says where to give the letter.
- **The letter is read in the caller's language from a faithful written translation**, so the
  reading no longer mixes in English words.
- **No separate transcription model:** only `openai/gpt-realtime-2.1` hears the caller.
- **Arzi hangs up by itself** once the letter is ready and the caller says they are done
  (LiveKit's `EndCallTool`); never earlier unless the caller asks to stop. The letter is then
  marked completed and saved to My letters.
- **Name and phone number are mandatory; the employee ID is optional.** Arzi always asks for a
  phone number and cannot skip it or the name (they identify the sender). For unpaid wages it
  asks for the employee ID once; without one, full name and phone are enough. Both go in the
  letter's sign-off.
- **Arzi always speaks first:** the greeting cannot be cut off by background noise.
- **Change by voice works after a call:** the letter is rebuilt from the saved facts and edits,
  and the letter stays on screen while it changes.
- Setup guide: `docs/guides/setup.md`, covering how to start the web server and voice agent
  (Docker or uv), verify it, test on a phone and fix common problems.
- **The call runs on one real-time speech-to-speech model**, `openai/gpt-realtime-2.1` via
  LiveKit Inference. It waits for the speaker to finish (semantic turn detection, low eagerness)
  and filters background noise.
- **Voice rules adapted from the receptionist agent:**
  - short, varied acknowledgements and no canned lines;
  - read back only exact details;
  - match the caller;
  - stop when interrupted.
- **The language is asked on every call.** Language chips on the home screen (English by
  default) set the screen and greeting language. All seven languages are fully translated.
- **Confirmations are voice only.**
- **Interface for people who cannot read:**
  - a turn orb with tones;
  - icon fact cards;
  - a narrated picture guide;
  - giant Listen and Download buttons;
  - delete in My letters.
- **Everything runs on LiveKit.** The guide voice is Gemini TTS, and letter translation uses a
  Gemini LLM, both through LiveKit Inference.
- **Removed:**
  - the Sarvam integration and its spend ledger;
  - the speech-to-text → LLM → text-to-speech pipeline;
  - the browser-only demo mode;
  - typing and the on-screen yes/no buttons.

## 0.1.0 – 2026-11-29

First working prototype for Build for Bharat, Round 2: spoken intake, fact confirmation, formal
letter in English or Hindi, voice edits, PDF export and Docker Compose setup.
