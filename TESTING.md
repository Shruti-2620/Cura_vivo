# Testing report

Last run: 17 December 2026, Windows 11, Python 3.14, MongoDB 8.3. **80 of 80 automated tests passed.**

The tests use their own `cura_test` database and never touch demo data.

## Automated (real API, real MongoDB)

| Area | What is checked |
|---|---|
| Login | Wrong password, forged token, rate limit, registering cannot choose a role, a deactivated user is locked out at once |
| Records | Patient A cannot open patient B. A doctor without a visit gets 403, and the same 403 for an ID that does not exist. Support and admin cannot open records |
| Visit codes | Wrong code, single use, locked after five tries, a signed visit cannot be rewritten |
| Family | Other families blocked on every route, links work one way only, an adult's consent code is required and can be withdrawn, a guardian cannot pass on an adult's record |
| Tickets | Full Open, Replied, Resolved loop. Patients never see unsent drafts. Search, filters, assignment, medical tickets hidden from support |
| Curo | FAQ answers, prescriptions, visits, live ticket status, the right family member, confirm before sending, no double send, emergencies, medical questions |
| Hugging Face client | Bad token, no credit, rate limit, model loading, network down, empty answer, bad request, recovery on retry |
| Privacy | Medicines, names, IDs, email and phone never appear in what is sent to the AI provider |

## By hand in the browser

Patient home, Family Lobby, timeline, Curo chat, sending a question to a doctor, raising a ticket for a child, support reply with an edited draft, saving an answer as a help article, a doctor refused and then checked in by code, signing a visit, people and audit pages. At phone width, eleven patient and public pages had no sideways scrolling.

## Not tested

- **A live Hugging Face reply.** A real token was accepted on 17 December 2026, but the account had no credit, so Hugging Face answered "402". The tests use a scripted stand-in for the Hugging Face server. CURA showed that reason on screen and used the help articles instead. The model names were confirmed on Hugging Face's public list on 17 December 2026.
- Browsers other than Chromium, screen readers, and many users at once.
