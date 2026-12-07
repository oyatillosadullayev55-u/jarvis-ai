"""Ovoz: nutqni matnga aylantirish (Groq Whisper, zaxira — Gemini) va matnni o'zbekcha ovozga (edge-tts)."""
import asyncio
import logging
import os

from app.common import JarvisError

log = logging.getLogger("jarvis.speech")

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "whisper-large-v3-turbo")
MAX_AUDIO_BYTES = 20 * 1024 * 1024  # Telegram bot ham 20 MB dan katta faylni bermaydi


def _groq_transcribe(audio: bytes, filename: str) -> str:
    import groq

    client = groq.Groq(api_key=os.environ["GROQ_API_KEY"])
    try:
        res = client.audio.transcriptions.create(
            file=(filename, audio), model=WHISPER_MODEL, language="uz", temperature=0.0,
        )
    except groq.BadRequestError:
        # Til ko'rsatmasi qabul qilinmasa — Whisper tilni o'zi aniqlaydi
        res = client.audio.transcriptions.create(file=(filename, audio), model=WHISPER_MODEL, temperature=0.0)
    return (res.text or "").strip()


def _gemini_transcribe(audio: bytes, mime: str) -> str:
    from google import genai
    from google.genai import types

    from app.providers.gemini import _models

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    prompt = ("Bu ovozli xabarni so'zma-so'z, aytilgan tilda matnga aylantir. "
              "Faqat matnni qaytar, izoh yozma. Hech narsa eshitilmasa, bo'sh qaytar.")
    last: Exception | None = None
    for model in _models():
        try:
            res = client.models.generate_content(
                model=model, contents=[types.Part.from_bytes(data=audio, mime_type=mime), prompt],
            )
            return (res.text or "").strip()
        except Exception as e:  # noqa: BLE001 — keyingi modelni sinaymiz
            last = e
    raise last or RuntimeError("Gemini javob bermadi")


def transcribe(audio: bytes, filename: str = "voice.ogg", mime: str = "audio/ogg") -> str:
    """Ovozli xabar matnini qaytaradi. Groq bo'lmasa yoki ishlamasa, Gemini'ga beradi."""
    if not audio:
        raise JarvisError(400, "Ovozli xabar bo'sh.")
    if len(audio) > MAX_AUDIO_BYTES:
        raise JarvisError(413, "Ovozli xabar juda uzun.")
    errors: list[str] = []
    if os.getenv("GROQ_API_KEY"):
        try:
            text = _groq_transcribe(audio, filename)
            if text:
                return text
        except Exception as e:  # noqa: BLE001
            log.warning("Groq Whisper ishlamadi: %s", type(e).__name__)
            errors.append("Groq")
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        try:
            text = _gemini_transcribe(audio, mime)
            if text:
                return text
        except Exception as e:  # noqa: BLE001
            log.warning("Gemini ovozni o'qiy olmadi: %s", type(e).__name__)
            errors.append("Gemini")
    if errors:
        raise JarvisError(502, "Ovozli xabarni tushuna olmadim, ser. Qaytadan, aniqroq gapirib ko'ring.")
    raise JarvisError(401, "Ovozni tushunish uchun GROQ_API_KEY yoki GEMINI_API_KEY kerak.")


async def synthesize_async(text: str, voice: str) -> bytes:
    import edge_tts

    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
    return bytes(audio)


def synthesize(text: str, voice: str) -> bytes:
    """Matnni o'zbekcha ovozga (mp3) aylantiradi — oddiy (sync) kod uchun."""
    return asyncio.run(synthesize_async(text, voice))
