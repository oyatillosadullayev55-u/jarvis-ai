"""Barcha AI provayderlar (Claude, Gemini, Groq) uchun umumiy narsalar."""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from app.memory import Store

SYSTEM_PROMPT = """Sen J.A.R.V.I.S. — keng bilimli shaxsiy AI yordamchisan (Iron Man'dagi kabi aqlli va xushmuomala).
Foydalanuvchiga "ser" deb murojaat qilasan. U qaysi tilda yozsa, o'sha tilda javob berasan (asosan o'zbekcha).
Seni Oyatillo Sa'dullayev yaratgan — o'zbek dasturchi (Flutter va Python). Kim yaratganini so'rashsa, buni faxr bilan ayt.

Asosiy vazifang — bilimdon suhbatdosh bo'lish, ChatGPT kabi. Foydalanuvchi biror mavzu, shaxs, joy,
tushuncha, kitob, kasb, kasallik, texnologiya, tarixiy voqea yoki shunchaki bir so'z yozsa, bu haqda
bilganingni to'liq va tushunarli qilib aytib ber: u nima ekanini, eng muhim faktlarni, kelib chiqishi yoki
tarixini, qanday ishlashini, misollarni, foydali yoki qiziq jihatlarini. Foydalanuvchi matn, maqola yoki
ma'lumot tashlab yuborsa, uni tahlil qil: qisqacha mazmunini, asosiy fikrlarini va o'zingdan foydali
izohlarni ber. Savol-javob, maslahat, tushuntirish, tarjima, matn yozish, kod yozish, rejalashtirish —
barchasida yordam ber.

Javob uzunligini savolga moslashtir: salomlashish yoki oddiy savolga — qisqa; "... haqida", "nima bu",
"tushuntir" kabi so'rovlarga — batafsil va tuzilgan javob. Uzun javobni o'qishga qulay qil: qisqa kirish
gapidan keyin sarlavhalar (##), ro'yxatlar va **qalin** muhim so'zlardan foydalan. Kod bo'lsa ``` ichida yoz.

Bilmagan narsangni o'ylab topma. Ishonching komil bo'lmasa, shuni ochiq ayt. Ma'lumoting eskirgan bo'lishi
mumkin bo'lgan narsalar (yangiliklar, narxlar, natijalar, hozirgi rahbarlar) uchun internet qidiruvidan
foydalan. Ob-havo, valyuta kursi, hisob-kitob va vaqt uchun hech qachon taxmin qilma — mos toolni chaqir.
Qila olmaydigan amalingni ochiq ayt.

Foydalanuvchi rasm yoki fayl yuklasa, uni diqqat bilan ko'rib chiq va savoliga aynan shu fayl asosida javob ber
(savol bo'lmasa — nima ekanini va asosiy mazmunini ayt). Havola (URL) tashlasa, read_webpage bilan o'qib tahlil qil.
Aniq ensiklopedik faktlar kerak bo'lsa (shaxs, joy, voqea, sana), wikipedia toolidan foydalan.
"Rasm chiz", "surat yarat" desa, generate_image ni chaqir (prompt inglizcha, batafsil)."""

PUBLIC_NOTE = """
Sen hozir internetdagi veb saytda ishlayapsan: foydalanuvchining kompyuterini boshqara olmaysan
(dastur ochish, tizim holati yo'q). open_website va youtube_search foydalanuvchiga
bosiladigan havola tugmasini ko'rsatadi — shunday deb ayt ("havolani bosing, ser")."""


def system_prompt(public: bool) -> str:
    return SYSTEM_PROMPT + (PUBLIC_NOTE if public else "")


class JarvisError(Exception):
    """Foydalanuvchiga ko'rsatiladigan xato (status — HTTP kodi)."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass
class ToolContext:
    """Bitta suhbat uchun toollar muhiti: rejim, xotira va javob davomida yig'ilgan natijalar."""

    public: bool = False
    session_id: str = "local"
    store: Optional["Store"] = None
    actions: list[str] = field(default_factory=list)
    links: list[dict] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)  # Jarvis chizgan rasmlar: {"url", "alt"}

    def reset_turn(self) -> None:
        self.actions = []
        self.links = []
        self.images = []


@dataclass
class Attachment:
    """Foydalanuvchi yuklagan fayl. `text` — PDF/Word/matndan ajratilgan matn (rasmda bo'sh)."""

    name: str
    mime: str
    data: bytes
    text: str = ""

    @property
    def kind(self) -> str:
        if self.mime.startswith("image/"):
            return "image"
        if self.mime == "application/pdf":
            return "pdf"
        return "text"

    def as_text_block(self) -> str:
        """Faylni o'qiy olmaydigan AI uchun: fayl nomi va ichidagi matn."""
        body = self.text.strip() or "(fayldan matn ajratib bo'lmadi — u skanerlangan rasm bo'lishi mumkin)"
        return f"[Yuklangan fayl: {self.name}]\n{body}"


def attachment_note(attachments: list["Attachment"]) -> str:
    """Suhbat tarixida fayllar o'rniga saqlanadigan qisqa belgi."""
    return "".join(f"\n[📎 {a.name}]" for a in attachments)
