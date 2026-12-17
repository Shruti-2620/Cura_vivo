"""Fill the database with synthetic demo data. Every person here is invented.

  python seed.py           only if the database is empty
  python seed.py --reset   delete everything in the CURA database first
"""
import hashlib
import sys
from datetime import date, timedelta

from bson import ObjectId

from app import config
from app.database import client, db, ensure_indexes, next_id, now
from app.security import hash_password
from plugins.auth.routes import create_patient
from plugins.family.routes import create_dependent, join_family
from plugins.records.consent import give_consent, has_consent
from plugins.tickets.service import create_ticket, event, make_draft

PASSWORD = "CuraDemo#26"

FAQS = [
    ("Appointments", "How do I book an appointment?", "Call the front desk or visit any CURA clinic to book. Bring your CURA patient ID, shown at the top of your dashboard. At the visit, open the app and show the doctor your visit code.", "appointment booking book schedule slot see doctor"),
    ("Appointments", "How do I reschedule or cancel an appointment?", "Tell us the doctor's name and the date at least 4 hours before your slot, and we will move or cancel it. There is no fee for changing or cancelling in time.", "reschedule cancel change move appointment date postpone"),
    ("Appointments", "What should I bring to my first visit?", "Bring a photo ID, your CURA patient ID, any past reports, and a list of medicines you take now. Please arrive 15 minutes early.", "first visit bring documents id card"),
    ("Appointments", "What are the visiting hours for admitted patients?", "Visiting hours are 11 am to 1 pm and 5 pm to 7 pm every day. Two visitors at a time are allowed on the ward, and one in intensive care.", "visiting hours visitors ward timing admitted"),
    ("Prescriptions", "Where can I find my old prescriptions?", "Open My history and choose Prescriptions. Every prescription a CURA doctor has saved for you is there, newest first. You can also ask Curo to show your prescriptions.", "old previous prescriptions find see lost paper"),
    ("Prescriptions", "How do I get a prescription refilled?", "Only a doctor can renew a prescription. Ask Curo to send a question to your doctor, or book a follow-up visit. The pharmacy cannot refill an expired prescription.", "refill renew repeat prescription pharmacy finished run out"),
    ("Medical records", "Who can see my medical records?", "Only you and the doctors you have visited. Support staff and other doctors cannot open them. Your dashboard shows a list of everyone who opened your record.", "who can see access privacy records confidential secure share"),
    ("Medical records", "How do I share my records with a new doctor?", "Press Get visit code on your dashboard and tell the doctor your patient ID and the 6-digit code. It works once and lasts 15 minutes. After check-in the doctor can see your history.", "share records new doctor visit code check-in access"),
    ("Medical records", "How do I correct a mistake in my record?", "Tell us the visit date and what is wrong. The doctor who wrote the note will review it and add a correction. Signed notes are never erased, so your history stays complete.", "correct wrong mistake error update record notes"),
    ("Billing", "How do I get a copy of my bill?", "Tell us your visit date, and we will send the bill to your registered email within one working day.", "bill copy invoice receipt duplicate"),
    ("Billing", "Which payment methods and insurance do you accept?", "We accept UPI, cards, net banking and cash. For cashless insurance, show your insurance card at the desk before treatment so we can check your cover with the insurer.", "payment upi card cash insurance cashless accept pay"),
    ("Billing", "How long does a refund take?", "Approved refunds reach your original payment method in 5 to 7 working days. If it has been longer, send us your payment date and amount and we will trace it.", "refund money back delay days payment twice charged"),
    ("Reports", "When will my lab reports be ready?", "Most blood test reports are ready in 24 hours, and scans in 48 hours. Some special tests take longer, and the lab will tell you when the sample is taken.", "lab report ready test results blood scan when time collect"),
    ("Account", "How do I change my phone number or personal details?", "Open My profile, change your details and press Save. Keep your allergies and emergency contact up to date, because your doctor sees them at every visit.", "change phone number update profile details address edit"),
    ("Account", "I forgot my password. What do I do?", "Visit the front desk with a photo ID, or call from your registered phone number. For your safety we do not reset passwords over chat or ticket.", "forgot reset password login locked sign in"),
]


def fixed_id(email: str) -> ObjectId:
    """The same id after every reset, so a browser that is signed in stays signed in."""
    return ObjectId(hashlib.sha256(email.encode()).digest()[:12])


def visit(patient: dict, doctor: dict, days: int, reason: str, notes: str, rx: str = "", addendum: str = "") -> None:
    at = now() - timedelta(days=days, hours=3)
    db.visits.insert_one({
        "_id": next_id("VST"), "patient_id": patient["patient_id"], "patient_name": patient["name"], "doctor_id": doctor["_id"],
        "doctor_name": doctor["name"], "specialty": doctor["specialty"], "clinic": doctor["clinic"], "date": at, "status": "completed",
        "completed_at": at, "reason": reason, "notes": notes, "prescription": rx,
        "addenda": [{"at": at + timedelta(days=2), "text": addendum}] if addendum else []})
    if not has_consent(doctor["_id"], patient["patient_id"]):
        give_consent(patient["patient_id"], doctor, {"id": patient.get("_id"), "name": patient.get("agreed_by", patient["name"])}, at)


def run() -> None:
    if "--reset" in sys.argv:
        client.drop_database(config.MONGODB_DB)
    elif db.users.count_documents({}):
        sys.exit("The database already has data. Use: python seed.py --reset")
    ensure_indexes()

    def staff(name, email, role, specialty="", clinic=""):
        row = {"_id": fixed_id(email), "name": name, "email": email, "password": hash_password(PASSWORD), "role": role, "specialty": specialty,
               "clinic": clinic, "active": True, "created_at": now()}
        db.users.insert_one(row)
        return row

    kavya = staff("Dr. Kavya Menon", "kavya@cura.demo", "doctor", "General medicine", "CURA Indiranagar")
    rohan = staff("Dr. Rohan Das", "rohan@cura.demo", "doctor", "Cardiology", "CURA Heart Centre")
    sana = staff("Dr. Sana Iqbal", "sana@cura.demo", "doctor", "Dermatology", "CURA Koramangala")
    neil = staff("Neil Fernandes", "neil@cura.demo", "support")
    staff("Tara Joshi", "tara@cura.demo", "support")
    staff("Isha Kulkarni", "admin@cura.demo", "admin")

    meera = create_patient("Meera Nair", "meera@cura.demo", PASSWORD, "1988-04-12", "+91 90000 00001", user_id=fixed_id("meera@cura.demo"), gender="Female", blood_group="B+",
                           allergies="Penicillin", conditions="High blood pressure", emergency_contact="Vivek Nair, +91 90000 00002")
    arjun = create_patient("Arjun Shetty", "arjun@cura.demo", PASSWORD, "1995-11-03", "+91 90000 00003", user_id=fixed_id("arjun@cura.demo"), gender="Male", blood_group="O+",
                           allergies="None known", conditions="Seasonal allergies", emergency_contact="Latha Shetty, +91 90000 00004")
    create_patient("Fatima Khan", "fatima@cura.demo", PASSWORD, "2001-07-21", "+91 90000 00005", user_id=fixed_id("fatima@cura.demo"), gender="Female")

    visit(meera, kavya, 412, "Headaches and tiredness", "Headaches for three weeks, worse in the evening. BP 148/94 on two readings. No vision changes. Advised less salt and 30 minutes of walking a day.",
          "Amlodipine 5 mg, one tablet every morning, 30 days")
    visit(meera, kavya, 371, "Blood pressure review", "BP 136/86. Headaches settled. Tolerating the tablet well. Referred to cardiology for a baseline check.",
          "Amlodipine 5 mg, one tablet every morning, 90 days")
    visit(meera, rohan, 190, "Baseline heart check", "ECG normal. Echo normal with good pump function. Continue the current tablet and review in six months.",
          "Amlodipine 5 mg, one tablet every morning, 90 days\nAtorvastatin 10 mg, one tablet at night, 90 days",
          "Lipid report received. LDL 118. No change to the plan.")
    visit(meera, kavya, 24, "Sore throat and fever", "Fever for two days, throat red, no pus. Penicillin allergy noted, antibiotics not needed. Rest and fluids.",
          "Paracetamol 500 mg, one tablet if fever, up to 3 times a day, 3 days\nWarm salt water gargle, twice a day")
    visit(arjun, sana, 60, "Itchy skin patches", "Dry, itchy patches on both elbows. Likely mild eczema. Advised fragrance-free soap.",
          "Hydrocortisone 1% cream, thin layer twice a day, 7 days\nMoisturiser after every bath")

    # Meera manages two children without logins, and her mother Lakshmi, who shared a family code
    child = date.today().replace(day=1)
    aarav = create_dependent(meera, "Aarav Nair", child.replace(year=child.year - 8), "Son", gender="Male", blood_group="B+", allergies="Peanuts")
    diya = create_dependent(meera, "Diya Nair", child.replace(year=child.year - 4), "Daughter", gender="Female", blood_group="O+")
    lakshmi = create_patient("Lakshmi Nair", "lakshmi@cura.demo", PASSWORD, "1957-02-18", "+91 90000 00006", user_id=fixed_id("lakshmi@cura.demo"), gender="Female", blood_group="B+",
                             allergies="None known", conditions="Type 2 diabetes", emergency_contact="Meera Nair, +91 90000 00001")
    join_family(meera, lakshmi["patient_id"], "Mother", "shared code")
    aarav_p, diya_p = ({"patient_id": pid, "name": n, "_id": meera["_id"], "agreed_by": "Meera Nair"} for pid, n in ((aarav, "Aarav Nair"), (diya, "Diya Nair")))
    visit(aarav_p, kavya, 130, "School health check", "Height and weight on track for age. Vision normal. Peanut allergy noted on school form.")
    visit(aarav_p, kavya, 12, "Cough and cold", "Runny nose and cough for four days, no fever. Chest clear. Viral cold, no antibiotics needed.",
          "Saline nasal drops, 2 drops each side, 3 times a day, 5 days\nHoney in warm water at bedtime")
    visit(diya_p, kavya, 45, "Vaccination", "Booster given in the left arm. No reaction after 20 minutes of observation.", "Paracetamol syrup 5 ml only if fever after the vaccine")
    visit(lakshmi, rohan, 80, "Diabetes and heart review", "HbA1c 7.1. BP 132/80. ECG unchanged from last year. Keep walking daily.",
          "Metformin 500 mg, one tablet twice a day with food, 90 days")

    for cat, q, a, k in FAQS:
        db.faqs.insert_one({"_id": next_id("FAQ"), "category": cat, "question": q, "answer": a, "keywords": k, "used": 0, "updated_at": now(), "updated_by": "Seed"})

    def ticket(user, subject, text, category, hours, patient_id=""):
        t = create_ticket(user, subject, text, category, patient_id=patient_id)
        at = now() - timedelta(hours=hours)
        db.tickets.update_one({"_id": t["_id"]}, {"$set": {"created_at": at, "updated_at": at, "events.0.at": at}})
        return t["_id"]

    open_ids = [
        ticket(meera, "Need a copy of my bill", "Hello, I lost the bill from my last visit and my office needs it. Can you send me a copy?", "Billing", 2),
        ticket(arjun, "Where is my refund?", "I paid twice by UPI last week and was told I would get a refund. How long does it take?", "Billing", 5),
        ticket(arjun, "Moving my appointment", "I can't make it on Thursday. How do I reschedule my appointment to next week?", "Appointments", 26),
    ]
    open_ids.append(ticket(meera, "Aarav's vaccination record for school", "The school wants a copy of Aarav's record. How do I get one or correct the date on it?", "Medical records", 20, aarav))
    done = ticket(meera, "Visiting hours for my father", "What are the visiting hours? My father is admitted on the third floor.", "Appointments", 72)
    at = now() - timedelta(hours=70)
    db.tickets.update_one({"_id": done}, {
        "$set": {"status": "Resolved", "assigned_to": str(neil["_id"]), "assigned_name": neil["name"], "updated_at": at},
        "$push": {"messages": {"id": "seed1", "from": "support", "name": neil["name"], "at": at, "draft_use": "sent as drafted", "draft_mode": "faq",
                               "body": f"Hi Meera,\n\n{FAQS[3][2]}\n\nCURA Support"},
                  "events": event("Neil Fernandes replied, marked Resolved")}})
    open_ids.append(ticket(meera, "Question about my evening tablet", "Should I take the night tablet with food? I sometimes feel dizzy after it.", "Medical question", 8))
    for t in open_ids:
        make_draft(t)

    db.auditlogs.delete_many({})  # seeding is not real activity
    db.meta.insert_one({"_id": "demo", "password": PASSWORD, "accounts": [
        {"role": "Patient", "name": "Meera Nair", "email": "meera@cura.demo", "note": "Looks after 2 children and her mother"},
        {"role": "Patient", "name": "Arjun Shetty", "email": "arjun@cura.demo", "note": "1 visit, 2 open tickets"},
        {"role": "Doctor", "name": "Dr. Kavya Menon", "email": "kavya@cura.demo", "note": "Has treated Meera"},
        {"role": "Doctor", "name": "Dr. Sana Iqbal", "email": "sana@cura.demo", "note": "Has not treated Meera"},
        {"role": "Support", "name": "Neil Fernandes", "email": "neil@cura.demo", "note": "Ticket inbox"},
        {"role": "Admin", "name": "Isha Kulkarni", "email": "admin@cura.demo", "note": "Users and audit log"}]})
    print(f"Seeded '{config.MONGODB_DB}': {db.users.count_documents({})} users, {db.visits.count_documents({})} visits, "
          f"{db.faqs.count_documents({})} FAQs, {db.tickets.count_documents({})} tickets.")


if __name__ == "__main__":
    run()
