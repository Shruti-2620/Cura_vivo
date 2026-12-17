# Testing report

Last run: 17 December 2026, Windows 11, Python 3.14, MongoDB 8.3. **86 of 86 automated tests passed.**

The tests use their own `cura_test` database and never touch demo data.

## Automated (real API, real MongoDB)

| Area | What is checked |
|---|---|
| Login | Wrong password, forged token, rate limit, registering cannot choose a role, a deactivated user is locked out at once |
| Records | Patient A cannot open patient B. A doctor without a visit gets 403, and the same 403 for an ID that does not exist. Support and admin cannot open records |
| Visit codes | Wrong code, single use, locked after five tries, a signed visit cannot be rewritten |
| Consent | No code without agreeing, proof is saved, stopping access works on the next request, a guardian agrees for a child |
| Access log | Every read is logged with its sign-in, failed sign-ins and sign-outs are logged, no record is shown if logging fails |
| Family | Other families blocked on every route, links work one way only, an adult's consent code is required and can be withdrawn, a guardian cannot pass on an adult's record |
| Tickets | Full Open, Replied, Resolved loop. Patients never see unsent drafts. Search, filters, assignment, medical tickets hidden from support |
| Curo | FAQ answers, prescriptions, visits, live ticket status, the right family member, confirm before sending, no double send, emergencies, medical questions |
| Hugging Face client | Bad token, no credit, rate limit, model loading, network down, empty answer, bad request, recovery on retry |
| Privacy | Medicines, names, IDs, email and phone never appear in what is sent to the AI provider |

## By hand in the browser

Patient home, Family Lobby, timeline, Curo chat, sending a question to a doctor, raising a ticket for a child, support reply with an edited draft, saving an answer as a help article, a doctor refused and then checked in by code, signing a visit, people and audit pages. At phone width, eleven patient and public pages had no sideways scrolling.

## Live AI

Tested on 17 December 2026 with Groq (`openai/gpt-oss-120b`, with `gpt-oss-20b` as backup): four chat questions and four ticket drafts. Chat replies took 1 to 3 seconds. This found two wording faults that the scripted tests could not, both fixed: drafts missed the patient's name, and Curo said "your" about a child's prescriptions.

## Not tested

- **Live replies from Hugging Face.** The token was accepted, but the account has no credit ("402").
- Browsers other than Chromium, screen readers, and many users at once.
