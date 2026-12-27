"""الاتصال بـ Gemini عبر REST. المفتاح في data/secrets.json وليس في قاعدة البيانات، فلا يدخل النسخ الاحتياطية."""
import base64
import json
import os
import time

import httpx
from fastapi import HTTPException

from . import db

BASE = "https://generativelanguage.googleapis.com/v1beta"
MODEL, EMBED, DIMS = "gemini-3.8-flash", "gemini-embedding-2", 768
transport = None  # تستبدله الاختبارات


def _file():
    return db.HOME / "data" / "secrets.json"


def key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    try:
        return json.loads(_file().read_text("utf-8")).get("gemini", "")
    except (OSError, ValueError):
        return ""


def save_key(value):
    f = _file()
    if not value:
        f.unlink(missing_ok=True)
        return
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump({"gemini": value}, h)


def model():
    return db.get("ai_model", MODEL)


def explain(status, body):
    if "API key" in body or "API_KEY" in body or status == 401:
        return "مفتاح Gemini غير صحيح أو منتهي. راجعه من الإعدادات."
    if "location is not supported" in body:
        return "خدمة Gemini غير متاحة من موقعك الحالي."
    return {403: "المفتاح ليس له صلاحية لاستخدام هذه الخدمة.", 404: "نموذج Gemini المختار غير متاح. غيّره من الإعدادات.",
            429: "وصلت حد استخدام Gemini. جرّب بعد قليل أو راجع خطة حسابك."}.get(status, "خدمة Gemini لا تستجيب الآن. جرّب بعد قليل.")


def call(path, body=None, timeout=60, api_key=None):
    k = api_key or key()
    if not k:
        raise HTTPException(409, "أضف مفتاح Gemini من الإعدادات لتفعيل المحادثة.")
    with httpx.Client(timeout=timeout, transport=transport) as c:
        for attempt in (0, 1):
            try:
                r = c.request("POST" if body else "GET", f"{BASE}/{path}", json=body, headers={"x-goog-api-key": k})
            except httpx.TimeoutException:
                raise HTTPException(504, "Gemini تأخر بالرد. جرّب مرة ثانية.")
            except (httpx.HTTPError, UnicodeEncodeError):
                raise HTTPException(502, "ما قدرنا نتصل بـ Gemini. تأكد من الإنترنت.")
            if r.status_code in (500, 503) and not attempt:
                time.sleep(1)
                continue
            break
    if r.status_code != 200:
        # لا نمرر 401 حتى لا تعتبره الواجهة قفلًا للتطبيق
        raise HTTPException(429 if r.status_code == 429 else 502, explain(r.status_code, r.text))
    return r.json()


def models(api_key=None):
    found = call("models?pageSize=1000", timeout=20, api_key=api_key).get("models", [])
    return sorted(m["name"].removeprefix("models/") for m in found if "generateContent" in m.get("supportedGenerationMethods", []))


def generate(contents, system="", tools=None):
    body = {"contents": contents}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if tools:
        body["tools"] = [{"functionDeclarations": tools}]
    r = call(f"models/{model()}:generateContent", body)
    parts = (r.get("candidates") or [{}])[0].get("content", {})
    if not parts.get("parts"):
        raise HTTPException(502, "Gemini ما أعطى ردًا على هذا الطلب. جرّب صياغة ثانية.")
    return parts


def text_of(content):
    return "".join(p.get("text", "") for p in content["parts"] if not p.get("thought")).strip()


def read_file(data, mime):
    """يستخرج النص من صورة أو PDF ممسوح ضوئيًا."""
    return text_of(generate([{"role": "user", "parts": [
        {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode()}},
        {"text": "انسخ كل النص الموجود في هذا الملف كما هو دون تغيير أي رقم. إن كان صورة دون نص فصفها بجملتين. لا تضف أي تعليق."}]}]))


def embed(texts):
    """متجهات بطول 1، فيكون الضرب الداخلي هو التشابه."""
    out = []
    for i in range(0, len(texts), 50):
        r = call(f"models/{EMBED}:batchEmbedContents", {"requests": [
            {"model": f"models/{EMBED}", "content": {"parts": [{"text": t}]}, "outputDimensionality": DIMS} for t in texts[i:i + 50]]})
        for e in r["embeddings"]:
            n = sum(x * x for x in e["values"]) ** 0.5 or 1
            out.append([x / n for x in e["values"]])
    return out
