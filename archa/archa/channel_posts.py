"""Yangiliklar kanali uchun tayyor postlar (progrev): rasm static/img/posts/post-<id>.jpg, matn va tugma.

Bot ularni admin paneldan bittalab yoki har kuni avtomatik (navbatdagi joylanmaganini) kanalga joylaydi.
"""
from __future__ import annotations

POSTS: list[dict] = [
    {"id": 1, "title": "Archam nima", "button": "🎄 Archa ochish — bepul", "text": (
        "🎄 <b>Do'stlaringiz tilaklari — archangizda</b>\n\n"
        "Yangi yil archangizni oching va havolani do'stlaringizga yuboring. Ular archangizga o'yinchoq osib, "
        "sizga tilak yozadi.\n\n"
        "🔒 Tilaklarni hech kim o'qiy olmaydi — ular <b>1-yanvar 00:00 da</b> ochiladi.\n\n"
        "1️⃣ Archangizni yarating\n2️⃣ Do'stlarga yuboring\n3️⃣ Yangi yil kechasi o'qing\n\n"
        "Archa ochish — bepul 👇")},
    {"id": 2, "title": "Premium o'yinchoqlar", "button": "🎁 O'yinchoq tanlash", "text": (
        "🎁 <b>Tilak — ovoz, surat va sehr bilan</b>\n\n"
        "Oddiy so'z emas: premium o'yinchoqqa qo'shiq yoki ovozli tabrik, video, 3 tagacha surat qo'shish mumkin.\n\n"
        "✨ Har bir o'yinchoq 1-yanvarda o'z animatsiyasi bilan ochiladi: salyut, qor yog'ishi, bashorat, "
        "sirli do'st…\n\n"
        "Do'stingizning Yangi yil kechasini unutilmas qiling 👇")},
    {"id": 3, "title": "Juftliklar uchun bezaklar", "button": "💍 Bezak tanlash", "text": (
        "💞 <b>Juftliklar uchun 5 ta romantik bezak</b>\n\n"
        "🌹 <b>Shisha atirgul</b> — tilak gulbarglar ichida ochiladi\n"
        "💌 <b>Sevgi maktubi</b> — u sizga maktub bilan javob qaytara oladi\n"
        "📜 <b>Bizning tarix</b> — birga o'tgan kunlaringiz sanalari bilan\n"
        "💍 <b>Savol uzugi</b> — savol bering, javobini darhol bilasiz\n"
        "👩‍❤️‍👨 <b>Ikkimiz</b> — ikkovingiz birga yozadigan tilak\n\n"
        "Sevgan insoningiz archasiga osing 👇")},
    {"id": 4, "title": "10 do'st — 1 o'yinchoq bepul", "button": "👥 Do'stlarni chaqirish", "text": (
        "👥 <b>10 do'st — 1 premium o'yinchoq bepul</b>\n\n"
        "Havolangiz orqali kirib archa ochgan har 10 do'stingiz uchun istalgan premium o'yinchoq sizga sovg'a.\n\n"
        "Ilovada «Sovg'alar» bo'limida nechta do'st qolganini ko'rasiz 👇")},
    {"id": 5, "contest": True, "title": "Viloyatlar bellashuvi", "button": "🏆 Bellashuvga qo'shilish", "text": (
        "🏆 <b>Qaysi viloyat archalari yorqinroq?</b>\n\n"
        "Viloyatingizni tanlang — archangizga osilgan har bir o'yinchoq viloyatingizga ochko keltiradi. "
        "Premium o'yinchoq — ko'proq ochko.\n\n"
        "🥇 G'olib viloyat 1-yanvar kechasi e'lon qilinadi. Viloyatingizni qo'llab-quvvatlang 👇")},
    {"id": 6, "title": "O'zimga maktub", "button": "✉️ Maktub yozish", "text": (
        "✉️ <b>Bir yildan keyingi o'zingizga xat</b>\n\n"
        "Bu yil nimaga erishdingiz? Kelasi yilga qanday maqsadlar qo'yasiz? Yozing va muhrlang.\n\n"
        "🔒 Xatni hech kim o'qimaydi — bot uni kelasi yil arafasida faqat sizga yuboradi.\n\n"
        "Bepul 👇")},
    {"id": 7, "title": "Archa va fon bezaklari", "button": "🎨 Bezashni boshlash", "text": (
        "🎨 <b>Archangizni o'zingiz bezang</b>\n\n"
        "5 xil archa va 5 xil fon: klassik, nurli, atlas archa; kamin yoni, kutubxona, mehmonxona…\n\n"
        "2 tasi bepul, hammasini birga olsangiz — chegirma 👇")},
    {"id": 8, "title": "Storyga joylash", "button": "📸 Archamni ulashish", "text": (
        "📸 <b>Archangizni storyga — bir bosishda</b>\n\n"
        "Archangiz rasmi tayyor turadi: storyga joylang, do'stlarga rasm va «Tilak yozish» tugmasi bilan "
        "yuboring yoki kanalingizga joylang — bot o'zi joylaydi.\n\n"
        "Qancha ko'p odam ko'rsa, shuncha ko'p tilak 👇")},
    {"id": 9, "title": "Botda yo'q do'stga sovg'a", "button": "💌 Sovg'a yuborish", "text": (
        "💌 <b>Botda yo'q do'stga ham tilak yuboring</b>\n\n"
        "O'yinchoq tanlang, tilak yozing — havola olasiz. Do'stingiz havolani ochib archa yaratishi bilan "
        "tilagingiz uning archasiga osiladi.\n\n"
        "Kutilmagan sovg'a 👇")},
    {"id": 10, "title": "Yangi menyu", "button": "✨ Ilovani ochish", "text": (
        "✨ <b>Yangilanish: hammasi endi bir menyuda</b>\n\n"
        "🎄 <b>Archam</b> — archangiz va tilaklar\n"
        "🎁 <b>Sovg'alar</b> — barcha o'yinchoqlar narxi bilan, bezaklar, to'plamlar\n"
        "🎅 <b>Santa</b> — Secret Santa davralari\n"
        "▦ <b>Yana</b> — maktub, kanal, yordam\n\n"
        "Ilovani oching 👇")},
    {"id": 11, "title": "Secret Santa", "button": "🎅 Secret Santa o'ynash", "open": "santa", "text": (
        "🎅 <b>Secret Santa — Archam'da!</b>\n\n"
        "Do'stlar, ofis yoki sinf bilan davra oching. Taqdir har kimga bitta odamni tanlaydi — "
        "siz uning yashirin Santasisiz.\n\n"
        "❄️ Gulchambardagi qorni artib, kimga sovg'a berishingizni bilib olasiz\n"
        "🎁 Premium o'yinchoq yoki sovg'a qutisi uning archasiga «Secret Santa» nomi bilan tushadi\n"
        "✉️ Anonim xat yozishingiz mumkin, u esa Santasini topishga urinadi\n"
        "🎭 1-yanvar 00:00 da niqob tushadi\n\n"
        "🌍 Do'stlar yo'qmi? <b>Notanish Santa</b> qopiga sovg'a soling — 25-dekabr kechasi "
        "notanish odamga uchadi, sizga esa boshqa Santaning sovg'asi keladi.\n\n"
        "Davrangizni oching 👇")},
]

BY_ID = {p["id"]: p for p in POSTS}
