"""Family Health Lobby, self-service tracking, and Curo answering about dependents."""
import pytest

from app.database import db
from tests.test_support import chat, hf, raise_ticket, tool  # noqa: F401  (hf is a fixture)


@pytest.fixture
def kids(who):
    return {m["name"].split()[0]: m["id"] for m in who["meera"]("GET", "/family").json()["members"]}


def test_lobby_lists_separate_records(who, ids, kids):
    assert set(kids) == {"Meera", "Aarav", "Diya", "Lakshmi"} and len(set(kids.values())) == 4
    aarav = who["meera"]("GET", f"/records/patients/{kids['Aarav']}").json()
    assert {v["patient_id"] for v in aarav["visits"]} == {kids["Aarav"]}
    assert aarav["guardians"] == ["Meera Nair"]


def test_other_families_are_blocked(who, kids):
    for pid in kids.values():
        assert who["arjun"]("GET", f"/records/patients/{pid}").status_code == 403
        assert who["arjun"]("POST", f"/records/patients/{pid}/visit-code", {"consent": True}).status_code == 403
        assert who["arjun"]("GET", f"/records/patients/{pid}/access-log").status_code == 403
        assert who["arjun"]("POST", f"/family/code/{pid}").status_code == 403
        assert who["arjun"]("DELETE", f"/family/members/{pid}").status_code == 403


def test_guardianship_is_one_way(who, ids, kids):
    """Lakshmi shared her record with Meera. That does not open Meera's or the children's to Lakshmi."""
    for pid in (ids["meera"], kids["Aarav"]):
        assert who["lakshmi"]("GET", f"/records/patients/{pid}").status_code == 403
    assert [s["name"] for s in who["lakshmi"]("GET", "/family").json()["shared_with"]] == ["Meera Nair"]


def test_guardian_cannot_pass_on_an_adults_record(who, ids):
    assert who["meera"]("POST", f"/family/code/{ids['lakshmi']}").status_code == 403


def test_add_child_rules(who):
    child = {"name": "Kabir Shetty", "dob": "2020-05-05", "relationship": "Son", "declared": True}
    assert who["arjun"]("POST", "/family/dependents", {**child, "declared": False}).status_code == 422
    assert who["arjun"]("POST", "/family/dependents", {**child, "dob": "1980-01-01"}).status_code == 422
    assert who["kavya"]("POST", "/family/dependents", child).status_code == 403
    pid = who["arjun"]("POST", "/family/dependents", child).json()["id"]
    assert who["arjun"]("GET", f"/records/patients/{pid}").json()["visits"] == []
    assert who["arjun"]("DELETE", f"/family/members/{pid}").status_code == 409  # the only guardian


def test_link_adult_needs_their_code_and_can_be_withdrawn(who, ids):
    link = {"patient_id": ids["fatima"], "code": "123456", "relationship": "Sibling"}
    assert who["arjun"]("POST", "/family/link", link).status_code == 403
    visit = who["fatima"]("POST", f"/records/patients/{ids['fatima']}/visit-code", {"consent": True}).json()["code"]
    assert who["arjun"]("POST", "/family/link", {**link, "code": visit}).status_code == 403  # a visit code is not family consent
    code = who["fatima"]("POST", f"/family/code/{ids['fatima']}").json()["code"]
    assert who["arjun"]("POST", "/family/link", {**link, "code": code}).status_code == 201
    assert who["arjun"]("GET", f"/records/patients/{ids['fatima']}").status_code == 200
    tid = raise_ticket(who["fatima"])
    assert who["arjun"]("GET", f"/tickets/{tid}").status_code == 200
    guardian = who["fatima"]("GET", "/family").json()["shared_with"][0]["id"]
    assert who["fatima"]("DELETE", f"/family/shared/{guardian}").status_code == 204
    assert who["arjun"]("GET", f"/records/patients/{ids['fatima']}").status_code == 403
    assert who["arjun"]("GET", f"/tickets/{tid}").status_code == 404
    assert tid not in [t["id"] for t in who["arjun"]("GET", "/tickets").json()["tickets"]]


def test_second_parent_can_be_linked_to_a_child(who, kids):
    code = who["meera"]("POST", f"/family/code/{kids['Diya']}").json()["code"]
    assert who["arjun"]("POST", "/family/link", {"patient_id": kids["Diya"], "code": code, "relationship": "Daughter"}).status_code == 201
    assert who["arjun"]("GET", f"/records/patients/{kids['Diya']}").status_code == 200
    assert who["arjun"]("DELETE", f"/family/members/{kids['Diya']}").status_code == 204
    assert who["arjun"]("GET", f"/records/patients/{kids['Diya']}").status_code == 403


def test_guardian_raises_and_tracks_a_dependent_ticket(who, kids):
    tid = raise_ticket(who["meera"], patient_id=kids["Aarav"])
    t = who["meera"]("GET", f"/tickets/{tid}").json()
    assert t["patient_name"] == "Aarav Nair" and t["raised_by_name"] == "Meera Nair"
    assert t["created_at"] and t["updated_at"] and t["events"][0]["text"] == "Sent to support"
    assert "Hi Meera" in who["neil"]("GET", f"/tickets/{tid}").json()["draft"]["body"]
    who["neil"]("POST", f"/tickets/{tid}/reply", {"body": "The bill is on its way."})
    after = who["meera"]("GET", f"/tickets/{tid}").json()
    assert after["status"] == "Replied" and after["updated_at"] > t["updated_at"] and len(after["events"]) == 2
    only = who["meera"]("GET", f"/tickets?patient_id={kids['Aarav']}").json()["tickets"]
    assert tid in [x["id"] for x in only] and {x["patient_id"] for x in only} == {kids["Aarav"]}
    assert who["arjun"]("GET", f"/tickets?patient_id={kids['Aarav']}").json()["tickets"] == []
    r = who["arjun"]("POST", "/tickets", {"subject": "Copy of bill", "description": "For this child", "category": "Billing", "patient_id": kids["Aarav"]})
    assert r.status_code == 403


def test_guardian_views_are_logged(who, ids):
    who["meera"]("GET", f"/records/patients/{ids['lakshmi']}")
    rows = who["lakshmi"]("GET", f"/records/patients/{ids['lakshmi']}/access-log").json()
    assert any(r["user_name"] == "Meera Nair" and r["action"] == "viewed record" for r in rows)


def test_curo_answers_about_the_right_person(who, kids):
    m = who["meera"]
    m("DELETE", "/chat/session")
    a = chat(m, "Show Aarav's prescriptions")
    assert a["cards"][0]["person"] == "Aarav Nair" and "Saline" in a["cards"][0]["items"][0]["text"]
    assert chat(m, "and show his visits")["cards"][0]["person"] == "Aarav Nair"
    assert chat(m, "show my daughter's prescriptions")["cards"][0]["person"] == "Diya Nair"
    assert chat(m, "show my mother's visits")["cards"][0]["person"] == "Lakshmi Nair"
    a = chat(m, "show my prescriptions")
    assert a["cards"][0]["person"] == "Meera Nair"
    a = chat(m, "show my kids prescriptions")
    assert not a["cards"] and len(a["followups"]) == 2
    assert chat(m, a["followups"][0])["cards"][0]["person"] == "Aarav Nair"


def test_curo_refuses_people_who_are_not_linked(who):
    a = chat(who["arjun"], "show my mother's prescriptions")
    assert not a["cards"] and "Family Lobby" in a["content"]
    a = chat(who["arjun"], "Show Aarav's prescriptions")  # a stranger's child: Arjun only ever gets his own
    assert all(c["person"] == "Arjun Shetty" for c in a["cards"])
    assert chat(who["arjun"], "what are the visiting hours for my father?")["sources"]  # general questions still work


def test_curo_selected_member(who, kids):
    r = who["meera"]("POST", "/chat/message", {"message": "show prescriptions", "patient_id": kids["Diya"]}).json()["messages"][-1]
    assert r["cards"][0]["person"] == "Diya Nair"
    r = who["arjun"]("POST", "/chat/message", {"message": "show prescriptions", "patient_id": kids["Diya"]}).json()["messages"][-1]
    assert all(c["person"] == "Arjun Shetty" for c in r["cards"])


def test_curo_ticket_status_is_real(who, kids):
    tid = raise_ticket(who["meera"], patient_id=kids["Aarav"])
    a = chat(who["meera"], f"what is the status of {tid.lower()}?")
    assert a["cards"][0]["items"] == [{**a["cards"][0]["items"][0], "ticket_id": tid, "status": "Open"}]
    who["meera"]("PATCH", f"/tickets/{tid}", {"status": "Resolved"})
    assert chat(who["meera"], f"status of {tid}")["cards"][0]["items"][0]["status"] == "Resolved"
    assert not chat(who["arjun"], f"status of {tid}")["cards"]


def test_curo_sends_a_childs_question_to_the_childs_doctor(who, kids):
    a = chat(who["meera"], "Aarav has a fever and cough again, what should I do?")
    assert a["action"]["person"] == "Aarav Nair" and [d["name"] for d in a["action"]["doctors"]] == ["Dr. Kavya Menon"]
    tid = who["meera"]("POST", f"/chat/actions/{a['id']}", {"choice": "send"}).json()["messages"][-1]["action"]["ticket_id"]
    assert db.tickets.find_one({"_id": tid})["patient_id"] == kids["Aarav"]
    assert who["kavya"]("GET", f"/tickets/{tid}").status_code == 200


def test_family_names_never_reach_the_provider(hf, who):  # noqa: F811
    who["meera"]("DELETE", "/chat/session")
    hf.script += [tool("show_my_visits"), {"content": "The visits are on screen."}]
    a = chat(who["meera"], "Show the visits of Aarav Nair and not Lakshmi")
    assert a["mode"] in ("ai", "family")
    import json
    wire = json.dumps([s["body"] for s in hf.sent])
    assert "Aarav" not in wire and "Lakshmi" not in wire
