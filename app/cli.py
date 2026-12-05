"""Terminal rejimi: yozib yoki ovoz bilan gaplashish."""
import argparse
import sys

from app.chain import Assistant, provider_names
from app.common import JarvisError
from app.memory import get_store

EXIT_WORDS = {"xayr", "chiqish", "exit", "quit", "stop"}


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Windows konsoli emoji va o'zbekcha harflar uchun
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="J.A.R.V.I.S.")
    parser.add_argument("--voice", action="store_true", help="Ovozli rejim (mikrofon + ovoz)")
    args = parser.parse_args()

    speak = listen = None
    if args.voice:
        from app.voice import listen, speak

    jarvis = Assistant(public=False, session_id="local-cli", store=get_store())
    greeting = "Salom ser, J.A.R.V.I.S. xizmatingizda. Nima qilamiz?"
    print(f"   (AI: {provider_names()})")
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

        print("🤖 JARVIS: ", end="", flush=True)
        parts = []
        try:
            for chunk in jarvis.stream(user_text):  # javob jonli chiqadi
                parts.append(chunk)
                print(chunk, end="", flush=True)
            print(f"\n   ({jarvis.last_provider})\n")
        except JarvisError as e:
            print(f"\n❌ {e.message}\n")
            if e.status == 401:
                return
            continue
        if speak:
            speak("".join(parts))

    bye = "Xayr ser, kerak bo'lsam chaqiring."
    print(f"🤖 JARVIS: {bye}")
    if speak:
        speak(bye)
