"""قاعدة المعرفة: قراءة الملفات، التقسيم، والبحث بالكلمات والمعنى معًا."""
import html.parser
import io
import ipaddress
import logging
import math
import re
import socket
import threading
from array import array
from collections import Counter
from operator import mul
from pathlib import Path
from typing import Annotated
from urllib.parse import urljoin, urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, db, schedule

router = APIRouter()
log = logging.getLogger("zidan")
MAX_FILE, MAX_TEXT, SIZE = 15_000_000, 400_000, 900
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_indexing = threading.Lock()

# ---------- معالجة العربية ----------
_MAP = str.maketrans("أإآٱىةؤئ٠١٢٣٤٥٦٧٨٩", "اااايهوي0123456789")
STOP = set("في من علي عن الي هل ما شو كيف قديش كم هو هي هذا هذه انا عندي عندكم بدي لو او ثم مع كل اي يا مش".split())


def norm(s):
    return re.sub(r"[\u064B-\u0652\u0640]", "", s).translate(_MAP).lower()


def stem(w):
    for p in ("وال", "بال", "لل", "ال", "و", "ب", "ل"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    return w[:-1] if len(w) > 3 and w[-1] == "ه" else w


def words(s):
    return [stem(w) for w in re.findall(r"\w+", norm(s)) if len(w) > 1 and w not in STOP]


# ---------- قراءة الملفات ----------
def table(rows):
    """كل صف يُكتب مع أسماء أعمدته حتى يبقى مفهومًا لوحده بعد التقسيم."""
    rows = [[str(c).strip() if c is not None else "" for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        return "\n".join("، ".join(filter(None, r)) for r in rows)
    head = rows[0]
    return "\n".join("، ".join(f"{h}: {c}" if h else c for h, c in zip(head, r) if c) for r in rows[1:])


class Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style", "noscript", "svg")
        if tag in ("p", "div", "br", "li", "h1", "h2", "h3", "tr", "section"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style", "noscript", "svg") and self.skip > 0

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def from_html(s):
    p = Text()
    p.feed(s)
    return "".join(p.out)


def extract(name, data):
    ext = Path(name).suffix.lower()
    try:
        if ext in IMAGES:
            return ai.read_file(data, IMAGES[ext])
        if ext == ".pdf":
            import pypdf
            t = "\n\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(data)).pages)
            return t if len(t.strip()) > 20 else ai.read_file(data, "application/pdf")
        if ext == ".docx":
            import docx
            return "\n".join(b.text if hasattr(b, "text") else table([[c.text for c in r.cells] for r in b.rows])
                             for b in docx.Document(io.BytesIO(data)).iter_inner_content())
        if ext == ".xlsx":
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            return "\n\n".join(f"{ws.title}\n{table(ws.iter_rows(values_only=True))}" for ws in wb)
        if ext in (".txt", ".md", ".csv"):
            for enc in ("utf-8-sig", "cp1256"):
                try:
                    return data.decode(enc)
                except UnicodeDecodeError:
                    pass
    except HTTPException:
        raise
    except Exception as e:
        log.warning("unreadable %s: %s", ext, type(e).__name__)
        raise HTTPException(422, "ما قدرنا نقرأ الملف. تأكد إنه سليم وغير محمي بكلمة مرور.")
    raise HTTPException(415, "نوع الملف غير مدعوم. المدعوم: PDF وWord (docx) وExcel (xlsx) وصور ونصوص.")


def fetch(url):
    """صفحات عامة فقط: يمنع الوصول إلى أجهزة الشبكة الداخلية."""
    for _ in range(4):
        u = urlsplit(url)
        if u.scheme != "https" or not u.hostname:
            raise HTTPException(422, "اكتب رابطًا يبدأ بـ https://")
        try:
            ips = {i[4][0] for i in socket.getaddrinfo(u.hostname, 443)}
        except OSError:
            raise HTTPException(422, "ما لقينا هذا الموقع. تأكد من الرابط.")
        if any(not ipaddress.ip_address(i.split("%")[0]).is_global for i in ips):
            raise HTTPException(422, "هذا الرابط غير مسموح.")
        try:
            with httpx.Client(timeout=20, transport=ai.transport) as c, c.stream("GET", url) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers["location"])
                    continue
                if r.status_code != 200 or "text" not in r.headers.get("content-type", ""):
                    raise HTTPException(422, "الصفحة لا تسمح بالقراءة. انسخ النص وأضفه كملاحظة.")
                data = b""
                for part in r.iter_bytes():
                    data += part
                    if len(data) > 3_000_000:
                        break
                return from_html(data.decode(r.encoding or "utf-8", "replace"))
        except httpx.HTTPError:
            raise HTTPException(502, "ما قدرنا نفتح الرابط.")
    raise HTTPException(422, "الرابط يحوّل لصفحات كثيرة.")


# ---------- الفهرسة ----------
def split(text):
    out, cur = [], ""
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        while line:
            if len(line) > SIZE:
                cut = line.rfind(" ", 0, SIZE)
                piece, line = line[:cut if cut > 0 else SIZE], line[cut if cut > 0 else SIZE:].strip()
            else:
                piece, line = line, ""
            if cur and len(cur) + len(piece) > SIZE:
                out.append(cur)
                cur = ""
            cur += ("\n" if cur else "") + piece
    return out + [cur] if cur else out


def save(name, kind, text, id=None):
    text = text.replace("\x00", "").strip()[:MAX_TEXT]
    if len(text) < 3:
        raise HTTPException(422, "ما لقينا نصًا داخل الملف.")
    with db.tx() as con:
        now = schedule.now().strftime(schedule.FMT)
        if id:
            if not con.execute("UPDATE docs SET name=?,text=? WHERE id=?", (name, text, id)).rowcount:
                raise HTTPException(404, "العنصر غير موجود.")
            con.execute("DELETE FROM chunks WHERE doc_id=?", (id,))
        else:
            id = con.execute("INSERT INTO docs(name,kind,text,created) VALUES(?,?,?,?)", (name, kind, text, now)).lastrowid
        con.executemany("INSERT INTO chunks(doc_id,text) VALUES(?,?)", [(id, c) for c in split(text)])
    index_later()
    return id


def index():
    """يحسب متجهات المقاطع الناقصة. يعمل نسخة واحدة في كل وقت."""
    from .privacy import Mask
    with _indexing:
        while todo := db.rows("SELECT c.id,c.text,d.name FROM chunks c JOIN docs d ON d.id=c.doc_id WHERE c.model IS NOT ? LIMIT 50", (ai.EMBED,)):
            mask = Mask()
            vecs = ai.embed([mask.hide(f"title: {t['name']} | text: {t['text']}") for t in todo])
            with db.tx() as con:
                con.executemany("UPDATE chunks SET vec=?,model=? WHERE id=?",
                                [(array("f", v).tobytes(), ai.EMBED, t["id"]) for v, t in zip(vecs, todo)])


def index_later():
    def run():
        try:
            index()
        except HTTPException as e:
            log.warning("indexing paused: %s", e.detail)
        except Exception as e:
            log.error("indexing failed: %s", type(e).__name__)
    if ai.key():
        threading.Thread(target=run, daemon=True).start()


def search(q, k=5):
    rows = db.rows("SELECT c.id,c.text,c.vec,c.model,d.name,d.id AS doc FROM chunks c JOIN docs d ON d.id=c.doc_id")
    if not rows:
        return []
    qs, bags = set(words(q)), [Counter(words(r["name"] + " " + r["text"])) for r in rows]
    avg, n, bm = sum(map(sum, (b.values() for b in bags))) / len(rows) or 1, len(rows), {}
    idf = {w: math.log(1 + (n - df + .5) / (df + .5)) for w in qs if (df := sum(w in b for b in bags))}
    for r, b in zip(rows, bags):
        size = sum(b.values())
        s = sum(i * b[w] * 2.2 / (b[w] + 1.2 * (.25 + .75 * size / avg)) for w, i in idf.items() if b[w])
        if s:
            bm[r["id"]] = s
    ranks = [sorted(bm, key=bm.get, reverse=True)]
    if ai.key() and any(r["model"] == ai.EMBED for r in rows):
        try:
            from .privacy import Mask
            v = ai.embed([Mask().hide(f"task: search result | query: {q}")])[0]
            sims = {r["id"]: sum(map(mul, v, array("f", r["vec"]))) for r in rows if r["model"] == ai.EMBED}
            ranks.append(sorted(sims, key=sims.get, reverse=True)[:k * 2])
        except HTTPException:
            pass  # البحث بالكلمات يكفي مؤقتًا
    score = Counter()
    for rank in ranks:
        for i, id in enumerate(rank):
            score[id] += 1 / (60 + i)
    by = {r["id"]: r for r in rows}
    return [{"doc": by[i]["doc"], "name": by[i]["name"], "text": by[i]["text"]} for i, _ in score.most_common(k)]


# ---------- المسارات ----------
def folder():
    return db.HOME / "data" / "files"


def image_of(id):
    return next(iter(folder().glob(f"{int(id)}.*")), None)


@router.get("/kb")
def list_docs():
    docs = db.rows("""SELECT d.id,d.name,d.kind,d.created,length(d.text) AS size,count(c.id) AS parts,
      coalesce(sum(c.model IS ?),0) AS ready FROM docs d LEFT JOIN chunks c ON c.doc_id=d.id GROUP BY d.id ORDER BY d.id DESC""", (ai.EMBED,))
    return {"docs": docs, "ai": bool(ai.key())}


class DocIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    text: Annotated[str, Field(min_length=3, max_length=MAX_TEXT)]


class LinkIn(BaseModel):
    url: Annotated[str, Field(max_length=1000)]


@router.post("/kb")
def add_text(d: DocIn):
    return {"id": save(d.name.strip(), "text", d.text)}


@router.post("/kb/link")
def add_link(d: LinkIn):
    return {"id": save(d.url.strip(), "link", fetch(d.url.strip()))}


@router.post("/kb/file")
async def add_file(name: str, request: Request):
    from starlette.concurrency import run_in_threadpool
    data = b""
    async for part in request.stream():
        data += part
        if len(data) > MAX_FILE:
            raise HTTPException(413, "حجم الملف أكبر من 15 ميجابايت.")
    name = Path(name.replace("\\", "/")).name[:200] or "ملف"

    def work():
        id = save(name, "file", extract(name, data))
        ext = Path(name).suffix.lower()
        if ext in IMAGES:
            folder().mkdir(parents=True, exist_ok=True)
            (folder() / f"{id}{ext}").write_bytes(data)
        return {"id": id}
    return await run_in_threadpool(work)


@router.get("/kb/{id}")
def get_doc(id: int):
    d = db.one("SELECT * FROM docs WHERE id=?", (id,))
    if not d:
        raise HTTPException(404, "العنصر غير موجود.")
    return {**d, "image": bool(image_of(id))}


@router.get("/kb/{id}/image")
def get_image(id: int):
    f = image_of(id)
    if not f:
        raise HTTPException(404, "العنصر غير موجود.")
    return FileResponse(f, media_type=IMAGES[f.suffix])


@router.put("/kb/{id}")
def edit_doc(id: int, d: DocIn):
    return {"id": save(d.name.strip(), "", d.text, id)}


@router.delete("/kb/{id}")
def del_doc(id: int):
    with db.tx() as con:
        if not con.execute("DELETE FROM docs WHERE id=?", (id,)).rowcount:
            raise HTTPException(404, "العنصر غير موجود.")
    if f := image_of(id):
        f.unlink()
    return {"ok": True}
