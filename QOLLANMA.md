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
| Ob-havo (3 kunlik) | "Samarqandda ob-havo qanday?" | ✅ | ✅ |
| Valyuta kursi (Markaziy bank) | "Dollar kursi qancha?" | ✅ | ✅ |
| Aniq hisob-kitob | "1 250 000 ning 12 foizi?" | ✅ | ✅ |
| YouTube / saytlar | "YouTube'da lo-fi musiqa qo'y" | ✅ ochadi | ✅ havola tugmasi |
| Dastur ochish | "Kalkulyatorni och" | ✅ | ❌ |
| Kompyuter holati | "Kompyuterim holati qanday?" | ✅ | ❌ |
| Eslatmalar (doimiy xotirada) | "Ertaga 10 da uchrashuv borligini eslab qol" | ✅ | ✅ |

**Bilimdon suhbatdosh:** istalgan mavzu, shaxs, joy, tushuncha yoki bitta so'z yozing (masalan *"Samarqand"*,
*"kvant kompyuter haqida"*, *"Alisher Navoiy"*) — Jarvis bilganini sarlavha va ro'yxatlar bilan batafsil aytib beradi.
Uzun matn yoki maqolani tashlasangiz (8000 belgigacha), uni tahlil qilib, qisqa mazmuni va asosiy fikrlarini beradi.
Ovoz yoqilgan bo'lsa, uzun javobning faqat qisqa mazmunini o'qiydi — to'liq matn ekranda qoladi.

**Fayl va havolalar bilan ishlash:**
- 📎 **Rasm** yuklang (yoki Ctrl+V bilan joylang, sahifaga sudrab tashlang) — Jarvis unda nima borligini aytadi:
  hujjat, taom, xato ekrani, uy vazifasi... (Gemini yoki Claude kerak; Groq rasm ko'rmaydi).
- 📄 **PDF, Word (.docx), matn** fayllarni o'qiydi: qisqa mazmun, asosiy fikrlar, savollaringizga hujjat asosida javob.
  Bir xabarga 3 tagacha fayl, har biri 8 MB gacha.
- 🔗 **Havola** tashlasangiz, sahifani ochib o'qiydi va tahlil qiladi (ichki tarmoq manzillari xavfsizlik uchun bloklangan).
- 📚 **Vikipediya** — shaxs, joy va voqealar haqida aniq faktlar.
- 🎨 **Rasm chizish** — "kosmosdagi mushuk rasmini chiz" (bepul Pollinations xizmati; tavsif o'sha xizmatga yuboriladi).
- ⧉ Har bir javob tagida **Nusxalash** tugmasi.

**Senior imkoniyatlar:**
- ⚡ **Jonli javob** — javob so'zma-so'z chiqadi (ChatGPT kabi), kutib o'tirmaysiz.
- 🧠 **Doimiy xotira** — sahifani yangilasangiz ham suhbat joyida; eslatmalar saqlanadi.
- 🔁 **AI zanjiri** — bir AI'ning limiti tugasa, keyingisi avtomatik javob beradi.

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

**Doimiy xotira (tavsiya etiladi):** bepul Render serveri qayta ishga tushganda lokal fayllar o'chadi.
Suhbatlar va eslatmalar saqlanib qolishi uchun bepul Postgres ulang:
1. https://neon.tech da (GitHub bilan) ro'yxatdan o'ting → **Create project** (region: Europe).
2. **Connection string** ni nusxalang (`postgresql://...` bilan boshlanadi).
3. Render → `jarvis-ai` → **Environment** → `DATABASE_URL` = shu qator → **Save, rebuild, and deploy**.

Saytdagi `/api/config` sahifasida `"memory": "postgres"` ko'rinsa — ulandi.

**Zaxira AI (Groq) qo'shish:** Render → `jarvis-ai` servisi → **Environment** → **Add Environment Variable** →
Key: `GROQ_API_KEY`, Value: Groq kalitingiz → **Save, rebuild, and deploy**.

**Bilib qo'ying:**
- GitHub'ga har safar push qilsangiz, Render saytni avtomatik yangilaydi.
- Bepul server 15 daqiqa ishlatilmasa uxlaydi — keyingi ochilishda ~1 daqiqa kutasiz.
- Kalit yoki parolni o'zgartirish: Render → servis → **Environment** → qiymatni tahrirlang → **Save changes**.

---

## 5.1. Telegram bot 🤖

Jarvis Telegram'da ham ishlaydi: matn, **ovozli xabar** (ovoz bilan javob beradi), rasm va fayllar.

1. Telegram'da **@BotFather** ga yozing → `/newbot` → bot nomi (masalan *Jarvis*) va username (masalan *mening_jarvis_bot*).
2. BotFather bergan **token**ni nusxalang (`123456:ABC...` ko'rinishida). ⚠️ Uni hech kimga bermang.
3. Render → `jarvis-ai` → **Environment** → `TELEGRAM_BOT_TOKEN` = token → **Save, rebuild, and deploy**.
4. Botingizga Telegram'da `/start` yozing — u **sizning ID raqamingizni** aytadi.
5. Render'da `TELEGRAM_ALLOWED_USERS` = shu ID (bir nechta bo'lsa vergul bilan) → saqlang.

Tayyor! Endi bot faqat ruxsat berilganlarga javob beradi (begonalar API kalitingizni ishlata olmaydi).

| Nima yuborasiz | Jarvis nima qiladi |
|---|---|
| Matn | Javob jonli chiqadi (xabar yangilanib boradi), chiroyli formatda |
| 🎙 Ovozli xabar | Eshitib matnga aylantiradi (Groq Whisper / Gemini), javobni **matn + ovoz** bilan beradi |
| 🖼 Rasm (izoh bilan yoki izohsiz) | Rasmda nima borligini aytadi / savolga javob beradi |
| 📄 PDF, Word, matn fayl | O'qib, tahlil qiladi |
| `/new` | Yangi suhbat |

> Bepul Render serveri uxlab qolgan bo'lsa, birinchi xabarga javob ~1 daqiqa kechikishi mumkin.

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
| `GEMINI_MODELS` | Gemini modellari zanjiri (vergul bilan): biri topilmasa yoki limiti tugasa keyingisi | `gemini-3.8-flash,gemini-3-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite` |
| `JARVIS_PUBLIC` | `1` — internetdagi rejim (xavfli amallar o'chadi) | o'chiq |
| `JARVIS_PASSWORD` | Saytga kirish paroli (`JARVIS_PUBLIC=1` da majburiy, `JARVIS_OPEN=1` bo'lmasa) | — |
| `JARVIS_OPEN` | `1` — ochiq demo: parolsiz kirish, faqat kunlik/daqiqalik limitlar himoya qiladi | o'chiq |
| `GEMINI_SEARCH` | `0` — Gemini'ning Google qidiruvini o'chiradi (bepul tarifda limiti 0 bo'lishi mumkin) | yoqiq |
| `JARVIS_DAILY_LIMIT` | Bir kunda jami savollar soni | `200` |
| `JARVIS_PER_MINUTE_LIMIT` | Bir kishidan daqiqasiga savollar | `10` |
| `DATABASE_URL` | Doimiy xotira (Postgres). Bo'lmasa — lokal `jarvis.db` (SQLite) | SQLite |
| `JARVIS_HISTORY_TURNS` | AI eslab qoladigan oxirgi savol-javoblar soni | `20` |
| `JARVIS_TZ` | Vaqt zonasi | `Asia/Tashkent` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot tokeni (@BotFather) | — |
| `TELEGRAM_ALLOWED_USERS` | Botdan foydalanishi mumkin bo'lgan Telegram ID'lar, vergul bilan | — |
| `JARVIS_VOICE` | Ovoz: `uz-UZ-SardorNeural` (erkak) yoki `uz-UZ-MadinaNeural` (ayol) | Sardor |
| `JARVIS_LISTEN_LANG` | Terminal ovozli rejimida eshitish tili | `uz-UZ` |
| `PORT` | Server porti | `8000` |

---

## 7. Loyiha tuzilishi

```
jarvis-ai/
├── server.py                # Veb saytni ishga tushirish: python server.py
├── jarvis.py                # Terminal rejimi: python jarvis.py [--voice]
├── app/
│   ├── config.py            # Barcha sozlamalar (.env dan)
│   ├── common.py            # Jarvis xarakteri (system prompt), xatolar, ToolContext
│   ├── tools.py             # Qobiliyatlar: ob-havo, valyuta, kalkulyator, YouTube, eslatmalar...
│   ├── chain.py             # AI zanjiri: Gemini -> Groq -> Claude, kontekstni uzatish
│   ├── memory.py            # Doimiy xotira: SQLite (lokal) yoki Postgres (internet)
│   ├── server.py            # FastAPI: parol, limitlar, jonli javob (SSE), tarix, ovoz
│   ├── telegram.py          # Telegram bot: webhook, jonli javob, ovoz, rasm, fayllar
│   ├── speech.py            # Ovoz -> matn (Groq Whisper / Gemini), matn -> ovoz (edge-tts)
│   ├── files.py             # Yuklangan fayllarni tekshirish, PDF/Word matnini ajratish
│   ├── cli.py, voice.py     # Terminal va ovozli rejim
│   ├── providers/           # Har bir AI: gemini.py, groq.py, claude.py (hammasi streaming)
│   └── static/              # Sayt: index.html, style.css, app.js
├── tests/                   # 48 ta avtomatik test (pytest)
├── .github/workflows/ci.yml # Har push'da testlar GitHub'da o'zi ishlaydi
├── render.yaml              # Render.com sozlamasi
├── requirements*.txt        # Kutubxonalar (web / hammasi / dasturchi)
└── pyproject.toml           # pytest va ruff sozlamalari
```

**Qanday ishlaydi:**
```
Brauzer ──(SSE: javob bo'laklab)──► app/server.py ──► app/chain.py ──► Gemini ─(limit)─► Groq ─(limit)─► Claude
                                         │                  │
                                         │                  └─► app/tools.py (ob-havo, valyuta, hisob...)
                                         ▼
                                   app/memory.py (suhbat + eslatmalar)
```

### Testlarni ishga tushirish
```powershell
pip install -r requirements-dev.txt
```
```powershell
pytest
```
```powershell
ruff check .
```
GitHub'ga push qilganingizda xuddi shu tekshiruvlar **Actions** bo'limida avtomatik ishlaydi (yashil ✅ — hammasi joyida).

---

## 8. Yangi qobiliyat qo'shish

Barcha AI'lar (Gemini, Groq, Claude) toollarni **bitta ro'yxatdan** oladi — qo'shish uchun faqat `app/tools.py` ni o'zgartirasiz.

Misol: "tasodifiy son" qobiliyati.

**1-qadam.** `app/tools.py` da funksiya yozing (birinchi parametr doim `ctx`):
```python
import random

def random_number(ctx: ToolContext, max_value: str) -> str:
    return str(random.randint(1, int(max_value)))
```

**2-qadam.** Xuddi shu fayldagi `TOOLS` ro'yxatiga qo'shing:
```python
Tool("random_number", "1 dan max_value gacha tasodifiy son.",
     _params(max_value="Eng katta son"), random_number, label="🎲 son"),
```
`public_ok=False` qo'shsangiz, bu tool faqat kompyuteringizda ishlaydi (internetdagi saytda yo'q).

**3-qadam.** `tests/test_tools.py` ga test yozing va `pytest` ni ishga tushiring.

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
