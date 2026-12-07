import pytest
from fastapi.testclient import TestClient

from app import telegram
from app.config import Settings
from app.server import RateLimiter, Sessions, create_app
from app.telegram import TelegramBot, md_to_tg_html, parse_allowed, speech_summary, split_message

OWNER = 111
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 30  # Telegram fotolarni doim JPEG qilib beradi
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 30


class SyncPool:
    """Testda fon ishini darhol bajaramiz."""

    def submit(self, fn, *a):
        fn(*a)


@pytest.fixture
def bot(store, monkeypatch):
    calls: list[tuple[str, dict]] = []
    b = TelegramBot("123:SECRET", Sessions(Settings(public=True, password="x" * 8), store),
                    RateLimiter(100, 100), store, "uz-UZ-SardorNeural", {OWNER})
    b._pool = SyncPool()
    msg_ids = iter(range(1, 1000))

    def fake_api(method, files=None, **params):
        calls.append((method, {**params, **({"files": list(files)} if files else {})}))
        return {"message_id": next(msg_ids)} if method == "sendMessage" else True

    monkeypatch.setattr(b, "api", fake_api)
    monkeypatch.setattr(b, "download", lambda file_id: JPEG if file_id.startswith("photo") else b"OggS-audio")
    monkeypatch.setattr(telegram, "synthesize", lambda text, voice: b"ID3-mp3")
    b.calls = calls
    return b


def update(text=None, user=OWNER, chat_type="private", uid=1, **extra):
    msg = {"chat": {"id": user, "type": chat_type}, "from": {"id": user}, **extra}
    if text is not None:
        msg["text"] = text
    return {"update_id": uid, "message": msg}


def methods(bot):
    return [m for m, _ in bot.calls]


# ---------------------------------------------------------------- formatlash
def test_markdown_to_telegram_html_is_safe():
    out = md_to_tg_html("## Sarlavha\n- **muhim** va *qiya*\n<script>x</script> `kod` [havola](https://kun.uz)\n"
                        "```py\nif a < b: pass\n```")
    assert "<b>Sarlavha</b>" in out and "• <b>muhim</b> va <i>qiya</i>" in out
    assert "&lt;script&gt;" in out and "<script>" not in out
    assert "<code>kod</code>" in out and '<a href="https://kun.uz">havola</a>' in out
    assert "<pre>if a &lt; b: pass</pre>" in out


def test_split_and_summary():
    text = "qator\n" * 2000
    parts = split_message(text, limit=4000)
    assert len(parts) == 4 and all(len(p) <= 4000 for p in parts)
    assert "".join(parts).replace("\n", "") == text.replace("\n", "")  # hech narsa yo'qolmadi
    assert speech_summary("Birinchi gap. Ikkinchi gap.\n\n## Batafsil\n- ko'p narsa") == "Birinchi gap. Ikkinchi gap."
    assert parse_allowed("111, 222 abc -333") == {111, 222, -333}


# ---------------------------------------------------------------- ruxsat
def test_stranger_gets_their_id_and_nothing_else(bot, fake_providers):
    created = fake_providers(gemini={})
    bot.process(update("salom", user=999))
    assert methods(bot) == ["sendMessage"]
    assert "999" in bot.calls[0][1]["text"] and "shaxsiy" in bot.calls[0][1]["text"]
    assert "gemini" not in created  # begona odam AI'ni ishlata olmaydi


def test_unconfigured_bot_explains_setup(bot):
    bot.allowed = set()
    bot.process(update("salom", user=555))
    assert "TELEGRAM_ALLOWED_USERS" in bot.calls[0][1]["text"] and "555" in bot.calls[0][1]["text"]


def test_group_chats_are_ignored(bot):
    bot.process(update("salom", chat_type="group"))
    assert bot.calls == []


# ---------------------------------------------------------------- suhbat
def test_text_answer_is_streamed_and_formatted(bot, fake_providers):
    fake_providers(gemini={"reply": "**Samarqand** qadimiy shahar"})
    bot.process(update("Samarqand"))
    assert methods(bot)[:2] == ["sendChatAction", "sendMessage"]  # "O'ylayapman..."
    final = [p for m, p in bot.calls if m == "editMessageText"][-1]
    assert final["parse_mode"] == "HTML" and final["text"] == "<b>Samarqand</b> qadimiy shahar"
    assert "sendAudio" not in methods(bot)  # matnga matn bilan javob


def test_voice_message_is_transcribed_and_answered_with_voice(bot, fake_providers, monkeypatch):
    created = fake_providers(gemini={"reply": "Toshkentda bugun quyoshli."})
    monkeypatch.setattr(telegram, "transcribe", lambda audio, name, mime: "Toshkentda ob-havo qanday?")
    bot.process(update(voice={"file_id": "voice1", "mime_type": "audio/ogg"}))
    assert created["gemini"].asked == ["Toshkentda ob-havo qanday?"]
    heard = [p["text"] for m, p in bot.calls if m == "sendMessage"][0]
    assert "Toshkentda ob-havo qanday?" in heard
    audio = [p for m, p in bot.calls if m == "sendAudio"]
    assert audio and audio[0]["files"] == ["audio"]


def test_photo_is_passed_to_vision_model(bot, fake_providers):
    created = fake_providers(gemini={"reply": "Bu rasm"})
    bot.process(update(caption="bu nima?", photo=[{"file_id": "photo-small"}, {"file_id": "photo-big"}]))
    att = created["gemini"].attachments
    assert created["gemini"].asked == ["bu nima?"] and att[0].kind == "image" and att[0].data == JPEG


def test_bad_document_is_rejected_politely(bot, fake_providers):
    fake_providers(gemini={})
    bot.process(update(document={"file_id": "doc1", "file_name": "virus.exe", "mime_type": "application/x-msdownload"}))
    assert "qo'llab-quvvatlanmaydi" in bot.calls[-1][1]["text"]


def test_generated_images_and_links_are_sent(bot, fake_providers, monkeypatch):
    created = fake_providers(gemini={"reply": "tayyor"})

    def stream_with_tools(text, attachments=None):
        p = created["gemini"]
        p.ctx.images.append({"url": "https://image.pollinations.ai/prompt/cat", "alt": "cat"})
        p.ctx.links.append({"title": "▶ YouTube: lo-fi", "url": "https://www.youtube.com/results?q=lo-fi"})
        yield "tayyor"

    bot.process(update("salom", uid=1))  # provayderni yaratish uchun
    monkeypatch.setattr(created["gemini"], "stream", stream_with_tools)
    bot.calls.clear()
    bot.process(update("mushuk chiz", uid=2))
    assert "sendPhoto" in methods(bot)
    kb = [p for m, p in bot.calls if m == "sendMessage" and "reply_markup" in p][0]["reply_markup"]
    assert kb["inline_keyboard"][0][0]["url"].startswith("https://www.youtube.com/")


def test_new_command_resets_conversation(bot, fake_providers, store):
    fake_providers(gemini={"reply": "ok"})
    bot.process(update("salom"))
    assert store.history(f"tg-{OWNER}")
    bot.process(update("/new", uid=2))
    assert store.history(f"tg-{OWNER}") == []


def test_duplicate_updates_are_answered_once(bot, fake_providers):
    created = fake_providers(gemini={"reply": "ok"})
    bot.handle_update(update("salom", uid=7))
    bot.handle_update(update("salom", uid=7))
    assert created["gemini"].asked == ["salom"]


# ---------------------------------------------------------------- webhook
def test_webhook_requires_telegram_secret(store, monkeypatch):
    handled = []
    monkeypatch.setattr(TelegramBot, "handle_update", lambda self, u: handled.append(u))
    cfg = Settings(public=True, password="sirli-parol", telegram_token="123:SECRET", telegram_allowed=str(OWNER),
                   public_url="")
    c = TestClient(create_app(cfg, store))
    secret = TelegramBot("123:SECRET", None, None, None, "", set()).secret
    assert c.post("/telegram/webhook", json={"update_id": 1}).status_code == 403
    assert c.post("/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "xato"}).status_code == 403
    r = c.post("/telegram/webhook", json={"update_id": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": secret})
    assert r.status_code == 200 and handled == [{"update_id": 1}]  # sayt paroli shart emas
    assert c.get("/").status_code == 401  # sayt esa hali ham parol bilan


def test_webhook_absent_without_token(store):
    c = TestClient(create_app(Settings(public=True, password="sirli-parol"), store))
    assert c.post("/telegram/webhook", json={}).status_code == 404
