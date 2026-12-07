"""
Groq — ikkinchi BEPUL variant (karta kerak emas, juda tez).
Kalit: https://console.groq.com/keys  ->  GROQ_API_KEY
"""
import json
import os
from collections.abc import Iterator

import groq

from app.common import Attachment, JarvisError, ToolContext, system_prompt
from app.tools import execute_tool, openai_tools

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b")
MAX_TOOL_ROUNDS = 8
MAX_HISTORY = 40  # bepul tarifda token limiti kichik: eski xabarlarni qisqartiramiz


class GroqProvider:
    label = "Groq"
    supports_images = False  # gpt-oss faqat matnni tushunadi: PDF/Word matni beriladi, rasm — yo'q

    def __init__(self, ctx: ToolContext) -> None:
        self.ctx = ctx
        self.messages: list = []
        self._client = None
        self._model = MODEL
        self._search = True  # Groq'ning o'z internet qidiruvi (qo'llanmasa, o'zi o'chadi)

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        for user_text, answer in pairs:
            self.messages += [{"role": "user", "content": user_text}, {"role": "assistant", "content": answer}]

    def _open(self, messages: list):
        for _ in range(3):
            tools = openai_tools(self.ctx.public) + ([{"type": "browser_search"}] if self._search else [])
            try:
                return self._client.chat.completions.create(
                    model=self._model,
                    messages=[{"role": "system", "content": system_prompt(self.ctx.public)}] + messages,
                    tools=tools,
                    tool_choice="auto",
                    max_completion_tokens=8192,
                    stream=True,
                )
            except groq.AuthenticationError as e:
                raise JarvisError(401, "Groq kaliti noto'g'ri. GROQ_API_KEY ni tekshiring.") from e
            except groq.RateLimitError as e:
                if self._model != FALLBACK_MODEL:
                    self._model = FALLBACK_MODEL
                    continue
                raise JarvisError(429, "Groq'ning bepul limiti tugadi.") from e
            except groq.BadRequestError as e:
                if self._search:
                    self._search = False
                    continue
                raise JarvisError(502, "Groq so'rovni qabul qilmadi.") from e
            except groq.APIStatusError as e:
                raise JarvisError(502, f"Groq xatosi ({e.status_code}).") from e
            except groq.APIConnectionError as e:
                raise JarvisError(503, "Groq serveriga ulanib bo'lmadi.") from e
        raise JarvisError(502, "Groq javob bermadi.")

    def stream(self, user_text: str, attachments: list[Attachment] | None = None) -> Iterator[str]:
        if self._client is None:
            key = os.getenv("GROQ_API_KEY")
            if not key:
                raise JarvisError(401, "GROQ_API_KEY topilmadi.")
            self._client = groq.Groq(api_key=key)

        recent = self.messages[-MAX_HISTORY:]
        while recent and recent[0]["role"] != "user":  # kesilgan joy tool xabaridan boshlanmasin
            recent = recent[1:]
        files = "\n\n".join(a.as_text_block() for a in attachments or [])
        content = f"{files}\n\n{user_text or 'Shu faylni koʻrib chiq.'}" if files else user_text
        new_msgs: list = [{"role": "user", "content": content}]

        try:
            for _ in range(MAX_TOOL_ROUNDS):
                text_parts: list[str] = []
                calls: dict[int, dict] = {}
                for chunk in self._open(recent + new_msgs):
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if getattr(delta, "executed_tools", None) and "web_search" not in self.ctx.actions:
                        self.ctx.actions.append("web_search")
                    if delta.content:
                        text_parts.append(delta.content)
                        yield delta.content
                    for tc in delta.tool_calls or []:  # tool chaqiruvlari bo'laklab keladi
                        slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                        slot["id"] = tc.id or slot["id"]
                        if tc.function:
                            slot["name"] += tc.function.name or ""
                            slot["arguments"] += tc.function.arguments or ""

                if not calls:
                    new_msgs.append({"role": "assistant", "content": "".join(text_parts)})
                    self.messages = recent + new_msgs
                    return

                new_msgs.append({
                    "role": "assistant",
                    "content": "".join(text_parts),
                    "tool_calls": [
                        {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
                        for c in calls.values()
                    ],
                })
                for c in calls.values():
                    try:
                        args = json.loads(c["arguments"] or "{}")
                        if not isinstance(args, dict):
                            raise ValueError
                        output, _ = execute_tool(self.ctx, c["name"], args)
                    except ValueError:
                        output = "Tool parametrlari noto'g'ri JSON."
                    new_msgs.append({"role": "tool", "tool_call_id": c["id"], "content": output})
            yield "\n(vazifa juda ko'p qadam talab qildi)"
        except groq.APIError as e:  # oqim o'rtasidagi xato
            raise JarvisError(502, "Groq oqimi uzildi.") from e
