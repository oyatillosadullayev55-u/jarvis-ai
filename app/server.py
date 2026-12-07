"""J.A.R.V.I.S. veb serveri (FastAPI): parol, limitlar, jonli javob (SSE), xotira, ovoz."""
import base64
import binascii
import datetime
import json
import logging
import secrets
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Iterator
from pathlib import Path

import edge_tts
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from app.chain import Assistant, provider_names
from app.common import Attachment, JarvisError
from app.config import Settings, settings
from app.files import parse_attachments
from app.memory import Store, get_store
from app.telegram import TelegramBot, parse_allowed
from app.tools import ACTION_LABELS

STATIC_DIR = Path(__file__).parent / "static"
log = logging.getLogger("jarvis.server")

SessionId = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class AttachmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    mime: str = Field(min_length=1, max_length=120)
    data_b64: str = Field(min_length=4, max_length=17_000_000)  # ~12 MB fayl base64 ko'rinishida


class ChatIn(BaseModel):
    session_id: str = SessionId
    message: str = Field(default="", max_length=8000)  # uzun matn ham tashlash mumkin
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def _not_empty(self) -> "ChatIn":
        if not self.message.strip() and not self.attachments:
            raise ValueError("Xabar yoki fayl bo'lishi kerak.")
        return self


class ResetIn(BaseModel):
    session_id: str = SessionId


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)


class RateLimiter:
    """Kunlik umumiy limit + har bir IP uchun daqiqalik limit (API kalitlarni himoya qiladi)."""

    def __init__(self, daily: int, per_minute: int) -> None:
        self.daily, self.per_minute = daily, per_minute
        self._lock = threading.Lock()
        self._recent: dict[str, deque] = {}
        self._day = datetime.date.today()
        self._count = 0

    def check(self, ip: str) -> None:
        now = time.time()
        with self._lock:
            if self._day != datetime.date.today():
                self._day, self._count = datetime.date.today(), 0
            if self._count >= self.daily:
                raise HTTPException(429, "Bugungi savollar limiti tugadi, ser. Ertaga qaytib keling.")
            q = self._recent.setdefault(ip, deque())
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                raise HTTPException(429, "Juda tez yozyapsiz, ser. Bir daqiqa kuting.")
            q.append(now)
            self._count += 1
            if len(self._recent) > 5000:
                self._recent.clear()


class Sessions:
    """Har bir brauzer uchun alohida Assistant (eng eskilari xotiradan chiqariladi)."""

    def __init__(self, cfg: Settings, store: Store | None) -> None:
        self.cfg, self.store = cfg, store
        self._items: OrderedDict[str, tuple[Assistant, threading.Lock]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, session_id: str) -> tuple[Assistant, threading.Lock]:
        with self._lock:
            if session_id in self._items:
                self._items.move_to_end(session_id)
            else:
                assistant = Assistant(self.cfg.public, session_id, self.store, self.cfg.history_turns)
                self._items[session_id] = (assistant, threading.Lock())
                while len(self._items) > self.cfg.max_sessions:
                    self._items.popitem(last=False)
            return self._items[session_id]

    def drop(self, session_id: str) -> None:
        with self._lock:
            self._items.pop(session_id, None)


def _client_ip(request: Request) -> str:
    # Render kabi proxy haqiqiy IP'ni oxiriga qo'shadi; boshidagilarni foydalanuvchi soxtalashtirishi mumkin
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else "?")


def _files(body: "ChatIn") -> list[Attachment]:
    """Fayllarni javob boshlanishidan oldin tekshiramiz — xato bo'lsa darhol 4xx qaytadi."""
    try:
        return parse_attachments([a.model_dump() for a in body.attachments])
    except JarvisError as e:
        raise HTTPException(e.status, e.message) from e


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(cfg: Settings | None = None, store: Store | None = None) -> FastAPI:
    cfg = cfg or settings()
    if cfg.public and not cfg.open_access and len(cfg.password) < 6:
        raise SystemExit(
            "JARVIS_PUBLIC=1 bo'lsa, JARVIS_PASSWORD kamida 6 belgi bo'lishi shart "
            "(yoki ochiq demo uchun JARVIS_OPEN=1 — unda faqat limitlar himoya qiladi)."
        )
    store = store if store is not None else get_store()
    sessions = Sessions(cfg, store)
    limiter = RateLimiter(cfg.daily_limit, cfg.per_minute_limit)
    bot: TelegramBot | None = None
    if cfg.telegram_token:
        bot = TelegramBot(cfg.telegram_token, sessions, limiter, store, cfg.voice, parse_allowed(cfg.telegram_allowed))
        if cfg.public_url:  # webhook'ni fonda o'rnatamiz — server ishga tushishini kutdirmaymiz
            threading.Thread(target=bot.setup_webhook, args=(cfg.public_url,), daemon=True).start()
    app = FastAPI(title="J.A.R.V.I.S.", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def require_password(request: Request, call_next):
        # /telegram/webhook parol bilan emas, Telegram'ning maxfiy kaliti bilan himoyalangan
        if (cfg.open_access or not cfg.password
                or request.url.path in ("/healthz", "/telegram/webhook")):
            return await call_next(request)
        header = request.headers.get("authorization", "")
        if header.startswith("Basic "):
            try:
                _, _, given = base64.b64decode(header[6:]).decode("utf-8").partition(":")
            except (binascii.Error, UnicodeDecodeError):
                given = ""
            if secrets.compare_digest(given.encode(), cfg.password.encode()):
                return await call_next(request)
        return Response("Parol kerak", status_code=401,
                        headers={"WWW-Authenticate": 'Basic realm="JARVIS", charset="UTF-8"'})

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True}

    @app.post("/telegram/webhook")
    async def telegram_webhook(request: Request) -> dict:
        if bot is None:
            raise HTTPException(404, "Telegram bot sozlanmagan")
        given = request.headers.get("x-telegram-bot-api-secret-token", "")
        if not secrets.compare_digest(given.encode(), bot.secret.encode()):
            raise HTTPException(403, "Noto'g'ri kalit")
        try:
            update = await request.json()
        except ValueError:
            raise HTTPException(400, "JSON emas") from None
        bot.handle_update(update)  # javob fonda tayyorlanadi — Telegram kutib qolmaydi
        return {"ok": True}

    @app.get("/api/config")
    def config() -> dict:
        return {"public": cfg.public, "providers": provider_names(), "memory": store.kind,
                "labels": ACTION_LABELS}

    @app.get("/api/history")
    def history(session_id: str = Query(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")) -> dict:
        return {"messages": store.history(session_id, cfg.history_turns)}

    @app.post("/api/chat")
    def chat(body: ChatIn, request: Request) -> dict:
        files = _files(body)
        limiter.check(_client_ip(request))
        assistant, lock = sessions.get(body.session_id)
        with lock:
            try:
                answer = assistant.ask(body.message, files)
            except JarvisError as e:
                raise HTTPException(e.status, e.message) from e
        return {"answer": answer, "actions": assistant.last_actions, "links": assistant.last_links,
                "images": assistant.last_images, "provider": assistant.last_provider}

    @app.post("/api/chat/stream")
    def chat_stream(body: ChatIn, request: Request) -> StreamingResponse:
        files = _files(body)
        limiter.check(_client_ip(request))
        assistant, lock = sessions.get(body.session_id)

        def events() -> Iterator[str]:
            if not lock.acquire(timeout=90):  # shu suhbatda boshqa javob hali tugamagan
                yield _sse({"type": "error", "status": 429, "message": "Oldingi javob hali tugamadi, ser."})
                return
            try:
                for chunk in assistant.stream(body.message, files):
                    yield _sse({"type": "delta", "text": chunk})
                yield _sse({"type": "done", "provider": assistant.last_provider,
                            "actions": assistant.last_actions, "links": assistant.last_links,
                            "images": assistant.last_images})
            except JarvisError as e:
                yield _sse({"type": "error", "status": e.status, "message": e.message})
            except Exception:  # noqa: BLE001
                log.exception("Kutilmagan xato")
                yield _sse({"type": "error", "status": 500, "message": "Serverda kutilmagan xato."})
            finally:
                lock.release()

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/reset")
    def reset(body: ResetIn) -> dict:
        sessions.drop(body.session_id)
        store.clear_session(body.session_id)
        return {"ok": True}

    @app.post("/api/tts")
    async def tts(body: TtsIn) -> Response:
        audio = bytearray()
        try:
            async for chunk in edge_tts.Communicate(body.text, cfg.voice).stream():
                if chunk["type"] == "audio":
                    audio.extend(chunk["data"])
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"Ovoz yaratib bo'lmadi: {type(e).__name__}") from e
        return Response(bytes(audio), media_type="audio/mpeg")

    return app
