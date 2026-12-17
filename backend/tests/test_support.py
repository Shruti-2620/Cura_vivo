"""Problem statement B, Curo, and the workflows that join both."""
import json

import httpx
import openai
import pytest

from app.database import db
from plugins.assistant import llm, safety


def raise_ticket(user, **kw):
    body = {"subject": "Copy of my bill", "description": "Please send me a copy of my bill.", "category": "Billing", **kw}
    r = user("POST", "/tickets", body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_at_least_ten_faqs_public(api):
    assert len(api.get("/api/v1/faqs").json()) >= 10


@pytest.mark.parametrize("q,expected", [
    ("how do i book an appointment", "How do I book an appointment?"), ("who can see my records", "Who can see my medical records?"),
    ("I lost my bill", "How do I get a copy of my bill?"), ("what time can family visit my dad in the ward", "What are the visiting hours for admitted patients?"),
    ("change my mobile number", "How do I change my phone number or personal details?"), ("when is my blood test ready", "When will my lab reports be ready?")])
def test_faq_search(api, q, expected):
    assert api.get("/api/v1/faqs", params={"q": q}).json()[0]["question"] == expected


def test_faq_search_returns_nothing_for_unrelated(api):
    assert api.get("/api/v1/faqs", params={"q": "can you help me with something"}).json() == []
    assert api.get("/api/v1/faqs", params={"q": 'my neighbour -"dog" is loud'}).json() == []


def test_faq_editing_is_staff_only(who):
    faq = {"question": "Is there parking at the hospital?", "answer": "Yes, the basement car park is free for patients.", "category": "General", "keywords": "parking car"}
    assert who["meera"]("POST", "/faqs", faq).status_code == 403
    assert who["kavya"]("POST", "/faqs", faq).status_code == 403
    fid = who["neil"]("POST", "/faqs", faq).json()["id"]
    assert who["neil"]("GET", "/faqs?q=parking").json()[0]["id"] == fid
    assert who["neil"]("PUT", f"/faqs/{fid}", {**faq, "answer": "Parking is free for two hours."}).json()["answer"].endswith("hours.")
    assert who["neil"]("DELETE", f"/faqs/{fid}").status_code == 204


def test_full_ticket_workflow(who):
    tid = raise_ticket(who["meera"])
    seen = who["meera"]("GET", f"/tickets/{tid}").json()
    assert seen["status"] == "Open" and "draft" not in seen  # the patient never sees an unsent draft
    t = who["neil"]("GET", f"/tickets/{tid}").json()
    assert "one working day" in t["draft"]["body"] and t["draft"]["sources"]
    assert who["neil"]("PATCH", f"/tickets/{tid}", {"status": "Replied"}).status_code == 409  # no reply yet
    r = who["neil"]("POST", f"/tickets/{tid}/reply", {"body": t["draft"]["body"] + "\nP.S. Checked."}).json()
    assert r["status"] == "Replied" and r["assigned_name"] == "Neil Fernandes" and r["messages"][-1]["draft_use"] == "edited before sending"
    patient_view = who["meera"]("GET", f"/tickets/{tid}").json()
    assert patient_view["messages"][-1]["body"].endswith("Checked.") and "draft_use" not in patient_view["messages"][-1]
    assert who["meera"]("POST", f"/tickets/{tid}/message", {"body": "It has not arrived yet, the bill."}).json()["status"] == "Open"
    assert who["neil"]("GET", f"/tickets/{tid}").json()["draft"]
    assert who["meera"]("PATCH", f"/tickets/{tid}", {"status": "Resolved"}).json()["status"] == "Resolved"
    assert who["neil"]("POST", f"/tickets/{tid}/reply", {"body": "Late reply"}).status_code == 409


def test_general_tickets_are_sorted(who):
    tid = raise_ticket(who["meera"], subject="Lab result", description="When will my lab report be ready?", category="General")
    assert who["neil"]("GET", f"/tickets/{tid}").json()["category"] == "Reports"


def test_ticket_privacy(who):
    tid = raise_ticket(who["meera"])
    assert who["arjun"]("GET", f"/tickets/{tid}").status_code == 404
    assert who["kavya"]("GET", f"/tickets/{tid}").status_code == 404
    assert who["meera"]("POST", f"/tickets/{tid}/reply", {"body": "I am staff"}).status_code == 403
    assert who["meera"]("POST", f"/tickets/{tid}/draft").status_code == 403
    assert tid not in [t["id"] for t in who["arjun"]("GET", "/tickets").json()["tickets"]]


def test_search_filter_assign(who):
    tid = raise_ticket(who["arjun"], subject="Unusual (regex* subject")
    found = who["neil"]("GET", "/tickets?q=(regex*&status=Open&category=Billing").json()["tickets"]
    assert [t["id"] for t in found] == [tid]
    staff = {s["name"]: s["id"] for s in who["neil"]("GET", "/tickets/staff").json()}
    assert who["neil"]("PATCH", f"/tickets/{tid}", {"assigned_to": staff["Tara Joshi"]}).json()["assigned_name"] == "Tara Joshi"
    assert tid in [t["id"] for t in who["tara"]("GET", "/tickets?mine=true").json()["tickets"]]
    assert who["neil"]("PATCH", f"/tickets/{tid}", {"assigned_to": "bad"}).status_code == 422


def test_medical_ticket_goes_to_treating_doctor_not_support(who):
    tid = raise_ticket(who["meera"], subject="My tablets", description="Can I take ibuprofen with my tablets?", category="General")
    assert who["neil"]("GET", f"/tickets/{tid}").status_code == 404
    assert who["admin"]("GET", f"/tickets/{tid}").status_code == 404
    assert who["rohan"]("GET", f"/tickets/{tid}").status_code == 404  # treated Meera, but was not asked
    t = who["kavya"]("GET", f"/tickets/{tid}").json()
    assert t["category"] == "Medical question"
    assert who["kavya"]("POST", f"/tickets/{tid}/reply", {"body": t["draft"]["body"]}).status_code == 422  # doctor must write the advice
    assert who["kavya"]("POST", f"/tickets/{tid}/reply", {"body": "Please avoid it and use paracetamol."}).json()["status"] == "Replied"


def test_cannot_send_question_to_a_doctor_not_visited(who):
    users = {u["email"]: u["id"] for u in who["admin"]("GET", "/admin/users").json()}
    r = who["meera"]("POST", "/tickets", {"subject": "Skin question", "description": "I have a rash on my arm", "category": "Medical question", "doctor_id": users["sana@cura.demo"]})
    assert r.status_code == 422


def test_support_can_escalate(who):
    tid = raise_ticket(who["meera"], subject="Something about tablets", description="It is about the white one")
    assert who["neil"]("POST", f"/tickets/{tid}/escalate").json()["sent_to"].startswith("Dr.")
    assert who["neil"]("GET", f"/tickets/{tid}").status_code == 404


def chat(user, text):
    r = user("POST", "/chat/message", {"message": text})
    assert r.status_code == 200, r.text
    return r.json()["messages"][-1]


def test_curo_offline_answers(who):
    m = who["meera"]
    a = chat(m, "How do I get a copy of my bill?")
    assert a["mode"] == "offline" and "one working day" in a["content"] and a["sources"]
    a = chat(m, "show my old prescriptions")
    assert a["cards"][0]["type"] == "prescriptions" and "Paracetamol" in a["cards"][0]["items"][0]["text"]
    assert chat(m, "show my visits")["cards"][0]["type"] == "visits"


def test_curo_ticket_needs_confirmation(who):
    m = who["arjun"]
    before = len(m("GET", "/tickets").json()["tickets"])
    a = chat(m, "I want to talk to a human about parking")
    assert a["action"]["status"] == "waiting" and len(m("GET", "/tickets").json()["tickets"]) == before
    r = m("POST", f"/chat/actions/{a['id']}", {"choice": "send"}).json()["messages"][-1]["action"]
    assert r["status"] == "sent" and r["ticket_id"]
    assert who["neil"]("GET", f"/tickets/{r['ticket_id']}").json()["draft"]["body"]
    assert m("POST", f"/chat/actions/{a['id']}", {"choice": "send"}).status_code == 409  # no double send


def test_curo_escalates_clinical_questions(who):
    a = chat(who["meera"], "I feel dizzy after my night tablet, should I stop taking it?")
    assert a["mode"] == "safety" and {d["name"] for d in a["action"]["doctors"]} == {"Dr. Kavya Menon", "Dr. Rohan Das"}
    rohan = next(d["id"] for d in a["action"]["doctors"] if "Rohan" in d["name"])
    tid = who["meera"]("POST", f"/chat/actions/{a['id']}", {"choice": "send", "doctor_id": rohan}).json()["messages"][-1]["action"]["ticket_id"]
    assert who["rohan"]("GET", f"/tickets/{tid}").status_code == 200
    assert who["kavya"]("GET", f"/tickets/{tid}").status_code == 404


def test_curo_emergency(who):
    a = chat(who["arjun"], "My father has chest pain")
    assert a["emergency"] and "112" in a["content"]


def test_curo_is_patient_only(who):
    for n in ("kavya", "neil", "admin"):
        assert who[n]("GET", "/chat/session").status_code == 403


@pytest.mark.parametrize("text,expected", [
    ("show my headache prescription", False), ("change my phone number", False), ("is it ok to reschedule", False), ("when are lab reports ready", False),
    ("I have a headache", True), ("I missed my dose", True), ("my son has fever", True), ("Diya is vomiting", True), ("she has a rash on her arm", True), ("is there a lab near me", False),
    ("my father has a bill to pay", False), ("is my report normal", True), ("what does my blood report mean", True)])
def test_clinical_rules(text, expected):
    assert safety.is_clinical(text) is expected


# ---------- Hugging Face, over a fake network so every failure can be tested ----------

@pytest.fixture
def hf(monkeypatch):
    """Scripted Hugging Face: each item is a status code, an exception, or a message dict."""
    sent: list[dict] = []
    script: list = []

    def handler(request: httpx.Request):
        sent.append({"body": json.loads(request.content), "auth": request.headers["authorization"], "url": str(request.url)})
        item = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, int):
            return httpx.Response(item, json={"error": {"message": "x"}})
        return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", **item}}]})

    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm, "make_client", lambda cfg: openai.OpenAI(
        api_key=cfg["token"], base_url=cfg["base_url"], max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handler))))
    return type("HF", (), {"sent": sent, "script": script})


def tool(name, **args):
    return {"content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


@pytest.mark.parametrize("reply,reason,calls", [
    (401, "invalid_key", 1), (402, "no_credit", 1), (429, "rate_limited", 4), (503, "loading", 4),
    ({"content": ""}, "empty", 4), (httpx.ConnectError("down"), "network", 2), (400, "error", 2)])
def test_hf_failures(hf, reply, reason, calls):
    hf.script.append(reply)
    with pytest.raises(llm.AIUnavailable) as e:
        llm.complete([{"role": "user", "content": "hi"}])
    assert e.value.reason == reason and len(hf.sent) == calls


def test_hf_recovers_after_loading(hf):
    hf.script += [503, {"content": "<think>hidden</think>Hello"}]
    assert llm.complete([{"role": "user", "content": "hi"}])["content"] == "Hello"
    assert hf.sent[0]["url"].startswith("https://router.huggingface.co/v1/")


def test_curo_ai_prescriptions_never_reach_provider(hf, who):
    who["meera"]("DELETE", "/chat/session")
    hf.script += [tool("show_my_prescriptions"), {"content": "Your prescriptions are on screen."}]
    a = chat(who["meera"], "I am Meera Nair, CURA-1001, meera@cura.demo, +91 90000 00001. Where are my prescriptions?")
    assert a["mode"] == "ai" and a["cards"][0]["items"]
    wire = json.dumps([s["body"] for s in hf.sent])
    for secret in ("Amlodipine", "Paracetamol", "Meera", "Nair", "CURA-1001", "meera@", "90000", "Kavya"):
        assert secret not in wire, secret


def test_medical_text_never_reaches_provider(hf, who):
    hf.script.append({"content": "ok"})
    chat(who["meera"], "I have a rash after my tablet")
    raise_ticket(who["fatima"], subject="Tablet question", description="Should I stop taking my tablet?")
    assert hf.sent == []
    chat(who["meera"], "thanks, how do I book?")  # later turns must not leak it through history either
    assert "rash" not in json.dumps([s["body"] for s in hf.sent])


def test_ai_ticket_draft(hf, who):
    hf.script.append({"content": "Hi,\n\nWe will email your bill within one working day.\n\nKind regards,\nCURA Support"})
    tid = raise_ticket(who["meera"], description="Please send a copy of my bill. Call me on 90000 00001. Meera Nair")
    d = who["neil"]("GET", f"/tickets/{tid}").json()["draft"]
    assert d["mode"] == "ai" and d["body"] == "Hi Meera,\n\nWe will email your bill within one working day.\n\nCURA Support"
    prompt = hf.sent[0]["body"]["messages"][1]["content"]
    assert "Meera" not in prompt and "90000" not in prompt and "one working day" in prompt


def test_curo_falls_back_when_ai_dies_mid_answer(hf, who):
    hf.script += [tool("search_faqs", query="bill copy"), 401]
    a = chat(who["meera"], "How do I get a copy of my bill?")
    assert a["mode"] == "offline" and "one working day" in a["content"]


def test_curo_survives_bad_tool_calls(hf, who):
    hf.script += [tool("delete_everything"), {"content": "I can't do that."}]
    assert chat(who["meera"], "delete the hospital")["content"] == "I can't do that."


def test_status_tells_the_truth(hf, api):
    hf.script += [402, {"content": "ready"}]
    with pytest.raises(llm.AIUnavailable):
        llm.complete([{"role": "user", "content": "hi"}])
    status = api.get("/api/v1/chat/status").json()
    assert status["ai"] is False and "credit" in status["note"]
    llm.complete([{"role": "user", "content": "hi"}])
    body = api.get("/api/v1/chat/status").text
    assert '"ai":true' in body and "test-token" not in body


def test_every_ticket_has_a_draft_or_reply():
    for t in db.tickets.find({"status": "Open"}):
        assert t["draft"], t["_id"]


def test_saving_a_groq_key_switches_provider(monkeypatch, tmp_path):
    import set_token
    (tmp_path / ".env").write_text("JWT_SECRET_KEY=keep\nHF_TOKEN=\nHF_MODEL=old\n", "utf8")
    for key in ("HF_TOKEN", "HF_BASE_URL", "HF_MODEL", "HF_FALLBACK_MODEL"):
        monkeypatch.setenv(key, "")
    monkeypatch.setattr(set_token, "__file__", str(tmp_path / "set_token.py"))
    monkeypatch.setattr(set_token, "getpass", lambda _: "gsk_" + "a" * 30)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"content": "ready", "model": "m"})
    assert set_token.main() == 0
    text = (tmp_path / ".env").read_text("utf8")
    assert "JWT_SECRET_KEY=keep" in text and "https://api.groq.com/openai/v1" in text and "HF_MODEL=openai/gpt-oss-120b" in text
