from app.memory import Store, _normalize_url


def test_history_order_and_limit(store):
    for i in range(5):
        store.add_turn("s1", f"savol {i}", f"javob {i}", "Gemini")
    store.add_turn("s2", "boshqa", "suhbat")
    h = store.history("s1", limit=3)
    assert [m["user_text"] for m in h] == ["savol 2", "savol 3", "savol 4"]
    assert h[-1] == {"user_text": "savol 4", "answer": "javob 4", "provider": "Gemini"}


def test_clear_session_keeps_others_and_notes(store):
    store.add_turn("s1", "a", "b")
    store.add_turn("s2", "c", "d")
    store.add_note("s1", "muhim")
    store.clear_session("s1")
    assert store.history("s1") == []
    assert len(store.history("s2")) == 1
    assert [n["text"] for n in store.list_notes("s1")] == ["muhim"]


def test_survives_restart(tmp_path):
    url = f"sqlite:///{tmp_path / 'j.db'}"
    Store(url).add_turn("s1", "salom", "salom ser")
    assert Store(url).history("s1")[0]["answer"] == "salom ser"  # yangi ulanish — ma'lumot joyida


def test_notes_have_local_time(store):
    store.add_note("s1", "x")
    created = store.list_notes("s1")[0]["created_at"]
    assert created.tzinfo is not None and created.utcoffset().total_seconds() == 5 * 3600


def test_postgres_url_normalization():
    assert _normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert _normalize_url("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert _normalize_url("sqlite:///x.db") == "sqlite:///x.db"
