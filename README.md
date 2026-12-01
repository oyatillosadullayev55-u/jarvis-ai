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

## Ishga tushirish
```powershell
python jarvis.py          # yozib gaplashish
python jarvis.py --voice  # ovoz bilan
```
Yoki VS Code'da **F5** → "Jarvis (matn)" / "Jarvis (ovoz)".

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
