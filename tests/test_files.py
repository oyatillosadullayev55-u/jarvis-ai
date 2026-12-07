import base64
import io

import pytest

from app.chain import Assistant
from app.common import JarvisError
from app.files import DOCX, parse_attachments

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def make_docx(text: str) -> bytes:
    import docx

    d = docx.Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pdf(text: str) -> bytes:
    # Bitta sahifali, matnli eng kichik PDF
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def test_image_is_accepted_without_text():
    [a] = parse_attachments([{"name": "rasm.png", "mime": "image/png", "data_b64": b64(PNG)}])
    assert a.kind == "image" and a.text == ""


def test_pdf_docx_and_text_are_read():
    files = parse_attachments([
        {"name": "hujjat.pdf", "mime": "application/pdf", "data_b64": b64(make_pdf("Salom PDF"))},
        {"name": "xat.docx", "mime": DOCX, "data_b64": b64(make_docx("Salom Word"))},
        {"name": "eslatma.txt", "mime": "text/plain", "data_b64": b64(b"Salom matn")},
    ])
    assert "Salom PDF" in files[0].text and files[0].kind == "pdf"
    assert "Salom Word" in files[1].text and files[1].kind == "text"
    assert files[2].text == "Salom matn"
    assert "[Yuklangan fayl: xat.docx]" in files[1].as_text_block()


@pytest.mark.parametrize("item,status", [
    ({"name": "x.exe", "mime": "application/x-msdownload", "data_b64": b64(b"MZ")}, 415),
    ({"name": "soxta.png", "mime": "image/png", "data_b64": b64(b"<script>alert(1)</script>")}, 415),
    ({"name": "buzuq.png", "mime": "image/png", "data_b64": "@@@notbase64@@@"}, 400),
    ({"name": "katta.png", "mime": "image/png", "data_b64": b64(PNG + b"\x00" * (9 * 1024 * 1024))}, 413),
])
def test_bad_files_are_rejected(item, status):
    with pytest.raises(JarvisError) as e:
        parse_attachments([item])
    assert e.value.status == status


def test_too_many_files():
    item = {"name": "r.png", "mime": "image/png", "data_b64": b64(PNG)}
    with pytest.raises(JarvisError) as e:
        parse_attachments([item] * 4)
    assert e.value.status == 413


def test_images_only_go_to_vision_models(fake_providers, store):
    created = fake_providers(gemini={"error": JarvisError(429, "limit")}, groq={"reply": "groq"},
                             claude={"reply": "claude ko'rdi"})
    files = parse_attachments([{"name": "r.png", "mime": "image/png", "data_b64": b64(PNG)}])
    a = Assistant(session_id="s1", store=store)
    assert a.ask("bu nima?", files) == "claude ko'rdi"  # Groq rasm ko'rmaydi — chetlab o'tildi
    assert "groq" not in created
    assert created["claude"].attachments == files
    # Xotirada faylning o'zi emas, faqat belgisi saqlanadi
    assert store.history("s1")[0]["user_text"] == "bu nima?\n[📎 r.png]"


def test_image_without_vision_provider_is_explained(fake_providers, store):
    fake_providers(groq={})
    files = parse_attachments([{"name": "r.png", "mime": "image/png", "data_b64": b64(PNG)}])
    with pytest.raises(JarvisError) as e:
        Assistant(session_id="s1", store=store).ask("bu nima?", files)
    assert e.value.status == 422 and "Groq" in e.value.message
