"""
Telegram bot: Jarvis bilan Telegram'da gaplashish — matn, ovozli xabar, rasm va fayllar.

Ishlash tartibi (webhook): Telegram har bir xabarni /telegram/webhook ga yuboradi, server darhol
"qabul qildim" deydi va javobni fonda tayyorlaydi. Javob jonli chiqadi: xabar har ~1 soniyada yangilanadi.

Sozlamalar:
    TELEGRAM_BOT_TOKEN       @BotFather bergan token (maxfiy)
    TELEGRAM_ALLOWED_USERS   botdan foydalanishi mumkin bo'lgan Telegram ID'lar, vergul bilan
"""
import base64
import hashlib
import html
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests

from app.common import JarvisError
from app.files import parse_attachments
from app.speech import synthesize, transcribe

log = logging.getLogger("jarvis.telegram")

API = "https://api.telegram.org"
MAX_MSG = 4000  # Telegram chegarasi 4096
EDIT_EVERY = 1.2  # jonli javobda xabarni necha soniyada bir yangilash
TIMEOUT = 30


class TelegramError(Exception):
    pass


# --------------------------------------------------------------------------- Markdown -> Telegram HTML
def md_to_tg_html(text: str) -> str:
    """Jarvis javobidagi Markdown'ni Telegram tushunadigan xavfsiz HTML'ga o'giradi."""
    out: list[str] = []
    parts = re.split(r"```[a-zA-Z0-9_+-]*\n?(.*?)```", text, flags=re.S)
    for i, part in enumerate(parts):
        if i % 2 == 1:  # kod bloki
            out.append(f"<pre>{html.escape(part.rstrip())}</pre>")
            continue
        s = html.escape(part, quote=False)
        s = re.sub(r"^\s*#{1,6}\s+(.+)$", r"<b>\1</b>", s, flags=re.M)
        s = re.sub(r"^(\s*)[-*•]\s+", r"\1• ", s, flags=re.M)
        s = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<![*\w])\*([^*\n]+?)\*(?![*\w])", r"<i>\1</i>", s)
        s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
                   lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', s)
        out.append(s)
    return "".join(out).strip()


def split_message(text: str, limit: int = MAX_MSG) -> list[str]:
    """Uzun matnni qator chegaralarida Telegram sig'adigan bo'laklarga bo'ladi."""
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        chunks.append(text)
    return chunks or [""]


def speech_summary(text: str, limit: int = 600) -> str:
    """Ovozli javob uchun: birinchi xatbosh, Markdown belgilarsiz."""
    first = re.split(r"\n\s*\n|\n\s*#", text.strip())[0]
    first = re.sub(r"```.*?```|https?://\S+|[*_#`>\[\]]", " ", first, flags=re.S)
    first = " ".join(first.split())
    if len(first) <= limit:
        return first
    cut = first[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: end + 1] if end > 150 else cut + "…"


# --------------------------------------------------------------------------- bot
class TelegramBot:
    def __init__(self, token: str, sessions: Any, limiter: Any, store: Any, voice: str,
                 allowed_users: set[int], api_base: str = API) -> None:
        self.token = token
        self.sessions = sessions
        self.limiter = limiter
        self.store = store
        self.voice = voice
        self.allowed = allowed_users
        self.api_base = api_base
        # Webhook maxfiy kaliti tokendan hosil qilinadi: alohida sozlash shart emas
        self.secret = hashlib.sha256(f"jarvis-webhook:{token}".encode()).hexdigest()[:48]
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tg")
        self._seen: dict[int, float] = {}
        self._seen_lock = threading.Lock()

    # ---- Telegram API
    def api(self, method: str, files: dict | None = None, **params: Any) -> Any:
        try:
            r = requests.post(f"{self.api_base}/bot{self.token}/{method}", data=params if files else None,
                              json=None if files else params, files=files, timeout=TIMEOUT)
            data = r.json()
        except (requests.RequestException, ValueError) as e:
            # Xatoni token bilan birga logga yozmaymiz (URL ichida token bor)
            raise TelegramError(f"{method}: {type(e).__name__}") from None
        if not data.get("ok"):
            raise TelegramError(f"{method}: {data.get('description', 'xato')}")
        return data.get("result")

    def download(self, file_id: str) -> bytes:
        info = self.api("getFile", file_id=file_id)
        try:
            r = requests.get(f"{self.api_base}/file/bot{self.token}/{info['file_path']}", timeout=60)
            r.raise_for_status()
        except requests.RequestException as e:
            raise TelegramError(f"download: {type(e).__name__}") from None
        return r.content

    def setup_webhook(self, base_url: str) -> None:
        url = base_url.rstrip("/") + "/telegram/webhook"
        try:
            self.api("setWebhook", url=url, secret_token=self.secret,
                     allowed_updates=["message"], drop_pending_updates=False)
            self.api("setMyCommands", commands=[
                {"command": "start", "description": "Boshlash"},
                {"command": "new", "description": "Yangi suhbat"},
                {"command": "help", "description": "Nimalar qila olaman"},
            ])
            log.info("Telegram webhook o'rnatildi: %s", url)
        except TelegramError as e:
            log.error("Telegram webhook o'rnatilmadi: %s", e)

    # ---- kiruvchi xabarlar
    def handle_update(self, update: dict) -> None:
        """Webhook'dan keladi: darhol qaytadi, ishni fonda bajaradi."""
        uid = update.get("update_id")
        if isinstance(uid, int):
            with self._seen_lock:  # Telegram bir xabarni qayta yuborsa, ikki marta javob bermaymiz
                now = time.time()
                if uid in self._seen:
                    return
                self._seen = {k: t for k, t in self._seen.items() if now - t < 600}
                self._seen[uid] = now
        self._pool.submit(self._safe_process, update)

    def _safe_process(self, update: dict) -> None:
        try:
            self.process(update)
        except Exception:  # noqa: BLE001
            log.exception("Telegram xabarini qayta ishlashda xato")

    def process(self, update: dict) -> None:
        msg = update.get("message")
        if not msg or msg.get("chat", {}).get("type") != "private":
            return  # faqat shaxsiy suhbatlar
        chat_id = msg["chat"]["id"]
        user_id = msg.get("from", {}).get("id", 0)

        if user_id not in self.allowed:
            self._reply_not_allowed(chat_id, user_id)
            return

        text = (msg.get("text") or msg.get("caption") or "").strip()
        if text.startswith("/"):
            self._command(chat_id, user_id, text.split()[0].split("@")[0].lower())
            return

        try:
            self.limiter.check(f"tg:{user_id}")
        except Exception as e:  # HTTPException: limit tugagan
            self.send(chat_id, f"⏳ {getattr(e, 'detail', 'Limit tugadi')}")
            return

        self._typing(chat_id)
        attachments = []
        by_voice = False
        try:
            if msg.get("voice") or msg.get("audio") or msg.get("video_note"):
                media = msg.get("voice") or msg.get("audio") or msg.get("video_note")
                audio = self.download(media["file_id"])
                mime = media.get("mime_type") or ("video/mp4" if msg.get("video_note") else "audio/ogg")
                heard = transcribe(audio, "voice.ogg", mime)
                if not heard:
                    self.send(chat_id, "🎙 Hech narsa eshitmadim, ser. Qaytadan gapirib ko'ring.")
                    return
                self.send(chat_id, f"🎙 <i>{html.escape(heard)}</i>", parse_mode="HTML")
                text = f"{text}\n{heard}".strip()
                by_voice = True
            elif msg.get("photo"):
                photo = msg["photo"][-1]  # eng katta o'lcham
                data = self.download(photo["file_id"])
                attachments = parse_attachments([{"name": "rasm.jpg", "mime": "image/jpeg",
                                                  "data_b64": base64.b64encode(data).decode()}])
            elif msg.get("document"):
                doc = msg["document"]
                data = self.download(doc["file_id"])
                attachments = parse_attachments([{"name": doc.get("file_name", "fayl"),
                                                  "mime": doc.get("mime_type", ""),
                                                  "data_b64": base64.b64encode(data).decode()}])
        except JarvisError as e:
            self.send(chat_id, f"⚠ {e.message}")
            return
        except TelegramError:
            self.send(chat_id, "⚠ Faylni Telegram'dan yuklab bo'lmadi (20 MB dan kichik bo'lishi kerak).")
            return

        if not text and not attachments:
            self.send(chat_id, "Ser, matn, ovozli xabar, rasm yoki fayl yuboring.")
            return
        self._answer(chat_id, user_id, text, attachments, by_voice)

    def _reply_not_allowed(self, chat_id: int, user_id: int) -> None:
        if not self.allowed:
            self.send(chat_id, (
                "👋 Salom! Bot hali sozlanmagan.\n\n"
                f"Sizning Telegram ID'ingiz: <code>{user_id}</code>\n\n"
                "Uni Render'dagi <b>TELEGRAM_ALLOWED_USERS</b> sozlamasiga yozing — shundan keyin men "
                "faqat sizga xizmat qilaman."), parse_mode="HTML")
        else:
            self.send(chat_id, (
                "Kechirasiz, bu shaxsiy yordamchi.\n"
                f"Sizning ID: <code>{user_id}</code> — egasidan uni qo'shishini so'rang."), parse_mode="HTML")

    def _command(self, chat_id: int, user_id: int, cmd: str) -> None:
        if cmd in ("/start", "/help"):
            self.send(chat_id, (
                "🤖 <b>J.A.R.V.I.S.</b> xizmatingizda, ser!\n\n"
                "• Istalgan savol yoki mavzuni yozing — batafsil tushuntiraman\n"
                "• 🎙 Ovozli xabar yuboring — eshitib, ovoz bilan javob beraman\n"
                "• 🖼 Rasm yuboring — unda nima borligini aytaman\n"
                "• 📄 PDF, Word yoki matn fayl yuboring — o'qib, tahlil qilaman\n"
                "• 🔗 Havola tashlang — sahifani o'qib beraman\n"
                "• 🎨 «Mushuk rasmini chiz» — rasm chizaman\n"
                "• 🌤 Ob-havo, 💱 valyuta kursi, 🧮 hisob-kitob\n\n"
                "/new — yangi suhbat boshlash"), parse_mode="HTML")
        elif cmd == "/new":
            sid = f"tg-{chat_id}"
            self.sessions.drop(sid)
            self.store.clear_session(sid)
            self.send(chat_id, "🧹 Yangi suhbat boshlandi, ser.")
        elif cmd == "/id":
            self.send(chat_id, f"Sizning Telegram ID: <code>{user_id}</code>", parse_mode="HTML")
        else:
            self.send(chat_id, "Bunday buyruqni bilmayman. /help ni bosing.")

    # ---- javob (jonli)
    def _answer(self, chat_id: int, user_id: int, text: str, attachments: list, by_voice: bool) -> None:
        assistant, lock = self.sessions.get(f"tg-{chat_id}")
        if not lock.acquire(timeout=120):
            self.send(chat_id, "⏳ Oldingi javob hali tugamadi, ser.")
            return
        try:
            placeholder = self.send(chat_id, "⏳ O'ylayapman...")
            msg_id = placeholder.get("message_id") if placeholder else None
            answer, last_edit, shown = "", time.time(), ""
            try:
                for chunk in assistant.stream(text, attachments or None):
                    answer += chunk
                    if msg_id and time.time() - last_edit >= EDIT_EVERY:
                        preview = answer[:MAX_MSG - 2] + " ▌"
                        if preview != shown:
                            self._edit(chat_id, msg_id, preview)
                            shown, last_edit = preview, time.time()
            except JarvisError as e:
                self._finish(chat_id, msg_id, f"⚠ {e.message}", plain=True)
                return
            answer = answer.strip() or "Bajarildi, ser."
            self._finish(chat_id, msg_id, answer)

            for im in assistant.last_images:
                try:
                    self.api("sendPhoto", chat_id=chat_id, photo=im["url"], caption=im.get("alt", "")[:200])
                except TelegramError:
                    self.send(chat_id, f"🎨 Rasm: {im['url']}")
            if assistant.last_links:
                buttons = [[{"text": ln["title"][:60], "url": ln["url"]}] for ln in assistant.last_links[:5]]
                self.send(chat_id, "🔗 Havolalar:", reply_markup={"inline_keyboard": buttons})
            if by_voice:
                self._voice_reply(chat_id, answer)
        finally:
            lock.release()

    def _finish(self, chat_id: int, msg_id: int | None, answer: str, plain: bool = False) -> None:
        """Yakuniy javob: chiroyli formatda; Telegram qabul qilmasa — oddiy matn."""
        parts = split_message(answer)
        for i, part in enumerate(parts):
            formatted = part if plain else md_to_tg_html(part)
            mode = None if plain else "HTML"
            ok = (self._edit(chat_id, msg_id, formatted, mode) if (i == 0 and msg_id)
                  else bool(self.send(chat_id, formatted, parse_mode=mode)))
            if not ok and not plain:  # HTML xato bo'lsa — oddiy matn
                if i == 0 and msg_id:
                    self._edit(chat_id, msg_id, part)
                else:
                    self.send(chat_id, part)

    def _voice_reply(self, chat_id: int, answer: str) -> None:
        summary = speech_summary(answer)
        if not summary:
            return
        try:
            mp3 = synthesize(summary, self.voice)
            self.api("sendAudio", files={"audio": ("jarvis.mp3", mp3, "audio/mpeg")},
                     chat_id=chat_id, title="Jarvis", performer="J.A.R.V.I.S.")
        except Exception as e:  # noqa: BLE001 — ovoz chiqmasa ham matn javob yetkazilgan
            log.warning("Ovozli javob yuborilmadi: %s", type(e).__name__)

    # ---- yordamchilar
    def send(self, chat_id: int, text: str, **params: Any) -> dict | None:
        params = {k: v for k, v in params.items() if v is not None}
        try:
            return self.api("sendMessage", chat_id=chat_id, text=text[:4096],
                            disable_web_page_preview=True, **params)
        except TelegramError as e:
            log.warning("sendMessage xato: %s", e)
            return None

    def _edit(self, chat_id: int, msg_id: int, text: str, parse_mode: str | None = None) -> bool:
        params = {"chat_id": chat_id, "message_id": msg_id, "text": text[:4096], "disable_web_page_preview": True}
        if parse_mode:
            params["parse_mode"] = parse_mode
        try:
            self.api("editMessageText", **params)
            return True
        except TelegramError as e:
            return "not modified" in str(e)

    def _typing(self, chat_id: int) -> None:
        try:
            self.api("sendChatAction", chat_id=chat_id, action="typing")
        except TelegramError:
            pass


def parse_allowed(raw: str) -> set[int]:
    out = set()
    for part in re.split(r"[,\s]+", raw or ""):
        if part.strip().lstrip("-").isdigit():
            out.add(int(part))
    return out
