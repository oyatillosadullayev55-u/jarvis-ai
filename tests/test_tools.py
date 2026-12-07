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


# ---------------------------------------------------------------- yangi toollar
class FakeResp:
    def __init__(self, status=200, headers=None, body=b"", data=None):
        self.status_code = status
        self.headers = headers or {}
        self._body = body
        self._data = data
        self.encoding = "utf-8"
        self.is_redirect = status in (301, 302, 303, 307, 308)
        self.is_permanent_redirect = status in (301, 308)

    def iter_content(self, n):
        yield self._body

    def json(self):
        return self._data

    def close(self):
        pass


def _public_dns(monkeypatch, mapping):
    import socket

    def fake_getaddrinfo(host, port):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (mapping.get(host, "93.184.216.34"), port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)


def test_read_webpage_extracts_main_text(ctx, monkeypatch):
    _public_dns(monkeypatch, {})
    html = b"<html><head><title>Yangilik</title><script>evil()</script></head><body><nav>menyu</nav>" \
           b"<article><p>Bugun Toshkentda muhim voqea bo'ldi va bu haqida batafsil ma'lumot berildi.</p>" \
           b"<p>Ikkinchi xatboshi ham bor, unda qo'shimcha tafsilotlar yozilgan.</p></article></body></html>"
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResp(200, {"Content-Type": "text/html"}, html))
    out, is_error = execute_tool(ctx, "read_webpage", {"url": "https://kun.uz/news/1"})
    assert not is_error
    assert "Sarlavha: Yangilik" in out and "muhim voqea" in out
    assert "evil" not in out and "menyu" not in out


def test_read_webpage_blocks_redirect_to_internal_network(ctx, monkeypatch):
    _public_dns(monkeypatch, {"evil.example": "93.184.216.34", "internal.example": "10.0.0.5"})
    calls = []

    def fake_get(url, **k):
        calls.append(url)
        return FakeResp(302, {"Location": "http://internal.example/admin"})

    monkeypatch.setattr(requests, "get", fake_get)
    out, is_error = execute_tool(ctx, "read_webpage", {"url": "https://evil.example/"})
    assert is_error and "ichki tarmoq" in out
    assert calls == ["https://evil.example/"]  # ichki manzilga so'rov umuman yuborilmadi


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost:8000/", "http://169.254.169.254/latest/"])
def test_read_webpage_blocks_private_addresses(ctx, url, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("so'rov ketmasligi kerak")))
    out, is_error = execute_tool(ctx, "read_webpage", {"url": url})
    assert is_error and "ichki tarmoq" in out


def test_wikipedia_falls_back_to_english(ctx, monkeypatch):
    def fake_get(url, params=None, **k):
        if "uz.wikipedia" in url:
            return FakeResp(data=["x", [], [], []])
        if "opensearch" in str(params):
            return FakeResp(data=["x", ["Quantum computing"], [""], [""]])
        return FakeResp(data={"title": "Quantum computing", "extract": "A quantum computer is...",
                              "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_computing"}}})

    monkeypatch.setattr(requests, "get", fake_get)
    out = tools.wikipedia(ctx, "kvant kompyuter", "uz")
    assert "(Vikipediya, en)" in out and "A quantum computer" in out


def test_generate_image_returns_picture(ctx):
    out, is_error = execute_tool(ctx, "generate_image", {"prompt": "a robot  reading,  watercolor"})
    assert not is_error and len(ctx.images) == 1
    url = ctx.images[0]["url"]
    assert url.startswith("https://image.pollinations.ai/prompt/a%20robot%20reading%2C%20watercolor?")
    assert "safe=true" in url


# ---------------------------------------------------------------- kompyuterdagi ilovalarni ochish
FAKE_APPS = [
    {"name": "Calculator", "id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
    {"name": "Google Chrome", "id": "Chrome"},
    {"name": "Telegram", "id": "TelegramDesktop"},
    {"name": "Uninstall Telegram", "id": r"{X}\unins000.exe"},
    {"name": "Word", "id": "Microsoft.Office.WINWORD.EXE.15"},
    {"name": "WordPad", "id": r"{Y}\wordpad.exe"},
    {"name": "Android Studio", "id": r"{Z}\studio64.exe"},
]


@pytest.fixture
def windows_apps(monkeypatch):
    launched = []
    monkeypatch.setattr(tools.platform, "system", lambda: "Windows")
    monkeypatch.setattr(tools, "installed_apps", lambda refresh=False: FAKE_APPS)
    monkeypatch.setattr(tools, "_APPS_CACHE", {"time": 0.0, "apps": FAKE_APPS})
    monkeypatch.setattr(tools.subprocess, "Popen", lambda cmd, shell=False: launched.append((cmd, shell)))
    return launched


@pytest.mark.parametrize("query,expected", [
    ("kalkulyator", "Calculator"), ("xrom", "Google Chrome"), ("telegram", "Telegram"),
    ("word", "Word"), ("android", "Android Studio"), ("TELEGRAM", "Telegram"),
])
def test_find_apps_by_uzbek_or_partial_name(query, expected):
    assert tools.find_apps(query, FAKE_APPS)[0]["name"] == expected


def test_open_app_launches_only_start_menu_entries(ctx, windows_apps):
    out, is_error = execute_tool(ctx, "open_app", {"app": "telegram"})
    assert not is_error and "'Telegram' ochildi" in out
    assert windows_apps == [(["explorer.exe", r"shell:AppsFolder\TelegramDesktop"], False)]  # shell yo'q


def test_open_app_ignores_uninstallers(ctx, windows_apps):
    execute_tool(ctx, "open_app", {"app": "telegram"})
    assert "unins000" not in windows_apps[0][0][1]


def test_open_app_unknown(ctx, windows_apps):
    out, is_error = execute_tool(ctx, "open_app", {"app": "mavjud-emas-ilova; rm -rf /"})
    assert is_error and "topilmadi" in out and windows_apps == []


def test_open_app_blocked_on_public_site(store, windows_apps):
    out, is_error = execute_tool(ToolContext(public=True, store=store), "open_app", {"app": "telegram"})
    assert is_error and windows_apps == []


def test_list_apps(ctx, windows_apps):
    out, _ = execute_tool(ctx, "list_apps", {"query": "word"})
    assert "Word" in out and "WordPad" in out
    out, _ = execute_tool(ctx, "list_apps", {"query": ""})
    assert "Jami 6 ta ilova" in out and "Uninstall" not in out
