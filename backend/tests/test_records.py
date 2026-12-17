"""Problem statement A: Digital Health Records."""


def test_login_and_bad_password(api):
    assert api.post("/api/v1/auth/login", json={"email": "meera@cura.demo", "password": "wrong"}).status_code == 401
    assert api.get("/api/v1/records/me").status_code == 401
    assert api.get("/api/v1/records/me", headers={"Authorization": "Bearer forged.token.here"}).status_code == 401


def test_login_is_rate_limited(api):
    codes = [api.post("/api/v1/auth/login", json={"email": "x@cura.demo", "password": "bad"}).status_code for _ in range(10)]
    assert codes[0] == 401 and codes[-1] == 429


def test_register_gets_unique_patient_id(api, ids):
    r = api.post("/api/v1/auth/register", json={"name": "Test Person", "email": "t1@cura.demo", "password": "longenough1", "dob": "1990-01-01"})
    assert r.status_code == 201 and r.json()["user"]["patient_id"] not in ids.values()
    assert r.json()["user"]["role"] == "patient"
    again = api.post("/api/v1/auth/register", json={"name": "Test Person", "email": "T1@cura.demo", "password": "longenough1", "dob": "1990-01-01"})
    assert again.status_code == 409


def test_register_cannot_choose_role(api):
    r = api.post("/api/v1/auth/register", json={"name": "Sneaky", "email": "t2@cura.demo", "password": "longenough1", "dob": "1990-01-01", "role": "admin"})
    assert r.json()["user"]["role"] == "patient"


def test_patient_timeline_is_newest_first(who):
    visits = who["meera"]("GET", "/records/me").json()["visits"]
    dates = [v["date"] for v in visits]
    assert len(visits) >= 4 and dates == sorted(dates, reverse=True)
    assert visits[0]["notes"] and visits[0]["prescription"]


def test_patient_cannot_open_another_patient(who, ids):
    assert who["arjun"]("GET", f"/records/patients/{ids['meera']}").status_code == 403
    assert who["meera"]("GET", f"/records/patients/{ids['meera']}").status_code == 200


def test_only_treating_doctor_can_open(who, ids):
    assert who["kavya"]("GET", f"/records/patients/{ids['meera']}").status_code == 200
    denied = who["sana"]("GET", f"/records/patients/{ids['meera']}")
    unknown = who["sana"]("GET", "/records/patients/CURA-9999")
    assert denied.status_code == unknown.status_code == 403
    assert denied.json() == unknown.json()  # ids cannot be probed
    assert who["sana"]("POST", f"/records/patients/{ids['meera']}/visits", {"reason": "Try"}).status_code == 403


def test_support_and_admin_cannot_open_records(who, ids):
    for n in ("neil", "admin"):
        assert who[n]("GET", f"/records/patients/{ids['meera']}").status_code == 403
        assert who[n]("GET", "/records/patients").status_code == 403


def test_doctor_list_only_has_own_patients(who, ids):
    seen = {p["id"] for p in who["sana"]("GET", "/records/patients").json()}
    assert ids["arjun"] in seen and ids["meera"] not in seen  # Meera never visited Sana


def test_visit_code_flow(who, ids):
    doctor, pid = who["rohan"], ids["fatima"]
    assert doctor("GET", f"/records/patients/{pid}").status_code == 403
    code = who["fatima"]("POST", f"/records/patients/{ids['fatima']}/visit-code", {"consent": True}).json()["code"]
    wrong = "000000" if code != "000000" else "111111"
    assert doctor("POST", "/records/check-in", {"patient_id": pid, "code": wrong}).status_code == 403
    r = doctor("POST", "/records/check-in", {"patient_id": pid.lower(), "code": code, "reason": "Palpitations"})
    assert r.status_code == 201 and r.json()["status"] == "in_progress"
    assert doctor("POST", "/records/check-in", {"patient_id": pid, "code": code}).status_code == 403  # single use
    vid = r.json()["id"]
    assert doctor("GET", f"/records/patients/{pid}").status_code == 200
    # another doctor still has no access and cannot write
    assert who["kavya"]("PUT", f"/records/visits/{vid}", {"reason": "xx", "notes": "nope"}).status_code == 403
    assert doctor("PUT", f"/records/visits/{vid}", {"reason": "Palpitations", "notes": "   "}).status_code == 422
    done = doctor("PUT", f"/records/visits/{vid}", {"reason": "Palpitations", "notes": "ECG normal.", "prescription": "Cut down on coffee"})
    assert done.status_code == 200 and done.json()["status"] == "completed"
    assert doctor("PUT", f"/records/visits/{vid}", {"reason": "Change", "notes": "rewrite"}).status_code == 409  # signed
    assert doctor("POST", f"/records/visits/{vid}/addenda", {"text": "Echo booked."}).status_code == 201
    mine = who["fatima"]("GET", "/records/me").json()["visits"]
    assert mine[0]["prescription"] == "Cut down on coffee" and mine[0]["addenda"][0]["text"] == "Echo booked."


def test_visit_code_locks_after_five_wrong_tries(who, ids):
    code = who["arjun"]("POST", f"/records/patients/{ids['arjun']}/visit-code", {"consent": True}).json()["code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        who["kavya"]("POST", "/records/check-in", {"patient_id": ids["arjun"], "code": wrong})
    assert who["kavya"]("POST", "/records/check-in", {"patient_id": ids["arjun"], "code": code}).status_code == 403


def test_follow_up_visit(who, ids):
    r = who["sana"]("POST", f"/records/patients/{ids['arjun']}/visits", {"reason": "Eczema review"})
    assert r.status_code == 201
    assert who["sana"]("POST", f"/records/patients/{ids['arjun']}/visits", {"reason": "Again"}).status_code == 409


def test_patient_sees_who_opened_and_who_was_refused(who, ids):
    who["kavya"]("GET", f"/records/patients/{ids['meera']}")
    who["sana"]("GET", f"/records/patients/{ids['meera']}")
    rows = who["meera"]("GET", f"/records/patients/{ids['meera']}/access-log").json()
    assert any(r["user_name"] == "Dr. Kavya Menon" and r["allowed"] for r in rows)
    assert any(r["user_name"] == "Dr. Sana Iqbal" and not r["allowed"] for r in rows)


def test_admin_rules(who):
    assert who["neil"]("GET", "/admin/users").status_code == 403
    assert who["meera"]("GET", "/audit").status_code == 403
    assert who["admin"]("GET", "/audit?denied=true").json()
    users = who["admin"]("GET", "/admin/users").json()
    assert not any("password" in u for u in users)
    patient = next(u for u in users if u["email"] == "arjun@cura.demo")
    assert who["admin"]("PATCH", f"/admin/users/{patient['id']}", {"role": "support"}).status_code == 409


def test_deactivated_user_is_locked_out_at_once(api, who):
    body = {"name": "Temp Staff", "email": "temp@cura.demo", "password": "CuraDemo#26", "role": "support"}
    uid = who["admin"]("POST", "/admin/users", body).json()["id"]
    token = api.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert api.get("/api/v1/tickets", headers=h).status_code == 200
    who["admin"]("PATCH", f"/admin/users/{uid}", {"active": False})
    assert api.get("/api/v1/tickets", headers=h).status_code == 401
