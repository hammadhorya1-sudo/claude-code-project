import importlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

THU, FRI, SAT = "2026-12-24", "2026-12-25", "2026-12-26"


@pytest.fixture
def c(tmp_path, monkeypatch):
    from backend import auth, db, main, schedule
    monkeypatch.setattr(db, "HOME", tmp_path)
    monkeypatch.setattr(db, "DB", tmp_path / "data/clinic.db")
    monkeypatch.setattr(db, "BACKUPS", tmp_path / "backups")
    monkeypatch.setattr(schedule, "now", lambda: datetime(2026, 12, 24, 10, 0))
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 1)) as cl:
        assert cl.post("/api/setup", json={"pin": "1234"}).status_code == 200
        yield cl


def book(c, start=f"{THU}T13:00", name="سارة", phone="0599000001", minutes=40, **k):
    return c.post("/api/appointments", json=dict(name=name, phone=phone, service="تنظيف الأسنان", start=start, minutes=minutes, **k))


def test_prices_match_owner_list(c):
    s = {x["name"]: x["price"] for x in c.get("/api/clinic").json()["services"]}
    assert s == {"علاج العصب": 300, "الحشوة التجميلية": 150, "تركيب الزيركون": 1000, "تركيب البورسلان": 500, "تنظيف الأسنان": 100}


def test_everything_needs_pin(c):
    c.cookies.clear()
    from backend.main import api
    n = 0
    for r in api.routes:
        for m in r.methods:
            n += 1
            assert c.request(m, r.path.replace("{id}", "1"), json={}).status_code == 401, r.path
    assert n > 25


def test_pin_lockout_and_setup_once(c):
    assert c.post("/api/setup", json={"pin": "9999"}).status_code == 409
    c.cookies.clear()
    assert [c.post("/api/login", json={"pin": "0000"}).status_code for _ in range(6)] == [401] * 5 + [429]
    assert c.post("/api/login", json={"pin": "1234"}).status_code == 429


def test_change_pin_ends_other_sessions(c):
    old = c.cookies["zidan_session"]
    assert c.post("/api/pin", json={"old": "0000", "pin": "5678"}).status_code == 401
    assert c.post("/api/pin", json={"old": "1234", "pin": "٥٦٧٨"}).status_code == 200
    assert c.get("/api/tasks").status_code == 200
    c.cookies.clear()
    c.cookies.set("zidan_session", old)
    assert c.get("/api/tasks").status_code == 401
    assert c.post("/api/login", json={"pin": "5678"}).status_code == 200


def test_foreign_host_refused(c):
    assert c.get("/api/state", headers={"host": "evil.example"}).status_code == 400


def test_overlap_rules(c):
    assert book(c).status_code == 201
    for t in ("13:00", "13:20", "13:39"):
        assert book(c, f"{THU}T{t}", "أحمد", "0599000002").status_code == 409, t
    assert book(c, f"{THU}T13:40", "أحمد", "0599000002").status_code == 201


def test_hours_friday_past(c):
    assert book(c, f"{THU}T12:59").status_code == 422
    assert book(c, f"{THU}T19:20").status_code == 201
    assert book(c, f"{SAT}T19:21").status_code == 422
    assert book(c, f"{SAT}T19:30", minutes=30).status_code == 201
    r = book(c, f"{FRI}T14:00")
    assert r.status_code == 422 and "الجمعة" in r.json()["detail"]
    assert book(c, "2026-12-23T14:00").status_code == 422


def test_concurrent_booking_one_wins(c):
    with ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda i: book(c, name=f"م{i}", phone=f"059900010{i}").status_code, range(8)))
    assert sorted(codes) == [201] + [409] * 7


def test_cancel_frees_and_revive_checks(c):
    a = book(c).json()["id"]
    c.patch(f"/api/appointments/{a}", json={"status": "cancelled"})
    assert book(c, name="أحمد", phone="0599000002").status_code == 201
    assert c.patch(f"/api/appointments/{a}", json={"status": "confirmed"}).status_code == 409
    r = c.patch(f"/api/appointments/{a}", json={"status": "confirmed", "start": f"{THU}T15:00"})
    assert r.status_code == 200 and r.json()["status"] == "confirmed"


def test_move_marks_changed_and_ignores_self(c):
    a = book(c).json()["id"]
    r = c.patch(f"/api/appointments/{a}", json={"start": f"{THU}T13:10"}).json()
    assert (r["status"], r["start"], r["end"]) == ("changed", f"{THU}T13:10", f"{THU}T13:50")
    r = c.patch(f"/api/appointments/{a}", json={"notes": "x"}).json()
    assert r["minutes"] == 40 and r["start"] == f"{THU}T13:10"


def test_slots(c):
    get = lambda d, m=40: c.get("/api/slots", params={"day": d, "minutes": m}).json()
    assert get(FRI) == {"closed": True, "slots": []}
    s = get(THU)["slots"]
    assert s[0] == "13:00" and s[-1] == "19:00" and len(s) == 10
    book(c, f"{THU}T14:00")
    s = get(THU)["slots"]
    assert s[:3] == ["13:00", "14:40", "15:20"]
    assert all(book(c, f"{THU}T{t}", "ب", "0599000009").status_code == 201 for t in s)


def test_two_chairs(c):
    cl = c.get("/api/clinic").json()
    assert c.put("/api/clinic", json={**cl, "chairs": 2}).status_code == 200
    assert [book(c, name=n, phone="0599000003").status_code for n in "ابج"] == [201, 201, 409]


def test_unknown_service_and_bad_phone(c):
    base = dict(name="س", phone="0599000001", start=f"{THU}T13:00", minutes=40)
    assert c.post("/api/appointments", json={**base, "service": "تقويم"}).status_code == 422
    r = book(c, phone="12")
    assert r.status_code == 422 and "رقم الهاتف" in r.json()["detail"]


def test_patients_search_history_delete(c):
    a = book(c, phone="٠٥٩٩-000-001").json()
    book(c, f"{THU}T15:00")
    book(c, f"{THU}T16:00", name="أخوها")
    ps = c.get("/api/patients", params={"q": "0599000001"}).json()
    assert len(ps) == 2 and c.get("/api/patients", params={"q": "%"}).json() == []
    p = c.get(f"/api/patients/{a['patient_id']}").json()
    assert len(p["appointments"]) == 2
    assert c.post(f"/api/patients/{p['id']}/log", json={"text": "اتصال"}).json()["log"][0]["text"] == "اتصال"
    assert c.delete(f"/api/patients/{p['id']}").status_code == 200
    assert len(c.get("/api/appointments").json()) == 1


def test_dashboard_reminder(c, monkeypatch):
    from backend import schedule
    a = book(c).json()["id"]
    book(c, f"{SAT}T13:00")
    d = c.get("/api/dashboard").json()
    assert (d["today"], d["week"], d["remind"]) == (1, 1, [])
    monkeypatch.setattr(schedule, "now", lambda: datetime(2026, 12, 24, 12, 35))
    assert [x["id"] for x in c.get("/api/dashboard").json()["remind"]] == [a]


def test_tasks_notes(c):
    t = c.post("/api/tasks", json={"title": "متابعة", "due": THU}).json()[0]
    assert c.get("/api/dashboard").json()["tasks"] == 1
    assert c.patch(f"/api/tasks/{t['id']}", json={"done": True}).json()[0]["done"] == 1
    n = c.post("/api/notes", json={"body": "ملاحظة"}).json()[0]
    assert c.put(f"/api/notes/{n['id']}", json={"body": "جديد"}).json()[0]["body"] == "جديد"
    assert c.delete("/api/notes/99").status_code == 404


def test_data_survives_restart_and_backup(c):
    from backend import db
    book(c)
    f = c.post("/api/backup").json()["file"]
    assert sqlite3.connect(db.BACKUPS / f).execute("SELECT count(*) FROM appointments").fetchone()[0] == 1
    db.init()
    assert len(c.get("/api/appointments").json()) == 1 and len(c.get("/api/clinic").json()["services"]) == 5
