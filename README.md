# CURA

One secure health record that follows the patient, with **Curo**, an assistant that finds records, tracks tickets and drafts support replies.

Built for two hackathon problem statements, joined by one patient identity:

| Requirement | Where it is |
|---|---|
| **13B Digital Health Records**: profile with past visits | My history, Profile |
| Doctors add visit notes and prescriptions as text | Doctor, patient page |
| Patients see their history as a timeline | My history |
| Only doctors the patient has visited can view records | `backend/plugins/records/access.py` |
| **8B Reply and Resolution Assistant**: 10+ FAQ answers | 15 seeded, edited under Help articles |
| Agent drafts a reply for each ticket | `backend/plugins/assistant/curo.py` |
| Staff can edit and send the reply | Support, ticket page |
| Ticket status: Open, Replied, Resolved | Every ticket, live |
| **Extra**: self-service ticket tracking | My tickets, refreshes every 4 to 5 seconds |
| **Extra**: Family Health Lobby | Family |

## Run it (Windows)

You need Python 3.12 or newer, Node 20 or newer, and MongoDB running on port 27017.

```powershell
.\setup.ps1
```

```powershell
.\start.ps1
```

Open http://localhost:8000. If PowerShell blocks the scripts, run `powershell -ExecutionPolicy Bypass -File .\setup.ps1`.

### Turn on the AI

Free route: make a key at https://console.groq.com/keys and paste it in step 2. Groq hosts the same kind of open models, and its free plan allows 100 requests a day per model.

Hugging Face route:

1. Create a token at https://huggingface.co/settings/tokens with the permission **Make calls to Inference Providers**.
2. Run this, paste the token and press Enter. It is tested, then saved in `backend/.env`. Then restart CURA.

```powershell
backend\.venv\Scripts\python.exe backend\set_token.py
```

The Hugging Face account needs credit: free accounts get none, and PRO accounts get $2 a month ([pricing](https://huggingface.co/docs/inference-providers/pricing)).

Without a token or credit everything still works: Curo and the drafts use the help articles and plain rules, and the screen says so.

## Demo accounts

The login page lists them, one click each. Every password is `CuraDemo#26`. All people are invented.

| Role | Email | Good for showing |
|---|---|---|
| Patient | meera@cura.demo | Two children and her mother in the Family Lobby |
| Patient | arjun@cura.demo | Cannot open Meera's family |
| Patient | lakshmi@cura.demo | Meera's mother: can stop Meera's access |
| Doctor | kavya@cura.demo | Has treated Meera |
| Doctor | sana@cura.demo | Has not treated Meera, so is refused |
| Support | neil@cura.demo | Ticket inbox with drafted replies |
| Admin | admin@cura.demo | People and audit log |

Reset the demo data at any time. This deletes everything in the `cura` database:

```powershell
backend\.venv\Scripts\python.exe backend\seed.py --reset
```

## A five-minute demo

1. **Sana** opens `/patient/?id=CURA-1001` and is refused.
2. **Meera** presses *Get visit code*. Sana checks her in with it, reads the history, and signs a note and prescription.
3. **Meera** sees the new visit, and sees that Sana was refused and then let in.
4. Meera asks Curo "Show Aarav's prescriptions", then "My tablet makes me dizzy, should I stop it?". Curo does not guess: it offers to send the question to her own doctor.
5. Meera raises a billing ticket. **Neil** opens it, edits the drafted reply and sends. Meera's page changes to Replied by itself.

## How it works

```
React (Next.js, static build)  ->  Python FastAPI  ->  MongoDB
                                        |
                                        +-> Hugging Face Inference Providers (drafts and chat)
```

FastAPI serves the built website too, so there is one process and one address.

**Reused from the provided code.** From the agent platform: the plugin structure, JWT login, the OpenAI-style client, the tool-calling loop, the approval step, the chat session endpoints and the chat page. `/chat/ensure` and `/chat/regenerate`, which that page called but its API never had, now exist. FAQ topics and the support form fields came from the marketing site. Google, cron, Docker and the vector database were left out.

**MongoDB collections:** `users`, `patients`, `visits`, `families`, `family_members`, `guardianships`, `tickets`, `faqs`, `chatsessions`, `codes`, `auditlogs`.

### Who can open what (checked in the API, not just hidden on screen)

| | Own record | Family record | Other patients | Support tickets | Doctor questions |
|---|---|---|---|---|---|
| Patient | Yes | Only with an active link | No | Own and linked family | Own and linked family |
| Doctor | | | Only after a visit | No | Only those sent to them |
| Support, admin | | | No | Yes | No |

- A first visit needs a 6-digit code from the patient. It works once, for 15 minutes, and locks after 5 wrong tries.
- Being family gives no access by itself. An adult shares a one-time family code and can withdraw access. A parent adds a child under 18 by declaring guardianship, which only ever creates a new, empty record.
- Signed visit notes cannot be changed, only added to.
- Every view and every refusal is logged, and patients can read the log for their own record.

### What the AI provider sees

- Prescriptions, notes and visits are never sent. Curo's record tools show them on the patient's screen and tell the model only "2 prescriptions shown".
- Names, patient IDs, emails and phone numbers are removed first.
- Emergencies and medical questions are caught by rules before any AI call, and are not sent.
- No draft reaches a patient until a person presses send.

## Tests

```powershell
backend\.venv\Scripts\python.exe -m pytest backend -q
```

See [TESTING.md](TESTING.md) for what is covered and what is not.

## Known limits

- Guardians keep access after a child turns 18. A real product needs a handover to the child's own account.
- Medical and emergency detection uses English word rules. It can miss unusual phrasing.
- Removing names relies on the family names we hold, so a stranger's name typed into a message is not removed.
- Guardianship is declared, not verified with documents.
- No password reset, email or SMS.
- This is a demo, not a certified medical system.
