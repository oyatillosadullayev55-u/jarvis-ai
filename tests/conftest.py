import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import chain  # noqa: E402
from app.common import JarvisError, ToolContext  # noqa: E402
from app.memory import Store  # noqa: E402

API_ENV = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
           "JARVIS_PROVIDER", "JARVIS_PROVIDERS", "JARVIS_PUBLIC", "JARVIS_PASSWORD", "JARVIS_OPEN", "DATABASE_URL")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Testlar haqiqiy kalitlarga va tarmoqqa tegmasin."""
    for k in API_ENV:
        monkeypatch.delenv(k, raising=False)
    chain.reset_cooldowns()
    yield
    chain.reset_cooldowns()


@pytest.fixture
def store(tmp_path):
    return Store(f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def ctx(store):
    return ToolContext(public=False, session_id="test-session", store=store)


class FakeProvider:
    """Haqiqiy AI o'rniga: oldindan aytilgan javob yoki xato beradi."""

    registry: dict = {}

    def __init__(self, name, ctx, reply=None, error=None, fail_after_chunks=None):
        self.label = name
        self.ctx = ctx
        self.reply = reply or f"{name} javobi"
        self.error = error
        self.fail_after_chunks = fail_after_chunks
        self.seeded: list = []
        self.asked: list = []

    def seed(self, pairs):
        self.seeded += pairs

    def stream(self, text, attachments=None):
        self.asked.append(text)
        self.attachments = attachments or []
        if self.error and self.fail_after_chunks is None:
            raise self.error
        for i, word in enumerate(self.reply.split(" ")):
            if self.fail_after_chunks is not None and i >= self.fail_after_chunks:
                raise self.error or JarvisError(502, "uzildi")
            yield word if i == 0 else " " + word


@pytest.fixture
def fake_providers(monkeypatch):
    """`setup(gemini={...}, groq={...})` — qaysi AI qanday ishlashini belgilaydi."""
    created: dict = {}

    def setup(**specs):
        for name in specs:
            monkeypatch.setenv(chain.KEYS[name][0], "test-key")

        def make(name, ctx):
            p = FakeProvider(name, ctx, **specs.get(name, {}))
            created[name] = p
            return p

        monkeypatch.setattr(chain, "make_provider", make)
        return created

    return setup


@pytest.fixture
def no_network(monkeypatch):
    import requests

    def blocked(*a, **k):
        raise AssertionError("Testda tarmoqqa chiqish taqiqlangan")

    monkeypatch.setattr(requests, "get", blocked)
    return monkeypatch


os.environ.setdefault("JARVIS_TZ", "Asia/Tashkent")
