"""
Doimiy xotira: suhbatlar va eslatmalar.

- Lokal: SQLite fayl (jarvis.db) — hech narsa sozlash shart emas.
- Internetda: DATABASE_URL (masalan Neon.tech bepul Postgres) — server qayta ishga tushsa ham saqlanadi.
"""
import datetime
import threading
from zoneinfo import ZoneInfo

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    insert,
    select,
)

from app.config import settings

metadata = MetaData()

messages = Table(
    "messages", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("session_id", String(64), index=True, nullable=False),
    Column("user_text", Text, nullable=False),
    Column("answer", Text, nullable=False),
    Column("provider", String(32), nullable=False, default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

notes = Table(
    "notes", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("session_id", String(64), index=True, nullable=False),
    Column("text", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


def _normalize_url(url: str) -> str:
    # Neon/Render "postgres://..." beradi; SQLAlchemy psycopg3 drayverini kutadi
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class Store:
    def __init__(self, url: str) -> None:
        url = _normalize_url(url)
        kwargs = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        self.engine = create_engine(url, **kwargs)
        metadata.create_all(self.engine)
        self.kind = "sqlite" if url.startswith("sqlite") else "postgres"

    # ---- suhbat
    def add_turn(self, session_id: str, user_text: str, answer: str, provider: str = "") -> None:
        with self.engine.begin() as c:
            c.execute(insert(messages).values(
                session_id=session_id, user_text=user_text, answer=answer, provider=provider, created_at=_now(),
            ))

    def history(self, session_id: str, limit: int = 20) -> list[dict]:
        """Oxirgi `limit` ta savol-javob, eskisidan yangisiga."""
        with self.engine.connect() as c:
            rows = c.execute(
                select(messages.c.user_text, messages.c.answer, messages.c.provider)
                .where(messages.c.session_id == session_id)
                .order_by(messages.c.id.desc())
                .limit(limit)
            ).mappings().all()
        return [dict(r) for r in reversed(rows)]

    def clear_session(self, session_id: str) -> None:
        with self.engine.begin() as c:
            c.execute(delete(messages).where(messages.c.session_id == session_id))

    # ---- eslatmalar
    def add_note(self, session_id: str, text: str) -> None:
        with self.engine.begin() as c:
            c.execute(insert(notes).values(session_id=session_id, text=text[:2000], created_at=_now()))

    def list_notes(self, session_id: str, limit: int = 50) -> list[dict]:
        tz = ZoneInfo(settings().timezone)
        with self.engine.connect() as c:
            rows = c.execute(
                select(notes.c.text, notes.c.created_at)
                .where(notes.c.session_id == session_id)
                .order_by(notes.c.id.desc())
                .limit(limit)
            ).mappings().all()
        out = []
        for r in reversed(rows):
            created = r["created_at"]
            if created.tzinfo is None:  # SQLite vaqt zonasini saqlamaydi
                created = created.replace(tzinfo=datetime.timezone.utc)
            out.append({"text": r["text"], "created_at": created.astimezone(tz)})
        return out


_store: Store | None = None
_store_lock = threading.Lock()


def get_store() -> Store:
    global _store
    with _store_lock:
        if _store is None:
            _store = Store(settings().database_url)
        return _store
