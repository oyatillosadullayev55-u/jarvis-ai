"""
Google Gemini — BEPUL asosiy variant (karta kerak emas).
Kalit: https://aistudio.google.com/apikey  ->  GEMINI_API_KEY
"""
import os
from collections.abc import Iterator

from google import genai
from google.genai import errors, types

from app.common import Attachment, JarvisError, ToolContext, system_prompt
from app.tools import available_tools, execute_tool

# Modellar zanjiri: eng aqllisidan boshlab. Biri topilmasa (404) yoki limiti tugasa (429),
# keyingisiga o'tiladi. Har bir modelning bepul limiti alohida. GEMINI_MODELS bilan o'zgartiriladi.
DEFAULT_MODELS = ["gemini-3.8-flash", "gemini-3-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def _models() -> list[str]:
    custom = [m.strip() for m in os.getenv("GEMINI_MODELS", "").split(",") if m.strip()]
    legacy = [m for m in (os.getenv("GEMINI_MODEL"), os.getenv("GEMINI_FALLBACK_MODEL")) if m]
    models = custom or legacy + DEFAULT_MODELS
    return list(dict.fromkeys(models))  # tartibni saqlab, takrorlarni olib tashlaymiz


MAX_TOOL_ROUNDS = 8


def _to_error(e: errors.APIError) -> JarvisError:
    msg = (e.message or "").lower()
    if e.code in (401, 403) or "api key" in msg:
        return JarvisError(401, "Gemini kaliti noto'g'ri yoki ruxsat yo'q. GEMINI_API_KEY ni tekshiring.")
    if e.code == 429:
        return JarvisError(429, "Gemini'ning bepul limiti tugadi.")
    return JarvisError(502, f"Gemini xatosi ({e.code}).")


class GeminiProvider:
    label = "Gemini"
    supports_images = True

    def __init__(self, ctx: ToolContext) -> None:
        self.ctx = ctx
        self.history: list[types.Content] = []
        self._client = None
        self._models = _models()
        self._model_index = 0
        # Google qidiruvi (model funksiyalar bilan birga qo'llamasa, o'zi o'chadi).
        # Bepul tarifda qidiruv limiti 0 bo'lishi mumkin — GEMINI_SEARCH=0 bilan butunlay o'chiriladi.
        self._search = os.getenv("GEMINI_SEARCH", "1") != "0"

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        for user_text, answer in pairs:
            self.history.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
            self.history.append(types.Content(role="model", parts=[types.Part(text=answer)]))

    def _config(self) -> types.GenerateContentConfig:
        decls = [
            types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters)
            for t in available_tools(self.ctx.public)
        ]
        tools = [types.Tool(function_declarations=decls)]
        if self._search:
            tools.append(types.Tool(google_search=types.GoogleSearch()))
        return types.GenerateContentConfig(
            system_instruction=system_prompt(self.ctx.public),
            tools=tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    @property
    def model(self) -> str:
        return self._models[self._model_index]

    def _next_model(self) -> bool:
        if self._model_index + 1 < len(self._models):
            self._model_index += 1
            return True
        return False

    def _open_stream(self, contents: list):
        """Oqimni ochadi; qidiruv yoki model muammosida moslashib qayta urinadi."""
        for _ in range(len(self._models) * 2 + 2):
            try:
                it = self._client.models.generate_content_stream(
                    model=self.model, contents=contents, config=self._config()
                )
                first = next(it, None)  # xatolar odatda birinchi bo'lakda chiqadi
                return first, it
            except errors.APIError as e:
                key_problem = "api key" in (e.message or "").lower()
                # 400: model qidiruvni funksiyalar bilan birga qo'llamaydi;
                # 429: bepul tarifda Google qidiruvi limiti 0 bo'lishi mumkin — avval qidiruvsiz urinamiz
                if e.code in (400, 429) and self._search and not key_problem:
                    self._search = False
                    continue
                # 404: model nomi eskirgan; 429: limiti tugagan; 500/503: model hozir band — keyingi model
                if e.code in (404, 429, 500, 503) and self._next_model():
                    continue
                raise _to_error(e) from e
        raise JarvisError(502, "Gemini javob bermadi.")

    def stream(self, user_text: str, attachments: list[Attachment] | None = None) -> Iterator[str]:
        if self._client is None:
            key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if not key:
                raise JarvisError(401, "GEMINI_API_KEY topilmadi.")
            self._client = genai.Client(api_key=key)

        parts = [types.Part(text=user_text or "Shu faylni ko'rib chiq.")]
        for a in attachments or []:
            if a.kind in ("image", "pdf"):  # Gemini rasm va PDF'ni o'zi "ko'radi"
                parts.append(types.Part(text=f"[Yuklangan fayl: {a.name}]"))
                parts.append(types.Part.from_bytes(data=a.data, mime_type=a.mime))
            else:
                parts.append(types.Part(text=a.as_text_block()))
        turn = [types.Content(role="user", parts=parts)]
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                first, it = self._open_stream(self.history + turn)
                model_parts: list[types.Part] = []
                calls: list[types.FunctionCall] = []
                chunks = [first] if first is not None else []
                for chunk in _chain(chunks, it):
                    cand = (chunk.candidates or [None])[0]
                    if cand is None or cand.content is None:
                        continue
                    meta = cand.grounding_metadata
                    if meta and meta.web_search_queries and "web_search" not in self.ctx.actions:
                        self.ctx.actions.append("web_search")
                    for part in cand.content.parts or []:
                        model_parts.append(part)
                        if part.function_call:
                            calls.append(part.function_call)
                        elif part.text and not part.thought:
                            yield part.text
                turn.append(types.Content(role="model", parts=model_parts or [types.Part(text="")]))
                if not calls:
                    self.history += turn
                    return
                responses = []
                for call in calls:
                    output, is_error = execute_tool(self.ctx, call.name, dict(call.args or {}))
                    key = "error" if is_error else "result"
                    responses.append(types.Part.from_function_response(name=call.name, response={key: output}))
                turn.append(types.Content(role="user", parts=responses))
            yield "\n(vazifa juda ko'p qadam talab qildi)"
        except errors.APIError as e:  # oqim o'rtasidagi xato
            raise _to_error(e) from e


def _chain(first: list, rest) -> Iterator:
    yield from first
    yield from rest
