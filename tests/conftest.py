"""خادم Gemini محاكى: يسجل كل ما يُرسل إليه، ويرد بما يحدده الاختبار."""
import json
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient


class Gemini:
    def __init__(self):
        self.sent, self.replies, self.status, self.key = [], [], 200, "good-key"

    def __call__(self, req):
        if req.headers.get("x-goog-api-key") != self.key:
            return httpx.Response(400, json={"error": {"message": "API key not valid."}})
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"message": "x"}})
        if req.method == "GET":
            return httpx.Response(200, json={"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]} for n in ("gemini-3.8-flash", "gemini-3.6-flash")]})
        body = json.loads(req.content)
        self.sent.append(body)
        if "batchEmbed" in str(req.url):
            import zlib
            def vec(t):
                v = [0.0] * 16
                for w in t.split():
                    v[zlib.crc32(w.encode()) % 16] += 1
                return {"values": v}
            return httpx.Response(200, json={"embeddings": [vec(r["content"]["parts"][0]["text"]) for r in body["requests"]]})
        r = self.replies.pop(0) if self.replies else "تمام"
        parts = [{"text": r}] if isinstance(r, str) else [
            {"functionCall": {"id": f"c{i}", "name": n, "args": a}, **({"thoughtSignature": "SIG"} if not i else {})} for i, (n, a) in enumerate(r)]
        return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": parts}}]})

    @property
    def chat(self):
        return [b for b in self.sent if "contents" in b]


@pytest.fixture
def c(tmp_path, monkeypatch):
    from backend import ai, db, kb, main, schedule
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(db, "HOME", tmp_path)
    monkeypatch.setattr(db, "DB", tmp_path / "data/clinic.db")
    monkeypatch.setattr(db, "BACKUPS", tmp_path / "backups")
    monkeypatch.setattr(schedule, "now", lambda: datetime(2026, 12, 24, 10, 0))
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    monkeypatch.setattr(kb, "index_later", lambda: kb.index() if ai.key() else None)
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 1)) as cl:
        assert cl.post("/api/setup", json={"pin": "1234"}).status_code == 200
        yield cl


@pytest.fixture
def g(c, monkeypatch):
    from backend import ai
    fake = Gemini()
    monkeypatch.setattr(ai, "transport", httpx.MockTransport(fake))
    assert c.put("/api/ai", json={"key": "good-key"}).status_code == 200
    return fake
