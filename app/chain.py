"""
AI'lar zanjiri: Gemini -> Groq -> Claude.

Birinchi AI limit/xato bersa, javob boshlanmasidan oldin keyingisiga o'tiladi.
Suhbat xotirada saqlanadi va AI almashganda yangi AI'ga ham uzatiladi.
"""
import logging
import os
import threading
import time
from collections.abc import Iterator

from app.common import Attachment, JarvisError, ToolContext, attachment_note
from app.memory import Store
from app.providers import make_provider

log = logging.getLogger("jarvis.chain")

LABELS = {"gemini": "Gemini", "groq": "Groq", "claude": "Claude"}
KEYS = {
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "groq": ("GROQ_API_KEY",),
    "claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
}
DEFAULT_ORDER = ["gemini", "groq", "claude"]  # avval bepullar
IMAGE_CAPABLE = {"gemini", "claude"}  # rasmni "ko'ra" oladigan AI'lar

# Limiti tugagan / kaliti noto'g'ri AI shu muddat chetlab o'tiladi (barcha suhbatlar uchun umumiy)
COOLDOWN_SECONDS = {429: 10 * 60, 401: 30 * 60}
_cooldown: dict[str, float] = {}
_cooldown_lock = threading.Lock()


def provider_order() -> list[str]:
    """JARVIS_PROVIDERS=gemini,groq,claude — tartib; aks holda kaliti bor AI'lar, bepullari oldin."""
    raw = os.getenv("JARVIS_PROVIDERS") or os.getenv("JARVIS_PROVIDER") or ""
    chosen = [p.strip().lower() for p in raw.split(",") if p.strip().lower() in KEYS]
    if os.getenv("JARVIS_PROVIDER") and not os.getenv("JARVIS_PROVIDERS"):
        chosen += [p for p in DEFAULT_ORDER if p not in chosen]  # eski sozlama: biri oldin, qolgani zaxira
    order = chosen or DEFAULT_ORDER
    with_keys = [p for p in order if any(os.getenv(k) for k in KEYS[p])]
    return with_keys or order[:1]  # kalit umuman yo'q bo'lsa — birinchisi tushunarli xato beradi


def provider_names() -> str:
    return ", ".join(LABELS[p] for p in provider_order())


def reset_cooldowns() -> None:
    with _cooldown_lock:
        _cooldown.clear()


class Assistant:
    """Bitta suhbat (sessiya) uchun Jarvis."""

    def __init__(self, public: bool = False, session_id: str = "local", store: Store | None = None,
                 history_turns: int = 20) -> None:
        self.ctx = ToolContext(public=public, session_id=session_id, store=store)
        self.store = store
        self.order = provider_order()
        self.last_provider = ""
        self._providers: dict = {}
        self._synced: dict[str, int] = {}
        self._transcript: list[tuple[str, str]] = []
        if store is not None:  # server qayta ishga tushgan bo'lsa ham suhbat davom etadi
            self._transcript = [(h["user_text"], h["answer"]) for h in store.history(session_id, history_turns)]

    @property
    def last_actions(self) -> list[str]:
        return self.ctx.actions

    @property
    def last_links(self) -> list[dict]:
        return self.ctx.links

    @property
    def last_images(self) -> list[dict]:
        return self.ctx.images

    def _provider(self, name: str):
        if name not in self._providers:
            self._providers[name] = make_provider(name, self.ctx)
            self._synced[name] = 0
        p = self._providers[name]
        missing = self._transcript[self._synced[name]:]
        if missing:  # boshqa AI javob bergan qismni bu AI'ga ham yetkazamiz
            p.seed(missing)
            self._synced[name] = len(self._transcript)
        return p

    def stream(self, user_text: str, attachments: list[Attachment] | None = None) -> Iterator[str]:
        """Javobni bo'laklab beradi. Tugagach: last_provider / last_actions / last_links tayyor."""
        last_error: JarvisError | None = None
        now = time.time()
        order = self.order
        if any(a.kind == "image" for a in attachments or []):
            order = [p for p in order if p in IMAGE_CAPABLE]
            if not order:
                raise JarvisError(422, "Rasmni tushunish uchun Gemini yoki Claude kaliti kerak (Groq rasm ko'rmaydi).")
        candidates = [p for p in order if _cooldown.get(p, 0) <= now] or order

        for name in candidates:
            self.ctx.reset_turn()
            parts: list[str] = []
            try:
                provider = self._provider(name)
                chunks = provider.stream(user_text, attachments) if attachments else provider.stream(user_text)
                for chunk in chunks:
                    parts.append(chunk)
                    yield chunk
            except Exception as e:  # noqa: BLE001
                err = e if isinstance(e, JarvisError) else JarvisError(502, f"{LABELS[name]}: {type(e).__name__}")
                if parts:  # javob boshlangan edi — boshqa AI'ga o'tib bo'lmaydi
                    raise err from e
                log.warning("%s ishlamadi (%s): %s — keyingi AI'ga o'tilmoqda", LABELS[name], err.status, err.message)
                with _cooldown_lock:
                    _cooldown[name] = time.time() + COOLDOWN_SECONDS.get(err.status, 60)
                last_error = err
                continue

            answer = "".join(parts).strip()
            if not answer:
                answer = "Bajarildi, ser."
                yield answer
            self.last_provider = LABELS[name]
            # Fayllarning o'zi emas, faqat belgisi saqlanadi (boshqa AI'ga o'tganda matn sifatida boradi)
            user_text = (user_text + attachment_note(attachments or [])).strip()
            self._transcript.append((user_text, answer))
            self._synced[name] = len(self._transcript)
            if self.store is not None:
                try:
                    self.store.add_turn(self.ctx.session_id, user_text, answer, self.last_provider)
                except Exception:  # noqa: BLE001 — xotira xatosi javobni buzmasin
                    log.exception("Suhbatni saqlab bo'lmadi")
            return

        if last_error and len(candidates) > 1 and last_error.status == 429:
            raise JarvisError(429, "Ser, barcha bepul AI'larning limiti tugadi. Birozdan keyin urinib ko'ring.")
        raise last_error or JarvisError(503, "Hech qanday AI mavjud emas.")

    def ask(self, user_text: str, attachments: list[Attachment] | None = None) -> str:
        return "".join(self.stream(user_text, attachments)).strip()
