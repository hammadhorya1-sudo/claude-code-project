import io
import json

from tests.test_app import SAT, THU, book


def say(c, text, chat=None):
    r = c.post("/api/chat", json={"text": text, "chat": chat})
    assert r.status_code == 200, r.text
    return r.json()


last = lambda chat: chat["messages"][-1]


def test_no_key_and_key_storage(c, tmp_path):
    assert c.post("/api/chat", json={"text": "مرحبا"}).status_code == 409
    assert c.get("/api/chats").json() == []
    assert c.get("/api/ai").json() == {"ready": False, "model": "gemini-3.8-flash"}


def test_key_checked_never_returned_or_backed_up(c, g, tmp_path):
    assert c.put("/api/ai", json={"key": "bad"}).status_code == 502
    assert c.put("/api/ai", json={"model": "gemini-0"}).status_code == 422
    assert "good-key" not in c.get("/api/ai").text
    f = tmp_path / "backups" / c.post("/api/backup").json()["file"]
    assert b"good-key" not in f.read_bytes() and b"good-key" not in (tmp_path / "logs/app.log").read_bytes()
    assert c.put("/api/ai", json={"key": ""}).json()["ready"] is False


def test_urgent_never_reaches_model(c, g):
    for t in ("عندي ألم شديد بالضرس", "مريض وجهه متورّم ومعه سخونة", "في نزيف بعد الخلع", "وجع قوي من مبارح", "مش قادر أبلع"):
        m = last(say(c, t))
        assert m["face"] == "worried" and "0598365833" in m["text"] and "طوارئ" in m["text"], t
    assert g.chat == []
    say(c, "اكتب منشور توعوي عن نزيف اللثة")
    assert len(g.chat) == 1


def test_urgent_works_without_key(c):
    assert "الدكتور" in last(say(c, "نزيف ما بوقف"))["text"]


def test_price_guard(c, g):
    ok = ["علاج العصب بـ 300 شيكل", "ثلاث أسنان زيركون بـ 3,000 شيكل", "٣٠٠ شيكل"]
    for q, r in zip(["قديش علاج العصب؟", "قديش 3 زيركون؟", "سعر العصب؟"], ok):
        g.replies = [r]
        assert last(say(c, q))["text"] == r
    for q, r in [("قديش التقويم؟", "التقويم بـ 2500 شيكل"), ("قديش التقويم؟", "حوالي 500 شيكل"), ("سعر العصب؟", "بعد الخصم 250 ₪")]:
        g.replies = [r]
        m = last(say(c, q))
        assert "تأكيد من العيادة" in m["text"] and m["face"] == "apologizing", r


def test_price_from_uploaded_list_allowed(c, g):
    c.post("/api/kb", json={"name": "أسعار إضافية", "text": "خلع الضرس: 120 شيكل"})
    g.replies = ["خلع الضرس بـ 120 شيكل\nSOURCES: 1"]
    m = last(say(c, "قديش خلع الضرس؟"))
    assert m["text"] == "خلع الضرس بـ 120 شيكل" and m["sources"] == ["أسعار إضافية"] and m["face"] == "explaining"


def test_patient_data_never_leaves(c, g):
    book(c, name="ليلى خليل", phone="0599123456")
    c.post("/api/kb", json={"name": "ملاحظة", "text": "ليلى خليل بتفضّل المسا، رقمها 0599123456"})
    g.replies = [[("list_appointments", {"start": THU, "end": THU})], "موعد PATIENT_1 الساعة 1:00"]
    chat = say(c, "شو موعد ليلى خليل اليوم؟ رقمها 0599-123-456")
    assert last(chat)["text"] == "موعد ليلى خليل الساعة 1:00"
    g.replies = ["تمام"]
    say(c, "ذكّرني بمواعيد ليلى", chat["id"])
    g.replies = [[("propose_appointment", {"service": "تنظيف الأسنان", "day": SAT, "time": "16:00", "patient": "PATIENT_1", "phone": "PHONE_1"})], "تفضل"]
    m = last(say(c, "احجز لسامر عودة بكرة الساعة 4 رقمه 0568 777 888"))
    assert any("requests" in b for b in g.sent)
    sent = json.dumps(g.sent, ensure_ascii=False)
    for secret in ("ليلى", "خليل", "0599123456", "0599-123", "سامر", "عودة", "0568"):
        assert secret not in sent, secret
    assert "0598365833" in sent and "بكرة" in sent


def test_masking_keeps_ordinary_words(c):
    from backend.privacy import Mask
    for t in ("احجز موعد لبكرة", "موعد لتنظيف الأسنان", "المريض بدو يأجل الموعد", "احجز للأحد الساعة 5", "من 2026-12-24 الى 2026-12-30"):
        assert Mask().hide(t) == t
    assert "هبة" not in Mask().hide("احجزلي موعد للمريضة هبة عيسى يوم السبت") and "رامي" not in Mask().hide("موعد باسم رامي زيد")


def test_booking_needs_confirmation(c, g):
    g.replies = [[("free_slots", {"day": SAT}), ("propose_appointment", {"service": "تنظيف", "day": SAT, "time": "4:00", "patient": "PATIENT_1"})], "جهزت البطاقة"]
    chat = say(c, "احجز لسامر يوم السبت الساعة 4 تنظيف")
    a = last(chat)["actions"][0]
    assert a["data"] == {"name": "سامر", "phone": "", "service": "تنظيف الأسنان", "start": f"{SAT}T16:00", "minutes": 40}
    assert c.get("/api/appointments").json() == []
    # رد النموذج أُعيد كما هو مع التوقيع ومعرّفات الأدوات
    turn = g.chat[-1]["contents"]
    assert turn[-2]["parts"][0]["thoughtSignature"] == "SIG" and [p["functionResponse"]["id"] for p in turn[-1]["parts"]] == ["c0", "c1"]
    url = f"/api/actions/{a['id']}/confirm"
    assert c.post(url, json={"name": "سامر", "phone": ""}).status_code == 422
    r = c.post(url, json={"name": "سامر عودة", "phone": "0568777888"})
    assert last(r.json())["actions"][0]["state"] == "done"
    assert c.post(url, json={"name": "سامر عودة", "phone": "0568777888"}).status_code == 409
    ap = c.get("/api/appointments").json()
    assert len(ap) == 1 and ap[0]["status"] == "confirmed"


def test_unavailable_times_not_proposed(c, g):
    book(c, f"{SAT}T16:00")
    for day, t in ((SAT, "16:10"), ("2026-12-25", "15:00"), (SAT, "21:00"), ("bad", "x")):
        g.replies = [[("propose_appointment", {"service": "علاج العصب", "day": day, "time": t})], "مش متاح"]
        assert last(say(c, "احجز"))["actions"] == []
        assert "error" in g.chat[-1]["contents"][-1]["parts"][0]["functionResponse"]["response"]


def test_slot_taken_before_confirm(c, g):
    g.replies = [[("propose_appointment", {"service": "علاج العصب", "day": SAT, "time": "16:00"})], "تفضل"]
    a = last(say(c, "احجز عصب"))["actions"][0]
    book(c, f"{SAT}T16:00")
    url = f"/api/actions/{a['id']}"
    assert c.post(url + "/confirm", json={"name": "س ص", "phone": "0599000009"}).status_code == 409
    assert last(c.post(url + "/dismiss").json())["actions"][0]["state"] == "dismissed"


def test_cancel_by_chat(c, g):
    id = book(c).json()["id"]
    g.replies = [[("propose_change", {"appointment_id": id, "status": "cancelled"})], "أكد الإلغاء"]
    a = last(say(c, "ألغي موعد سارة"))["actions"][0]
    assert c.get("/api/appointments").json()[0]["status"] == "new"
    c.post(f"/api/actions/{a['id']}/confirm", json={})
    assert c.get("/api/appointments").json()[0]["status"] == "cancelled"


def test_task_note_memory(c, g):
    g.replies = [[("add_task", {"title": "تجهيز إعلان", "due": SAT}), ("add_note", {"body": "طلب مواد"})], "تم"]
    assert last(say(c, "ضيف مهمة تجهيز إعلان وملاحظة طلب مواد"))["face"] == "happy"
    assert c.get("/api/tasks").json()[0]["due"] == SAT and c.get("/api/notes").json()[0]["body"] == "طلب مواد"
    g.replies = [[("search_chats", {"query": "إعلان"})], "حكينا عنه"]
    chat = say(c, "شو حكينا قبل؟")
    assert "تجهيز إعلان" in json.dumps(g.chat[-1], ensure_ascii=False)
    g.replies = ["ثاني"]
    chat = say(c, "وبعدين؟", chat["id"])
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"] * 2 and len(g.chat[-1]["contents"]) == 3
    assert len(c.get("/api/chats").json()) == 2
    assert c.delete(f"/api/chats/{chat['id']}").status_code == 200


def test_model_errors_leave_no_trace(c, g):
    for code, want in ((429, 429), (503, 502), (404, 502), (403, 502)):
        g.status = code
        assert c.post("/api/chat", json={"text": "مرحبا"}).status_code == want
    assert c.get("/api/chats").json() == []


def test_endless_tool_loop_stops(c, g):
    g.replies = [[("free_slots", {"day": SAT})]] * 5 + ["خلصت"]
    assert last(say(c, "متى متاح؟"))["text"] == "خلصت" and "tools" not in g.chat[-1]


def up(c, name, data):
    return c.post("/api/kb/file", params={"name": name}, content=data)


def test_files(c, g):
    import docx
    import openpyxl
    d = docx.Document()
    d.add_paragraph("تعليمات بعد التنظيف: تجنب القهوة")
    t = d.add_table(2, 2)
    for i, v in enumerate(["الخدمة", "المدة", "تلميع", "20 دقيقة"]):
        t.cell(i // 2, i % 2).text = v
    b = io.BytesIO(); d.save(b)
    w = openpyxl.Workbook()
    for r in (["الخدمة", "السعر"], ["تبييض", 700], ["خلع", 120]):
        w.active.append(r)
    x = io.BytesIO(); w.save(x)
    assert up(c, "تعليمات.docx", b.getvalue()).status_code == 200
    assert up(c, "أسعار.xlsx", x.getvalue()).status_code == 200
    assert up(c, "قديم.txt", "سياسة الإلغاء قبل يوم".encode("cp1256")).status_code == 200
    g.replies = ["عنوان على الصورة"]
    id = up(c, "شعار.png", b"\x89PNG").json()["id"]
    assert c.get(f"/api/kb/{id}/image").headers["content-type"] == "image/png"
    texts = {d["name"]: c.get(f"/api/kb/{d['id']}").json()["text"] for d in c.get("/api/kb").json()["docs"]}
    assert "الخدمة: تلميع، المدة: 20 دقيقة" in texts["تعليمات.docx"] and "الخدمة: تبييض، السعر: 700" in texts["أسعار.xlsx"]
    assert "سياسة الإلغاء" in texts["قديم.txt"] and texts["شعار.png"] == "عنوان على الصورة"
    assert up(c, "x.exe", b"MZ").status_code == 415 and up(c, "x.pdf", b"junk").status_code == 422
    assert up(c, "x.txt", b"a" * 15_000_001).status_code == 413
    assert all(d["ready"] == d["parts"] for d in c.get("/api/kb").json()["docs"])


def test_search_arabic_forms_edit_delete(c):
    from backend import kb
    for n, t in (("سياسة", "إلغاءُ الموعد قبل ٢٤ ساعة"), ("مواقف", "يوجد موقف سيارات خلف العيادة"), ("أطفال", "نستقبل الأطفال من عمر ٣ سنوات")):
        id = c.post("/api/kb", json={"name": n, "text": t}).json()["id"]
    top = lambda q: (kb.search(q) or [{"name": None}])[0]["name"]
    assert top("كيف الغاء موعد") == "سياسة" and top("للسيارات") == "مواقف" and top("اطفال") == "أطفال"
    assert kb.search("تقسيط") == []
    c.put(f"/api/kb/{id}", json={"name": "أطفال", "text": "الدفع بالتقسيط متاح"})
    assert top("تقسيط") == "أطفال" and top("اطفال عمر") == "أطفال"
    c.delete(f"/api/kb/{id}")
    assert kb.search("تقسيط") == []


def test_links_public_only(c, g, monkeypatch):
    from backend import ai, kb
    import httpx
    ip = {"ok.example": "93.184.216.34", "lan.example": "192.168.1.1"}
    monkeypatch.setattr(kb.socket, "getaddrinfo", lambda h, p: [(0, 0, 0, "", (ip.get(h, h), p))])
    monkeypatch.setattr(kb, "index_later", lambda: None)
    pages = {"/": httpx.Response(200, html="<script>x()</script><h1>عيادتنا</h1><p>أهلًا</p>"), "/r": httpx.Response(302, headers={"location": "https://lan.example/"})}
    monkeypatch.setattr(ai, "transport", httpx.MockTransport(lambda r: pages[r.url.path]))
    post = lambda u: c.post("/api/kb/link", json={"url": u})
    r = post("https://ok.example/")
    assert "عيادتنا" in (t := c.get(f"/api/kb/{r.json()['id']}").json()["text"]) and "x()" not in t
    for u in ("https://lan.example/", "https://127.0.0.1/", "http://ok.example/", "https://ok.example/r", "file:///etc/passwd"):
        assert post(u).status_code == 422, u
