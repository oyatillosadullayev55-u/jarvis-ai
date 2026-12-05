"""
J.A.R.V.I.S. — shaxsiy AI yordamchi (Gemini — bepul, yoki Claude).

Ishga tushirish:
    python jarvis.py           # matn rejimi
    python jarvis.py --voice   # ovozli rejim (mikrofon + ovoz)
"""
import argparse
import os
import sys

import anthropic
from dotenv import load_dotenv

load_dotenv()

# Windows konsoli emoji va o'zbekcha harflarni chiqara olishi uchun
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import threading  # noqa: E402
import time  # noqa: E402

from common import PUBLIC_NOTE, SYSTEM_PROMPT, JarvisError  # noqa: E402
from tools import execute_tool, get_tool_definitions  # noqa: E402

MODEL = "claude-opus-5-5"
EXIT_WORDS = {"xayr", "chiqish", "exit", "quit", "stop"}

MAX_TOOL_ROUNDS = 8  # bitta savolda ko'pi bilan shuncha tool aylanishi (xarajatni cheklash)


class Jarvis:
    """Claude (pullik) yordamchisi."""

    def __init__(self, public: bool = False) -> None:
        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY ni .env dan oladi
        self.public = public  # True = internetdagi sayt (server kompyuteriga tegmaydi)
        self.tools = get_tool_definitions(public)
        self.system = SYSTEM_PROMPT + (PUBLIC_NOTE if public else "")
        self.messages: list = []
        self.last_actions: list[str] = []  # oxirgi javobda bajarilgan amallar (veb UI uchun)
        self.last_links: list[dict] = []  # public rejimda foydalanuvchiga ko'rsatiladigan havolalar

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        """Boshqa AI bilan bo'lgan suhbatni tarixga qo'shadi."""
        for user_text, answer in pairs:
            self.messages += [{"role": "user", "content": user_text}, {"role": "assistant", "content": answer}]

    def ask(self, user_text: str) -> str:
        """Savolga javob beradi. Xato bo'lsa, suhbat tarixi oldingi holatiga qaytariladi."""
        history_len = len(self.messages)
        try:
            return self._ask(user_text)
        except Exception as e:
            del self.messages[history_len:]
            raise _claude_error(e) from e

    def _ask(self, user_text: str) -> str:
        self.last_actions = []
        self.last_links = []
        self.messages.append({"role": "user", "content": user_text})

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=self.system,
                tools=self.tools,
                messages=self.messages,
                output_config={"effort": "low"},  # tez javob uchun; murakkab ishlar uchun "medium"
                # Model so'rovni rad etsa, server avtomatik boshqa modelga o'tkazadi
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            # Javobni to'liq (thinking bloklari bilan) tarixga qo'shamiz
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "refusal":
                return "Kechirasiz ser, bu so'rovni bajara olmayman."

            for block in response.content:
                if block.type == "server_tool_use" and block.name == "web_search":
                    self.last_actions.append("web_search")

            if response.stop_reason == "pause_turn":
                continue  # server tool (web_search) davom etishi uchun qayta yuboramiz

            if response.stop_reason == "tool_use":
                results = []
                for block in response.content:
                    if block.type == "tool_use":
                        print(f"   ⚙  {block.name}({block.input})")
                        self.last_actions.append(block.name)
                        output, is_error = execute_tool(block.name, dict(block.input), self.public, self.last_links)
                        results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": output,
                            "is_error": is_error,
                        })
                self.messages.append({"role": "user", "content": results})
                continue

            text = "".join(b.text for b in response.content if b.type == "text").strip()
            if response.stop_reason == "max_tokens":
                text += "\n(javob uzun bo'lgani uchun kesildi)"
            return text or "Bajarildi, ser."

        return "Ser, bu vazifa juda ko'p qadam talab qildi, iltimos savolni soddaroq qilib bering."


def _claude_error(e: Exception) -> Exception:
    """Claude xatolarini umumiy JarvisError'ga o'giradi (AI zanjiri keyingisiga o'ta olishi uchun)."""
    if isinstance(e, JarvisError):
        return e
    if isinstance(e, anthropic.AuthenticationError):
        return JarvisError(401, "Claude kaliti noto'g'ri. ANTHROPIC_API_KEY ni tekshiring.")
    if isinstance(e, TypeError):  # kalit umuman berilmagan
        return JarvisError(401, "ANTHROPIC_API_KEY topilmadi.")
    if isinstance(e, anthropic.RateLimitError):
        return JarvisError(429, "Claude limiti tugadi.")
    if isinstance(e, anthropic.APIStatusError):
        return JarvisError(502, f"Claude xatosi ({e.status_code}): {e.message}")
    if isinstance(e, anthropic.APIConnectionError):
        return JarvisError(503, "Anthropic serveriga ulanib bo'lmadi.")
    return e


# ---------------------------------------------------------------------------
# AI'lar zanjiri: birinchisining limiti tugasa, avtomatik keyingisiga o'tadi
# ---------------------------------------------------------------------------
PROVIDER_LABELS = {"gemini": "Gemini", "groq": "Groq", "claude": "Claude"}
PROVIDER_KEYS = {
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "groq": ("GROQ_API_KEY",),
    "claude": ("ANTHROPIC_API_KEY",),
}
DEFAULT_ORDER = ["gemini", "groq", "claude"]  # avval bepullar

# Limiti tugagan AI shu vaqtgacha chetlab o'tiladi (barcha suhbatlar uchun umumiy)
COOLDOWN_SECONDS = {429: 10 * 60, 401: 30 * 60}
_cooldown: dict[str, float] = {}
_cooldown_lock = threading.Lock()


def provider_order() -> list[str]:
    """Qaysi AI'lar va qaysi tartibda ishlatiladi.

    JARVIS_PROVIDERS=gemini,groq,claude — tartibni o'zingiz belgilaysiz.
    Aks holda: kaliti bor AI'lar, avval bepullari.
    """
    raw = os.getenv("JARVIS_PROVIDERS") or os.getenv("JARVIS_PROVIDER") or ""
    chosen = [p.strip().lower() for p in raw.split(",") if p.strip().lower() in PROVIDER_KEYS]
    if os.getenv("JARVIS_PROVIDER") and not os.getenv("JARVIS_PROVIDERS"):
        # eski sozlama: bitta AI birinchi, qolganlari zaxira
        chosen += [p for p in DEFAULT_ORDER if p not in chosen]
    order = chosen or DEFAULT_ORDER
    with_keys = [p for p in order if any(os.getenv(k) for k in PROVIDER_KEYS[p])]
    return with_keys or order[:1]  # hech qaysi kalit bo'lmasa — birinchisi tushunarli xato beradi


def provider_name() -> str:
    return ", ".join(PROVIDER_LABELS[p] for p in provider_order())


def _make(name: str, public: bool):
    if name == "gemini":
        from gemini_provider import GeminiJarvis
        return GeminiJarvis(public=public)
    if name == "groq":
        from groq_provider import GroqJarvis
        return GroqJarvis(public=public)
    return Jarvis(public=public)


class ChainJarvis:
    """Bir nechta AI ustidan yordamchi: limit tugasa yoki xato bo'lsa, keyingi AI javob beradi."""

    def __init__(self, public: bool = False) -> None:
        self.public = public
        self.order = provider_order()
        self.last_actions: list[str] = []
        self.last_links: list[dict] = []
        self.last_provider = ""
        self._instances: dict = {}
        self._synced: dict[str, int] = {}  # har bir AI suhbatning qaysi qismini biladi
        self._transcript: list[tuple[str, str]] = []

    def _get(self, name: str):
        if name not in self._instances:
            self._instances[name] = _make(name, self.public)
            self._synced[name] = 0
        inst = self._instances[name]
        missing = self._transcript[self._synced[name]:]
        if missing:  # boshqa AI javob bergan qismni bu AI'ga ham yetkazamiz
            inst.seed(missing)
            self._synced[name] = len(self._transcript)
        return inst

    def ask(self, user_text: str) -> str:
        last_error = None
        now = time.time()
        candidates = [p for p in self.order if _cooldown.get(p, 0) <= now] or self.order
        for name in candidates:
            inst = self._get(name)
            try:
                answer = inst.ask(user_text)
            except Exception as e:  # noqa: BLE001 — har qanday nosozlikda keyingi AI'ga o'tamiz
                if not isinstance(e, JarvisError):
                    e = JarvisError(502, f"{PROVIDER_LABELS[name]} kutilmagan xato: {type(e).__name__}")
                last_error = e
                print(f"   ↪  {PROVIDER_LABELS[name]}: {e.message} — keyingi AI'ga o'tilmoqda")
                wait = COOLDOWN_SECONDS.get(e.status, 60)
                with _cooldown_lock:
                    _cooldown[name] = time.time() + wait
                continue
            self.last_actions = inst.last_actions
            self.last_links = inst.last_links
            self.last_provider = PROVIDER_LABELS[name]
            self._transcript.append((user_text, answer))
            self._synced[name] = len(self._transcript)
            return answer

        if last_error and len(candidates) > 1 and last_error.status == 429:
            raise JarvisError(429, "Ser, barcha bepul AI'larning limiti tugadi. Birozdan keyin urinib ko'ring.")
        raise last_error or JarvisError(503, "Hech qanday AI mavjud emas.")


def create_assistant(public: bool = False) -> ChainJarvis:
    return ChainJarvis(public=public)


def main() -> None:
    parser = argparse.ArgumentParser(description="J.A.R.V.I.S.")
    parser.add_argument("--voice", action="store_true", help="Ovozli rejim")
    args = parser.parse_args()

    speak = listen = None
    if args.voice:
        from voice import listen, speak

    jarvis = create_assistant()
    print(f"   (AI: {provider_name()})")
    greeting = "Salom ser, J.A.R.V.I.S. xizmatingizda. Nima qilamiz?"
    print(f"\n🤖 JARVIS: {greeting}\n   (chiqish uchun: 'xayr')\n")
    if speak:
        speak(greeting)

    while True:
        try:
            if listen:
                user_text = listen()
                if not user_text:
                    continue
                print(f"👤 Siz: {user_text}")
            else:
                user_text = input("👤 Siz: ").strip()
                if not user_text:
                    continue
        except (KeyboardInterrupt, EOFError):
            break

        if user_text.lower().strip(" .!") in EXIT_WORDS:
            break

        try:
            answer = jarvis.ask(user_text)
            print(f"   (javob berdi: {jarvis.last_provider})")
        except JarvisError as e:
            answer = e.message
            if e.status == 401:
                print(f"❌ {answer}")
                return

        print(f"🤖 JARVIS: {answer}\n")
        if speak:
            speak(answer)

    bye = "Xayr ser, kerak bo'lsam chaqiring."
    print(f"🤖 JARVIS: {bye}")
    if speak:
        speak(bye)


if __name__ == "__main__":
    main()
