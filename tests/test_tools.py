import pytest
import requests

from app import tools
from app.common import ToolContext
from app.tools import (
    anthropic_tools,
    available_tools,
    calculate,
    execute_tool,
    get_currency_rate,
    get_weather,
    openai_tools,
)


class Resp:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


# ---------------------------------------------------------------- kalkulyator
@pytest.mark.parametrize("expr,expected", [
    ("2+2", "2+2 = 4"),
    ("(12500*3)/4", "(12500*3)/4 = 9 375"),
    ("2^10", "2^10 = 1 024"),
    ("1250000*12/100", "1250000*12/100 = 150 000"),
    ("10/3", "10/3 = 3.333333333"),
    ("-5+2", "-5+2 = -3"),
])
def test_calculate(ctx, expr, expected):
    assert calculate(ctx, expr) == expected


@pytest.mark.parametrize("expr", ["__import__('os')", "a+1", "2**1000", "1/0", "open('x')", ""])
def test_calculate_rejects_unsafe_or_invalid(ctx, expr):
    out, is_error = execute_tool(ctx, "calculate", {"expression": expr})
    assert is_error, out


# ---------------------------------------------------------------- rejimlar
def test_public_mode_blocks_local_only_tools(store):
    ctx = ToolContext(public=True, session_id="s1", store=store)
    out, is_error = execute_tool(ctx, "open_app", {"app": "calculator"})
    assert is_error and "mavjud emas" in out
    assert "open_app" not in [t.name for t in available_tools(public=True)]
    assert "open_app" in [t.name for t in available_tools(public=False)]


def test_public_mode_returns_links_instead_of_opening(store, monkeypatch):
    opened = []
    monkeypatch.setattr(tools.webbrowser, "open", opened.append)
    ctx = ToolContext(public=True, session_id="s1", store=store)
    out, is_error = execute_tool(ctx, "youtube_search", {"query": "lo-fi musiqa"})
    assert not is_error and opened == []
    assert ctx.links == [{"title": "▶ YouTube: lo-fi musiqa",
                          "url": "https://www.youtube.com/results?search_query=lo-fi+musiqa"}]
    execute_tool(ctx, "open_website", {"url": "kun.uz"})
    assert ctx.links[-1]["url"] == "https://kun.uz"
    assert ctx.actions == ["youtube_search", "open_website"]


def test_unknown_tool_and_bad_args(ctx):
    assert execute_tool(ctx, "rm_rf", {}) == ("Noma'lum tool: rm_rf", True)
    out, is_error = execute_tool(ctx, "calculate", {"wrong": "1+1"})
    assert is_error and "parametr" in out


# ---------------------------------------------------------------- eslatmalar
def test_notes_are_per_session(store):
    a = ToolContext(session_id="aaa", store=store)
    b = ToolContext(session_id="bbb", store=store)
    execute_tool(a, "save_note", {"text": "Ertaga 10 da uchrashuv"})
    out_a, _ = execute_tool(a, "read_notes", {})
    out_b, _ = execute_tool(b, "read_notes", {})
    assert "Ertaga 10 da uchrashuv" in out_a
    assert out_b == "Hali eslatmalar yo'q."


# ---------------------------------------------------------------- tashqi API'lar (soxta javoblar bilan)
def test_weather(ctx, monkeypatch):
    def fake_get(url, params=None, timeout=None):
        if "geocoding" in url:
            return Resp({"results": [{"name": "Tashkent", "country": "Uzbekistan", "latitude": 41.3, "longitude": 69.2}]})
        return Resp({
            "current": {"temperature_2m": 0.4, "weather_code": 71, "wind_speed_10m": 2.6, "relative_humidity_2m": 95},
            "daily": {"time": ["2026-12-05"], "temperature_2m_max": [3.2], "temperature_2m_min": [-1.6],
                      "weather_code": [73]},
        })

    monkeypatch.setattr(requests, "get", fake_get)
    out = get_weather(ctx, "Tashkent")
    assert "Tashkent" in out and "0°C" in out and "yengil qor" in out and "2026-12-05: -2°C … 3°C, qor" in out


def test_weather_city_not_found(ctx, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp({}))
    out, is_error = execute_tool(ctx, "get_weather", {"city": "Xyzzy"})
    assert is_error and "topilmadi" in out


def test_currency(ctx, monkeypatch):
    data = [{"Ccy": "USD", "CcyNm_UZ": "AQSH dollari", "Nominal": "1", "Rate": "12084.47", "Diff": "27.44",
             "Date": "05.12.2026"}]
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp(data))
    assert get_currency_rate(ctx, "usd") == (
        "1 USD (AQSH dollari) = 12 084.47 so'm (o'zgarish: 27.44), Markaziy bank kursi, 05.12.2026"
    )
    out, is_error = execute_tool(ctx, "get_currency_rate", {"currency": "XYZ"})
    assert is_error


def test_network_failure_is_reported_not_raised(ctx, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "get", boom)
    assert execute_tool(ctx, "get_weather", {"city": "Tashkent"}) == ("Tashqi xizmatga ulanib bo'lmadi.", True)


# ---------------------------------------------------------------- formatlar
def test_tool_schemas_are_consistent():
    for t in anthropic_tools(public=False, eager=True):
        assert t["input_schema"]["additionalProperties"] is False
        assert set(t["input_schema"]["required"]) == set(t["input_schema"]["properties"])
        assert t["eager_input_streaming"] is True
    names = [t["function"]["name"] for t in openai_tools(public=True)]
    assert "get_weather" in names and "system_status" not in names


def test_system_prompt_asks_for_full_answers():
    from app.common import system_prompt

    p = system_prompt(public=False)
    assert "batafsil" in p and "o'ylab topma" in p
    assert "1-3 gap" not in p  # eski "qisqa javob" cheklovi olib tashlangan
