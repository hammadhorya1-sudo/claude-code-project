"""واجهة برمجة التطبيق."""
import logging
import re
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from logging.handlers import RotatingFileHandler
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, db, schedule

log = logging.getLogger("zidan")
ARABIC = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


@asynccontextmanager
async def life(app):
    (db.HOME / "logs").mkdir(parents=True, exist_ok=True)
    h = RotatingFileHandler(db.HOME / "logs" / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    db.init()
    db.daily_backup()
    log.info("started")
    yield
    log.removeHandler(h)
    h.close()


app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
# يمنع مواقع الإنترنت من الوصول للتطبيق عبر اسم نطاق مزيف
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
open_api = APIRouter(prefix="/api")
api = APIRouter(prefix="/api", dependencies=[Depends(auth.require)])


@app.middleware("http")
async def headers(request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    if request.url.path.startswith("/api"):
        r.headers["Cache-Control"] = "no-store"
    return r


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    fields = {"name": "الاسم", "phone": "رقم الهاتف", "pin": "الرمز", "start": "التاريخ والوقت", "service": "الخدمة",
              "price": "السعر", "title": "المهمة", "body": "الملاحظة", "minutes": "مدة الموعد", "due": "التاريخ",
              "text": "النص", "key": "المفتاح", "model": "اسم النموذج", "url": "الرابط"}
    bad = [fields.get(str(e["loc"][-1]), str(e["loc"][-1])) for e in exc.errors()]
    return JSONResponse({"detail": "تأكد من: " + "، ".join(dict.fromkeys(bad))}, 422)


@app.exception_handler(Exception)
async def crash(request, exc):
    # نوع الخطأ ومكانه فقط، دون بيانات المرضى
    tb = exc.__traceback__
    while tb and tb.tb_next:
        tb = tb.tb_next
    log.error("%s %s: %s at %s:%s", request.method, request.url.path, type(exc).__name__,
              tb and tb.tb_frame.f_code.co_filename, tb and tb.tb_lineno)
    return JSONResponse({"detail": "صار خطأ غير متوقع. التفاصيل في ملف logs/app.log"}, 500)


def clean_phone(v):
    v = re.sub(r"[\s\-().]", "", v.translate(ARABIC))
    if not re.fullmatch(r"\+?\d{7,15}", v):
        raise ValueError("phone")
    return v


def clean_text(v):
    v = v.strip()
    if not v:
        raise ValueError("empty")
    return v


def clean_pin(v):
    v = v.translate(ARABIC)
    if not re.fullmatch(r"\d{4,8}", v):
        raise ValueError("pin")
    return v


Text = Annotated[str, Field(max_length=200), AfterValidator(clean_text)]
Long = Annotated[str, Field(max_length=4000)]
Phone = Annotated[str, AfterValidator(clean_phone)]
Pin = Annotated[str, AfterValidator(clean_pin)]
Time = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Minutes = Annotated[int, Field(ge=10, le=240)]
Status = Literal["new", "confirmed", "attended", "no_show", "cancelled", "changed"]
stamp = lambda: schedule.now().strftime(schedule.FMT)


def found(row):
    if not row:
        raise HTTPException(404, "العنصر غير موجود.")
    return row


def update(con, table, id, values):
    """أسماء الأعمدة تأتي من نماذج Pydantic فقط، لا من المستخدم."""
    if values:
        cols = ",".join(f'"{k}"=?' for k in values)
        if not con.execute(f"UPDATE {table} SET {cols} WHERE id=?", (*values.values(), id)).rowcount:
            raise HTTPException(404, "العنصر غير موجود.")


def delete(table, id):
    with db.tx() as con:
        if not con.execute(f"DELETE FROM {table} WHERE id=?", (id,)).rowcount:
            raise HTTPException(404, "العنصر غير موجود.")
    return {"ok": True}


def like(q):
    return "%" + re.sub(r"([\\%_])", r"\\\1", q.strip().translate(ARABIC)) + "%"


# ---------- الدخول ----------
class PinIn(BaseModel):
    pin: Pin


class PinChange(BaseModel):
    old: str
    pin: Pin


@open_api.get("/state")
def state(request: Request):
    return {"configured": auth.configured(), "authed": auth.is_authed(request)}


@open_api.post("/setup")
def setup(d: PinIn, request: Request, response: Response):
    if request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "أول إعداد يتم من كمبيوتر العيادة فقط.")
    with db.tx() as con:
        if con.execute("SELECT 1 FROM settings WHERE key='pin'").fetchone():
            raise HTTPException(409, "الرمز معيّن مسبقًا.")
        auth.set_pin(con, d.pin)
    auth.open_session(response)
    return {"ok": True}


@open_api.post("/login")
def login(d: PinIn, response: Response):
    auth.check_pin(d.pin)
    auth.open_session(response)
    return {"ok": True}


@api.post("/logout")
def logout(request: Request, response: Response):
    auth.close_session(request)
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@api.post("/pin")
def change_pin(d: PinChange, response: Response):
    auth.check_pin(d.old.translate(ARABIC))
    with db.tx() as con:
        auth.set_pin(con, d.pin)
    auth.open_session(response)
    return {"ok": True}


# ---------- العيادة والخدمات ----------
class Hours(BaseModel):
    open: Time
    close: Time


class ClinicIn(BaseModel):
    name: Text
    address: Text
    phone: Phone
    instagram: Annotated[str, Field(max_length=300, pattern=r"^(https://.*)?$")]
    hours: Hours
    closed_days: list[Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]]
    chairs: Annotated[int, Field(ge=1, le=20)]
    default_minutes: Minutes
    remind_minutes: Annotated[int, Field(ge=0, le=1440)] = 30


class ServiceIn(BaseModel):
    name: Text
    price: Annotated[float, Field(gt=0, le=1_000_000)]
    unit: Annotated[str, Field(max_length=60)] = ""


@api.get("/clinic")
def clinic():
    c = db.get("clinic")
    m = c.pop("appointment_minutes")
    return {"remind_minutes": 30, **c, "default_minutes": m["default"], "today": str(schedule.now().date()),
            "services": db.rows("SELECT * FROM services ORDER BY id")}


@api.put("/clinic")
def save_clinic(d: ClinicIn):
    if d.hours.open >= d.hours.close:
        raise HTTPException(422, "ساعة الإغلاق يجب أن تكون بعد ساعة الفتح.")
    c, new = db.get("clinic"), d.model_dump()
    c["appointment_minutes"]["default"] = new.pop("default_minutes")
    with db.tx() as con:
        db.put(con, "clinic", {**c, **new})
    return clinic()


def unique_service(run):
    try:
        with db.tx() as con:
            run(con)
    except db.sqlite3.IntegrityError:
        raise HTTPException(409, "هذه الخدمة موجودة.")
    return clinic()["services"]


@api.post("/services")
def add_service(d: ServiceIn):
    return unique_service(lambda c: c.execute("INSERT INTO services(name,price,unit) VALUES(?,?,?)", (d.name, d.price, d.unit)))


@api.put("/services/{id}")
def edit_service(id: int, d: ServiceIn):
    return unique_service(lambda c: update(c, "services", id, d.model_dump()))


@api.delete("/services/{id}")
def del_service(id: int):
    return delete("services", id)


# ---------- المواعيد ----------
APPT = """SELECT a.*, p.name, p.phone,
 CAST(round((julianday(a."end")-julianday(a.start))*1440) AS INTEGER) AS minutes
 FROM appointments a JOIN patients p ON p.id=a.patient_id """


class ApptIn(BaseModel):
    name: Text
    phone: Phone
    service: Text
    start: datetime
    minutes: Minutes
    notes: Long = ""
    status: Literal["new", "confirmed"] = "new"


class ApptEdit(BaseModel):
    service: Text | None = None
    start: datetime | None = None
    minutes: Minutes | None = None
    notes: Long | None = None
    status: Status | None = None


def local(d: datetime):
    return d.replace(tzinfo=None, second=0, microsecond=0)


def known_service(name, con):
    if not con.execute("SELECT 1 FROM services WHERE name=?", (name,)).fetchone():
        raise HTTPException(422, "الخدمة غير موجودة في القائمة. أضفها من الإعدادات أولًا.")


@api.get("/slots")
def get_slots(day: date, minutes: Minutes, exclude: int | None = None):
    closed = schedule.hours(day, db.get("clinic")) is None
    return {"closed": closed, "slots": schedule.slots(day, minutes, exclude)}


@api.get("/appointments")
def list_appts(start: date | None = None, end: date | None = None, q: str = ""):
    """المدى يشمل اليومين الأول والأخير."""
    where, args = ["1"], []
    if start:
        where.append("a.start>=?"); args.append(f"{start}T00:00")
    if end:
        where.append("a.start<?"); args.append(f"{end + timedelta(days=1)}T00:00")
    if q.strip():
        where.append("(p.name LIKE ? ESCAPE '\\' OR p.phone LIKE ? ESCAPE '\\' OR a.service LIKE ? ESCAPE '\\')")
        args += [like(q)] * 3
    order = "DESC" if q.strip() else ""
    return db.rows(APPT + "WHERE " + " AND ".join(where) + f" ORDER BY a.start {order} LIMIT 1000", args)


@api.post("/appointments", status_code=201)
def add_appt(d: ApptIn):
    start = local(d.start)
    with db.tx() as con:
        known_service(d.service, con)
        end = schedule.check(start, d.minutes)
        # رقم العائلة قد يتكرر، فالمطابقة بالاسم والرقم معًا
        p = con.execute("SELECT id FROM patients WHERE phone=? AND name=?", (d.phone, d.name)).fetchone()
        pid = p["id"] if p else con.execute("INSERT INTO patients(name,phone,created) VALUES(?,?,?)",
                                            (d.name, d.phone, stamp())).lastrowid
        id = con.execute('INSERT INTO appointments(patient_id,service,start,"end",status,notes,created) VALUES(?,?,?,?,?,?,?)',
                         (pid, d.service, start.strftime(schedule.FMT), end.strftime(schedule.FMT), d.status, d.notes, stamp())).lastrowid
    return db.one(APPT + "WHERE a.id=?", (id,))


@api.patch("/appointments/{id}")
def edit_appt(id: int, d: ApptEdit):
    with db.tx() as con:
        a = found(con.execute(APPT + "WHERE a.id=?", (id,)).fetchone())
        new = d.model_dump(exclude_none=True, exclude={"start", "minutes"})
        if d.service and d.service != a["service"]:
            known_service(d.service, con)
        start = local(d.start) if d.start else datetime.fromisoformat(a["start"])
        minutes = d.minutes or a["minutes"]
        moved = start.strftime(schedule.FMT) != a["start"]
        status = d.status or a["status"]
        revived = a["status"] in schedule.FREE and status not in schedule.FREE
        if moved or minutes != a["minutes"]:
            end = schedule.check(start, minutes, exclude=id)
            new |= {"start": start.strftime(schedule.FMT), "end": end.strftime(schedule.FMT)}
            if moved and not d.status:
                new["status"] = "changed"
        elif revived and schedule.clashes(start, start + timedelta(minutes=minutes),
                                          schedule.busy(start.date(), id), db.get("clinic")["chairs"]):
            raise HTTPException(409, "الوقت انحجز لمريض آخر. اختر وقتًا جديدًا للموعد.")
        update(con, "appointments", id, new)
    return db.one(APPT + "WHERE a.id=?", (id,))


# ---------- المرضى ----------
class PatientEdit(BaseModel):
    name: Text
    phone: Phone
    notes: Long = ""


class LogIn(BaseModel):
    text: Text


@api.get("/patients")
def list_patients(q: str = ""):
    return db.rows("""SELECT p.*, (SELECT count(*) FROM appointments a WHERE a.patient_id=p.id) AS visits,
      (SELECT min(start) FROM appointments a WHERE a.patient_id=p.id AND start>=? AND status NOT IN ('cancelled','no_show')) AS next
      FROM patients p WHERE p.name LIKE ? ESCAPE '\\' OR p.phone LIKE ? ESCAPE '\\' ORDER BY p.name LIMIT 500""", (stamp(), like(q), like(q)))


@api.get("/patients/{id}")
def get_patient(id: int):
    p = found(db.one("SELECT * FROM patients WHERE id=?", (id,)))
    return {**p, "appointments": db.rows(APPT + "WHERE p.id=? ORDER BY a.start DESC", (id,)),
            "log": db.rows("SELECT * FROM contact_log WHERE patient_id=? ORDER BY id DESC", (id,))}


@api.patch("/patients/{id}")
def edit_patient(id: int, d: PatientEdit):
    with db.tx() as con:
        update(con, "patients", id, d.model_dump())
    return get_patient(id)


@api.delete("/patients/{id}")
def del_patient(id: int):
    """يحذف المريض ومواعيده وسجل تواصله."""
    return delete("patients", id)


@api.post("/patients/{id}/log")
def add_log(id: int, d: LogIn):
    found(db.one("SELECT 1 FROM patients WHERE id=?", (id,)))
    with db.tx() as con:
        con.execute("INSERT INTO contact_log(patient_id,at,text) VALUES(?,?,?)", (id, stamp(), d.text))
    return get_patient(id)


# ---------- المهام والملاحظات ----------
class TaskIn(BaseModel):
    title: Text
    due: date | None = None


class TaskEdit(BaseModel):
    done: bool


class NoteIn(BaseModel):
    body: Annotated[Long, AfterValidator(clean_text)]


@api.get("/tasks")
def tasks():
    return db.rows("SELECT * FROM tasks ORDER BY done, due IS NULL, due, id DESC LIMIT 500")


@api.post("/tasks")
def add_task(d: TaskIn):
    with db.tx() as con:
        con.execute("INSERT INTO tasks(title,due,created) VALUES(?,?,?)", (d.title, d.due and str(d.due), stamp()))
    return tasks()


@api.patch("/tasks/{id}")
def edit_task(id: int, d: TaskEdit):
    with db.tx() as con:
        update(con, "tasks", id, {"done": int(d.done)})
    return tasks()


@api.delete("/tasks/{id}")
def del_task(id: int):
    return delete("tasks", id)


@api.get("/notes")
def notes():
    return db.rows("SELECT * FROM notes ORDER BY updated DESC, id DESC")


@api.post("/notes")
def add_note(d: NoteIn):
    with db.tx() as con:
        con.execute("INSERT INTO notes(body,updated) VALUES(?,?)", (d.body, stamp()))
    return notes()


@api.put("/notes/{id}")
def edit_note(id: int, d: NoteIn):
    with db.tx() as con:
        update(con, "notes", id, {"body": d.body, "updated": stamp()})
    return notes()


@api.delete("/notes/{id}")
def del_note(id: int):
    return delete("notes", id)


# ---------- الرئيسية والنسخ الاحتياطي ----------
@api.get("/dashboard")
def dashboard():
    n = schedule.now()
    today, c = n.date(), db.get("clinic")
    sat = today - timedelta(days=(today.weekday() + 2) % 7)  # الأسبوع يبدأ السبت
    week = list_appts(sat, sat + timedelta(days=6))
    active = [a for a in week if a["status"] not in schedule.FREE]
    day = [a for a in active if a["start"][:10] == str(today)]
    upcoming = db.rows(APPT + "WHERE a.start>=? AND a.status NOT IN ('cancelled','no_show') ORDER BY a.start LIMIT 5",
                       (n.strftime(schedule.FMT),))
    m, soon = c.get("remind_minutes", 30), (n + timedelta(minutes=c.get("remind_minutes", 30))).strftime(schedule.FMT)
    return {"now": n.strftime(schedule.FMT), "closed": schedule.hours(today, c) is None, "today": len(day), "week": len(active),
            "cancelled": sum(a["status"] == "cancelled" for a in week), "upcoming": upcoming,
            "remind": [a for a in upcoming if m and a["start"] <= soon],
            "tasks": db.one("SELECT count(*) n FROM tasks WHERE done=0")["n"],
            "free": schedule.slots(today, c["appointment_minutes"]["default"])}


@api.post("/backup")
def make_backup():
    return {"file": db.backup().name}


from . import chat, kb  # noqa: E402  (تستخدم الدوال المعرّفة أعلاه)

for r in (kb.router, chat.router):
    api.include_router(r)
app.include_router(open_api)
app.include_router(api)
DIST = db.ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))
