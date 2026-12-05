# 📘 J.A.R.V.I.S. — to'liq qo'llanma

Bu qo'llanma Jarvis'ni noldan ishga tushirishni va internetga joylashni qadam-baqadam tushuntiradi.
Dasturlashni bilmasangiz ham bo'ladi — buyruqlarni nusxalab qo'ying.

---

## Mundarija
1. [Jarvis nima?](#1-jarvis-nima)
2. [Kerakli narsalar](#2-kerakli-narsalar)
3. [Bepul AI kalitini olish (Gemini)](#3-bepul-ai-kalitini-olish-gemini)
4. [Kompyuterda ishga tushirish](#4-kompyuterda-ishga-tushirish)
5. [Internetga joylash (Render.com)](#5-internetga-joylash-rendercom)
6. [Sozlamalar](#6-sozlamalar)
7. [Loyiha tuzilishi](#7-loyiha-tuzilishi)
8. [Yangi qobiliyat qo'shish](#8-yangi-qobiliyat-qoshish)
9. [Muammolar va yechimlar](#9-muammolar-va-yechimlar)
10. [Xavfsizlik](#10-xavfsizlik)

---

## 1. Jarvis nima?

Jarvis — o'zbek tilida gaplashadigan shaxsiy AI yordamchi. U uch xil usulda ishlaydi:

| Usul | Buyruq | Qayerda |
|---|---|---|
| 💬 Terminalda yozish | `python jarvis.py` | Kompyuteringizda |
| 🎙 Terminalda ovoz bilan | `python jarvis.py --voice` | Kompyuteringizda |
| 🌐 Veb sayt | `python server.py` | Brauzerda (kompyuterda yoki internetda) |

**Nimalar qila oladi:**

| Qobiliyat | Misol | Kompyuterda | Internetdagi saytda |
|---|---|:---:|:---:|
| Suhbat, savol-javob | "Python nima?" | ✅ | ✅ |
| Internetdan qidirish | "Bugun Toshkentda ob-havo qanday?" | ✅ | ✅ |
| Vaqt va sana | "Soat necha bo'ldi?" | ✅ | ✅ |
| YouTube / saytlar | "YouTube'da lo-fi musiqa qo'y" | ✅ ochadi | ✅ havola tugmasi |
| Dastur ochish | "Kalkulyatorni och" | ✅ | ❌ |
| Kompyuter holati | "Kompyuterim holati qanday?" | ✅ | ❌ |
| Eslatmalar | "Ertaga 10 da uchrashuv borligini eslab qol" | ✅ | ❌ |

> Internetdagi saytda kompyuterni boshqaradigan amallar ataylab o'chirilgan — aks holda ular
> sizning emas, hosting serverining kompyuterida bajarilardi.

**Qaysi AI ishlaydi:**

| Tartib | AI | Narxi | Kalit |
|:---:|---|---|---|
| 1 | Google Gemini (Flash) | **Bepul** (kunlik limit bilan) | `GEMINI_API_KEY` |
| 2 | Groq (gpt-oss-120b) | **Bepul** (kunlik limit bilan), juda tez | `GROQ_API_KEY` |
| 3 | Claude (Opus 5.5) | Pullik, eng kuchli | `ANTHROPIC_API_KEY` |

**AI zanjiri:** kaliti berilgan AI'lar shu tartibda ishlaydi. Gemini'ning limiti tugasa yoki xato bersa,
Jarvis **avtomatik** Groq'ga, u ham ishlamasa Claude'ga o'tadi — suhbat konteksti saqlanadi.
Limiti tugagan AI 10 daqiqa chetlab o'tiladi, keyin yana sinab ko'riladi.
Saytda har bir javob ustida qaysi AI javob bergani ko'rinadi (masalan, `JARVIS · Groq`).

---

## 2. Kerakli narsalar

- **Python 3.10+** — https://www.python.org/downloads/ (o'rnatishda **"Add Python to PATH"** belgisini qo'ying)
- **VS Code** — https://code.visualstudio.com/ (+ "Python" kengaytmasi)
- **Git** — https://git-scm.com/
- **Google akkaunt** — bepul Gemini kaliti uchun
- Ovozli rejim uchun: mikrofon va **Chrome** yoki **Edge** brauzeri

Tekshirish (terminalda):
```powershell
python --version
```

---

## 3. Bepul AI kalitini olish (Gemini)

1. https://aistudio.google.com/apikey sahifasini oching.
2. Google akkauntingiz bilan kiring, shartlarga rozilik bering.
3. **Create API key** tugmasini bosing.
4. Chiqqan kalitni (`AIza...` bilan boshlanadi) nusxalab oling.

> ⚠️ Kalit — parol kabi. Uni hech kimga yubormang, GitHub'ga yuklamang, chatlarga yozmang.
> Oshkor bo'lsa, o'sha sahifada o'chirib, yangisini yarating.

> ℹ️ Bepul tarifda Google so'rovlaringizni modellarini yaxshilash uchun ishlatishi mumkin —
> shaxsiy ma'lumotlarni yozmang. Kunlik limitni AI Studio'da ko'rasiz.

### Zaxira bepul AI: Groq kaliti (tavsiya etiladi)
1. https://console.groq.com/keys sahifasiga kiring (Google yoki GitHub bilan).
2. **Create API Key** → nom bering (masalan `jarvis`) → kalitni nusxalang (`gsk_...` bilan boshlanadi).
3. `.env` fayliga `GROQ_API_KEY=gsk_...` deb yozing (Render'da — servisning **Environment** bo'limiga).

<details>
<summary><b>Claude kalitini olish (ixtiyoriy, pullik)</b></summary>

1. https://console.anthropic.com da ro'yxatdan o'ting.
2. **Settings → Billing** — Visa/Mastercard bilan kamida $5 kredit sotib oling.
3. **API Keys → Create Key** — `sk-ant-...` kalitni nusxalang (faqat bir marta ko'rsatiladi).
4. `.env` fayliga `ANTHROPIC_API_KEY=...` deb yozing. Claude birinchi bo'lsin desangiz: `JARVIS_PROVIDERS=claude,gemini,groq`.

</details>

---

## 4. Kompyuterda ishga tushirish

### 4.1. Loyihani yuklab olish
```powershell
git clone https://github.com/oyatillosadullayev55-u/jarvis-ai.git
```
```powershell
cd jarvis-ai
```
```powershell
code .
```

### 4.2. Kutubxonalarni o'rnatish (VS Code terminalida: `Ctrl + ~`)
```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\activate
```
```powershell
pip install -r requirements.txt
```

> `PyAudio` o'rnatilmasa — bu faqat terminal ovozli rejimiga kerak. Veb sayt usiz ham ishlaydi:
> `pip install -r requirements-web.txt`

### 4.3. Kalitni yozish
```powershell
copy .env.example .env
```
`.env` faylini oching va kalitni qo'ying:
```env
GEMINI_API_KEY=AIza...sizning_kalitingiz
```

### 4.4. Ishga tushirish

**Veb sayt (tavsiya etiladi):**
```powershell
python server.py
```
Brauzerda oching: **http://localhost:8000**

**Terminalda:**
```powershell
python jarvis.py
```
```powershell
python jarvis.py --voice
```

Yoki VS Code'da **F5** → kerakli variantni tanlang: "Jarvis (veb sayt)", "Jarvis (matn)", "Jarvis (ovoz)".

### 4.5. Veb saytdan foydalanish
- Pastdagi maydonga yozing va **Enter** bosing.
- 🎙 tugmasi yoki **Ctrl + Space** — o'zbekcha gapiring (birinchi marta brauzer mikrofon ruxsatini so'raydi).
- 🔊 — javoblarni ovoz bilan o'qishni yoqish/o'chirish.
- ↺ **Yangi suhbat** — suhbatni tozalash.

---

## 5. Internetga joylash (Render.com)

Saytni telefon yoki boshqa kompyuterdan ham ochish uchun uni bepul Render.com'ga joylaysiz.

1. https://render.com ga kiring → **Get Started** → **GitHub** orqali ro'yxatdan o'ting.
2. **New +** → **Blueprint** → `jarvis-ai` repo'sini tanlang (ko'rinmasa — **Configure GitHub** orqali ruxsat bering).
3. Sahifani to'ldiring:

   | Maydon | Nima yoziladi |
   |---|---|
   | Blueprint Name | `jarvis-ai` |
   | Branch | `main` (o'zgartirmang) |
   | Blueprint Path | bo'sh qoldiring |
   | `GEMINI_API_KEY` | bepul Gemini kalitingiz |
   | `JARVIS_PASSWORD` | saytga kirish paroli (kamida 6 belgi, o'zingiz o'ylab toping) |

4. **Deploy Blueprint** tugmasini bosing.
5. 2–5 daqiqada servis **Live** bo'ladi. Manzil: `https://jarvis-ai-xxxx.onrender.com`.
6. Saytni oching → login oynasi chiqadi:
   - **Username:** istalgan narsa
   - **Password:** `JARVIS_PASSWORD` qiymati

**Zaxira AI (Groq) qo'shish:** Render → `jarvis-ai` servisi → **Environment** → **Add Environment Variable** →
Key: `GROQ_API_KEY`, Value: Groq kalitingiz → **Save, rebuild, and deploy**.

**Bilib qo'ying:**
- GitHub'ga har safar push qilsangiz, Render saytni avtomatik yangilaydi.
- Bepul server 15 daqiqa ishlatilmasa uxlaydi — keyingi ochilishda ~1 daqiqa kutasiz.
- Kalit yoki parolni o'zgartirish: Render → servis → **Environment** → qiymatni tahrirlang → **Save changes**.

---

## 6. Sozlamalar

Barchasi `.env` faylida (kompyuterda) yoki Render'ning **Environment** bo'limida (internetda) yoziladi.

| O'zgaruvchi | Vazifasi | Standart qiymat |
|---|---|---|
| `GEMINI_API_KEY` | Bepul Gemini kaliti | — |
| `GROQ_API_KEY` | Bepul zaxira Groq kaliti | — |
| `ANTHROPIC_API_KEY` | Claude kaliti (pullik) | — |
| `JARVIS_PROVIDERS` | AI'lar tartibi, masalan `gemini,groq,claude` | kaliti borlari, bepullari oldin |
| `GROQ_MODEL` | Groq modeli | `openai/gpt-oss-120b` |
| `GEMINI_MODEL` | Gemini modeli | `gemini-flash-latest` |
| `GEMINI_FALLBACK_MODEL` | Limit tugaganda o'tiladigan model | `gemini-flash-lite-latest` |
| `JARVIS_PUBLIC` | `1` — internetdagi rejim (xavfli amallar o'chadi) | o'chiq |
| `JARVIS_PASSWORD` | Saytga kirish paroli (`JARVIS_PUBLIC=1` da majburiy) | — |
| `JARVIS_DAILY_LIMIT` | Bir kunda jami savollar soni | `200` |
| `JARVIS_PER_MINUTE_LIMIT` | Bir kishidan daqiqasiga savollar | `10` |
| `JARVIS_VOICE` | Ovoz: `uz-UZ-SardorNeural` (erkak) yoki `uz-UZ-MadinaNeural` (ayol) | Sardor |
| `JARVIS_LISTEN_LANG` | Terminal ovozli rejimida eshitish tili | `uz-UZ` |
| `PORT` | Server porti | `8000` |

---

## 7. Loyiha tuzilishi

```
jarvis-ai/
├── jarvis.py            # Claude yordamchisi + AI zanjiri + terminal rejimi
├── gemini_provider.py   # Bepul Gemini yordamchisi
├── groq_provider.py     # Bepul zaxira: Groq yordamchisi
├── common.py            # Umumiy: Jarvis xarakteri (system prompt), xatolar
├── tools.py             # Kompyuterdagi amallar (dastur ochish, YouTube, eslatmalar...)
├── voice.py             # Terminal ovozli rejimi: eshitish va gapirish
├── server.py            # Veb sayt serveri (FastAPI): parol, limitlar, API
├── static/
│   ├── index.html       # Sayt sahifasi
│   ├── style.css        # Dizayn (HUD uslubi)
│   └── app.js           # Sayt mantig'i: chat, mikrofon, ovoz
├── render.yaml          # Render.com sozlamasi
├── requirements.txt     # Barcha kutubxonalar
├── requirements-web.txt # Faqat veb sayt uchun kutubxonalar
├── .env.example         # Sozlamalar namunasi (.env ga nusxalanadi)
└── .vscode/launch.json  # VS Code'da F5 bilan ishga tushirish
```

**Qanday ishlaydi:**
```
Siz (brauzer) ──► server.py ──► Gemini ─(limit)─► Groq ─(limit)─► Claude
                     │              │
                     │      "kalkulyatorni och" kerak
                     │              ▼
                     │         tools.py (amalni bajaradi)
                     ▼
               javob + o'zbekcha ovoz (edge-tts)
```

---

## 8. Yangi qobiliyat qo'shish

Misol: "tasodifiy son ayt" qobiliyati.

**1-qadam.** `tools.py` da funksiya yozing:
```python
import random

def random_number(max_value: int) -> str:
    return str(random.randint(1, max_value))
```

**2-qadam.** Xuddi shu faylda `HANDLERS` ga qo'shing:
```python
HANDLERS = {
    ...
    "random_number": random_number,
}
```

**3-qadam (Claude uchun).** `TOOL_DEFINITIONS` ro'yxatiga tavsif qo'shing:
```python
{
    "name": "random_number",
    "description": "1 dan max_value gacha tasodifiy son qaytaradi.",
    "input_schema": {
        "type": "object",
        "properties": {"max_value": {"type": "integer", "description": "Eng katta son"}},
        "required": ["max_value"],
        "additionalProperties": False,
    },
    "strict": True,
},
```

**4-qadam (Gemini uchun).** `gemini_provider.py` dagi `_functions()` ichiga qo'shing:
```python
def random_number(max_value: int) -> str:
    """1 dan max_value gacha tasodifiy son qaytaradi."""
    self.last_actions.append("random_number")
    return T.random_number(max_value)
```
va `fns = [...]` ro'yxatiga `random_number` ni qo'shing.

**5-qadam.** Serverni qayta ishga tushiring va so'rang: *"1 dan 100 gacha tasodifiy son ayt"*.

---

## 9. Muammolar va yechimlar

| Muammo | Yechim |
|---|---|
| `python` topilmadi | Python'ni qayta o'rnating, **"Add to PATH"** ni belgilang, VS Code'ni qayta oching |
| `pip install` da PyAudio xatosi | `pip install -r requirements-web.txt` — veb sayt PyAudio'siz ishlaydi |
| "GEMINI_API_KEY topilmadi" | `.env` fayli loyiha papkasida ekanini va kalit to'g'ri yozilganini tekshiring, serverni qayta ishga tushiring |
| "Gemini kaliti noto'g'ri" | AI Studio'dan kalitni qaytadan nusxalang (bo'sh joylarsiz) |
| "Barcha bepul AI'larning limiti tugadi" | Kuting (limitlar har kuni yangilanadi), `GROQ_API_KEY` qo'shilganini tekshiring yoki Claude kalitini qo'shing |
| 🎙 tugmasi ishlamaydi | Chrome yoki Edge ishlating; manzil satridagi 🔒 → mikrofonga ruxsat bering |
| Ovoz chiqmayapti | 🔊 yoqilganini va kompyuter ovozi o'chiq emasligini tekshiring |
| Render'da "Deploy failed" | Render → servis → **Logs** — oxirgi qizil qatorlarni o'qing |
| Render: "JARVIS_PASSWORD kamida 6 belgi" | **Environment** bo'limida parolni uzunroq qiling |
| Sayt sekin ochiladi | Bepul Render serveri uxlagan — ~1 daqiqa kuting |
| `Address already in use` | Server allaqachon ishlayapti — eski terminalni yoping yoki boshqa port bilan ishga tushiring: `$env:PORT=8001; python server.py` |

---

## 10. Xavfsizlik

- 🔑 `.env` fayli `.gitignore` da — u GitHub'ga **hech qachon** yuklanmaydi. Kalitlarni faqat `.env` yoki Render **Environment** bo'limiga yozing.
- 🔒 Internetdagi sayt parol bilan himoyalangan; parolsiz server umuman ishga tushmaydi.
- 🛡 Kunlik va daqiqalik limitlar kalitingizni begonalar sarflab yuborishidan saqlaydi.
- 🚫 Kompyuteringizda `python server.py` faqat `127.0.0.1` da ishlaydi — uni routerda ochmang (port forwarding qilmang).
- ♻️ Kalit oshkor bo'lsa — darhol o'chirib, yangisini yarating.

---

🤖 *"Doim xizmatingizda, ser."*
