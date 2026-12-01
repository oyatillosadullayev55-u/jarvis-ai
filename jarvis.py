"""
J.A.R.V.I.S. — Claude asosidagi shaxsiy yordamchi.

Ishga tushirish:
    python jarvis.py           # matn rejimi
    python jarvis.py --voice   # ovozli rejim (mikrofon + ovoz)
"""
import argparse
import sys

import anthropic
from dotenv import load_dotenv

load_dotenv()

# Windows konsoli emoji va o'zbekcha harflarni chiqara olishi uchun
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from tools import LINK_TOOLS, LOCAL_ONLY_TOOLS, get_tool_definitions, link_for, run_tool  # noqa: E402

MODEL = "claude-opus-5-5"
EXIT_WORDS = {"xayr", "chiqish", "exit", "quit", "stop"}

SYSTEM_PROMPT = """Sen J.A.R.V.I.S. — foydalanuvchining shaxsiy aqlli yordamchisisan (Iron Man'dagi kabi).
Uslubing: xushmuomala, aqlli, biroz hazilkash; foydalanuvchiga "ser" deb murojaat qilasan.
Foydalanuvchi qaysi tilda yozsa, o'sha tilda javob ber (asosan o'zbekcha).
Javoblaring qisqa va aniq bo'lsin (1-3 gap), chunki ular ovoz bilan o'qiladi;
foydalanuvchi batafsil so'rasa, kengroq yoz. Markdown jadvallar ishlatma.
Kompyuterda biror amal kerak bo'lsa, mos toolni chaqir. Yangi ma'lumot (yangiliklar,
ob-havo, kurslar) kerak bo'lsa web_search'dan foydalan. Ro'yxatda yo'q amalni bajara
olmasang, buni ochiq ayt."""

PUBLIC_NOTE = """
Sen hozir internetdagi veb saytda ishlayapsan: foydalanuvchining kompyuterini boshqara olmaysan
(dastur ochish, tizim holati, eslatmalar yo'q). open_website va youtube_search foydalanuvchiga
bosiladigan havola tugmasini ko'rsatadi — shunday deb ayt ("havolani bosing, ser")."""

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


def main() -> None:
    parser = argparse.ArgumentParser(description="J.A.R.V.I.S.")
    parser.add_argument("--voice", action="store_true", help="Ovozli rejim")
    args = parser.parse_args()

    speak = listen = None
    if args.voice:
        from voice import listen, speak

    jarvis = Jarvis()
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
