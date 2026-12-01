# 🤖 J.A.R.V.I.S. — shaxsiy AI yordamchi

Claude (Opus 5.5) asosida ishlaydi, o'zbek tilida gaplashadi, ovoz bilan boshqariladi.

## Imkoniyatlar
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
`.env` faylini ochib, `ANTHROPIC_API_KEY` ga kalitingizni yozing (https://console.anthropic.com).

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
   - `ANTHROPIC_API_KEY` — Anthropic kalitingiz
   - `JARVIS_PASSWORD` — saytga kirish paroli (kamida 6 belgi, o'zingiz o'ylab toping)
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
