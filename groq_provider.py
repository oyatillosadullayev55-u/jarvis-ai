"""
Groq — ikkinchi BEPUL variant (karta kerak emas, juda tez).
Kalit: https://console.groq.com/keys  ->  GROQ_API_KEY
"""
import json
import os

import groq

from common import PUBLIC_NOTE, SYSTEM_PROMPT, JarvisError
from tools import execute_tool, openai_style_tools

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b")
MAX_TOOL_ROUNDS = 8
MAX_HISTORY = 40  # bepul tarifda token limiti kichik: eski xabarlarni qisqartiramiz


class GroqJarvis:
    def __init__(self, public: bool = False) -> None:
        self.public = public
        self.system = SYSTEM_PROMPT + (PUBLIC_NOTE if public else "")
        self.tools = openai_style_tools(public)
        self.messages: list = []
        self.last_actions: list[str] = []
        self.last_links: list[dict] = []
        self._client = None
        self._model = MODEL
        self._search = True  # Groq'ning o'z internet qidiruvi (model qo'llamasa, o'zi o'chadi)

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        """Boshqa AI bilan bo'lgan suhbatni tarixga qo'shadi (AI almashganda kontekst yo'qolmasin)."""
        for user_text, answer in pairs:
            self.messages += [{"role": "user", "content": user_text}, {"role": "assistant", "content": answer}]

    def _create(self, messages: list):
        tool_list = list(self.tools)
        if self._search:
            tool_list.append({"type": "browser_search"})
        return self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": self.system}] + messages,
            tools=tool_list,
            tool_choice="auto",
            max_completion_tokens=4096,
        )

    def _call(self, messages: list):
        for _ in range(3):
            try:
                return self._create(messages)
            except groq.AuthenticationError as e:
                raise JarvisError(401, "Groq kaliti noto'g'ri. GROQ_API_KEY ni tekshiring.") from e
            except groq.RateLimitError as e:
                if self._model != FALLBACK_MODEL:
                    self._model = FALLBACK_MODEL  # limiti alohida bo'lgan kichikroq modelga o'tamiz
                    continue
                raise JarvisError(429, "Groq'ning bepul limiti tugadi.") from e
            except groq.BadRequestError as e:
                if self._search:  # qidiruv tooli qo'llanmasa — usiz urinamiz
                    self._search = False
                    continue
                raise JarvisError(502, f"Groq xatosi: {e.message}") from e
            except groq.APIStatusError as e:
                raise JarvisError(502, f"Groq xatosi ({e.status_code}).") from e
            except groq.APIConnectionError as e:
                raise JarvisError(503, "Groq serveriga ulanib bo'lmadi.") from e
        raise JarvisError(502, "Groq javob bermadi.")

    def ask(self, user_text: str) -> str:
        self.last_actions = []
        self.last_links = []
        if self._client is None:
            key = os.getenv("GROQ_API_KEY")
            if not key:
                raise JarvisError(401, "GROQ_API_KEY topilmadi. Bepul kalitni https://console.groq.com/keys dan oling.")
            self._client = groq.Groq(api_key=key)

        history_len = len(self.messages)
        recent = self.messages[-MAX_HISTORY:]
        while recent and recent[0]["role"] != "user":  # kesilgan joy tool xabaridan boshlanmasin
            recent = recent[1:]
        turn = recent + [{"role": "user", "content": user_text}]
        new_msgs = [turn[-1]]
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                msg = self._call(turn).choices[0].message
                if getattr(msg, "executed_tools", None):
                    self.last_actions.append("web_search")

                calls = [c for c in (msg.tool_calls or []) if c.type == "function"]
                if not calls:
                    answer = (msg.content or "").strip() or "Bajarildi, ser."
                    new_msgs.append({"role": "assistant", "content": answer})
                    self.messages = self.messages[:history_len] + new_msgs
                    return answer

                assistant = {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {"id": c.id, "type": "function",
                         "function": {"name": c.function.name, "arguments": c.function.arguments}}
                        for c in calls
                    ],
                }
                turn.append(assistant)
                new_msgs.append(assistant)
                for c in calls:
                    try:
                        args = json.loads(c.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    self.last_actions.append(c.function.name)
                    output, _ = execute_tool(c.function.name, args, self.public, self.last_links)
                    tool_msg = {"role": "tool", "tool_call_id": c.id, "content": output}
                    turn.append(tool_msg)
                    new_msgs.append(tool_msg)
            raise JarvisError(502, "Vazifa juda ko'p qadam talab qildi, ser.")
        except Exception:
            del self.messages[history_len:]
            raise
