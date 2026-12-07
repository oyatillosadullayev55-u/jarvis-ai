import json

import pytest
from fastapi.testclient import TestClient

from app.common import JarvisError
from app.config import Settings
from app.server import create_app

SID = "test-session-1"
AUTH = ("anyone", "sirli-parol")


def make_client(store, **overrides):
    cfg = Settings(**{"public": True, "password": AUTH[1], "daily_limit": 100, "per_minute_limit": 100, **overrides})
    return TestClient(create_app(cfg, store))


def sse_events(resp):
    return [json.loads(line[5:]) for line in resp.text.split("\n\n") if line.startswith("data:")]


def test_public_mode_requires_password(store):
    with pytest.raises(SystemExit):
        create_app(Settings(public=True, password=""), store)


def test_password_protection(store):
    c = make_client(store)
    assert c.get("/").status_code == 401
    assert c.get("/static/app.js").status_code == 401
    assert c.get("/", auth=("x", "xato")).status_code == 401
    assert c.get("/", auth=AUTH).status_code == 200
    assert c.get("/healthz").json() == {"ok": True}  # Render tekshiruvi uchun ochiq


def test_open_demo_needs_no_password(store, fake_providers):
    fake_providers(gemini={"reply": "Salom ser"})
    c = TestClient(create_app(Settings(public=True, password="", open_access=True, daily_limit=1,
                                       per_minute_limit=100), store))
    assert c.get("/").status_code == 200
    assert c.post("/api/chat/stream", json={"session_id": SID, "message": "salom"}).status_code == 200
    # API kalitni kunlik limit himoya qiladi
    assert c.post("/api/chat/stream", json={"session_id": SID, "message": "yana"}).status_code == 429


def test_stream_chat(store, fake_providers):
    fake_providers(gemini={"reply": "Salom ser"})
    c = make_client(store)
    r = c.post("/api/chat/stream", auth=AUTH, json={"session_id": SID, "message": "salom"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = sse_events(r)
    assert [e["text"] for e in events if e["type"] == "delta"] == ["Salom", " ser"]
    assert events[-1] == {"type": "done", "provider": "Gemini", "actions": [], "links": [], "images": []}
    # Tarix xotiraga yozildi
    h = c.get("/api/history", auth=AUTH, params={"session_id": SID}).json()["messages"]
    assert h == [{"user_text": "salom", "answer": "Salom ser", "provider": "Gemini"}]


def test_stream_error_event(store, fake_providers):
    fake_providers(gemini={"error": JarvisError(401, "kalit noto'g'ri")})
    c = make_client(store)
    events = sse_events(c.post("/api/chat/stream", auth=AUTH, json={"session_id": SID, "message": "x"}))
    assert events == [{"type": "error", "status": 401, "message": "kalit noto'g'ri"}]


def test_non_stream_chat_still_works(store, fake_providers):
    fake_providers(gemini={"reply": "ok"})
    r = make_client(store).post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"})
    assert r.json()["answer"] == "ok"


def test_reset_clears_history(store, fake_providers):
    fake_providers(gemini={})
    c = make_client(store)
    c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"})
    c.post("/api/reset", auth=AUTH, json={"session_id": SID})
    assert c.get("/api/history", auth=AUTH, params={"session_id": SID}).json()["messages"] == []


def test_rate_limits(store, fake_providers):
    fake_providers(gemini={})
    c = make_client(store, per_minute_limit=2)
    codes = [c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    c = make_client(store, daily_limit=1)
    codes = [c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"}).status_code for _ in range(2)]
    assert codes == [200, 429]


def test_spoofed_forwarded_for_does_not_bypass_limit(store, fake_providers):
    fake_providers(gemini={})
    c = make_client(store, per_minute_limit=1)
    ok = c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"},
                headers={"x-forwarded-for": "1.1.1.1, 9.9.9.9"})
    spoof = c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "x"},
                   headers={"x-forwarded-for": "2.2.2.2, 9.9.9.9"})  # proxy qo'shgan oxirgi IP o'sha
    assert (ok.status_code, spoof.status_code) == (200, 429)


@pytest.mark.parametrize("bad", ["short", "a" * 65, "../../etc", "has space 123"])
def test_session_id_validation(store, bad):
    r = make_client(store).post("/api/chat", auth=AUTH, json={"session_id": bad, "message": "x"})
    assert r.status_code == 422


def test_config_hides_nothing_secret(store, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-key")
    cfg = make_client(store).get("/api/config", auth=AUTH).json()
    assert cfg["public"] is True and cfg["providers"] == "Gemini" and cfg["memory"] == "sqlite"
    assert "super-secret-key" not in json.dumps(cfg)


def test_long_pasted_text_is_accepted(store, fake_providers):
    fake_providers(gemini={"reply": "tahlil"})
    c = make_client(store)
    long_text = "Bu maqola matni. " * 400  # ~6800 belgi: foydalanuvchi butun maqolani tashlashi mumkin
    assert c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": long_text}).status_code == 200
    too_long = "x" * 8001
    assert c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": too_long}).status_code == 422


def test_chat_with_attachment_and_validation(store, fake_providers):
    import base64

    created = fake_providers(gemini={"reply": "rasmda mushuk"})
    c = make_client(store)
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20).decode()
    r = c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": "",
                                             "attachments": [{"name": "m.png", "mime": "image/png", "data_b64": png}]})
    assert r.status_code == 200 and r.json()["answer"] == "rasmda mushuk"
    assert created["gemini"].attachments[0].name == "m.png"
    # Bo'sh xabar va fayl yo'q — rad etiladi; yaroqsiz fayl — darhol 415
    assert c.post("/api/chat", auth=AUTH, json={"session_id": SID, "message": " "}).status_code == 422
    bad = {"name": "x.exe", "mime": "application/x-msdownload", "data_b64": "TVo="}
    r = c.post("/api/chat/stream", auth=AUTH, json={"session_id": SID, "message": "bu?", "attachments": [bad]})
    assert r.status_code == 415
