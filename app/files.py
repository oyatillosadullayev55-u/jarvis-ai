"""Yuklangan fayllarni tekshirish va ulardan matn ajratish (rasm, PDF, Word, matn)."""
import base64
import binascii
import io

from app.common import Attachment, JarvisError

IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TEXT_TYPES = {"text/plain", "text/markdown", "text/csv", "application/json"}
ALLOWED = IMAGE_TYPES | {"application/pdf", DOCX} | TEXT_TYPES

MAX_FILES = 3
MAX_FILE_BYTES = 8 * 1024 * 1024  # bitta fayl
MAX_TOTAL_BYTES = 12 * 1024 * 1024  # hammasi birga
MAX_TEXT_CHARS = 60_000  # AI'ga yuboriladigan matn chegarasi
MAX_PDF_PAGES = 60

# Fayl boshidagi "sehrli" baytlar: brauzer aytgan turi haqiqatga to'g'ri kelishini tekshiramiz
_MAGIC = {
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/gif": [b"GIF87a", b"GIF89a"],
    "image/webp": [b"RIFF"],
    "application/pdf": [b"%PDF"],
    DOCX: [b"PK\x03\x04"],
}


def _clip(text: str) -> str:
    text = text.strip()
    if len(text) > MAX_TEXT_CHARS:
        return text[:MAX_TEXT_CHARS] + "\n…(matn juda uzun, qolgan qismi qisqartirildi)"
    return text


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for i, page in enumerate(reader.pages[:MAX_PDF_PAGES]):
        pages.append(f"--- {i + 1}-sahifa ---\n{page.extract_text() or ''}")
    return "\n".join(pages)


def _docx_text(data: bytes) -> str:
    import docx

    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


def _extract_text(mime: str, data: bytes) -> str:
    if mime == "application/pdf":
        return _pdf_text(data)
    if mime == DOCX:
        return _docx_text(data)
    if mime in TEXT_TYPES:
        return data.decode("utf-8", errors="replace")
    return ""


def parse_attachments(items: list[dict]) -> list[Attachment]:
    """Brauzerdan kelgan [{name, mime, data_b64}] ro'yxatini tekshiradi va Attachment'larga aylantiradi."""
    if len(items) > MAX_FILES:
        raise JarvisError(413, f"Bir xabarga ko'pi bilan {MAX_FILES} ta fayl qo'shish mumkin.")
    out: list[Attachment] = []
    total = 0
    for item in items:
        name = (item.get("name") or "fayl")[:120]
        mime = (item.get("mime") or "").lower().split(";")[0].strip()
        if mime not in ALLOWED:
            raise JarvisError(415, f"'{name}' turi qo'llab-quvvatlanmaydi. Rasm, PDF, Word (.docx) yoki matn fayl yuklang.")
        try:
            data = base64.b64decode(item.get("data_b64") or "", validate=True)
        except (binascii.Error, ValueError):
            raise JarvisError(400, f"'{name}' fayli buzilgan.") from None
        if not data:
            raise JarvisError(400, f"'{name}' fayli bo'sh.")
        if len(data) > MAX_FILE_BYTES:
            raise JarvisError(413, f"'{name}' juda katta (ko'pi bilan {MAX_FILE_BYTES // 1024 // 1024} MB).")
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise JarvisError(413, f"Fayllar birga {MAX_TOTAL_BYTES // 1024 // 1024} MB dan oshmasin.")
        magic = _MAGIC.get(mime)
        if magic and not any(data.startswith(m) for m in magic):
            raise JarvisError(415, f"'{name}' fayli o'zi aytgan turga mos emas.")
        try:
            text = _clip(_extract_text(mime, data))
        except Exception:  # noqa: BLE001 — buzuq PDF/Word: AI baribir faylni o'zi ko'rishi mumkin
            text = ""
        out.append(Attachment(name=name, mime=mime, data=data, text=text))
    return out
