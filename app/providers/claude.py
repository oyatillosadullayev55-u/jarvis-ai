"""Claude (Anthropic) — pullik, eng kuchli variant. Kalit: ANTHROPIC_API_KEY."""
import base64
import os
from collections.abc import Iterator

import anthropic

from app.common import Attachment, JarvisError, ToolContext, system_prompt
from app.tools import anthropic_tools, execute_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
MAX_TOOL_ROUNDS = 8
WEB_SEARCH = {"type": "web_search_20260209", "name": "web_search", "max_uses": 3}


def _to_error(e: Exception) -> JarvisError:
    if isinstance(e, anthropic.AuthenticationError):
        return JarvisError(401, "Claude kaliti noto'g'ri. ANTHROPIC_API_KEY ni tekshiring.")
    if isinstance(e, anthropic.RateLimitError):
        return JarvisError(429, "Claude limiti tugadi.")
    if isinstance(e, anthropic.APIStatusError):
        return JarvisError(502, f"Claude xatosi ({e.status_code}).")
    if isinstance(e, anthropic.APIConnectionError):
        return JarvisError(503, "Anthropic serveriga ulanib bo'lmadi.")
    return JarvisError(502, f"Claude kutilmagan xato: {type(e).__name__}")


class ClaudeProvider:
    label = "Claude"
    supports_images = True

    def __init__(self, ctx: ToolContext) -> None:
        self.ctx = ctx
        self.messages: list = []
        self._client = None

    def seed(self, pairs: list[tuple[str, str]]) -> None:
        for user_text, answer in pairs:
            self.messages += [{"role": "user", "content": user_text}, {"role": "assistant", "content": answer}]

    def _client_or_error(self) -> anthropic.Anthropic:
        if self._client is None:
            if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
                raise JarvisError(401, "ANTHROPIC_API_KEY topilmadi.")
            self._client = anthropic.Anthropic()
        return self._client

    def stream(self, user_text: str, attachments: list[Attachment] | None = None) -> Iterator[str]:
        client = self._client_or_error()
        history_len = len(self.messages)
        self.messages.append({"role": "user", "content": _user_content(user_text, attachments or [])})
        tools = anthropic_tools(self.ctx.public, eager=True) + [WEB_SEARCH]
        try:
            json_retries = 0
            for _ in range(MAX_TOOL_ROUNDS):
                try:
                    with client.beta.messages.stream(
                        model=MODEL,
                        max_tokens=16000,
                        system=system_prompt(self.ctx.public),
                        tools=tools,
                        messages=self.messages,
                        output_config={"effort": "medium"},  # to'liq va o'ylangan javob; tezroq kerak bo'lsa "low"
                        # Model so'rovni rad etsa, server avtomatik boshqa modelga o'tkazadi
                        betas=["server-side-fallback-2026-07-01"],
                        fallbacks="default",
                    ) as s:
                        yield from s.text_stream
                        response = s.get_final_message()
                except ValueError as e:
                    # Tool kiritmasi (JSON) umuman o'qilmadi — shu bosqichni qayta yuboramiz
                    json_retries += 1
                    if json_retries > 2:
                        raise JarvisError(502, "Claude noto'g'ri formatda javob berdi.") from e
                    continue
                json_retries = 0
                self.messages.append({"role": "assistant", "content": response.content})

                if any(b.type == "server_tool_use" for b in response.content):
                    self.ctx.actions.append("web_search")
                if response.stop_reason == "pause_turn":
                    continue
                if response.stop_reason == "refusal":
                    yield "Kechirasiz ser, bu so'rovni bajara olmayman."
                    return
                tool_uses = [b for b in response.content if b.type == "tool_use"]
                if not tool_uses:
                    if response.stop_reason == "max_tokens":
                        yield "\n(javob uzun bo'lgani uchun kesildi)"
                    return
                if response.stop_reason == "max_tokens":
                    # Tool kiritmasi kesilgan bo'lishi mumkin — bajarmaymiz
                    yield "\n(javob uzun bo'lgani uchun kesildi)"
                    return

                results = []
                for b in tool_uses:
                    args = b.input if isinstance(b.input, dict) else {}
                    output, is_error = execute_tool(self.ctx, b.name, args)
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": output, "is_error": is_error})
                self.messages.append({"role": "user", "content": results})
            yield "\n(vazifa juda ko'p qadam talab qildi)"
        except JarvisError:
            del self.messages[history_len:]
            raise
        except Exception as e:
            del self.messages[history_len:]
            raise _to_error(e) from e


def _user_content(user_text: str, attachments: list[Attachment]):
    """Matn + fayllar: rasm va PDF'ni Claude o'zi ko'radi, qolganlari matn bo'lib boradi."""
    if not attachments:
        return user_text
    blocks: list[dict] = []
    for a in attachments:
        b64 = base64.standard_b64encode(a.data).decode()
        if a.kind == "image":
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": a.mime, "data": b64}})
        elif a.kind == "pdf":
            blocks.append({"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": b64},
                           "title": a.name})
        else:
            blocks.append({"type": "text", "text": a.as_text_block()})
    blocks.append({"type": "text", "text": user_text or "Shu faylni ko'rib chiq."})
    return blocks
