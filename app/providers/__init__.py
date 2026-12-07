"""AI provayderlar. Har biri bir xil interfeysga ega:

    provider = Provider(ctx)            # ctx: ToolContext (rejim, xotira, natijalar)
    provider.seed([(savol, javob), ...]) # oldingi suhbatni yuklash
    for chunk in provider.stream(text):  # javob bo'laklari (jonli)
        ...

Xatolar faqat `JarvisError` ko'rinishida chiqadi (status: 401 kalit, 429 limit, 5xx boshqa).
"""
from collections.abc import Iterator
from typing import Protocol

from app.common import Attachment, ToolContext


class Provider(Protocol):
    label: str
    supports_images: bool  # rasmni "ko'ra" oladimi

    def __init__(self, ctx: ToolContext) -> None: ...

    def seed(self, pairs: list[tuple[str, str]]) -> None: ...

    def stream(self, user_text: str, attachments: list[Attachment] | None = None) -> Iterator[str]: ...


def make_provider(name: str, ctx: ToolContext) -> Provider:
    if name == "gemini":
        from app.providers.gemini import GeminiProvider
        return GeminiProvider(ctx)
    if name == "groq":
        from app.providers.groq import GroqProvider
        return GroqProvider(ctx)
    if name == "claude":
        from app.providers.claude import ClaudeProvider
        return ClaudeProvider(ctx)
    raise ValueError(f"Noma'lum AI: {name}")
