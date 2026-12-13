# The company portal

Status: built (2026-12-11) and deployed at `arzi.online/company`; on by default. Set
`ARZI_COMPANY_PORTAL=false` to switch it off.

## What it is

Arzi as a company's complaint line, from the first call to the fix. An employee calls the
company's helpline; the letter becomes a numbered complaint in the company's portal (`/company`);
it is checked against the company's rules and the labour law; staff approve calls back to the
employee; and **only the employee's own yes closes it**. The demo company is the made-up
**Sitara Constructions**, on Arzi's one phone number.

## The three agents

| Agent | Does | Where |
|---|---|---|
| **Suno** | Answers the helpline, writes the letter, says the complaint number, answers "what happened to my complaint?". Every total is worked out by the server, never by the model (for underpaid: (agreed - paid) x months, read back for a yes) | Sarvam; words in `sarvam/suno/` |
| **Dharma** | Reads each complaint against the rules, lists what is missing, drafts questions | `src/arzi/company/reviewer.py` (Sarvam 105B) |
| **Sandesh** | Calls the employee back, once staff approve | Sarvam; words in `sarvam/sandesh/` |

Arzi is the product's name, never an agent's.

## A complaint's life

| Staff see | It means | What moves it on |
|---|---|---|
| **Review** | New, or waiting for staff. "Reopened" and "Didn't pick up (n times)" are at the top | Staff approve or skip a call, say it is fixed, or say it is not valid |
| **In progress** | A call to the employee is booked or happening | How the call ends |
| **Done** | The employee agreed it is fixed | Nothing: it is over |
| **Not valid** | The employee agreed to close it | Nothing: it is over |

- Staff never set a status, and nothing closes by itself.
- A no, a missed call, the wrong person or an unclear answer always comes back to Review.
- Ids start with the kind: `UP` unpaid wages, `FN` fired without notice, `PF` PF or ESI, `IN`
  injury, `LP` underpaid, `PN` pension, `OT` other. One counter, so a number never repeats.

## A call by Sandesh

The server places it with Sarvam's instant outbound API and sends six variables: `company_name`,
`worker_name`, `complaint_number`, `call_kind` (`ask`, `confirm`, `decline`), `call_details`,
`task_id`. Afterwards Sarvam works out three from the conversation, and the server reads them:

| Variable | Values |
|---|---|
| `call_result` | `answered`, `wrong_person`, `voicemail` |
| `worker_agrees` | `yes`, `no`, `unclear` (any doubt is `unclear`) |
| `call_summary` | One or two sentences |

Sandesh says nothing about a complaint until the person says who they are, asks twice before a
complaint is closed, never argues with a no, and never asks for bank details, Aadhaar, a card or
an OTP (the server refuses to send such a question as well).

## Privacy

- **Who is calling, and whether they may be named:** the employee list, the "Am I speaking
  with …?" question, Unidentified callers and the privacy question at the end of each call are in
  [the employee list and privacy](05-employee-list-and-privacy.md).
- **A password (since 2026-12-12).** The portal opens with `ARZI_COMPANY_PASSWORD`; every one of
  its API requests needs the signed-in cookie, except the company's name on the sign-in card and
  the phone platform's webhook (which checks its own token). One password for the whole team, for
  now: role-based access comes later.
- **Sandesh calls only numbers on the employee list.** It is checked when staff approve a call and
  again just before it is dialled, so whoever has the password can still never ring a stranger.
  Sandesh is switched on when `SARVAM_CALLER_APP_ID`, `SARVAM_CALLER_VERSION` and
  `SARVAM_CONNECTION_ID` are set (version 1 of Sandesh was committed on 2026-12-12).
- **The website works like the phone line (since 2026-12-13).** A website call is the company's
  too: the typed number is looked up on the employee list, a letter becomes a complaint with a
  number, and a status request hears about that number's complaints. The page that made the call
  still shows its details and letter live; a phone-line call is never shown on any page.
- A company's calls and letters (phone or website) are listed in History and My complaints like
  any other: a letter is the complaint (the owner's choice, 2026-12-13). Numbers stay masked there.
- Phone numbers are masked everywhere in the portal, also inside letters and conversations.
- **Asking for a status.** From the phone line, a caller hears about their own number's
  complaints, and so does a website caller about the number they typed. From any other number
  the complaint number and the full name must both match, and only the status is said.
- A webhook is believed only with the secret token sent with that call, and only to say that a
  call was not picked up. Everything else is read from Sarvam.

Known limits: complaint numbers run in order, so someone who knows an employee's full name could
guess their way to a status. The website trusts the number typed into it (the owner's choice), so
anyone who types an employee's number is recognised as that employee and hears their statuses.

## Not built

Many companies, anonymous complaints, an automatic SMS (Suno says the letter is sent by SMS; the
text with its link, `arzi.online/<complaint number>`, is sent by hand, once, with
`scripts/send_letter_sms.py`), automatic retries, and the cost of outbound calls and reviews on
the Admin portal.

## Before calling real employees

Businesses must declare automated calls to their telecom provider first (TRAI). Check with the
number's provider.
