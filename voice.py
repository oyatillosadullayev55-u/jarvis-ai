"""Ovoz: eshitish (mikrofon -> matn) va gapirish (matn -> ovoz)."""
import asyncio
import os
import re
import tempfile

import edge_tts
import pygame
import speech_recognition as sr

VOICE = os.getenv("JARVIS_VOICE", "uz-UZ-SardorNeural")  # o'zbekcha erkak ovozi
LISTEN_LANG = os.getenv("JARVIS_LISTEN_LANG", "uz-UZ")

_recognizer = sr.Recognizer()
_recognizer.pause_threshold = 0.8
pygame.mixer.init()


def _clean_for_speech(text: str) -> str:
    # Markdown belgilari va havolalarni ovozda o'qimaslik uchun olib tashlaymiz
    text = re.sub(r"https?://\S+", "", text)
    return re.sub(r"[*_#`>\[\]]", "", text).strip()


def speak(text: str) -> None:
    text = _clean_for_speech(text)
    if not text:
        return
    path = os.path.join(tempfile.gettempdir(), "jarvis_tts.mp3")
    try:
        pygame.mixer.music.unload()
        asyncio.run(edge_tts.Communicate(text, VOICE).save(path))
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(100)
    except Exception as e:
        print(f"(Ovoz chiqarishda xato: {e})")


def listen(timeout: int = 8) -> str | None:
    """Mikrofondan bir gapni eshitadi va matnga aylantiradi."""
    with sr.Microphone() as source:
        _recognizer.adjust_for_ambient_noise(source, duration=0.4)
        print("🎙  Eshityapman...")
        try:
            audio = _recognizer.listen(source, timeout=timeout, phrase_time_limit=15)
        except sr.WaitTimeoutError:
            return None
    try:
        return _recognizer.recognize_google(audio, language=LISTEN_LANG)
    except sr.UnknownValueError:
        return None
    except sr.RequestError as e:
        print(f"(Nutqni tanish xizmatida xato: {e})")
        return None
