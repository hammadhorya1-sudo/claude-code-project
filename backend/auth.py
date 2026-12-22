"""رمز PIN والجلسات."""
import hashlib
import hmac
import secrets
import time

from fastapi import HTTPException, Request

from . import db

COOKIE, DAYS = "zidan_session", 14


def _hash(pin, salt):
    return hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def configured():
    return db.get("pin") is not None


def set_pin(con, pin):
    salt = secrets.token_hex(16)
    db.put(con, "pin", {"salt": salt, "hash": _hash(pin, salt)})
    db.put(con, "pin_fails", {"n": 0, "until": 0})
    con.execute("DELETE FROM sessions")


def check_pin(pin):
    """بعد 5 محاولات خاطئة يُقفل الدخول دقيقة، ثم تتضاعف المدة حتى ساعة."""
    with db.tx() as con:  # المعاملة تمنع تجاوز العداد بطلبات متزامنة
        f = db.get("pin_fails", {"n": 0, "until": 0})
        wait = f["until"] - time.time()
        if wait > 0:
            status, msg = 429, f"محاولات كثيرة. جرّب بعد {int(wait // 60) + 1} دقيقة."
        else:
            p = db.get("pin")
            if p and hmac.compare_digest(_hash(pin, p["salt"]), p["hash"]):
                db.put(con, "pin_fails", {"n": 0, "until": 0})
                return
            n = f["n"] + 1
            lock = min(3600, 60 * 2 ** (n - 5)) if n >= 5 else 0
            db.put(con, "pin_fails", {"n": n, "until": time.time() + lock if lock else 0})
            status, msg = 401, "الرمز غير صحيح."
    raise HTTPException(status, msg)


def open_session(response):
    token = secrets.token_urlsafe(32)
    with db.tx() as con:
        con.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        con.execute("INSERT INTO sessions VALUES(?,?)", (_key(token), time.time() + DAYS * 86400))
    response.set_cookie(COOKIE, token, max_age=DAYS * 86400, httponly=True, samesite="strict")


def _key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def close_session(request):
    with db.tx() as con:
        con.execute("DELETE FROM sessions WHERE token_hash=?", (_key(request.cookies.get(COOKIE, "")),))


def is_authed(request: Request):
    return bool(db.one("SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                       (_key(request.cookies.get(COOKIE, "")), time.time())))


def require(request: Request):
    if not is_authed(request):
        raise HTTPException(401, "أدخل رمز الدخول أولًا.")
