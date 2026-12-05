"""Jarvis'ning kompyuterda bajaradigan amallari (tools)."""
import datetime
import os
import platform
import subprocess
import webbrowser
from urllib.parse import quote_plus

import psutil

# Claude'ga yuboriladigan tool ta'riflari
TOOL_DEFINITIONS = [
    {
        "name": "get_datetime",
        "description": "Hozirgi sana, kun va vaqtni qaytaradi.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "open_website",
        "description": "Brauzerda sayt ochadi. URL to'liq bo'lishi kerak (https://...).",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Ochiladigan URL"}},
            "required": ["url"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "youtube_search",
        "description": "YouTube'da qidiruv natijalarini brauzerda ochadi (musiqa, video qo'yish uchun).",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Qidiruv so'zi"}},
            "required": ["query"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "open_app",
        "description": (
            "Kompyuterdagi dasturni ochadi. Ruxsat etilganlar: "
            "notepad, calculator, explorer, vscode, chrome, paint, cmd, settings, task_manager."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"app": {"type": "string", "description": "Dastur nomi ro'yxatdan"}},
            "required": ["app"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "system_status",
        "description": "Kompyuter holati: CPU, RAM, disk va batareya foizi.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "save_note",
        "description": "Foydalanuvchi aytgan eslatmani notes.txt fayliga yozadi.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "Eslatma matni"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "read_notes",
        "description": "Saqlangan eslatmalarni o'qiydi.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    # Anthropic serverida ishlaydigan internet qidiruvi (kod yozish shart emas)
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 3},
]

# Faqat shu dasturlarni ochishga ruxsat (xavfsizlik uchun ixtiyoriy buyruq bajarilmaydi)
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

NOTES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "notes.txt")

WEEKDAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]


def get_datetime() -> str:
    now = datetime.datetime.now()
    return f"{now:%Y-%m-%d}, {WEEKDAYS[now.weekday()]}, soat {now:%H:%M}"


def open_website(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Ochildi: {url}"


def youtube_search(query: str) -> str:
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(query))
    return f"YouTube'da qidirilmoqda: {query}"


def open_app(app: str) -> str:
    key = app.strip().lower().replace(" ", "_")
    if platform.system() != "Windows":
        return "Dastur ochish hozircha faqat Windows'da ishlaydi."
    cmd = APPS_WINDOWS.get(key)
    if not cmd:
        return f"'{app}' ruxsat etilganlar ro'yxatida yo'q. Mavjud: {', '.join(APPS_WINDOWS)}"
    subprocess.Popen(cmd, shell=False)
    return f"{app} ochildi."


def system_status() -> str:
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
    bat = psutil.sensors_battery()
    bat_txt = f"{bat.percent:.0f}% ({'quvvatlanmoqda' if bat.power_plugged else 'batareyada'})" if bat else "yo'q"
    return f"CPU: {cpu}%, RAM: {ram}%, Disk: {disk}%, Batareya: {bat_txt}"


def save_note(text: str) -> str:
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M}] {text}\n")
    return "Eslatma saqlandi."


def read_notes() -> str:
    if not os.path.exists(NOTES_FILE):
        return "Hali eslatmalar yo'q."
    with open(NOTES_FILE, encoding="utf-8") as f:
        return f.read()[-4000:] or "Hali eslatmalar yo'q."


HANDLERS = {
    "get_datetime": get_datetime,
    "open_website": open_website,
    "youtube_search": youtube_search,
    "open_app": open_app,
    "system_status": system_status,
    "save_note": save_note,
    "read_notes": read_notes,
}


# Internetdagi (public) rejimda server kompyuteriga tegadigan amallar o'chiriladi
LOCAL_ONLY_TOOLS = {"open_app", "system_status", "save_note", "read_notes"}
# Public rejimda bular serverda ochilmaydi, foydalanuvchiga havola tugmasi bo'lib boradi
LINK_TOOLS = {"open_website", "youtube_search"}


def get_tool_definitions(public: bool) -> list:
    if not public:
        return TOOL_DEFINITIONS
    return [t for t in TOOL_DEFINITIONS if t["name"] not in LOCAL_ONLY_TOOLS]


def link_for(name: str, args: dict) -> dict:
    """Public rejim uchun: amal o'rniga foydalanuvchiga ko'rsatiladigan havola."""
    if name == "youtube_search":
        q = args.get("query", "")
        return {"title": f"▶ YouTube: {q}", "url": "https://www.youtube.com/results?search_query=" + quote_plus(q)}
    url = args.get("url", "")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return {"title": f"🌐 {url}", "url": url}


def execute_tool(name: str, args: dict, public: bool, links: list) -> tuple[str, bool]:
    """Toolni rejimga qarab bajaradi: public rejimda xavfli amallar bloklanadi, havolalar `links` ga yig'iladi."""
    if public:
        if name in LOCAL_ONLY_TOOLS:
            return "Bu amal veb saytda mavjud emas.", True
        if name in LINK_TOOLS:
            links.append(link_for(name, args))
            return "Havola foydalanuvchiga tugma sifatida ko'rsatildi; u bosib ochadi.", False
    return run_tool(name, args)


def openai_style_tools(public: bool) -> list:
    """Anthropic uslubidagi ta'riflarni OpenAI/Groq formatiga o'giradi (server toollarsiz)."""
    out = []
    for t in get_tool_definitions(public):
        if "input_schema" not in t:
            continue  # web_search kabi Anthropic server toollari
        out.append({
            "type": "function",
            "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]},
        })
    return out


def run_tool(name: str, args: dict) -> tuple[str, bool]:
    """Toolni bajaradi. (natija, xato_mi) qaytaradi."""
    fn = HANDLERS.get(name)
    if fn is None:
        return f"Noma'lum tool: {name}", True
    try:
        return fn(**args), False
    except Exception as e:  # tool xatosi Claude'ga qaytariladi, dastur to'xtamaydi
        return f"Xato: {e}", True
