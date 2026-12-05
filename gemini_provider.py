"""
Google Gemini — BEPUL variant (karta kerak emas).
Kalit: https://aistudio.google.com/apikey  ->  GEMINI_API_KEY
"""
import os

from google import genai
from google.genai import errors, types

import tools as T
from common import PUBLIC_NOTE, SYSTEM_PROMPT, JarvisError

# "latest" taxalluslari doim eng yangi bepul Flash modeliga ishora qiladi
MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
# Asosiy modelning bepul limiti tugasa, shunga o'tamiz (limiti kattaroq)
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-flash-lite-latest")


def _to_jarvis_error(e: errors.APIError) -> JarvisError:
    msg = (e.message or "").lower()
    if e.code in (401, 403) or "api key" in msg:
        return JarvisError(401, "Gemini kaliti noto'g'ri yoki ruxsat yo'q. GEMINI_API_KEY ni tekshiring.")
    if e.code == 429:
        return JarvisError(429, "Gemini'ning bepul limiti tugadi, ser. Birozdan keyin (yoki ertaga) urinib ko'ring.")
    return JarvisError(502, f"Gemini xatosi ({e.code}): {e.message}")


class GeminiJarvis:
    def __init__(self, public: bool = False) -> None:
        self.public = public
        self.system = SYSTEM_PROMPT + (PUBLIC_NOTE if public else "")
        self.last_actions: list[str] = []
        self.last_links: list[dict] = []
        self._client = None
        self._chat = None
        self._model = MODEL
        self._search = True  # Google qidiruvi (model qo'llamasa, o'zi o'chadi)
        self._pending: list = []  # chat yaratilishidan oldin kelgan boshqa AI suhbati

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        """Boshqa AI bilan bo'lgan suhbatni tarixga qo'shadi (AI almashganda kontekst yo'qolmasin)."""
        contents = []
        for user_text, answer in pairs:
            contents.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
            contents.append(types.Content(role="model", parts=[types.Part(text=answer)]))
        if self._chat is None:
            self._pending += contents
        else:
            self._new_chat(self._chat.get_history() + contents)

    # ---- Gemini chaqira oladigan funksiyalar (docstring = tavsif) ----
    def _functions(self) -> list:
        def get_datetime() -> str:
            """Hozirgi sana, kun va vaqtni qaytaradi."""
            self.last_actions.append("get_datetime")
            return T.get_datetime()

        def open_website(url: str) -> str:
            """Brauzerda sayt ochadi. url — to'liq manzil (https://...)."""
            self.last_actions.append("open_website")
            if self.public:
                self.last_links.append(T.link_for("open_website", {"url": url}))
                return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi."
            return T.open_website(url)

        def youtube_search(query: str) -> str:
            """YouTube'da musiqa yoki video qidiradi va natijani ochadi."""
            self.last_actions.append("youtube_search")
            if self.public:
                self.last_links.append(T.link_for("youtube_search", {"query": query}))
                return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi."
            return T.youtube_search(query)

        def open_app(app: str) -> str:
            """Kompyuterdagi dasturni ochadi. app: notepad, calculator, explorer, vscode, chrome, paint, cmd, settings yoki task_manager."""
            self.last_actions.append("open_app")
            return T.open_app(app)

        def system_status() -> str:
            """Kompyuter holati: CPU, RAM, disk va batareya foizi."""
            self.last_actions.append("system_status")
            return T.system_status()

        def save_note(text: str) -> str:
            """Foydalanuvchi aytgan eslatmani saqlaydi."""
            self.last_actions.append("save_note")
            return T.save_note(text)

        def read_notes() -> str:
            """Saqlangan eslatmalarni o'qiydi."""
            self.last_actions.append("read_notes")
            return T.read_notes()

        fns = [get_datetime, open_website, youtube_search]
        if not self.public:  # internetdagi saytda server kompyuteriga tegmaymiz
            fns += [open_app, system_status, save_note, read_notes]
        return fns

    def _new_chat(self, history: list | None = None) -> None:
        tool_list: list = self._functions()
        if self._search:
            tool_list.append(types.Tool(google_search=types.GoogleSearch()))
        config = types.GenerateContentConfig(
            system_instruction=self.system,
            tools=tool_list,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=8),
        )
        self._chat = self._client.chats.create(model=self._model, config=config, history=history or [])

    def ask(self, user_text: str) -> str:
        self.last_actions = []
        self.last_links = []
        if self._client is None:
            key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if not key:
                raise JarvisError(401, "GEMINI_API_KEY topilmadi. Bepul kalitni https://aistudio.google.com/apikey dan oling.")
            self._client = genai.Client(api_key=key)
            self._new_chat(self._pending)
            self._pending = []

        response = None
        for _ in range(3):
            try:
                response = self._chat.send_message(user_text)
                break
            except errors.APIError as e:
                history = self._chat.get_history()
                key_problem = "api key" in (e.message or "").lower()
                if e.code == 400 and self._search and not key_problem:
                    # Ba'zi modellar qidiruv + funksiyalarni birga qo'llamaydi: qidiruvsiz qayta urinamiz
                    self._search = False
                    self._new_chat(history)
                    continue
                if e.code == 429 and self._model != FALLBACK_MODEL:
                    self._model = FALLBACK_MODEL  # limiti kattaroq modelga o'tamiz
                    self._new_chat(history)
                    continue
                raise _to_jarvis_error(e) from e
        if response is None:
            raise JarvisError(502, "Gemini javob bermadi, ser. Qayta urinib ko'ring.")

        try:
            meta = response.candidates[0].grounding_metadata
            if meta and meta.web_search_queries:
                self.last_actions.append("web_search")
        except (AttributeError, IndexError, TypeError):
            pass

        return (response.text or "").strip() or "Bajarildi, ser."
