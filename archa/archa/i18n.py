"""Bot tillari: o'zbek (asosiy), rus, qozoq, qirg'iz, qoraqalpoq.

Til foydalanuvchiga bog'lanadi (users.lang): birinchi kirishda Telegram tilidan aniqlanadi, keyin
«🌐 Til» tugmasi (bot) yoki ilova sozlamasi bilan o'zgaradi — ikkalasi bitta qiymatni ishlatadi.
Qozoq, qirg'iz va qoraqalpoq tarjimalarini ona tili egasi ko'rib chiqishi tavsiya etiladi.
"""
from __future__ import annotations

LANGS = {"uz": "O'zbekcha", "ru": "Русский", "kk": "Қазақша", "ky": "Кыргызча", "kaa": "Qaraqalpaqsha"}
FLAGS = {"uz": "🇺🇿", "ru": "🇷🇺", "kk": "🇰🇿", "ky": "🇰🇬", "kaa": "🇺🇿"}
DEFAULT = "uz"


def detect(code: str | None) -> str:
    """Telegram language_code -> bizning til (noma'lum bo'lsa o'zbekcha)."""
    c = (code or "").lower().split("-")[0]
    if c in LANGS:
        return c
    return "ru" if c in ("uk", "be") else DEFAULT


def norm(lang: str | None) -> str:
    return lang if lang in LANGS else DEFAULT


def t(lang: str | None, key: str, **kw) -> str:
    row = T.get(key)
    if row is None:
        return key
    text = row.get(norm(lang)) or row["uz"]
    return text.format(**kw) if kw else text


T: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ /start
    "welcome": {
        "uz": "Salom, {name}! 🎄\n\nO'z Yangi yil archangizni yarating va havolani do'stlaringizga yuboring. Ular archangizga "
              "tilak osadi, siz esa ularni <b>1-yanvar soat 00:00</b> da o'qiysiz.\n\n"
              "🎁 Yaqinlaringizga <b>tabriknoma</b> ham yasang — shu yerning o'zida, bepul.",
        "ru": "Привет, {name}! 🎄\n\nСоздайте свою новогоднюю ёлку и отправьте ссылку друзьям. Они повесят на неё пожелания, "
              "а вы прочитаете их <b>1 января в 00:00</b>.\n\n"
              "🎁 А ещё сделайте близким <b>открытку</b> — прямо здесь и бесплатно.",
        "kk": "Сәлем, {name}! 🎄\n\nӨз жаңажылдық шыршаңызды жасап, сілтемесін достарыңызға жіберіңіз. Олар шыршаңызға "
              "тілек іледі, ал сіз оларды <b>1 қаңтар сағат 00:00</b>-де оқисыз.\n\n"
              "🎁 Жақындарыңызға <b>құттықтау хат</b> та жасаңыз — осы жерде, тегін.",
        "ky": "Салам, {name}! 🎄\n\nӨзүңүздүн жаңы жылдык балатыңызды түзүп, шилтемесин досторуңузга жөнөтүңүз. Алар балатыңызга "
              "каалоо илишет, а сиз аларды <b>1-январь саат 00:00</b>дө окуйсуз.\n\n"
              "🎁 Жакындарыңызга <b>куттуктоо открыткасын</b> да жасаңыз — ушул жерде, акысыз.",
        "kaa": "Sálem, {name}! 🎄\n\nÓz Jańa jıl archańızdı jaratıń hám siltemesin doslarıńızǵa jiberiń. Olar archańızǵa tilek iledi, al siz olardı <b>1-yanvar saat 00:00</b> de oqıysız.\n\n🎁 Jaqınlarıńızǵa <b>qutlıqlaw xat</b> ta soǵıń — usı jerdiń ózinde, biypul.",
    },
    "m_open": {"uz": "🎄 Archamni ochish", "ru": "🎄 Открыть мою ёлку", "kk": "🎄 Шыршамды ашу",
               "ky": "🎄 Балатымды ачуу", "kaa": "🎄 Archamdı ashıw"},
    "m_create": {"uz": "🎄 Archa yaratish", "ru": "🎄 Создать ёлку", "kk": "🎄 Шырша жасау",
                 "ky": "🎄 Балат түзүү", "kaa": "🎄 Archa jaratıw"},
    "m_tab": {"uz": "🎁 Tabriknoma yasash", "ru": "🎁 Сделать открытку", "kk": "🎁 Құттықтау жасау",
              "ky": "🎁 Куттуктоо жасоо", "kaa": "🎁 Qutlıqlaw xat soǵıw"},
    "m_gift": {"uz": "💌 Sevganingga sirli tilak", "ru": "💌 Тайное пожелание любимым", "kk": "💌 Сүйіктіңе құпия тілек",
               "ky": "💌 Сүйгөнүңө сырдуу каалоо", "kaa": "💌 Súygenińe sırlı tilek"},
    "m_ch": {"uz": "📢 Guruh yoki kanalga joylash", "ru": "📢 Разместить в группе или канале",
             "kk": "📢 Топқа не арнаға жариялау", "ky": "📢 Топко же каналга жайгаштыруу",
             "kaa": "📢 Toparǵa yamasa kanalǵa jaylastırıw"},
    "m_letter": {"uz": "✉️ O'zimga maktub", "ru": "✉️ Письмо себе", "kk": "✉️ Өзіме хат", "ky": "✉️ Өзүмө кат",
                 "kaa": "✉️ Ózime xat"},
    "m_ref": {"uz": "🎁 10 do'st = premium o'yinchoq", "ru": "🎁 10 друзей = премиум-игрушка",
              "kk": "🎁 10 дос = премиум ойыншық", "ky": "🎁 10 дос = премиум оюнчук", "kaa": "🎁 10 dos = premium oyınshıq"},
    "m_regions": {"uz": "🏆 Viloyatlar bellashuvi", "ru": "🏆 Битва регионов", "kk": "🏆 Өңірлер жарысы",
                  "ky": "🏆 Облустар таймашы", "kaa": "🏆 Wálayatlar bellesiwi"},
    "lang_pick": {"uz": "🌐 Tilni tanlang:", "ru": "🌐 Выберите язык:", "kk": "🌐 Тілді таңдаңыз:",
                  "ky": "🌐 Тилди тандаңыз:", "kaa": "🌐 Tildi tańlań:"},
    "lang_set": {"uz": "✅ Til: O'zbekcha", "ru": "✅ Язык: русский", "kk": "✅ Тіл: қазақша", "ky": "✅ Тил: кыргызча",
                 "kaa": "✅ Til: qaraqalpaqsha"},
    "sub_need": {
        "uz": "🎄 Archaga kirish uchun avval kanalimizga obuna bo'ling, so'ng «✅ Obuna bo'ldim» ni bosing:",
        "ru": "🎄 Чтобы войти, сначала подпишитесь на наш канал, затем нажмите «✅ Я подписался»:",
        "kk": "🎄 Кіру үшін алдымен арнамызға жазылып, содан соң «✅ Жазылдым» түймесін басыңыз:",
        "ky": "🎄 Кирүү үчүн алгач каналыбызга жазылып, анан «✅ Жазылдым» баскычын басыңыз:",
        "kaa": "🎄 Archaǵa kiriw ushın aldın kanalımızǵa aǵza bolıń, soń «✅ Aǵza boldım» dı basıń:",
    },
    "sub_btn": {"uz": "✅ Obuna bo'ldim", "ru": "✅ Я подписался", "kk": "✅ Жазылдым", "ky": "✅ Жазылдым",
                "kaa": "✅ Aǵza boldım"},
    "sub_not": {"uz": "Siz hali kanalga obuna bo'lmadingiz!", "ru": "Вы ещё не подписались на канал!",
                "kk": "Сіз әлі арнаға жазылмадыңыз!", "ky": "Сиз али каналга жазыла элексиз!",
                "kaa": "Siz ele kanalǵa aǵza bolmadıńız!"},
    "sub_ok": {"uz": "Rahmat! ✅", "ru": "Спасибо! ✅", "kk": "Рақмет! ✅", "ky": "Рахмат! ✅", "kaa": "Raxmet! ✅"},
    "invite": {
        "uz": "🎄 <b>{title}</b>ning archasi sizni kutmoqda!\n\nUnga shisha o'yinchoq tanlab tilak osing. "
              "Tilaklar 1-yanvar soat 00:00 da ochiladi ✨",
        "ru": "🎄 Ёлка <b>{title}</b> ждёт вас!\n\nВыберите стеклянную игрушку и повесьте пожелание. "
              "Пожелания откроются 1 января в 00:00 ✨",
        "kk": "🎄 <b>{title}</b> шыршасы сізді күтуде!\n\nШыны ойыншық таңдап, тілек іліңіз. "
              "Тілектер 1 қаңтар сағат 00:00-де ашылады ✨",
        "ky": "🎄 <b>{title}</b> балаты сизди күтүүдө!\n\nАйнек оюнчук тандап, каалоо илиңиз. "
              "Каалоолор 1-январь саат 00:00дө ачылат ✨",
        "kaa": "🎄 <b>{title}</b> archası sizdi kútpekte!\n\nOǵan shiyshe oyınshıq tańlap tilek ilip qoyıń. Tilekler 1-yanvar saat 00:00 de ashıladı ✨",
    },
    "btn_write": {"uz": "✍️ Tilak yozish", "ru": "✍️ Написать пожелание", "kk": "✍️ Тілек жазу",
                  "ky": "✍️ Каалоо жазуу", "kaa": "✍️ Tilek jazıw"},
    "gift_in": {
        "uz": "🎁 Sizga tilak yozishdi! Uni olish uchun archangizni yarating — tilak darhol osiladi va 1-yanvar 00:00 da ochiladi ✨",
        "ru": "🎁 Вам написали пожелание! Чтобы получить его, создайте ёлку — оно сразу повиснет и откроется 1 января в 00:00 ✨",
        "kk": "🎁 Сізге тілек жазды! Оны алу үшін шыршаңызды жасаңыз — тілек бірден ілініп, 1 қаңтар 00:00-де ашылады ✨",
        "ky": "🎁 Сизге каалоо жазышты! Аны алуу үчүн балатыңызды түзүңүз — каалоо дароо илинип, 1-январь 00:00дө ачылат ✨",
        "kaa": "🎁 Sizge tilek jazdı! Onı alıw ushın archańızdı jaratıń — tilek dárhál iledi hám 1-yanvar 00:00 de ashıladı ✨",
    },
    "gift_btn": {"uz": "🎁 Tilakni olish", "ru": "🎁 Получить пожелание", "kk": "🎁 Тілекті алу", "ky": "🎁 Каалоону алуу",
                 "kaa": "🎁 Tilekti alıw"},
    "group_in": {
        "uz": "👥 Do'stlaringiz birgalikda tilak yozyapti — siz ham bir-ikki og'iz qo'shing!",
        "ru": "👥 Друзья вместе пишут пожелание — добавьте и вы пару слов!",
        "kk": "👥 Достарыңыз бірге тілек жазып жатыр — сіз де бір-екі ауыз қосыңыз!",
        "ky": "👥 Досторуңуз чогуу каалоо жазып жатышат — сиз да бир-эки сөз кошуңуз!",
        "kaa": "👥 Doslarıńız birgelikte tilek jazıp atır — siz de bir-eki awız qosıń!",
    },
    "group_btn": {"uz": "✍️ Tilakka qo'shilish", "ru": "✍️ Присоединиться", "kk": "✍️ Тілекке қосылу",
                  "ky": "✍️ Каалоого кошулуу", "kaa": "✍️ Tilekke qosılıw"},
    "need_tree": {"uz": "Avval archangizni yarating 🎄", "ru": "Сначала создайте свою ёлку 🎄",
                  "kk": "Алдымен шыршаңызды жасаңыз 🎄", "ky": "Алгач балатыңызды түзүңүз 🎄",
                  "kaa": "Aldın archańızdı jaratıń 🎄"},
    # -------------------------------------------------------------- tabriknoma
    "tab_head": {"uz": "🎁 <b>Tabriknoma yasash</b>", "ru": "🎁 <b>Новогодняя открытка</b>",
                 "kk": "🎁 <b>Құттықтау хат жасау</b>", "ky": "🎁 <b>Куттуктоо открыткасы</b>",
                 "kaa": "🎁 <b>Qutlıqlaw xat soǵıw</b>"},
    "tab_intro": {
        "uz": "Yaqinlaringizga Yangi yil tabriknomasini 1 daqiqada yasang — rasm tayyor bo'ladi, uni do'stingizga yuborasiz.",
        "ru": "Сделайте близким новогоднюю открытку за 1 минуту — получится картинка, которую вы отправите другу.",
        "kk": "Жақындарыңызға жаңажылдық құттықтауды 1 минутта жасаңыз — сурет дайын болады, оны досыңызға жібересіз.",
        "ky": "Жакындарыңызга жаңы жылдык куттуктоону 1 мүнөттө жасаңыз — сүрөт даяр болот, аны досуңузга жөнөтөсүз.",
        "kaa": "Jaqınlarıńızǵa Jańa jıl qutlıqlaw xatın 1 minutta soǵıń — súwret tayın boladı, onı dosıńızǵa jiberesiz.",
    },
    "tab_all": {"uz": "Barcha 10 ta dizayn siz uchun ochiq ✨", "ru": "Все 10 дизайнов открыты для вас ✨",
                "kk": "Барлық 10 дизайн сіз үшін ашық ✨", "ky": "Бардык 10 дизайн сиз үчүн ачык ✨",
                "kaa": "Barlıq 10 dizayn siz ushın ashıq ✨"},
    "tab_free": {
        "uz": "1–3 oddiy dizayn <b>bepul</b>, 4–10 — <b>premium</b> ({price} so'm, bir marta to'lanadi — keyin hammasi doim ochiq)",
        "ru": "Дизайны 1–3 <b>бесплатные</b>, 4–10 — <b>премиум</b> ({price} сум, оплата один раз — потом все открыты навсегда)",
        "kk": "1–3 қарапайым дизайн <b>тегін</b>, 4–10 — <b>премиум</b> ({price} сўм, бір рет төленеді — кейін бәрі ашық)",
        "ky": "1–3 жөнөкөй дизайн <b>акысыз</b>, 4–10 — <b>премиум</b> ({price} сум, бир жолу төлөнөт — андан кийин баары ачык)",
        "kaa": "1–3 ápiwayı dizayn <b>biypul</b>, 4–10 — <b>premium</b> ({price} swm, bir ret tólenedi — keyin hámmesi hámme waqıt ashıq)",
    },
    "tab_choose": {"uz": "Dizaynni tanlang 👇", "ru": "Выберите дизайн 👇", "kk": "Дизайнды таңдаңыз 👇",
                   "ky": "Дизайнды тандаңыз 👇", "kaa": "Dizayndı tańlań 👇"},
    "tab_design": {"uz": "🎨 Dizayn: <b>{name}</b>", "ru": "🎨 Дизайн: <b>{name}</b>", "kk": "🎨 Дизайн: <b>{name}</b>",
                   "ky": "🎨 Дизайн: <b>{name}</b>", "kaa": "🎨 Dizayn: <b>{name}</b>"},
    "tab_ask_to": {
        "uz": "✍️ Tabriknoma <b>kimga</b>? Ismini yozing.\n<i>Masalan: Onajon, Malika, Do'stim Sardor</i>",
        "ru": "✍️ <b>Кому</b> открытка? Напишите имя.\n<i>Например: Мама, Малика, Друг Сардор</i>",
        "kk": "✍️ Құттықтау <b>кімге</b>? Есімін жазыңыз.\n<i>Мысалы: Анашым, Айгерім, Досым Ерлан</i>",
        "ky": "✍️ Куттуктоо <b>кимге</b>? Атын жазыңыз.\n<i>Мисалы: Апакем, Айпери, Досум Азамат</i>",
        "kaa": "✍️ Qutlıqlaw xat <b>kimge</b>? Atın jazıń.\n<i>Mısalı: Anajan, Ayımjan, Dosım Baxtiyar</i>",
    },
    "tab_bad_name": {"uz": "Ismni qaytadan yozing 🙂", "ru": "Напишите имя ещё раз 🙂", "kk": "Есімді қайта жазыңыз 🙂",
                     "ky": "Атты кайра жазыңыз 🙂", "kaa": "Attı qaytadan jazıń 🙂"},
    "tab_ask_text": {
        "uz": "💌 <b>{name}</b> uchun tabrik matnini yozing ({n} belgigacha) yoki tayyoridan tanlang 👇",
        "ru": "💌 Напишите текст поздравления для <b>{name}</b> (до {n} символов) или выберите готовый 👇",
        "kk": "💌 <b>{name}</b> үшін құттықтау мәтінін жазыңыз ({n} таңбаға дейін) немесе дайынын таңдаңыз 👇",
        "ky": "💌 <b>{name}</b> үчүн куттуктоо текстин жазыңыз ({n} белгиге чейин) же даярын тандаңыз 👇",
        "kaa": "💌 <b>{name}</b> ushın qutlıqlaw tekstin jazıń ({n} belgige shekem) yamasa tayınınan tańlań 👇",
    },
    "tab_need_text": {"uz": "Tabrik matnini yozing ✍️", "ru": "Напишите текст поздравления ✍️",
                      "kk": "Құттықтау мәтінін жазыңыз ✍️", "ky": "Куттуктоо текстин жазыңыз ✍️",
                      "kaa": "Qutlıqlaw tekstin jazıń ✍️"},
    "tab_bad_text": {"uz": "Matnda nojo'ya so'z bor — boshqacha yozib ko'ring 🙂",
                     "ru": "В тексте есть неуместное слово — попробуйте иначе 🙂",
                     "kk": "Мәтінде орынсыз сөз бар — басқаша жазып көріңіз 🙂",
                     "ky": "Текстте орунсуз сөз бар — башкача жазып көрүңүз 🙂",
                     "kaa": "Tekstte orınsız sóz bar — basqasha jazıp kóriń 🙂"},
    "tab_ask_sign": {"uz": "🖋 Tabriknomaga kim nomidan? Imzoingizni yozing yoki tanlang:",
                     "ru": "🖋 От кого открытка? Напишите подпись или выберите:",
                     "kk": "🖋 Құттықтау кімнен? Қолтаңбаңызды жазыңыз немесе таңдаңыз:",
                     "ky": "🖋 Куттуктоо кимден? Колтамгаңызды жазыңыз же тандаңыз:",
                     "kaa": "🖋 Qutlıqlaw xat kimnen? Qolıńızdı jazıń yamasa tańlań:"},
    "tab_nosign": {"uz": "🤫 Imzosiz", "ru": "🤫 Без подписи", "kk": "🤫 Қолтаңбасыз", "ky": "🤫 Колтамгасыз",
                   "kaa": "🤫 Qolsız"},
    "tab_bad_sign": {"uz": "Imzoni boshqacha yozib ko'ring 🙂", "ru": "Попробуйте другую подпись 🙂",
                     "kk": "Қолтаңбаны басқаша жазып көріңіз 🙂", "ky": "Колтамганы башкача жазып көрүңүз 🙂",
                     "kaa": "Qoldı basqasha jazıp kóriń 🙂"},
    "tab_only_text": {"uz": "Iltimos, matn ko'rinishida yozing ✍️", "ru": "Пожалуйста, напишите текстом ✍️",
                      "kk": "Өтінеміз, мәтінмен жазыңыз ✍️", "ky": "Сураныч, текст менен жазыңыз ✍️",
                      "kaa": "Ótinish, tekst túrinde jazıń ✍️"},
    "tab_fail": {"uz": "⚠️ Rasmni chizib bo'lmadi, birozdan keyin qayta urinib ko'ring.",
                 "ru": "⚠️ Не удалось нарисовать картинку, попробуйте чуть позже.",
                 "kk": "⚠️ Суретті салу мүмкін болмады, сәлден соң қайталаңыз.",
                 "ky": "⚠️ Сүрөттү тартуу мүмкүн болбоду, бир аздан кийин кайталаңыз.",
                 "kaa": "⚠️ Súwretti sızıw múmkin bolmadı, birazdan keyin qaytalap kóriń."},
    "tab_caption": {"uz": "🎄 <b>{name}</b>, Yangi yilingiz bilan!", "ru": "🎄 <b>{name}</b>, с Новым годом!",
                    "kk": "🎄 <b>{name}</b>, Жаңа жылыңызбен!", "ky": "🎄 <b>{name}</b>, Жаңы жылыңыз менен!",
                    "kaa": "🎄 <b>{name}</b>, Jańa jılıńız qutlı bolsın!"},
    "tab_caption0": {"uz": "🎄 Yangi yilingiz bilan!", "ru": "🎄 С Новым годом!", "kk": "🎄 Жаңа жылыңызбен!",
                     "ky": "🎄 Жаңы жылыңыз менен!", "kaa": "🎄 Jańa jılıńız qutlı bolsın!"},
    "tab_btn_make": {"uz": "🎁 Sen ham tabriknoma yasa", "ru": "🎁 Сделай и ты открытку", "kk": "🎁 Сен де құттықтау жаса",
                     "ky": "🎁 Сен да куттуктоо жаса", "kaa": "🎁 Sen de qutlıqlaw xat soq"},
    "tab_btn_tree": {"uz": "🎄 Yangi yil archangni yarat", "ru": "🎄 Создай свою новогоднюю ёлку",
                     "kk": "🎄 Жаңажылдық шыршаңды жаса", "ky": "🎄 Жаңы жылдык балатыңды түз",
                     "kaa": "🎄 Jańa jıl archańdı jarat"},
    "tab_done": {
        "uz": "✅ <b>Tabriknoma tayyor!</b>\n\nYuqoridagi rasmni do'stingizga <b>yuboring (forward)</b> — u ham tugma orqali "
              "o'z tabriknomasini yasay oladi.",
        "ru": "✅ <b>Открытка готова!</b>\n\n<b>Перешлите (forward)</b> картинку выше другу — он тоже сможет сделать свою "
              "открытку по кнопке.",
        "kk": "✅ <b>Құттықтау дайын!</b>\n\nЖоғарыдағы суретті досыңызға <b>жіберіңіз (forward)</b> — ол да түйме арқылы "
              "өз құттықтауын жасай алады.",
        "ky": "✅ <b>Куттуктоо даяр!</b>\n\nЖогорудагы сүрөттү досуңузга <b>жөнөтүңүз (forward)</b> — ал да баскыч аркылуу "
              "өз куттуктоосун жасай алат.",
        "kaa": "✅ <b>Qutlıqlaw xat tayın!</b>\n\nJoqarıdaǵı súwretti dosıńızǵa <b>jiberiń (forward)</b> — ol da túyme arqalı óz qutlıqlaw xatın soǵa aladı.",
    },
    "tab_btn_re": {"uz": "🎨 Boshqa dizaynda", "ru": "🎨 Другой дизайн", "kk": "🎨 Басқа дизайн", "ky": "🎨 Башка дизайн",
                   "kaa": "🎨 Basqa dizaynda"},
    "tab_btn_new": {"uz": "✏️ Yangi tabriknoma", "ru": "✏️ Новая открытка", "kk": "✏️ Жаңа құттықтау",
                    "ky": "✏️ Жаңы куттуктоо", "kaa": "✏️ Jańa qutlıqlaw xat"},
    "prem_title": {"uz": "⭐ <b>Premium tabriknoma</b> — {price} so'm", "ru": "⭐ <b>Премиум-открытки</b> — {price} сум",
                   "kk": "⭐ <b>Премиум құттықтау</b> — {price} сўм", "ky": "⭐ <b>Премиум куттуктоо</b> — {price} сум",
                   "kaa": "⭐ <b>Premium qutlıqlaw xat</b> — {price} swm"},
    "prem_desc": {
        "uz": "Bir marta to'laysiz — 7 ta premium dizayn doim siz uchun ochiq, xohlagancha tabriknoma yasaysiz.",
        "ru": "Платите один раз — 7 премиум-дизайнов открыты навсегда, делайте сколько угодно открыток.",
        "kk": "Бір рет төлейсіз — 7 премиум дизайн әрқашан ашық, қалағаныңызша құттықтау жасайсыз.",
        "ky": "Бир жолу төлөйсүз — 7 премиум дизайн дайыма ачык, каалашыңызча куттуктоо жасайсыз.",
        "kaa": "Bir ret tóleysiz — 7 premium dizayn hámme waqıt siz ushın ashıq, qálegenińizshe qutlıqlaw xat soǵasız.",
    },
    "prem_off": {"uz": "To'lov hozircha yoqilmagan. Bepul dizaynlardan foydalaning 🎄",
                 "ru": "Оплата пока не включена. Пользуйтесь бесплатными дизайнами 🎄",
                 "kk": "Төлем әзірге қосылмаған. Тегін дизайндарды пайдаланыңыз 🎄",
                 "ky": "Төлөм азырынча күйгүзүлгөн эмес. Акысыз дизайндарды колдонуңуз 🎄",
                 "kaa": "Tólem házirshe qosılmaǵan. Biypul dizaynlardan paydalanıń 🎄"},
    "prem_wait": {"uz": "To'lov o'tishi bilan dizaynlar ochiladi va sizga xabar keladi.",
                  "ru": "Как только оплата пройдёт, дизайны откроются и придёт сообщение.",
                  "kk": "Төлем өткен соң дизайндар ашылып, сізге хабар келеді.",
                  "ky": "Төлөм өткөндөн кийин дизайндар ачылып, сизге билдирүү келет.",
                  "kaa": "Tólem ótiwden dizaynlar ashıladı hám sizge xabar keledi."},
    "btn_pay": {"uz": "💳 {name} orqali to'lash", "ru": "💳 Оплатить через {name}", "kk": "💳 {name} арқылы төлеу",
                "ky": "💳 {name} аркылуу төлөө", "kaa": "💳 {name} arqalı tólew"},
    "btn_card": {"uz": "🧾 Kartaga o'tkazib, chek yuborish", "ru": "🧾 Перевести на карту и отправить чек",
                 "kk": "🧾 Картаға аударып, чек жіберу", "ky": "🧾 Картага которуп, чек жөнөтүү",
                 "kaa": "🧾 Kartaǵa ótkerip, chek jiberiw"},
    "btn_back_free": {"uz": "⬅️ Bepul dizaynlar", "ru": "⬅️ Бесплатные дизайны", "kk": "⬅️ Тегін дизайндар",
                      "ky": "⬅️ Акысыз дизайндар", "kaa": "⬅️ Biypul dizaynlar"},
    "card_info": {
        "uz": "🧾 <b>Buyurtma #{id}</b> — {amount} so'm\n\nKarta{brand}: <code>{number}</code>\nEgasi: {holder}\n\n"
              "To'lov qilib, <b>chek rasmini shu yerga yuboring</b>. Tekshirilgach premium dizaynlar ochiladi.",
        "ru": "🧾 <b>Заказ #{id}</b> — {amount} сум\n\nКарта{brand}: <code>{number}</code>\nВладелец: {holder}\n\n"
              "Оплатите и <b>пришлите сюда фото чека</b>. После проверки премиум-дизайны откроются.",
        "kk": "🧾 <b>Тапсырыс #{id}</b> — {amount} сўм\n\nКарта{brand}: <code>{number}</code>\nИесі: {holder}\n\n"
              "Төлеп, <b>чек суретін осында жіберіңіз</b>. Тексерілген соң премиум дизайндар ашылады.",
        "ky": "🧾 <b>Буйрутма #{id}</b> — {amount} сум\n\nКарта{brand}: <code>{number}</code>\nЭэси: {holder}\n\n"
              "Төлөп, <b>чектин сүрөтүн ушул жерге жөнөтүңүз</b>. Текшерилгенден кийин премиум дизайндар ачылат.",
        "kaa": "🧾 <b>Buyırtpa #{id}</b> — {amount} swm\n\nKarta{brand}: <code>{number}</code>\nIyesi: {holder}\n\nTólep, <b>chek súwretin usı jerge jiberiń</b>. Tekserilgennen keyin premium dizaynlar ashıladı.",
    },
    "order_old": {"uz": "Bu buyurtma eskirgan — qaytadan tanlang.", "ru": "Этот заказ устарел — выберите заново.",
                  "kk": "Бұл тапсырыс ескірген — қайта таңдаңыз.", "ky": "Бул буйрутма эскирген — кайра тандаңыз.",
                  "kaa": "Bul buyırtpa eskirgen — qaytadan tańlań."},
    "btn_cancel": {"uz": "❌ Bekor qilish", "ru": "❌ Отменить", "kk": "❌ Болдырмау", "ky": "❌ Жокко чыгаруу",
                   "kaa": "❌ Biykar etiw"},
    "prem_open": {
        "uz": "✅ To'lov tasdiqlandi! <b>Premium tabriknoma</b> ochildi ⭐\nEndi barcha 10 ta dizayn siz uchun — xohlagancha tabriknoma yasang.",
        "ru": "✅ Оплата подтверждена! <b>Премиум-открытки</b> открыты ⭐\nТеперь все 10 дизайнов ваши — делайте сколько угодно.",
        "kk": "✅ Төлем расталды! <b>Премиум құттықтау</b> ашылды ⭐\nЕнді барлық 10 дизайн сіздікі — қалағаныңызша жасаңыз.",
        "ky": "✅ Төлөм тастыкталды! <b>Премиум куттуктоо</b> ачылды ⭐\nЭми бардык 10 дизайн сиздики — каалашыңызча жасаңыз.",
        "kaa": "✅ Tólem tastıyıqlandı! <b>Premium qutlıqlaw xat</b> ashıldı ⭐\nEndi barlıq 10 dizayn sizdiki — qálegenińizshe soǵıń.",
    },
    # rasm ustidagi yozuvlar
    "img_year": {"uz": "YANGI YIL", "ru": "НОВЫЙ ГОД", "kk": "ЖАҢА ЖЫЛ", "ky": "ЖАҢЫ ЖЫЛ", "kaa": "JAŃA JIL"},
    "img_happy": {"uz": "Yangi yilingiz bilan!", "ru": "С Новым годом!", "kk": "Жаңа жылыңызбен!",
                  "ky": "Жаңы жылыңыз менен!", "kaa": "Jańa jılıńız qutlı bolsın!"},
    "img_foot": {"uz": "Tabriknoma yasash: @{bot}", "ru": "Сделать открытку: @{bot}", "kk": "Құттықтау жасау: @{bot}",
                 "ky": "Куттуктоо жасоо: @{bot}", "kaa": "Qutlıqlaw xat soǵıw: @{bot}"},
    "opened": {"uz": "🎆 <b>Yangi yil muborak!</b>\n\nArchangiz ochildi — sizni <b>{count}</b> ta tilak kutmoqda.",
               "ru": "🎆 <b>С Новым годом!</b>\n\nВаша ёлка открылась — вас ждут пожелания: <b>{count}</b>.",
               "kk": "🎆 <b>Жаңа жылыңыз құтты болсын!</b>\n\nШыршаңыз ашылды — сізді <b>{count}</b> тілек күтуде.",
               "ky": "🎆 <b>Жаңы жылыңыз менен!</b>\n\nБалатыңыз ачылды — сизди <b>{count}</b> каалоо күтүүдө.",
               "kaa": "🎆 <b>Jańa jılıńız qutlı bolsın!</b>\n\nArchańız ashıldı — sizdi <b>{count}</b> tilek kútpekte."},
    "opened0": {"uz": "🎆 <b>Yangi yil muborak!</b>\n\nArchangiz ochildi. Yangi yilda barcha orzularingiz ushalsin!",
                "ru": "🎆 <b>С Новым годом!</b>\n\nВаша ёлка открылась. Пусть в новом году сбудутся все мечты!",
                "kk": "🎆 <b>Жаңа жылыңыз құтты болсын!</b>\n\nШыршаңыз ашылды. Жаңа жылда барлық армандарыңыз орындалсын!",
                "ky": "🎆 <b>Жаңы жылыңыз менен!</b>\n\nБалатыңыз ачылды. Жаңы жылда бардык кыялдарыңыз ишке ашсын!",
                "kaa": "🎆 <b>Jańa jılıńız qutlı bolsın!</b>\n\nArchańız ashıldı. Jańa jılda barlıq ármanlarıńız orınlansın!"},
    "btn_read": {"uz": "🎆 Tilaklarni o'qish", "ru": "🎆 Читать пожелания", "kk": "🎆 Тілектерді оқу",
                 "ky": "🎆 Каалоолорду окуу", "kaa": "🎆 Tileklerdi oqıw"},
    # ------------------------------------------------------------ kunlik eslatma
    "cd_head": {"uz": "⏳ Yangi yilga <b>{days} kun</b> qoldi!", "ru": "⏳ До Нового года осталось <b>{days} дн.</b>",
                "kk": "⏳ Жаңа жылға <b>{days} күн</b> қалды!", "ky": "⏳ Жаңы жылга <b>{days} күн</b> калды!",
                "kaa": "⏳ Jańa jılǵa <b>{days} kún</b> qaldı!"},
    "cd_tomorrow": {"uz": "🎆 <b>Ertaga Yangi yil!</b>", "ru": "🎆 <b>Завтра Новый год!</b>", "kk": "🎆 <b>Ертең Жаңа жыл!</b>",
                    "ky": "🎆 <b>Эртең Жаңы жыл!</b>", "kaa": "🎆 <b>Erteń Jańa jıl!</b>"},
    "cd_tip0": {"uz": "Yaqinlaringizga tilak yozib qo'ydingizmi? Ular uni aynan yarim tunda o'qiydi ✨",
                "ru": "Вы уже написали пожелания близким? Они прочитают их ровно в полночь ✨",
                "kk": "Жақындарыңызға тілек жазып қойдыңыз ба? Олар оны дәл түн ортасында оқиды ✨",
                "ky": "Жакындарыңызга каалоо жазып койдуңузбу? Алар аны так түн ортосунда окушат ✨",
                "kaa": "Jaqınlarıńızǵa tilek jazıp qoydıńız ba? Olar onı tap yarım túnde oqıydı ✨"},
    "cd_tip1": {"uz": "Archangiz havolasini do'stlaringizga yuboring — har bir tilak 1-yanvarda ochiladi 🎄",
                "ru": "Отправьте ссылку на свою ёлку друзьям — каждое пожелание откроется 1 января 🎄",
                "kk": "Шыршаңыздың сілтемесін достарыңызға жіберіңіз — әр тілек 1 қаңтарда ашылады 🎄",
                "ky": "Балатыңыздын шилтемесин досторуңузга жөнөтүңүз — ар бир каалоо 1-январда ачылат 🎄",
                "kaa": "Archańızdıń siltemesin doslarıńızǵa jiberiń — hár bir tilek 1-yanvarda ashıladı 🎄"},
    "cd_tip2": {"uz": "Onangizga, do'stingizga yoki sevganingizga chiroyli tabriknoma yasang — 1 daqiqa vaqt oladi 🎁",
                "ru": "Сделайте красивую открытку маме, другу или любимому человеку — это займёт 1 минуту 🎁",
                "kk": "Анаңызға, досыңызға немесе сүйіктіңізге әдемі құттықтау жасаңыз — 1 минут қана 🎁",
                "ky": "Апаңызга, досуңузга же сүйгөнүңүзгө кооз куттуктоо жасаңыз — 1 мүнөт гана 🎁",
                "kaa": "Anańızǵa, dosıńızǵa yamasa súygenińizge sulıw qutlıqlaw xat soǵıń — bar bolǵanı 1 minut 🎁"},
    "cd_tip3": {"uz": "Kimdir sizni eslab, archangizga tilak osishini kutyapti — havolani ulashing 💌",
                "ru": "Кто-то хочет повесить вам пожелание — поделитесь ссылкой на ёлку 💌",
                "kk": "Біреу сізді еске алып, шыршаңызға тілек ілгісі келеді — сілтемені бөлісіңіз 💌",
                "ky": "Кимдир бирөө сизди эстеп, балатыңызга каалоо илгиси келет — шилтемени бөлүшүңүз 💌",
                "kaa": "Kimdur sizdi eslep, archańızǵa tilek ilgisi keledi — siltemeni ulasıń 💌"},
    "cd_tip4": {"uz": "Bu yil kimga eng ko'p rahmat aytmoqchisiz? Unga bir og'iz iliq so'z yozing ❤️",
                "ru": "Кому в этом году вы больше всего благодарны? Напишите ему пару тёплых слов ❤️",
                "kk": "Биыл кімге ең көп алғыс айтқыңыз келеді? Оған бір ауыз жылы сөз жазыңыз ❤️",
                "ky": "Быйыл кимге эң көп ыраазычылык айткыңыз келет? Ага бир ооз жылуу сөз жазыңыз ❤️",
                "kaa": "Bıyıl kimge eń kóp raxmet aytqıńız keledi? Oǵan bir awız jıllı sóz jazıń ❤️"},
    "cd_tip5": {"uz": "Yangi yil kechasi o'qiladigan tilaklar — eng kutilgan sovg'a. O'zingiznikini yozing 🎆",
                "ru": "Пожелания, которые читают в новогоднюю ночь, — самый ожидаемый подарок. Напишите своё 🎆",
                "kk": "Жаңа жыл түнінде оқылатын тілектер — ең күтілген сыйлық. Өзіңіздікін жазыңыз 🎆",
                "ky": "Жаңы жыл түнүндө окулган каалоолор — эң күтүлгөн белек. Өзүңүздүкүн жазыңыз 🎆",
                "kaa": "Jańa jıl túni oqılatuǵın tilekler — eń kútilgen sıylıq. Ózińizdikin jazıń 🎆"},
    "cd_btn_write": {"uz": "✍️ Do'stga tilak yozish", "ru": "✍️ Написать пожелание другу", "kk": "✍️ Досқа тілек жазу",
                     "ky": "✍️ Доско каалоо жазуу", "kaa": "✍️ Dosqa tilek jazıw"},
    "cd_until": {"uz": "YANGI YILGACHA", "ru": "ДО НОВОГО ГОДА", "kk": "ЖАҢА ЖЫЛҒА ДЕЙІН", "ky": "ЖАҢЫ ЖЫЛГА ЧЕЙИН",
                 "kaa": "JAŃA JILǴA SHEKEM"},
    "cd_left": {"uz": "KUN QOLDI", "ru": "ДНЕЙ ОСТАЛОСЬ", "kk": "КҮН ҚАЛДЫ", "ky": "КҮН КАЛДЫ", "kaa": "KÚN QALDI"},
    "cd_big": {"uz": "Ertaga!", "ru": "Завтра!", "kk": "Ертең!", "ky": "Эртең!", "kaa": "Erteń!"},
    "cd_sub": {"uz": "Tilaklar yarim tunda ochiladi", "ru": "Пожелания откроются в полночь", "kk": "Тілектер түн ортасында ашылады",
               "ky": "Каалоолор түн ортосунда ачылат", "kaa": "Tilekler yarım túnde ashıladı"},
    "cd_date": {"uz": "1-yanvar 00:00", "ru": "1 января 00:00", "kk": "1 қаңтар 00:00", "ky": "1-январь 00:00",
                "kaa": "1-yanvar 00:00"},
}

# Tabriknoma dizaynlari nomi va tayyor matnlar
BG_TITLES = {
    "sodda_yashil": {"uz": "Oddiy yashil", "ru": "Простой зелёный", "kk": "Қарапайым жасыл", "ky": "Жөнөкөй жашыл", "kaa": "Ápiwayı jasıl"},
    "sodda_krem": {"uz": "Oddiy krem", "ru": "Простой кремовый", "kk": "Қарапайым кремді", "ky": "Жөнөкөй крем", "kaa": "Ápiwayı krem"},
    "sodda_kok": {"uz": "Oddiy ko'k", "ru": "Простой синий", "kk": "Қарапайым көк", "ky": "Жөнөкөй көк", "kaa": "Ápiwayı kók"},
    "yashil": {"uz": "Oltin archa", "ru": "Золотая ёлка", "kk": "Алтын шырша", "ky": "Алтын балат", "kaa": "Altın archa"},
    "krem": {"uz": "Oltin naqsh", "ru": "Золотой узор", "kk": "Алтын өрнек", "ky": "Алтын оюу", "kaa": "Altın naǵıs"},
    "qizil": {"uz": "Qizil baxmal", "ru": "Красный бархат", "kk": "Қызыл барқыт", "ky": "Кызыл баркыт", "kaa": "Qızıl barqıt"},
    "salyut": {"uz": "Mushakbozlik", "ru": "Салют", "kk": "Отшашу", "ky": "Салют", "kaa": "Salyut"},
    "oltin": {"uz": "Oltin konfetti", "ru": "Золотое конфетти", "kk": "Алтын конфетти", "ky": "Алтын конфетти", "kaa": "Altın konfetti"},
    "shimol": {"uz": "Shimol yog'dusi", "ru": "Северное сияние", "kk": "Солтүстік шұғыласы", "ky": "Түндүк жаркыраганы", "kaa": "Arqa jaqtılıǵı"},
    "sovga": {"uz": "Sovg'alar", "ru": "Подарки", "kk": "Сыйлықтар", "ky": "Белектер", "kaa": "Sıylıqlar"},
}

READY = {   # murojaat (ism) sarlavhada — matn u bilan boshlanmaydi
    "ona": {
        "label": {"uz": "👩 Onamga", "ru": "👩 Маме", "kk": "👩 Анама", "ky": "👩 Апама", "kaa": "👩 Anama"},
        "uz": "Yangi yil sizga sog'lik, xotirjamlik va cheksiz quvonch olib kelsin. Mehringiz, duolaringiz uchun rahmat — "
              "siz borsiz, uyimiz doim iliq.",
        "ru": "Пусть Новый год принесёт вам здоровье, спокойствие и бесконечную радость. Спасибо за вашу любовь и заботу — "
              "пока вы рядом, в доме всегда тепло.",
        "kk": "Жаңа жыл сізге денсаулық, тыныштық және шексіз қуаныш әкелсін. Мейіріміңіз бен дұғаларыңыз үшін рақмет — "
              "сіз барда үйіміз әрдайым жылы.",
        "ky": "Жаңы жыл сизге ден соолук, тынчтык жана чексиз кубаныч алып келсин. Мээримиңиз жана дубаларыңыз үчүн рахмат — "
              "сиз барда үйүбүз дайыма жылуу.",
        "kaa": "Jańa jıl sizge densawlıq, tınıshlıq hám sheksiz quwanısh alıp kelsin. Meyirimińiz, duwalarıńız ushın raxmet — siz barsız, úyimiz hámme waqıt jıllı.",
    },
    "ota": {
        "label": {"uz": "👨 Otamga", "ru": "👨 Папе", "kk": "👨 Әкеме", "ky": "👨 Атама", "kaa": "👨 Ákeme"},
        "uz": "Yangi yil muborak! Sizga mustahkam sog'lik, uzoq umr va har kuni xursandchilik tilayman. Siz bizning tayanchimizsiz.",
        "ru": "С Новым годом! Желаю вам крепкого здоровья, долгих лет и радости каждый день. Вы — наша опора.",
        "kk": "Жаңа жылыңыз құтты болсын! Сізге мықты денсаулық, ұзақ ғұмыр және күнде қуаныш тілеймін. Сіз біздің тірегімізсіз.",
        "ky": "Жаңы жылыңыз менен! Сизге бекем ден соолук, узак өмүр жана күн сайын кубаныч каалайм. Сиз биздин таянычыбызсыз.",
        "kaa": "Jańa jılıńız qutlı bolsın! Sizge bekkem densawlıq, uzaq ómir hám hár kúni quwanısh tileymen. Siz bizdiń tayanıshımızsız.",
    },
    "dost": {
        "label": {"uz": "🤝 Do'stga", "ru": "🤝 Другу", "kk": "🤝 Досқа", "ky": "🤝 Доско", "kaa": "🤝 Dosqa"},
        "uz": "Yangi yil muborak, do'stim! Yangi yil omad, yangi imkoniyatlar va ko'p kulgili kunlar olib kelsin. "
              "Bizning do'stligimiz yillar osha mustahkam bo'lsin!",
        "ru": "С Новым годом, друг! Пусть год принесёт удачу, новые возможности и много весёлых дней. "
              "Пусть наша дружба крепнет с годами!",
        "kk": "Жаңа жылың құтты болсын, досым! Жаңа жыл сәттілік, жаңа мүмкіндіктер және көп күлкілі күндер әкелсін. "
              "Достығымыз жылдар бойы берік болсын!",
        "ky": "Жаңы жылың менен, досум! Жаңы жыл ийгилик, жаңы мүмкүнчүлүктөр жана көп күлкүлүү күндөрдү алып келсин. "
              "Достугубуз жылдар бою бекем болсун!",
        "kaa": "Jańa jılıń qutlı bolsın, dosım! Jańa jıl tabıs, jańa múmkinshilikler hám kóp kúlkili kúnler alıp kelsin. Doslıǵımız jıllar dawamında bekkem bolsın!",
    },
    "sevgi": {
        "label": {"uz": "❤️ Sevgilimga", "ru": "❤️ Любимому", "kk": "❤️ Сүйіктіме", "ky": "❤️ Сүйгөнүмө", "kaa": "❤️ Súyiklime"},
        "uz": "Yangi yilni sen bilan kutib olish — eng katta baxt. Bu yil ham bir-birimizni asraylik, orzularimiz birga "
              "ushalsin. Seni sevaman!",
        "ru": "Встречать Новый год с тобой — самое большое счастье. Давай беречь друг друга и в этом году, пусть наши мечты "
              "сбудутся вместе. Люблю тебя!",
        "kk": "Жаңа жылды сенімен қарсы алу — ең үлкен бақыт. Биыл да бір-бірімізді сақтайық, армандарымыз бірге орындалсын. "
              "Сені сүйемін!",
        "ky": "Жаңы жылды сен менен тосуу — эң чоң бакыт. Быйыл да бири-бирибизди сактайлы, кыялдарыбыз чогуу ишке ашсын. "
              "Сени сүйөм!",
        "kaa": "Jańa jıldı seniń menen kútip alıw — eń úlken baxıt. Bıyıl da bir-birimizdi asırayıq, ármanlarımız birge orınlansın. Seni súyemen!",
    },
    "hamkasb": {
        "label": {"uz": "💼 Hamkasbga", "ru": "💼 Коллеге", "kk": "💼 Әріптеске", "ky": "💼 Кесиптешке", "kaa": "💼 Kásiplesime"},
        "uz": "Yangi yil muborak! Yangi yilda katta yutuqlar, qiziqarli loyihalar va mustahkam sog'lik tilayman. "
              "Birga ishlash men uchun quvonch.",
        "ru": "С Новым годом! Желаю в новом году больших успехов, интересных проектов и крепкого здоровья. "
              "Работать с вами — радость.",
        "kk": "Жаңа жылыңыз құтты болсын! Жаңа жылда үлкен жетістіктер, қызықты жобалар және мықты денсаулық тілеймін. "
              "Бірге жұмыс істеу мен үшін қуаныш.",
        "ky": "Жаңы жылыңыз менен! Жаңы жылда чоң ийгиликтерди, кызыктуу долбоорлорду жана бекем ден соолук каалайм. "
              "Чогуу иштөө мен үчүн кубаныч.",
        "kaa": "Jańa jılıńız qutlı bolsın! Jańa jılda úlken tabıslar, qızıqlı joybarlar hám bekkem densawlıq tileymen. Birge islesiw men ushın quwanısh.",
    },
    "ustoz": {
        "label": {"uz": "📚 Ustozga", "ru": "📚 Учителю", "kk": "📚 Ұстазға", "ky": "📚 Устатка", "kaa": "📚 Ustazıma"},
        "uz": "Yangi yil muborak! Bergan bilimingiz va sabringiz uchun rahmat. Sizga sog'lik, baxt va shogirdlaringiz "
              "yutuqlaridan quvonch tilayman.",
        "ru": "С Новым годом! Спасибо за ваши знания и терпение. Желаю здоровья, счастья и радости от успехов ваших учеников.",
        "kk": "Жаңа жылыңыз құтты болсын! Берген біліміңіз бен шыдамыңыз үшін рақмет. Сізге денсаулық, бақыт және "
              "шәкірттеріңіздің жетістіктерінен қуаныш тілеймін.",
        "ky": "Жаңы жылыңыз менен! Берген билимиңиз жана сабырыңыз үчүн рахмат. Сизге ден соолук, бакыт жана "
              "шакирттериңиздин ийгиликтеринен кубаныч каалайм.",
        "kaa": "Jańa jılıńız qutlı bolsın! Bergen bilimińiz hám sabırıńız ushın raxmet. Sizge densawlıq, baxıt hám shákirtlerińizdiń tabıslarınan quwanısh tileymen.",
    },
}

# Tabrik qutisi va «Meni qanchalik bilasan?» testi (bot xabarlari)
T.update({
    # ------------------------------------------------------------------ tabrik qutisi va «Meni qanchalik bilasan?»
    "card_in": {"uz": "🎁 Sizga Yangi yil sovg'asi bor! Qutini oching:", "ru": "🎁 У вас новогодний подарок! Откройте коробку:",
                "kk": "🎁 Сізге Жаңа жыл сыйлығы бар! Қорапты ашыңыз:", "ky": "🎁 Сизге Жаңы жыл белеги бар! Кутуну ачыңыз:",
                "kaa": "🎁 Sizge Jańa jıl sawǵası bar! Qutını ashıń:"},
    "card_btn": {"uz": "🎁 Sovg'ani ochish", "ru": "🎁 Открыть подарок", "kk": "🎁 Сыйлықты ашу", "ky": "🎁 Белекти ачуу",
                 "kaa": "🎁 Sawǵanı ashıw"},
    "card_paid": {
        "uz": "✅ To'lov tasdiqlandi! <b>Tabrik qutingiz tayyor</b> 🎁\n\nHavola: {link}\nUni do'stlaringizga yuboring — ochgan har kim ismini yozib, qutini ochadi.",
        "ru": "✅ Оплата подтверждена! <b>Ваша поздравительная коробка готова</b> 🎁\n\nСсылка: {link}\nОтправьте её друзьям — каждый откроет коробку, написав своё имя.",
        "kk": "✅ Төлем расталды! <b>Құттықтау қорабыңыз дайын</b> 🎁\n\nСілтеме: {link}\nОны достарыңызға жіберіңіз — ашқан әркім атын жазып, қорапты ашады.",
        "ky": "✅ Төлөм ырасталды! <b>Куттуктоо кутуңуз даяр</b> 🎁\n\nШилтеме: {link}\nАны досторуңузга жөнөтүңүз — ачкан ар ким атын жазып, кутуну ачат.",
        "kaa": "✅ Tólem tastıyıqlandı! <b>Qutlıqlaw qutıńız tayın</b> 🎁\n\nSilteme: {link}\nOnı doslarıńızǵa jiberiń — ashqan hár kim atın jazıp, qutını ashadı.",
    },
    "card_share": {"uz": "Sizga Yangi yil sovg'asi bor 🎁 Qutini oching:", "ru": "У вас новогодний подарок 🎁 Откройте коробку:",
                   "kk": "Сізге Жаңа жыл сыйлығы бар 🎁 Қорапты ашыңыз:", "ky": "Сизге Жаңы жыл белеги бар 🎁 Кутуну ачыңыз:",
                   "kaa": "Sizge Jańa jıl sawǵası bar 🎁 Qutını ashıń:"},
    "share_btn": {"uz": "📤 Do'stlarga yuborish", "ru": "📤 Отправить друзьям", "kk": "📤 Достарға жіберу", "ky": "📤 Досторго жөнөтүү",
                  "kaa": "📤 Doslarǵa jiberiw"},
    "quiz_in": {
        "uz": "🎯 <b>{title}</b> sizni test qildi: «Meni qanchalik bilasan?» — 10 savol, 2 daqiqa.",
        "ru": "🎯 <b>{title}</b> проверяет вас тестом «Насколько ты меня знаешь?» — 10 вопросов, 2 минуты.",
        "kk": "🎯 <b>{title}</b> сізді тексерді: «Мені қаншалықты білесің?» — 10 сұрақ, 2 минут.",
        "ky": "🎯 <b>{title}</b> сизди сынады: «Мени канчалык билесиң?» — 10 суроо, 2 мүнөт.",
        "kaa": "🎯 <b>{title}</b> sizdi tekserdi: «Meni qanshelli bileseń?» — 10 soraw, 2 minut.",
    },
    "quiz_btn": {"uz": "🎯 Testni boshlash", "ru": "🎯 Начать тест", "kk": "🎯 Тестті бастау", "ky": "🎯 Тестти баштоо",
                 "kaa": "🎯 Testti baslaw"},
    "quiz_done": {
        "uz": "🎯 Siz <b>{title}</b>ning «Meni qanchalik bilasan?» testini yechdingiz!\n\nNatija: <b>{score}/{n}</b>",
        "ru": "🎯 Вы прошли тест «Насколько ты меня знаешь?» — <b>{title}</b>!\n\nРезультат: <b>{score}/{n}</b>",
        "kk": "🎯 Сіз «Мені қаншалықты білесің?» тестін шештіңіз — <b>{title}</b>!\n\nНәтиже: <b>{score}/{n}</b>",
        "ky": "🎯 Сиз «Мени канчалык билесиң?» тестин чечтиңиз — <b>{title}</b>!\n\nЖыйынтык: <b>{score}/{n}</b>",
        "kaa": "🎯 Siz «Meni qanshelli bileseń?» testin sheshtińiz — <b>{title}</b>!\n\nNátiyje: <b>{score}/{n}</b>",
    },
    "quiz_rank": {
        "uz": "\n🏆 Reyting: {total} kishi ichida <b>{rank}-o'rin</b>",
        "ru": "\n🏆 Рейтинг: <b>{rank}-е место</b> из {total}",
        "kk": "\n🏆 Рейтинг: {total} адамның ішінде <b>{rank}-орын</b>",
        "ky": "\n🏆 Рейтинг: {total} кишинин ичинен <b>{rank}-орун</b>",
        "kaa": "\n🏆 Reyting: {total} adam ishinde <b>{rank}-orın</b>",
    },
    "quiz_ahead": {"uz": " ({name}ga {gap} ball yetmadi)", "ru": " (до {name} не хватило {gap})",
                   "kk": " ({name} дейін {gap} ұпай жетпеді)", "ky": " ({name} чейин {gap} упай жетпеди)",
                   "kaa": " ({name} ge shekem {gap} ball jetpedi)"},
    "quiz_first": {"uz": "\n🏆 Siz bu testni birinchi bo'lib yechdingiz!", "ru": "\n🏆 Вы прошли этот тест первым!",
                   "kk": "\n🏆 Сіз бұл тестті бірінші болып шештіңіз!", "ky": "\n🏆 Сиз бул тестти биринчи болуп чечтиңиз!",
                   "kaa": "\n🏆 Siz bul testti birinshi bolıp sheshtińiz!"},
    "quiz_lit": {
        "uz": "\n\n✨ {title}ning archasida sizning chirog'ingiz yondi. Endi unga yilda bir marta aytiladigan tilagingizni yozing — 1-yanvar 00:00 da ochiladi.",
        "ru": "\n\n✨ На ёлке ({title}) загорелся ваш огонёк. Теперь напишите пожелание, которое говорят раз в году, — оно откроется 1 января в 00:00.",
        "kk": "\n\n✨ Шыршада ({title}) сіздің шамыңыз жанды. Енді жылына бір рет айтылатын тілегіңізді жазыңыз — 1 қаңтар 00:00-де ашылады.",
        "ky": "\n\n✨ Балатта ({title}) сиздин чырагыңыз күйдү. Эми жылына бир жолу айтылуучу каалооңузду жазыңыз — 1-январь 00:00дө ачылат.",
        "kaa": "\n\n✨ Archada ({title}) sizdiń shıraǵıńız jandı. Endi jılına bir ret aytılatuǵın tilegińizdi jazıń — 1-yanvar 00:00 de ashıladı.",
    },
    "quiz_wish_btn": {"uz": "✨ {title}ga tilak yozish", "ru": "✨ Пожелание: {title}", "kk": "✨ Тілек жазу: {title}",
                      "ky": "✨ Каалоо жазуу: {title}", "kaa": "✨ Tilek jazıw: {title}"},
    "quiz_own_btn": {"uz": "🎯 O'z testimni tuzaman", "ru": "🎯 Создать свой тест", "kk": "🎯 Өз тестімді құрамын",
                     "ky": "🎯 Өз тестимди түзөм", "kaa": "🎯 Óz testimdi dúzemen"},
    "quiz_owner": {
        "uz": "🎯 <b>{name}</b> «Meni qanchalik bilasan?» testingizni yechdi: <b>{score}/{n}</b>\nNatijalar va girlyandangiz archada.",
        "ru": "🎯 <b>{name}</b> прошёл(ла) ваш тест «Насколько ты меня знаешь?»: <b>{score}/{n}</b>\nРезультаты и гирлянда — на вашей ёлке.",
        "kk": "🎯 <b>{name}</b> «Мені қаншалықты білесің?» тестіңізді шешті: <b>{score}/{n}</b>\nНәтижелер мен гирлянда — шыршаңызда.",
        "ky": "🎯 <b>{name}</b> «Мени канчалык билесиң?» тестиңизди чечти: <b>{score}/{n}</b>\nЖыйынтыктар жана гирлянда — балатыңызда.",
        "kaa": "🎯 <b>{name}</b> «Meni qanshelli bileseń?» testińizdi sheshti: <b>{score}/{n}</b>\nNátiyjeler hám girlyanda — archańızda.",
    },
    "quiz_owner_btn": {"uz": "🎄 Natijalarni ko'rish", "ru": "🎄 Посмотреть результаты", "kk": "🎄 Нәтижелерді көру",
                       "ky": "🎄 Жыйынтыктарды көрүү", "kaa": "🎄 Nátiyjelerdi kóriw"},
    "b:Jon do'st": {"uz": "Jon do'st", "ru": "Лучший друг", "kk": "Жан дос", "ky": "Жан дос", "kaa": "Jan dos"},
    "b:Eng yaqin do'st": {"uz": "Eng yaqin do'st", "ru": "Самый близкий друг", "kk": "Ең жақын дос", "ky": "Эң жакын дос", "kaa": "Eń jaqın dos"},
    "b:Yaxshi do'st": {"uz": "Yaxshi do'st", "ru": "Хороший друг", "kk": "Жақсы дос", "ky": "Жакшы дос", "kaa": "Jaqsı dos"},
    "b:Tanish": {"uz": "Tanish", "ru": "Знакомый", "kk": "Таныс", "ky": "Тааныш", "kaa": "Tanıs"},
    "b:Endi tanishamiz": {"uz": "Endi tanishamiz", "ru": "Будем знакомы", "kk": "Енді танысамыз", "ky": "Эми таанышабыз", "kaa": "Endi tanısamız"},
})

T["btn_open"] = {"uz": "🎄 Archani ochish", "ru": "🎄 Открыть ёлку", "kk": "🎄 Шыршаны ашу",
                 "ky": "🎄 Балатыны ачуу", "kaa": "🎄 Archanı ashıw"}
