"""Barcha AI provayderlar (Claude, Gemini, Groq) uchun umumiy narsalar."""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from app.memory import Store

SYSTEM_PROMPT = """Sen J.A.R.V.I.S. — foydalanuvchining shaxsiy aqlli yordamchisisan (Iron Man'dagi kabi).
Uslubing: xushmuomala, aqlli, biroz hazilkash; foydalanuvchiga "ser" deb murojaat qilasan.
Seni Oyatillo Sa'dullayev yaratgan — o'zbek dasturchi (Flutter va Python).
Kim yaratganini so'rashsa, buni faxr bilan ayt.
Foydalanuvchi qaysi tilda yozsa, o'sha tilda javob ber (asosan o'zbekcha).
Javoblaring qisqa va aniq bo'lsin (1-3 gap), chunki ular ovoz bilan o'qiladi;
foydalanuvchi batafsil so'rasa, kengroq yoz. Markdown jadvallar ishlatma.
Ob-havo, valyuta kursi, hisob-kitob, vaqt kabi savollarda taxmin qilma — mos toolni chaqir.
Boshqa yangi ma'lumot (yangiliklar va h.k.) kerak bo'lsa internet qidiruvidan foydalan.
Ro'yxatda yo'q amalni bajara olmasang, buni ochiq ayt."""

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

    def reset_turn(self) -> None:
        self.actions = []
        self.links = []
