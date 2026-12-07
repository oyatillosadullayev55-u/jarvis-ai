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
from urllib.parse import quote, quote_plus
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
# Start menyuda yo'q, lekin kerakli tizim dasturlari (shell=False, faqat shu ro'yxat)
SYSTEM_APPS = {
    "cmd": ["cmd", "/c", "start", "cmd"],
    "powershell": ["cmd", "/c", "start", "powershell"],
    "explorer": ["explorer"],
    "settings": ["explorer", "ms-settings:"],
    "task manager": ["taskmgr"],
    "control panel": ["control"],
}

# O'zbekcha / so'zlashuv nomlari -> Start menyudagi nomi
APP_ALIASES = {
    "kalkulyator": "calculator", "hisoblagich": "calculator", "calc": "calculator",
    "bloknot": "notepad", "daftar": "notepad",
    "xrom": "chrome", "gugl xrom": "chrome", "google chrome": "chrome", "brauzer": "chrome",
    "edj": "edge", "telegramm": "telegram", "vatsap": "whatsapp", "votsap": "whatsapp",
    "kamera": "camera", "soat": "clock", "budilnik": "clock", "kalendar": "calendar",
    "sozlamalar": "settings", "parametrlar": "settings", "nastroyka": "settings",
    "fayllar": "file explorer", "provodnik": "file explorer", "papkalar": "file explorer", "explorer": "file explorer",
    "vazifalar menejeri": "task manager", "dispetcher": "task manager",
    "rasm": "paint", "musiqa": "media player", "video": "media player", "pochta": "outlook",
    "vord": "word", "eksel": "excel", "pauerpoint": "powerpoint", "vs kod": "visual studio code",
    "vscode": "visual studio code", "vs code": "visual studio code", "terminal": "terminal",
    "buyruqlar satri": "cmd", "komandnaya stroka": "cmd",
}

_APPS_CACHE: dict = {"time": 0.0, "apps": []}
_APPS_TTL = 600  # 10 daqiqa: yangi o'rnatilgan ilova shu vaqtda ko'rinadi


def installed_apps(refresh: bool = False) -> list[dict]:
    """Start menyudagi barcha ilovalar: [{"name", "id"}]. Windows'ning Get-StartApps buyrug'idan olinadi."""
    import json
    import time

    if platform.system() != "Windows":
        return []
    now = time.time()
    if not refresh and _APPS_CACHE["apps"] and now - _APPS_CACHE["time"] < _APPS_TTL:
        return _APPS_CACHE["apps"]
    out = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
        capture_output=True, timeout=20, check=False,
    )
    raw = out.stdout.decode("utf-8", errors="replace").strip()
    data = json.loads(raw) if raw else []
    if isinstance(data, dict):
        data = [data]
    apps = [{"name": a["Name"], "id": a["AppID"]} for a in data if a.get("Name") and a.get("AppID")]
    _APPS_CACHE.update(time=now, apps=apps)
    return apps


_NOISE = ("uninstall", "readme", "help", "documentation", "release notes", "website", "o'chirish")


def _norm(s: str) -> str:
    return " ".join(s.lower().replace("ʻ", "'").replace("‘", "'").replace("’", "'").split())


def find_apps(query: str, apps: list[dict]) -> list[dict]:
    """Nom bo'yicha ilovalarni topadi: eng mosi birinchi. Bo'sh ro'yxat — topilmadi."""
    import difflib

    q = _norm(query)
    q = APP_ALIASES.get(q, q)
    if not q:
        return []
    scored = []
    for a in apps:
        name = _norm(a["name"])
        if any(n in name for n in _NOISE) and not any(n in q for n in _NOISE):
            continue
        if name == q:
            score = 100
        elif name.startswith(q + " ") or name.startswith(q):
            score = 80 - min(len(name) - len(q), 30) / 3  # qisqaroq nom — aniqroq moslik
        elif f" {q}" in f" {name}":
            score = 60 - min(len(name) - len(q), 30) / 3
        else:
            ratio = difflib.SequenceMatcher(None, q, name).ratio()
            score = ratio * 50 if ratio >= 0.75 else 0
        if score:
            scored.append((score, a))
    scored.sort(key=lambda x: (-x[0], len(x[1]["name"])))
    return [a for _, a in scored]


def open_app(ctx: ToolContext, app: str) -> str:
    if platform.system() != "Windows":
        raise ToolFailure("Ilova ochish faqat Windows kompyuterda ishlaydi.")
    query = _norm(app)
    key = APP_ALIASES.get(query, query)
    matches = find_apps(app, installed_apps())
    if not matches and key in SYSTEM_APPS:
        subprocess.Popen(SYSTEM_APPS[key], shell=False)
        return f"{app} ochildi."
    if not matches:
        installed_apps(refresh=True)  # balki yaqinda o'rnatilgan
        matches = find_apps(app, _APPS_CACHE["apps"])
    if not matches:
        raise ToolFailure(f"'{app}' nomli ilova topilmadi. list_apps bilan o'rnatilgan ilovalarni qidirib ko'r.")
    best = matches[0]
    # Ilova faqat Start menyudagi ro'yxatdan ochiladi (AppID bitta argument, shell yo'q — buyruq qo'shib bo'lmaydi)
    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{best['id']}"], shell=False)
    others = [m["name"] for m in matches[1:4]]
    hint = f" (o'xshashlari: {', '.join(others)})" if others else ""
    return f"'{best['name']}' ochildi{hint}."


def list_apps(ctx: ToolContext, query: str) -> str:
    if platform.system() != "Windows":
        raise ToolFailure("Bu faqat Windows kompyuterda ishlaydi.")
    apps = installed_apps()
    if query.strip():
        found = find_apps(query, apps)[:25]
        if not found:
            return f"'{query}' bo'yicha ilova topilmadi. Jami {len(apps)} ta ilova o'rnatilgan."
        return "Topilgan ilovalar: " + ", ".join(a["name"] for a in found)
    names = sorted({a["name"] for a in apps if not any(n in a["name"].lower() for n in _NOISE)}, key=str.lower)
    return f"Jami {len(names)} ta ilova: " + ", ".join(names)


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


# --------------------------------------------------------------------------- veb sahifani o'qish (xavfsiz)
MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_PAGE_CHARS = 15_000
USER_AGENT = "Mozilla/5.0 (compatible; JarvisAI/2.0; +https://github.com/oyatillosadullayev55-u/jarvis-ai)"


def _check_public_url(url: str) -> None:
    """Server o'z ichki tarmog'iga (localhost, 10.x, 169.254.x ...) so'rov yubormasin — SSRF himoyasi."""
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ToolFailure("Faqat http:// yoki https:// bilan boshlanadigan havolani o'qiy olaman.")
    if parts.username or parts.password:
        raise ToolFailure("Login-parolli havolani o'qimayman.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except socket.gaierror:
        raise ToolFailure(f"'{parts.hostname}' sayti topilmadi.") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise ToolFailure("Bu manzil ichki tarmoqqa tegishli — uni o'qimayman.")


def read_webpage(ctx: ToolContext, url: str) -> str:
    from bs4 import BeautifulSoup

    url = _normalize_url(url)
    for _ in range(4):  # yo'naltirishlarni (redirect) o'zimiz kuzatamiz: har birini qayta tekshiramiz
        _check_public_url(url)
        resp = requests.get(url, timeout=HTTP_TIMEOUT, allow_redirects=False, stream=True,
                            headers={"User-Agent": USER_AGENT, "Accept-Language": "uz,ru;q=0.8,en;q=0.7"})
        if resp.is_redirect or resp.is_permanent_redirect:
            from urllib.parse import urljoin

            url = urljoin(url, resp.headers.get("Location", ""))
            resp.close()
            continue
        break
    else:
        raise ToolFailure("Sahifa juda ko'p marta boshqa manzilga yo'naltirdi.")
    if resp.status_code >= 400:
        raise ToolFailure(f"Sahifa ochilmadi (HTTP {resp.status_code}).")
    ctype = resp.headers.get("Content-Type", "")
    if not any(t in ctype for t in ("text/html", "text/plain", "application/xhtml")):
        raise ToolFailure(f"Bu havola veb sahifa emas ({ctype.split(';')[0] or 'noma`lum tur'}).")
    raw = b""
    for chunk in resp.iter_content(64 * 1024):
        raw += chunk
        if len(raw) > MAX_PAGE_BYTES:
            break
    resp.close()
    if "text/plain" in ctype:
        return _clip_text(raw.decode(resp.encoding or "utf-8", errors="replace"), url)
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "iframe"]):
        tag.decompose()
    title = soup.title.get_text(strip=True) if soup.title else ""
    main = soup.find("article") or soup.find("main") or soup.body or soup
    lines = [ln.strip() for ln in main.get_text("\n").splitlines()]
    text = "\n".join(ln for ln in lines if len(ln) > 1)
    if len(text) < 80:
        raise ToolFailure("Sahifadan matn topilmadi (u JavaScript bilan yuklanadigan bo'lishi mumkin).")
    return _clip_text(f"Sarlavha: {title}\n\n{text}", url)


def _clip_text(text: str, url: str) -> str:
    if len(text) > MAX_PAGE_CHARS:
        text = text[:MAX_PAGE_CHARS] + "\n…(sahifa uzun, qolgan qismi qisqartirildi)"
    return f"Manba: {url}\n{text}"


# --------------------------------------------------------------------------- Vikipediya
def wikipedia(ctx: ToolContext, query: str, lang: str) -> str:
    """Avval so'ralgan tilda, topilmasa inglizcha Vikipediyadan qisqa ma'lumot."""
    langs = list(dict.fromkeys([(lang or "uz").strip().lower()[:3], "en"]))
    headers = {"User-Agent": USER_AGENT}
    for lg in langs:
        found = requests.get(
            f"https://{lg}.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": query, "limit": 1, "format": "json"},
            headers=headers, timeout=HTTP_TIMEOUT,
        ).json()
        if len(found) < 2 or not found[1]:
            continue
        title = found[1][0]
        summary = requests.get(
            f"https://{lg}.wikipedia.org/api/rest_v1/page/summary/{quote_plus(title.replace(' ', '_'))}",
            headers=headers, timeout=HTTP_TIMEOUT,
        ).json()
        extract = summary.get("extract", "").strip()
        if extract:
            page = summary.get("content_urls", {}).get("desktop", {}).get("page", "")
            return f"{summary.get('title', title)} (Vikipediya, {lg}):\n{extract}\nManba: {page}"
    raise ToolFailure(f"Vikipediyada '{query}' bo'yicha maqola topilmadi.")


# --------------------------------------------------------------------------- rasm chizish (Pollinations, bepul)
def generate_image(ctx: ToolContext, prompt: str) -> str:
    import random

    prompt = " ".join(prompt.split())[:400]
    if not prompt:
        raise ToolFailure("Nimani chizish kerakligini ayting.")
    seed = random.randint(1, 10**9)
    url = (f"https://image.pollinations.ai/prompt/{quote(prompt, safe='')}"
           f"?width=1024&height=1024&nologo=true&safe=true&seed={seed}")
    ctx.images.append({"url": url, "alt": prompt})
    return "Rasm tayyorlanmoqda va foydalanuvchiga ko'rsatildi (yuklanishi 10-20 soniya oladi). Rasmni ta'riflama, qisqa izoh yetarli."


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
    Tool("read_webpage", "Havola (URL) bo'yicha veb sahifani ochib, matnini o'qiydi — maqola, yangilik va h.k.",
         _params(url="To'liq havola, masalan https://kun.uz/news/..."), read_webpage, label="📄 sahifa"),
    Tool("wikipedia", "Vikipediyadan shaxs, joy, voqea yoki tushuncha haqida aniq ma'lumot oladi.",
         _params(query="Qidiruv so'zi, masalan 'Amir Temur'", lang="Til kodi: uz, ru yoki en"), wikipedia,
         label="📚 Vikipediya"),
    Tool("generate_image", "Tavsif bo'yicha rasm chizadi (sun'iy intellekt rasm generatori).",
         _params(prompt="Rasm tavsifi INGLIZCHA va batafsil: nima, uslub, ranglar, yorug'lik"), generate_image,
         label="🎨 rasm"),
    Tool("open_app", "Kompyuterga o'rnatilgan istalgan ilovani nomi bo'yicha ochadi: Telegram, Chrome, Word, "
         "Android Studio, Kalkulyator, Sozlamalar va h.k. Nom aniq bo'lmasa ham eng mosini topadi.",
         _params(app="Ilova nomi, foydalanuvchi aytganidek (masalan 'telegram', 'kalkulyator', 'android studio')"),
         open_app, public_ok=False, label="🖥 ilova"),
    Tool("list_apps", "Kompyuterga o'rnatilgan ilovalarni qidiradi yoki hammasini sanab beradi.",
         _params(query="Qidiruv so'zi; hammasi kerak bo'lsa bo'sh qoldir"), list_apps, public_ok=False,
         label="📋 ilovalar"),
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
