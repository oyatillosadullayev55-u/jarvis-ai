# 🤖 J.A.R.V.I.S. — shaxsiy AI yordamchi

> 📘 **Yangi boshlovchilar uchun to'liq qo'llanma: [QOLLANMA.md](QOLLANMA.md)**

O'zbek tilida gaplashadi, ovoz bilan boshqariladi. Uch xil AI bilan ishlaydi:

| AI | Narxi | Kalit |
|---|---|---|
| **Google Gemini** (Flash) | **Bepul** (kunlik limit bilan, karta kerak emas) | https://aistudio.google.com/apikey → `GEMINI_API_KEY` |
| **Groq** (gpt-oss-120b) | **Bepul** zaxira, juda tez | https://console.groq.com/keys → `GROQ_API_KEY` |
| **Claude** (Opus 5.5) | Pullik, kuchliroq | https://console.anthropic.com → `ANTHROPIC_API_KEY` |

Kaliti berilgan AI'lar zanjir bo'lib ishlaydi: Gemini limiti tugasa — avtomatik Groq, keyin Claude (tartib: `JARVIS_PROVIDERS=gemini,groq,claude`).

[![CI](https://github.com/oyatillosadullayev55-u/jarvis-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/oyatillosadullayev55-u/jarvis-ai/actions/workflows/ci.yml)

## Imkoniyatlar
- 🤖 **Telegram bot** — matn, ovozli xabar (ovoz bilan javob), rasm va fayllar ([qo'llanma](QOLLANMA.md#51-telegram-bot-))
- ⚡ Jonli javob — so'zma-so'z chiqadi (streaming)
- 🧠 Doimiy xotira — suhbat va eslatmalar saqlanadi (SQLite / Postgres)
- 🌤 Ob-havo, 💱 valyuta kursi (Markaziy bank), 🧮 aniq hisob-kitob
- 💬 Har qanday savolga javob, suhbatni eslab qoladi
- 🌐 Internetdan qidirish (yangiliklar, ob-havo, kurslar)
- 🖥 Dasturlarni ochish: notepad, calculator, vscode, chrome, explorer, paint, cmd, settings, task manager
- ▶️ YouTube'da musiqa/video qidirish, saytlarni ochish
- 📊 Kompyuter holati (CPU, RAM, disk, batareya)
- 📝 Eslatmalarni saqlash va o'qish
- 🎙 Ovozli rejim: o'zbekcha eshitadi va o'zbekcha gapiradi

## O'rnatish (VS Code terminalida)
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
`.env` faylini ochib, `GEMINI_API_KEY` ga bepul kalitingizni yozing (yoki `ANTHROPIC_API_KEY` ga Claude kalitini).

### Bepul Gemini kalitini olish
1. https://aistudio.google.com/apikey ga Google akkauntingiz bilan kiring.
2. **Create API key** → kalitni nusxalang (`AIza...` bilan boshlanadi).

> Bepul tarifda Google so'rovlaringizni o'z modellarini yaxshilash uchun ishlatishi mumkin — shaxsiy ma'lumot yozmang.

## 🌐 Veb sayt
```powershell
python server.py
```
Brauzerda oching: **http://localhost:8000**

- Jarvis uslubidagi HUD interfeys (aylanuvchi "reaktor", telefonda ham ishlaydi)
- 🎙 tugmasi (yoki **Ctrl+Space**) — o'zbekcha gapiring (Chrome yoki Edge kerak)
- Javoblarni o'zbekcha ovozda o'qiydi (🔊 tugmasi bilan o'chiriladi)
- "↺ Yangi suhbat" — suhbatni tozalaydi

> ⚠️ Kalkulyator ochish, YouTube va boshqa amallar **server ishlayotgan kompyuterda** bajariladi.
> Server faqat `127.0.0.1` da ishlaydi. Uni internetga ochmang: unda boshqalar ham
> sizning kompyuteringizni boshqarib, API kalitingizdan pul sarflay oladi.

## 🚀 Internetga joylash (Render.com, bepul)
1. https://render.com da ro'yxatdan o'ting (GitHub orqali kirish qulay).
2. **New → Blueprint** → `jarvis-ai` repo'sini tanlang. Render `render.yaml` ni o'zi o'qiydi.
3. U ikkita maxfiy qiymatni so'raydi:
   - `GEMINI_API_KEY` — bepul Gemini kalitingiz
   - `JARVIS_PASSWORD` — saytga kirish paroli (kamida 6 belgi, o'zingiz o'ylab toping)
   (Claude kerak bo'lsa, keyinroq servisning **Environment** bo'limida `ANTHROPIC_API_KEY` qo'shing.)
4. **Apply** bosing. 2–3 daqiqada sayt `https://jarvis-ai-xxxx.onrender.com` kabi manzilda ochiladi.

Saytga kirganda brauzer login oynasini chiqaradi: **foydalanuvchi nomi** — istalgan narsa, **parol** — `JARVIS_PASSWORD`.

Internetdagi versiyada (`JARVIS_PUBLIC=1`):
- kompyuterni boshqaradigan amallar (dastur ochish, tizim holati, eslatmalar) o'chirilgan;
- YouTube va saytlar sizning brauzeringizda ochiladigan tugma bo'lib chiqadi;
- bir kunda ko'pi bilan 200 ta savol (`JARVIS_DAILY_LIMIT`), bir daqiqada 10 ta — API kalitingiz himoyasi uchun.

> Bepul Render serveri 15 daqiqa ishlatilmasa uxlab qoladi, keyingi ochilishda ~1 daqiqa uyg'onadi.

## 💻 Terminal rejimi
```powershell
python jarvis.py          # yozib gaplashish
python jarvis.py --voice  # ovoz bilan
```
Yoki VS Code'da **F5** → "Jarvis (veb sayt)" / "Jarvis (matn)" / "Jarvis (ovoz)".

Chiqish: `xayr` deb ayting/yozing.

## Misollar
- "Soat necha bo'ldi?"
- "YouTube'da Shoxrux qo'shiqlarini qo'y"
- "Kalkulyatorni och"
- "Kompyuterim holati qanday?"
- "Ertaga soat 10 da uchrashuv borligini eslab qol"
- "Bugun Toshkentda ob-havo qanday?"

## Kengaytirish
Yangi qobiliyat qo'shish uchun `tools.py` da:
1. funksiya yozing,
2. `TOOL_DEFINITIONS` ga ta'rifini qo'shing,
3. `HANDLERS` ga ulang.

## 🧪 Dasturchilar uchun
```powershell
pip install -r requirements-dev.txt
pytest          # 48 ta test
ruff check .    # kod uslubi
```
Tuzilma va yangi qobiliyat qo'shish: [QOLLANMA.md](QOLLANMA.md) (7–8-bo'limlar).
