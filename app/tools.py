"""
Jarvis'ning qobiliyatlari (tools).

Har bir tool bir marta `TOOLS` ro'yxatida ta'riflanadi; Claude, Gemini va Groq uchun
formatlar shu ro'yxatdan avtomatik yasaladi. Yangi qobiliyat qo'shish = bitta funksiya + bitta `Tool(...)`.
"""
import ast
import datetime
import operator
import os
import platform
import subprocess
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import psutil
import requests

from app.common import ToolContext
from app.config import settings

HTTP_TIMEOUT = 10
WEEKDAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]


class ToolFailure(Exception):
    """Tool ishlamadi — matni AI'ga xato sifatida qaytariladi."""


# --------------------------------------------------------------------------- vaqt
def get_datetime(ctx: ToolContext) -> str:
    now = datetime.datetime.now(ZoneInfo(settings().timezone))
    return f"{now:%Y-%m-%d}, {WEEKDAYS[now.weekday()]}, soat {now:%H:%M} ({settings().timezone})"


# --------------------------------------------------------------------------- havolalar
def _youtube_url(query: str) -> str:
    return "https://www.youtube.com/results?search_query=" + quote_plus(query)


def _normalize_url(url: str) -> str:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def open_website(ctx: ToolContext, url: str) -> str:
    url = _normalize_url(url)
    if ctx.public:
        ctx.links.append({"title": f"🌐 {url}", "url": url})
        return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi."
    webbrowser.open(url)
    return f"Ochildi: {url}"


def youtube_search(ctx: ToolContext, query: str) -> str:
    url = _youtube_url(query)
    if ctx.public:
        ctx.links.append({"title": f"▶ YouTube: {query}", "url": url})
        return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi."
    webbrowser.open(url)
    return f"YouTube'da qidirilmoqda: {query}"


# --------------------------------------------------------------------------- kompyuter (faqat lokal)
APPS_WINDOWS = {
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "explorer": ["explorer"],
    "vscode": ["cmd", "/c", "code"],
    "chrome": ["cmd", "/c", "start", "chrome"],
    "paint": ["mspaint"],
    "cmd": ["cmd", "/c", "start", "cmd"],
    "settings": ["cmd", "/c", "start", "ms-settings:"],
    "task_manager": ["taskmgr"],
}


def open_app(ctx: ToolContext, app: str) -> str:
    key = app.strip().lower().replace(" ", "_")
    if platform.system() != "Windows":
        raise ToolFailure("Dastur ochish faqat Windows'da ishlaydi.")
    cmd = APPS_WINDOWS.get(key)
    if not cmd:
        raise ToolFailure(f"'{app}' ruxsat etilganlar ro'yxatida yo'q. Mavjud: {', '.join(APPS_WINDOWS)}")
    subprocess.Popen(cmd, shell=False)
    return f"{app} ochildi."


def system_status(ctx: ToolContext) -> str:
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
    bat = psutil.sensors_battery()
    bat_txt = f"{bat.percent:.0f}% ({'quvvatlanmoqda' if bat.power_plugged else 'batareyada'})" if bat else "yo'q"
    return f"CPU: {cpu}%, RAM: {ram}%, Disk: {disk}%, Batareya: {bat_txt}"


# --------------------------------------------------------------------------- eslatmalar (xotirada)
def save_note(ctx: ToolContext, text: str) -> str:
    if ctx.store is None:
        raise ToolFailure("Xotira ulanmagan.")
    ctx.store.add_note(ctx.session_id, text)
    return "Eslatma saqlandi."


def read_notes(ctx: ToolContext) -> str:
    if ctx.store is None:
        raise ToolFailure("Xotira ulanmagan.")
    notes = ctx.store.list_notes(ctx.session_id)
    if not notes:
        return "Hali eslatmalar yo'q."
    return "\n".join(f"[{n['created_at']:%Y-%m-%d %H:%M}] {n['text']}" for n in notes)


# --------------------------------------------------------------------------- ob-havo (Open-Meteo, bepul)
WEATHER_CODES = {
    0: "ochiq osmon", 1: "asosan ochiq", 2: "qisman bulutli", 3: "bulutli",
    45: "tuman", 48: "qirovli tuman", 51: "mayda yomg'ir", 53: "mayda yomg'ir", 55: "kuchli mayda yomg'ir",
    61: "yengil yomg'ir", 63: "yomg'ir", 65: "kuchli yomg'ir", 66: "muzli yomg'ir", 67: "kuchli muzli yomg'ir",
    71: "yengil qor", 73: "qor", 75: "kuchli qor", 77: "qor donalari",
    80: "jala", 81: "kuchli jala", 82: "juda kuchli jala", 85: "qor yog'ishi", 86: "kuchli qor yog'ishi",
    95: "momaqaldiroq", 96: "do'l bilan momaqaldiroq", 99: "kuchli do'l bilan momaqaldiroq",
}


def get_weather(ctx: ToolContext, city: str) -> str:
    geo = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1, "language": "en"},
        timeout=HTTP_TIMEOUT,
    ).json()
    if not geo.get("results"):
        raise ToolFailure(f"'{city}' shahri topilmadi. Nomini inglizcha yozib ko'ring (masalan Bukhara).")
    place = geo["results"][0]
    data = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,weather_code,wind_speed_10m,relative_humidity_2m",
            "daily": "temperature_2m_max,temperature_2m_min,weather_code",
            "timezone": "auto",
            "forecast_days": 3,
        },
        timeout=HTTP_TIMEOUT,
    ).json()
    cur = data["current"]
    daily = data["daily"]
    lines = [
        f"{place['name']} ({place.get('country', '')}): hozir {cur['temperature_2m']:.0f}°C, "
        f"{WEATHER_CODES.get(cur['weather_code'], 'noma`lum')}, shamol {cur['wind_speed_10m']:.0f} km/soat, "
        f"namlik {cur['relative_humidity_2m']}%."
    ]
    for day, tmax, tmin, code in zip(
        daily["time"], daily["temperature_2m_max"], daily["temperature_2m_min"], daily["weather_code"], strict=False
    ):
        lines.append(f"{day}: {tmin:.0f}°C … {tmax:.0f}°C, {WEATHER_CODES.get(code, 'noma`lum')}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- valyuta (O'zbekiston Markaziy banki)
def get_currency_rate(ctx: ToolContext, currency: str) -> str:
    code = currency.strip().upper()
    rates = requests.get("https://cbu.uz/uz/arkhiv-kursov-valyut/json/", timeout=HTTP_TIMEOUT).json()
    for r in rates:
        if r["Ccy"] == code:
            nominal = r.get("Nominal", "1")
            rate = f"{float(r['Rate']):,.2f}".replace(",", " ")
            return f"{nominal} {code} ({r['CcyNm_UZ']}) = {rate} so'm (o'zgarish: {r['Diff']}), Markaziy bank kursi, {r['Date']}"
    raise ToolFailure(f"'{code}' valyutasi topilmadi. Masalan: USD, EUR, RUB, KZT, CNY.")


# --------------------------------------------------------------------------- kalkulyator (xavfsiz)
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ToolFailure("Daraja juda katta.")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ToolFailure("Faqat sonlar va + - * / // % ** ( ) ishlatish mumkin.")


def calculate(ctx: ToolContext, expression: str) -> str:
    expr = expression.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", ".")
    if len(expr) > 200:
        raise ToolFailure("Ifoda juda uzun.")
    try:
        result = _eval(ast.parse(expr, mode="eval"))
    except ZeroDivisionError:
        raise ToolFailure("Nolga bo'lib bo'lmaydi.") from None
    except SyntaxError:
        raise ToolFailure("Ifodani tushunmadim.") from None
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    shown = f"{result:,}".replace(",", " ") if isinstance(result, int) else f"{result:.10g}"
    return f"{expression} = {shown}"


# --------------------------------------------------------------------------- ro'yxat
@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Callable[..., str]
    public_ok: bool = True  # internetdagi saytda ham ishlaydimi
    label: str = ""  # saytda ko'rsatiladigan belgi


def _params(**props: str) -> dict:
    return {
        "type": "object",
        "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props),
        "additionalProperties": False,
    }


TOOLS: list[Tool] = [
    Tool("get_datetime", "Hozirgi sana, hafta kuni va vaqtni qaytaradi.", _params(), get_datetime, label="🕒 vaqt"),
    Tool("get_weather", "Shahardagi hozirgi ob-havo va 3 kunlik prognoz.",
         _params(city="Shahar nomi INGLIZCHA: Tashkent, Samarkand, Bukhara, Moscow..."), get_weather, label="🌤 ob-havo"),
    Tool("get_currency_rate", "Valyutaning so'mdagi rasmiy kursi (O'zbekiston Markaziy banki).",
         _params(currency="Valyuta kodi: USD, EUR, RUB, KZT, CNY..."), get_currency_rate, label="💱 valyuta"),
    Tool("calculate", "Matematik ifodani aniq hisoblaydi (taxmin qilma, shuni ishlat).",
         _params(expression="Masalan: (12500*3)/4 yoki 2**10"), calculate, label="🧮 hisob"),
    Tool("open_website", "Saytni ochadi (internetdagi saytda — havola tugmasi).",
         _params(url="To'liq manzil, masalan https://kun.uz"), open_website, label="🌐 sayt"),
    Tool("youtube_search", "YouTube'da musiqa yoki video qidiradi.",
         _params(query="Qidiruv so'zi"), youtube_search, label="▶ YouTube"),
    Tool("save_note", "Foydalanuvchi aytgan eslatmani doimiy xotiraga saqlaydi.",
         _params(text="Eslatma matni"), save_note, label="📝 eslatma"),
    Tool("read_notes", "Saqlangan eslatmalarni o'qiydi.", _params(), read_notes, label="📖 eslatmalar"),
    Tool("open_app", f"Kompyuterdagi dasturni ochadi. Mavjud: {', '.join(APPS_WINDOWS)}.",
         _params(app="Dastur nomi ro'yxatdan"), open_app, public_ok=False, label="🖥 dastur"),
    Tool("system_status", "Kompyuter holati: CPU, RAM, disk, batareya.", _params(), system_status,
         public_ok=False, label="📊 tizim"),
]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}
ACTION_LABELS = {t.name: t.label for t in TOOLS} | {"web_search": "🔎 internet"}


def available_tools(public: bool) -> list[Tool]:
    return [t for t in TOOLS if t.public_ok or not public]


def execute_tool(ctx: ToolContext, name: str, args: dict) -> tuple[str, bool]:
    """Toolni bajaradi. (natija, xato_mi) qaytaradi; hech qachon exception tashlamaydi."""
    tool = TOOLS_BY_NAME.get(name)
    if tool is None:
        return f"Noma'lum tool: {name}", True
    if ctx.public and not tool.public_ok:
        return "Bu amal veb saytda mavjud emas.", True
    ctx.actions.append(name)
    try:
        return tool.handler(ctx, **{k: str(v) for k, v in (args or {}).items()}), False
    except ToolFailure as e:
        return str(e), True
    except TypeError:
        return "Tool parametrlari noto'g'ri.", True
    except requests.RequestException:
        return "Tashqi xizmatga ulanib bo'lmadi.", True
    except Exception as e:  # noqa: BLE001 — tool xatosi suhbatni to'xtatmasin
        return f"Xato: {type(e).__name__}", True


# --------------------------------------------------------------------------- formatlar
def anthropic_tools(public: bool, eager: bool = False) -> list[dict]:
    out = []
    for t in available_tools(public):
        d = {"name": t.name, "description": t.description, "input_schema": t.parameters, "strict": True}
        if eager:
            d["eager_input_streaming"] = True
        out.append(d)
    return out


def openai_tools(public: bool) -> list[dict]:
    return [
        {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
        for t in available_tools(public)
    ]


def link_for(name: str, args: dict) -> dict:  # orqaga moslik uchun
    if name == "youtube_search":
        return {"title": f"▶ YouTube: {args.get('query', '')}", "url": _youtube_url(args.get("query", ""))}
    url = _normalize_url(args.get("url", ""))
    return {"title": f"🌐 {url}", "url": url}
