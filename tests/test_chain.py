import pytest

from app import chain
from app.chain import Assistant, provider_order
from app.common import JarvisError


def test_provider_order_uses_only_configured_keys(monkeypatch):
    assert provider_order() == ["gemini"]  # kalit yo'q — birinchisi tushunarli xato beradi
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "y")
    assert provider_order() == ["groq", "claude"]
    monkeypatch.setenv("GEMINI_API_KEY", "z")
    assert provider_order() == ["gemini", "groq", "claude"]
    monkeypatch.setenv("JARVIS_PROVIDERS", "claude,gemini")
    assert provider_order() == ["claude", "gemini"]


def test_streams_from_first_provider(fake_providers, store):
    fake_providers(gemini={"reply": "Salom ser"}, groq={})
    a = Assistant(session_id="s1", store=store)
    assert list(a.stream("salom")) == ["Salom", " ser"]
    assert a.last_provider == "Gemini"
    assert store.history("s1")[0] == {"user_text": "salom", "answer": "Salom ser", "provider": "Gemini"}


def test_falls_back_when_limit_reached(fake_providers, store):
    created = fake_providers(gemini={"error": JarvisError(429, "limit")}, groq={"reply": "Groq javobi"})
    a = Assistant(session_id="s1", store=store)
    assert a.ask("savol") == "Groq javobi"
    assert a.last_provider == "Groq"
    assert chain._cooldown["gemini"] > 0
    # Keyingi savolda limiti tugagan Gemini chetlab o'tiladi
    a.ask("yana")
    assert created["gemini"].asked == ["savol"]


def test_context_is_handed_over_on_switch(fake_providers, store):
    created = fake_providers(gemini={"reply": "birinchi"}, groq={"reply": "ikkinchi"})
    a = Assistant(session_id="s1", store=store)
    a.ask("1-savol")
    created["gemini"].error = JarvisError(429, "limit")
    a.ask("2-savol")
    assert created["groq"].seeded == [("1-savol", "birinchi")]


def test_no_switch_after_answer_started(fake_providers, store):
    fake_providers(gemini={"reply": "bir ikki uch", "error": JarvisError(502, "uzildi"), "fail_after_chunks": 1},
                   groq={})
    a = Assistant(session_id="s1", store=store)
    got = []
    with pytest.raises(JarvisError):
        for chunk in a.stream("savol"):
            got.append(chunk)
    assert got == ["bir"]  # Groq'ga o'tilmadi — aks holda javob ikki marta chiqardi
    assert store.history("s1") == []


def test_all_limits_reached(fake_providers, store):
    fake_providers(gemini={"error": JarvisError(429, "a")}, groq={"error": JarvisError(429, "b")})
    with pytest.raises(JarvisError) as e:
        Assistant(session_id="s1", store=store).ask("savol")
    assert e.value.status == 429 and "barcha bepul" in e.value.message


def test_unexpected_exception_also_falls_back(fake_providers, store):
    fake_providers(gemini={"error": RuntimeError("bug")}, groq={"reply": "ok"})
    assert Assistant(session_id="s1", store=store).ask("savol") == "ok"


def test_history_restored_after_restart(fake_providers, store):
    created = fake_providers(gemini={"reply": "javob"})
    Assistant(session_id="s1", store=store).ask("eslab qol: ismim Ali")
    # "Server qayta ishga tushdi" — yangi Assistant, xotira o'sha
    Assistant(session_id="s1", store=store).ask("ismim nima?")
    assert created["gemini"].seeded == [("eslab qol: ismim Ali", "javob")]


def test_empty_answer_gets_default(fake_providers, store):
    fake_providers(gemini={"reply": " "})
    assert Assistant(session_id="s1", store=store).ask("x") == "Bajarildi, ser."


def test_gemini_switches_model_when_busy(monkeypatch):
    """503 (model band) bo'lsa, boshqa AI'ga emas, keyingi Gemini modeliga o'tiladi."""
    from google.genai import errors

    from app.common import ToolContext
    from app.providers.gemini import GeminiProvider

    tried = []

    class FakeModels:
        def generate_content_stream(self, model, contents, config):
            tried.append(model)
            if len(tried) == 1:
                raise errors.APIError(503, {"error": {"code": 503, "message": "overloaded", "status": "UNAVAILABLE"}})
            return iter([])

    p = GeminiProvider(ToolContext())
    p._client = type("C", (), {"models": FakeModels()})()
    p._search = False
    p._open_stream([])
    assert tried[0] != tried[1]  # ikkinchi urinish boshqa model bilan
