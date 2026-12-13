# Employee list, caller check and privacy

Status: built 2026-12-12 and deployed. Agreed with the owner on 2026-12-12.

## Why

A company that uses Arzi as its complaint line needs to know who is complaining before it can fix
anything. Workers, though, fear their managers: if a complaint can be traced to them, they may be
in trouble. So the company keeps a list of its employees, Suno recognises a caller from it, and at
the end of the call the caller decides whether their name and details may be shared.

## What happens

1. **The company's employee list.** Staff add employees in the portal (`/company/employees`), one
   by one or from a CSV file: employee ID, name, phone, role, site, address (where they live),
   joining date.
2. **Suno recognises the caller at the start.** As the call connects, before anyone speaks,
   Sarvam runs the tool `identify_caller` (lifecycle "start"); it saves the name the number
   belongs to in the agent variable `caller_name`. The greeting stays the same for everyone (a
   phone is often shared, so no name is said to whoever picks up). As soon as the caller has
   told the problem, the server's reply asks: "Am I speaking with Karthik Rommula?" (the server
   asks, not the prompt: on a live call on 2026-12-12 the agent skipped the question
   `caller_name` invited and went on to ask for the full name). A yes fills in the name,
   employee ID and address from the list (none of them asked or read back; on the website's call
   screen they, and the helpline's company, are marked "From your company", not "Confirmed": the
   caller never said them), so Suno asks only about the problem, and the complaint is linked to that employee. If Suno does ask by itself
   first, the server sees the answer and does not ask again. Until the caller answers, every
   reply asks again (a reply can be dropped when the caller keeps talking), three times at most;
   then the call goes on as for a stranger.
3. **Unidentified callers are still served.** A company's number is known mostly to its own
   people, so a caller who is not on the list, or who says they are not the person the number
   belongs to, is never turned away. Suno asks their name and where they live, but never an
   employee ID (contract workers mostly have none, and staff check who they are anyway). Their
   complaint is tagged **Unidentified**. Staff can check the person and add them to the list
   from the complaint; the complaint is then linked to them.
4. **One privacy question at the end.** After the complaint number, Suno asks one fixed sentence
   in the language of the call (`sarvam/suno/privacy.txt`): "May I share your name and details
   with your company's support team? If you say no, I will keep them private." Only a clear yes
   is **Shared**. A no, an unclear answer, or a call that ends first is **Private**.
5. **Who sees what.** For now the portal has one role, the company's admin, who sees everything.
   A private complaint carries a "Private" mark, so the admin knows the employee asked for it.
   Later, role-based access lets the admin choose which roles may see a private employee's
   details; everyone else will see the complaint without the person.

## Approaches considered

| Approach | Trade-off | Chosen |
|---|---|---|
| Privacy sentence fixed in Suno's prompt, answer saved by a new tool `set_privacy` | Exact wording in every language, like the farewell lines | Yes |
| Server sends the sentence in the tool reply | Suno rewords tool replies "in its own words", so the wording would drift | No |
| Say the name in the greeting | Tells whoever picks up a shared phone who it belongs to, before they confirm | No |
| A start tool names the caller; Suno asks right after the greeting; `confirm_identity` saves the answer | The caller is known before any detail is asked | Yes |
| Ask only after the caller has told the problem | Works without a start tool, but comes later in the call | Kept as the fallback |
| Block callers who are not on the list | Turns away contract workers, the people most often unpaid | No |

## Calls I made (the owner can change these)

- The question uses "your company", not its name, so one sentence works for every company.
- Silence or an unclear answer means Private: a worker is never exposed by accident.
- The site is where they work, not where they live: the letter's place is the address on the list,
  and when the list has none, Suno asks where they live.
- Complaints from before this change show neither mark: those callers were never asked.
- Employees are stored in the calls table next to the complaints (`COMPANY#<id>`,
  `EMPLOYEE#<employee id>`); a phone number belongs to at most one employee.
- The CSV has a header row: `employee_id,name,phone,role,site,address,joined` (joined as
  `YYYY-MM-DD`; role, site, address and joined may be left out).
  A row with an employee ID already on the list replaces that employee.

## Not built

Role-based access and the "who can see private details" setting; supervisors on the list (to hide
a complaint from the person it is about); several companies on several numbers.
