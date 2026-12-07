"""Barcha sozlamalar bir joyda (muhit o'zgaruvchilari / .env)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    public: bool = field(default_factory=lambda: os.getenv("JARVIS_PUBLIC") == "1")
    password: str = field(default_factory=lambda: os.getenv("JARVIS_PASSWORD", ""))
    # Ochiq demo: parolsiz kirish (API kalitni kunlik va daqiqalik limitlar himoya qiladi)
    open_access: bool = field(default_factory=lambda: os.getenv("JARVIS_OPEN") == "1")
    daily_limit: int = field(default_factory=lambda: _int("JARVIS_DAILY_LIMIT", 200))
    per_minute_limit: int = field(default_factory=lambda: _int("JARVIS_PER_MINUTE_LIMIT", 10))
    max_sessions: int = field(default_factory=lambda: _int("JARVIS_MAX_SESSIONS", 300))
    timezone: str = field(default_factory=lambda: os.getenv("JARVIS_TZ", "Asia/Tashkent"))
    voice: str = field(default_factory=lambda: os.getenv("JARVIS_VOICE", "uz-UZ-SardorNeural"))
    # Xotira: DATABASE_URL (Postgres) bo'lsa o'sha, aks holda lokal SQLite fayl
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL") or f"sqlite:///{ROOT / 'jarvis.db'}"
    )
    history_turns: int = field(default_factory=lambda: _int("JARVIS_HISTORY_TURNS", 20))
    # Telegram bot (ixtiyoriy): token @BotFather'dan, ruxsatli foydalanuvchilar ID'lari vergul bilan
    telegram_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
    telegram_allowed: str = field(default_factory=lambda: os.getenv("TELEGRAM_ALLOWED_USERS", ""))
    # Saytning internetdagi manzili (Render buni RENDER_EXTERNAL_URL sifatida o'zi beradi)
    public_url: str = field(
        default_factory=lambda: os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL", "")
    )


def settings() -> Settings:
    """Har chaqiriqda muhitni qayta o'qiydi (testlarda o'zgaruvchilarni almashtirish oson)."""
    return Settings()
