"""قواعد المواعيد: الدوام، العطلة، عدد الكراسي، والتعارض."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from . import db

FMT = "%Y-%m-%dT%H:%M"
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAYS_AR = dict(zip(DAYS, ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]))
STATUSES = ("new", "confirmed", "attended", "no_show", "cancelled", "changed")
FREE = ("cancelled", "no_show")  # حالات لا تحجز الكرسي


def now():
    return datetime.now(ZoneInfo(db.get("clinic")["timezone"])).replace(tzinfo=None)


def hours(day: date, clinic):
    """بداية ونهاية الدوام، أو None في العطلة."""
    if DAYS[day.weekday()] in clinic["closed_days"]:
        return None
    at = lambda t: datetime.fromisoformat(f"{day}T{t}")
    return at(clinic["hours"]["open"]), at(clinic["hours"]["close"])


def busy(day: date, exclude=None):
    q = db.rows('SELECT id,start,"end" FROM appointments WHERE start>=? AND start<? AND status NOT IN (?,?) ORDER BY start',
                (f"{day}T00:00", f"{day + timedelta(days=1)}T00:00", *FREE))
    return [(datetime.fromisoformat(r["start"]), datetime.fromisoformat(r["end"])) for r in q if r["id"] != exclude]


def clashes(start, end, taken, chairs):
    over = [(max(a, start), b) for a, b in taken if a < end and b > start]
    # أقصى إشغال يحدث دائمًا عند بداية أحد المواعيد
    return any(sum(a <= p < b for a, b in over) >= chairs for p, _ in over)


def check(start: datetime, minutes: int, exclude=None):
    clinic = db.get("clinic")
    end = start + timedelta(minutes=minutes)
    if start < now():
        raise HTTPException(422, "هذا الوقت مضى. اختر وقتًا قادمًا.")
    h = hours(start.date(), clinic)
    if not h:
        raise HTTPException(422, f"العيادة مغلقة يوم {DAYS_AR[DAYS[start.weekday()]]}.")
    if start < h[0] or end > h[1]:
        raise HTTPException(422, f"الموعد خارج الدوام ({clinic['hours']['open']} – {clinic['hours']['close']}).")
    if clashes(start, end, busy(start.date(), exclude), clinic["chairs"]):
        raise HTTPException(409, "هذا الوقت محجوز. اختر وقتًا آخر.")
    return end


def slots(day: date, minutes: int, exclude=None):
    """أوقات متاحة متتالية تبدأ من أول كل فراغ في الجدول."""
    clinic = db.get("clinic")
    h = hours(day, clinic)
    if not h:
        return []
    t, close = h
    n = now()
    if t < n:
        t = n.replace(second=0, microsecond=0) + timedelta(minutes=(5 - n.minute % 5))
    taken, out, step = busy(day, exclude), [], timedelta(minutes=minutes)
    while t + step <= close:
        if clashes(t, t + step, taken, clinic["chairs"]):
            t = min(b for a, b in taken if b > t)
        else:
            out.append(t.strftime("%H:%M"))
            t += step
    return out
