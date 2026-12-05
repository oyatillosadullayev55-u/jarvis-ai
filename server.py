"""
J.A.R.V.I.S. veb sayti (FastAPI).

Kompyuteringizda:
    python server.py            ->  http://localhost:8000

Internetda (Render.com va h.k.) muhit o'zgaruvchilari:
    JARVIS_PUBLIC=1             server kompyuterini boshqaradigan amallar o'chadi
    JARVIS_PASSWORD=...         saytga kirish paroli (public rejimda majburiy)
    JARVIS_DAILY_LIMIT=200      bir kunda jami nechta savolga javob beriladi
"""
import base64
import binascii
import datetime
import os
import secrets
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path

import anthropic
import edge_tts
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from common import JarvisError
from jarvis import create_assistant, provider_name

STATIC_DIR = Path(__file__).parent / "static"
VOICE = os.getenv("JARVIS_VOICE", "uz-UZ-SardorNeural")

PUBLIC = os.getenv("JARVIS_PUBLIC") == "1"
PASSWORD = os.getenv("JARVIS_PASSWORD", "")
DAILY_LIMIT = int(os.getenv("JARVIS_DAILY_LIMIT", "200"))
PER_MINUTE_LIMIT = int(os.getenv("JARVIS_PER_MINUTE_LIMIT", "10"))
MAX_SESSIONS = 300

if PUBLIC and len(PASSWORD) < 6:
    raise SystemExit(
        "JARVIS_PUBLIC=1 bo'lsa, JARVIS_PASSWORD kamida 6 belgi bo'lishi shart "
        "(aks holda istalgan odam API kalitingizdan pul sarflay oladi)."
    )

app = FastAPI(title="J.A.R.V.I.S.", docs_url=None, redoc_url=None, openapi_url=None)


# ---------- Parol (HTTP Basic Auth: brauzer o'zi login oynasini chiqaradi) ----------
@app.middleware("http")
async def require_password(request: Request, call_next):
    if not PASSWORD or request.url.path == "/healthz":
        return await call_next(request)
    header = request.headers.get("authorization", "")
    if header.startswith("Basic "):
        try:
            _, _, given = base64.b64decode(header[6:]).decode("utf-8").partition(":")
        except (binascii.Error, UnicodeDecodeError):
            given = ""
        if secrets.compare_digest(given.encode(), PASSWORD.encode()):
            return await call_next(request)
    return Response(
        "Parol kerak", status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="JARVIS", charset="UTF-8"'},
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ---------- Sessiyalar (har bir brauzer uchun alohida suhbat) ----------
_sessions: "OrderedDict[str, tuple[object, threading.Lock]]" = OrderedDict()
_registry_lock = threading.Lock()


def _get_session(session_id: str) -> tuple:
    with _registry_lock:
        if session_id in _sessions:
            _sessions.move_to_end(session_id)
        else:
            _sessions[session_id] = (create_assistant(public=PUBLIC), threading.Lock())
            while len(_sessions) > MAX_SESSIONS:  # eng eski suhbatni o'chiramiz
                _sessions.popitem(last=False)
        return _sessions[session_id]


# ---------- Limitlar (API kalitingizni himoya qilish) ----------
_limit_lock = threading.Lock()
_recent: dict[str, deque] = {}
_daily = {"date": datetime.date.today(), "count": 0}


def _check_limits(client_ip: str) -> None:
    now = time.time()
    with _limit_lock:
        today = datetime.date.today()
        if _daily["date"] != today:
            _daily.update(date=today, count=0)
        if _daily["count"] >= DAILY_LIMIT:
            raise HTTPException(429, "Bugungi savollar limiti tugadi, ser. Ertaga qaytib keling.")
        q = _recent.setdefault(client_ip, deque())
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= PER_MINUTE_LIMIT:
            raise HTTPException(429, "Juda tez yozyapsiz, ser. Bir daqiqa kuting.")
        q.append(now)
        _daily["count"] += 1
        if len(_recent) > 5000:  # xotira to'lib ketmasligi uchun
            _recent.clear()


def _client_ip(request: Request) -> str:
    # Render kabi proxy haqiqiy IP'ni oxiriga qo'shadi; boshidagilarni foydalanuvchi o'zi soxtalashtirishi mumkin
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else "?")


# ---------- API ----------
class ChatIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class ResetIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/config")
def config() -> dict:
    return {"public": PUBLIC, "provider": provider_name()}


@app.post("/api/chat")
def chat(body: ChatIn, request: Request) -> dict:
    _check_limits(_client_ip(request))
    jarvis, lock = _get_session(body.session_id)
    with lock:  # bitta suhbatga bir vaqtda bitta so'rov
        try:
            answer = jarvis.ask(body.message)
        except JarvisError as e:
            raise HTTPException(e.status, e.message)
        except anthropic.AuthenticationError:
            raise HTTPException(401, "API kalit noto'g'ri. ANTHROPIC_API_KEY ni tekshiring.")
        except anthropic.RateLimitError:
            raise HTTPException(429, "So'rovlar limiti tugadi, birozdan keyin urinib ko'ring.")
        except anthropic.APIStatusError as e:
            raise HTTPException(502, f"API xatosi ({e.status_code}): {e.message}")
        except anthropic.APIConnectionError:
            raise HTTPException(503, "Anthropic serveriga ulanib bo'lmadi.")
        except TypeError:  # kalit umuman berilmagan bo'lsa SDK shunday xato beradi
            raise HTTPException(401, "API kalit topilmadi. GEMINI_API_KEY (bepul) yoki ANTHROPIC_API_KEY ni sozlab, serverni qayta ishga tushiring.")
    return {"answer": answer, "actions": jarvis.last_actions, "links": jarvis.last_links, "provider": jarvis.last_provider}


@app.post("/api/reset")
def reset(body: ResetIn) -> dict:
    with _registry_lock:
        _sessions.pop(body.session_id, None)
    return {"ok": True}


@app.post("/api/tts")
async def tts(body: TtsIn) -> Response:
    """Matnni o'zbekcha ovozga aylantirib mp3 qaytaradi."""
    audio = bytearray()
    try:
        async for chunk in edge_tts.Communicate(body.text, VOICE).stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
    except Exception as e:
        raise HTTPException(502, f"Ovoz yaratib bo'lmadi: {e}")
    return Response(bytes(audio), media_type="audio/mpeg")


if __name__ == "__main__":
    # Public rejimda tashqaridan ulanish uchun 0.0.0.0, aks holda faqat shu kompyuter
    host = os.getenv("HOST", "0.0.0.0" if PUBLIC else "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    mode = "PUBLIC (internet)" if PUBLIC else "lokal"
    print(f"\n🤖 J.A.R.V.I.S. veb sayti [{mode}]: http://localhost:{port}\n")
    uvicorn.run(app, host=host, port=port, proxy_headers=True, forwarded_allow_ips="*")
