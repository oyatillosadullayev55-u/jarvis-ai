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

from common import PUBLIC_NOTE, SYSTEM_PROMPT, JarvisError  # noqa: E402
from tools import LINK_TOOLS, LOCAL_ONLY_TOOLS, get_tool_definitions, link_for, run_tool  # noqa: E402

MODEL = "claude-opus-5-5"
EXIT_WORDS = {"xayr", "chiqish", "exit", "quit", "stop"}

MAX_TOOL_ROUNDS = 8  # bitta savolda ko'pi bilan shuncha tool aylanishi (xarajatni cheklash)


class Jarvis:
    def __init__(self, public: bool = False) -> None:
        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY ni .env dan oladi
        self.public = public  # True = internetdagi sayt (server kompyuteriga tegmaydi)
        self.tools = get_tool_definitions(public)
        self.system = SYSTEM_PROMPT + (PUBLIC_NOTE if public else "")
        self.messages: list = []
        self.last_actions: list[str] = []  # oxirgi javobda bajarilgan amallar (veb UI uchun)
        self.last_links: list[dict] = []  # public rejimda foydalanuvchiga ko'rsatiladigan havolalar

    def ask(self, user_text: str) -> str:
        """Savolga javob beradi. Xato bo'lsa, suhbat tarixi oldingi holatiga qaytariladi."""
        history_len = len(self.messages)
        try:
            return self._ask(user_text)
        except Exception:
            del self.messages[history_len:]
            raise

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
                        output, is_error = self._run_tool(block.name, dict(block.input))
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

    def _run_tool(self, name: str, args: dict) -> tuple[str, bool]:
        if self.public:
            if name in LOCAL_ONLY_TOOLS:
                return "Bu amal veb saytda mavjud emas.", True
            if name in LINK_TOOLS:
                self.last_links.append(link_for(name, args))
                return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi.", False
        return run_tool(name, args)


def provider_name() -> str:
    """Qaysi AI ishlatiladi: JARVIS_PROVIDER, bo'lmasa qaysi kalit borligiga qarab."""
    name = os.getenv("JARVIS_PROVIDER", "").strip().lower()
    if name in ("gemini", "claude"):
        return name
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        return "gemini"  # bepul variant
    return "claude"


def create_assistant(public: bool = False):
    if provider_name() == "gemini":
        from gemini_provider import GeminiJarvis
        return GeminiJarvis(public=public)
    return Jarvis(public=public)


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
        except JarvisError as e:
            answer = e.message
            if e.status == 401:
                print(f"❌ {answer}")
                return
        except TypeError:
            print("❌ API kalit topilmadi. .env fayliga GEMINI_API_KEY (bepul) yoki ANTHROPIC_API_KEY yozing.")
            return
        except anthropic.AuthenticationError:
            print("❌ API kalit noto'g'ri. .env faylidagi ANTHROPIC_API_KEY ni tekshiring.")
            return
        except anthropic.RateLimitError:
            answer = "Ser, so'rovlar limiti tugadi, birozdan keyin urinib ko'ring."
        except anthropic.APIStatusError as e:
            answer = f"API xatosi ({e.status_code}): {e.message}"
        except anthropic.APIConnectionError:
            answer = "Internetga ulanib bo'lmadi, ser."

        print(f"🤖 JARVIS: {answer}\n")
        if speak:
            speak(answer)

    bye = "Xayr ser, kerak bo'lsam chaqiring."
    print(f"🤖 JARVIS: {bye}")
    if speak:
        speak(bye)


if __name__ == "__main__":
    main()
