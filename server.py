"""
J.A.R.V.I.S. veb sayti (FastAPI).

Ishga tushirish:
    python server.py
So'ng brauzerda: http://localhost:8000
"""
import os
import threading
from pathlib import Path

import anthropic
import edge_tts
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from jarvis import Jarvis

STATIC_DIR = Path(__file__).parent / "static"
VOICE = os.getenv("JARVIS_VOICE", "uz-UZ-SardorNeural")

app = FastAPI(title="J.A.R.V.I.S.")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Har bir brauzer (session_id) uchun alohida suhbat
_sessions: dict[str, Jarvis] = {}
_locks: dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()


def _get_session(session_id: str) -> tuple[Jarvis, threading.Lock]:
    with _registry_lock:
        if session_id not in _sessions:
            _sessions[session_id] = Jarvis()
            _locks[session_id] = threading.Lock()
        return _sessions[session_id], _locks[session_id]


class ChatIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


class ResetIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=3000)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/chat")
def chat(body: ChatIn) -> dict:
    jarvis, lock = _get_session(body.session_id)
    with lock:  # bitta suhbatga bir vaqtda bitta so'rov
        try:
            answer = jarvis.ask(body.message)
        except anthropic.AuthenticationError:
            raise HTTPException(401, "API kalit noto'g'ri. .env faylidagi ANTHROPIC_API_KEY ni tekshiring.")
        except anthropic.RateLimitError:
            raise HTTPException(429, "So'rovlar limiti tugadi, birozdan keyin urinib ko'ring.")
        except anthropic.APIStatusError as e:
            raise HTTPException(502, f"API xatosi ({e.status_code}): {e.message}")
        except anthropic.APIConnectionError:
            raise HTTPException(503, "Anthropic serveriga ulanib bo'lmadi.")
        except TypeError:  # kalit umuman berilmagan bo'lsa SDK shunday xato beradi
            raise HTTPException(401, "API kalit topilmadi. .env fayliga ANTHROPIC_API_KEY=... deb yozib, serverni qayta ishga tushiring.")
    return {"answer": answer, "actions": jarvis.last_actions}


@app.post("/api/reset")
def reset(body: ResetIn) -> dict:
    with _registry_lock:
        _sessions.pop(body.session_id, None)
        _locks.pop(body.session_id, None)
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
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    print(f"\n🤖 J.A.R.V.I.S. veb sayti: http://localhost:{port}\n")
    uvicorn.run(app, host=host, port=port)
