"""New requirement: consent before the first read, and an accountable log of every read."""


def check_in(who, pid, doctor="sana"):
    code = who["lakshmi"]("POST", f"/records/patients/{pid}/visit-code", {"consent": True}).json()["code"]
    return who[doctor]("POST", "/records/check-in", {"patient_id": pid, "code": code, "reason": "Skin check"})


def test_consent_is_needed_before_the_first_read(who, ids):
    pid = ids["lakshmi"]
    assert who["sana"]("GET", f"/records/patients/{pid}").status_code == 403
    assert who["lakshmi"]("POST", f"/records/patients/{pid}/visit-code", {"consent": False}).status_code == 422
    assert who["lakshmi"]("POST", f"/records/patients/{pid}/visit-code").status_code == 422
    visit = check_in(who, pid).json()
    assert who["sana"]("GET", f"/records/patients/{pid}").status_code == 200
    proof = who["lakshmi"]("GET", f"/records/patients/{pid}/consents").json()[0]
    assert proof["doctor_name"] == "Dr. Sana Iqbal" and proof["given_by_name"] == "Lakshmi Nair"
    assert proof["status"] == "active" and "I agree" in proof["text"] and proof["given_at"]

    # Withdrawing works on the very next request, on every route that reads the record
    doctor_id = visit["doctor_id"]
    assert who["arjun"]("DELETE", f"/records/patients/{pid}/consents/{doctor_id}").status_code == 403
    assert who["sana"]("DELETE", f"/records/patients/{pid}/consents/{doctor_id}").status_code == 403
    assert who["lakshmi"]("DELETE", f"/records/patients/{pid}/consents/{doctor_id}").status_code == 204
    assert who["sana"]("GET", f"/records/patients/{pid}").status_code == 403
    assert who["sana"]("POST", f"/records/patients/{pid}/visits", {"reason": "Again"}).status_code == 403
    row = next(p for p in who["sana"]("GET", "/records/patients").json() if p["id"] == pid)
    assert row["consent"] is False
    assert doctor_id not in [d["id"] for d in who["lakshmi"]("GET", "/records/me").json()["doctors"]]
    # The doctor can still finish the note for the visit that happened
    assert who["sana"]("PUT", f"/records/visits/{visit['id']}", {"reason": "Skin check", "notes": "Dry skin."}).status_code == 200

    # A new code gives access again, and the old proof is kept
    assert check_in(who, pid).status_code == 201
    assert [c["status"] for c in who["lakshmi"]("GET", f"/records/patients/{pid}/consents").json()][:2] == ["active", "withdrawn"]


def test_guardian_consents_for_a_child(who):
    kid = next(m for m in who["meera"]("GET", "/family").json()["members"] if m["name"].startswith("Diya"))["id"]
    code = who["meera"]("POST", f"/records/patients/{kid}/visit-code", {"consent": True}).json()["code"]
    assert who["sana"]("POST", "/records/check-in", {"patient_id": kid, "code": code}).status_code == 201
    assert who["meera"]("GET", f"/records/patients/{kid}/consents").json()[0]["given_by_name"] == "Meera Nair"


def test_every_read_is_logged_with_its_sign_in(who, ids):
    def views():
        rows = who["meera"]("GET", f"/records/patients/{ids['meera']}/access-log").json()
        return [r for r in rows if r["user_name"] == "Dr. Kavya Menon" and r["action"] == "viewed record"]
    before = len(views())
    for _ in range(3):
        who["kavya"]("GET", f"/records/patients/{ids['meera']}")
    after = views()
    assert len(after) == before + 3 and after[0]["session"].startswith("S-")
    log = who["admin"]("GET", "/audit?limit=300").json()
    login = next(r for r in log if r["session"] == after[0]["session"] and r["action"] == "signed in")
    assert login["user_name"] == "Dr. Kavya Menon" and login["ip"]


def test_failed_sign_ins_and_sign_outs_are_logged(api, who):
    api.post("/api/v1/auth/login", json={"email": "rohan@cura.demo", "password": "wrong"})
    assert who["tara"]("POST", "/auth/logout").status_code == 204
    actions = {(r["user_name"], r["action"]) for r in who["admin"]("GET", "/audit?limit=300").json()}
    assert {("Dr. Rohan Das", "failed sign-in"), ("Tara Joshi", "signed out")} <= actions


def test_the_log_cannot_be_edited(api):
    paths = {p: list(m) for p, m in api.get("/openapi.json").json()["paths"].items() if "audit" in p or "access-log" in p}
    assert paths and all(m == ["get"] for m in paths.values())


def test_no_record_is_shown_if_it_cannot_be_logged(who, ids, monkeypatch):
    from pymongo.errors import PyMongoError

    from plugins.records import routes

    def broken(*a, **k):
        raise PyMongoError("log unavailable")
    monkeypatch.setattr(routes, "log", broken)
    r = who["kavya"]("GET", f"/records/patients/{ids['meera']}")
    assert r.status_code == 503 and "visits" not in r.text
