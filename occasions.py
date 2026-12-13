"""RAMADAN DESIGN: bayramlar ro'yxati va ularning tabrik matnlari."""
from texts import AUDIENCES as RAMADAN

NEWYEAR = {
    "parents": {
        "button": "👨‍👩‍👧 Ota-onaga",
        "prompt": (
            "Ota-onangizga tabrik tayyorlaymiz. 💛\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Dadajon yoki Onajon"
        ),
        "main": "sizni Yangi yil bilan chin dildan tabriklayman!",
        "wishes": [
            "Yangi yil sizga sog'lik, xotirjamlik va baraka olib kelsin!",
            "Uyingiz doim fayzli, dasturxoningiz to'kin bo'lsin!",
            "Umringiz uzun, hayotingiz baxtli bo'lsin. Sizni juda yaxshi ko'raman!",
        ],
    },
    "friend": {
        "button": "🤝 Do'stga",
        "prompt": (
            "Do'stingizga tabrik tayyorlaymiz. 🤝\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Xurshidbek"
        ),
        "main": "sizni Yangi yil bilan tabriklayman!",
        "wishes": [
            "Yangi yilda barcha orzularingiz ushalsin, omad doim yor bo'lsin!",
            "Yangi yil sizga yangi marralar, quvonch va muvaffaqiyat olib kelsin!",
            "Sog'lik, baxt va yaxshi do'stlar doim yoningizda bo'lsin!",
        ],
    },
    "close": {
        "button": "❤️ Yaqin insonlarga",
        "prompt": (
            "Yaqin insoningizga tabrik tayyorlaymiz. ❤️\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Dilnoza"
        ),
        "main": "sizni Yangi yil bilan yurakdan tabriklayman!",
        "wishes": [
            "Yangi yil oilangizga mehr, hamjihatlik va baxt olib kelsin!",
            "Har bir kuningiz quvonchli, har bir tuningiz tinch bo'lsin!",
            "Barcha niyatlaringiz amalga oshsin, yuragingiz doim iliq bo'lsin!",
        ],
    },
    "all": {
        "button": "🌍 Barchaga",
        "prompt": (
            "Barchaga mo'ljallangan tabrik tayyorlaymiz. 🌍\n"
            "Rasmda ko'rinadigan murojaatni yozing.\n"
            "Masalan: Aziz do'stlar yoki Hurmatli hamkasblar"
        ),
        "main": "sizlarni Yangi yil bilan tabriklayman!",
        "wishes": [
            "Yangi yil barchamizga tinchlik, sog'lik va baraka olib kelsin!",
            "Yurtimiz obod, dasturxonimiz to'kin, qalblarimiz nurli bo'lsin!",
            "Yangi yilda orzularimiz ushalsin, quvonchlarimiz ko'paysin!",
        ],
    },
}

BIRTHDAY = {
    "parents": {
        "button": "👨‍👩‍👧 Ota-onaga",
        "prompt": (
            "Ota-onangizga tabrik tayyorlaymiz. 💛\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Dadajon yoki Onajon"
        ),
        "main": "sizni tug'ilgan kuningiz bilan chin dildan tabriklayman!",
        "wishes": [
            "Alloh sizga uzoq umr, mustahkam sog'lik va xotirjamlik ato qilsin!",
            "Duolaringiz ijobat bo'lsin, uyingiz doim fayz va baraka bilan to'lsin!",
            "Siz borligingiz uchun baxtliman. Sizni juda yaxshi ko'raman!",
        ],
    },
    "friend": {
        "button": "🤝 Do'stga",
        "prompt": (
            "Do'stingizga tabrik tayyorlaymiz. 🤝\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Xurshidbek"
        ),
        "main": "sizni tug'ilgan kuningiz bilan tabriklayman!",
        "wishes": [
            "Orzularingiz ushalsin, omad va quvonch doim yor bo'lsin!",
            "Yangi yoshingiz sizga yangi marralar va katta muvaffaqiyat olib kelsin!",
            "Sog'lik, baxt va yaxshi insonlar doim yoningizda bo'lsin!",
        ],
    },
    "close": {
        "button": "❤️ Yaqin insonga",
        "prompt": (
            "Yaqin insoningizga tabrik tayyorlaymiz. ❤️\n"
            "Rasmda ko'rinadigan ismni yozing.\n"
            "Masalan: Dilnoza"
        ),
        "main": "sizni tug'ilgan kuningiz bilan yurakdan tabriklayman!",
        "wishes": [
            "Hayotingiz mehr, tinchlik va cheksiz baxtga to'lsin!",
            "Yuragingiz doim iliq, kuningiz quvonchli, orzularingiz ravshan bo'lsin!",
            "Siz bilan o'tgan har bir kun men uchun katta baxt. Omad yor bo'lsin!",
        ],
    },
    "all": {
        "button": "🌍 Boshqalarga",
        "prompt": (
            "Tabrik tayyorlaymiz. 🌍\n"
            "Rasmda ko'rinadigan murojaatni yozing.\n"
            "Masalan: Aziz ustoz yoki Hurmatli hamkasb"
        ),
        "main": "sizni tug'ilgan kuningiz bilan tabriklayman!",
        "wishes": [
            "Sizga mustahkam sog'lik, ishlaringizga omad va baraka tilayman!",
            "Hayotingizda faqat quvonchli kunlar ko'p bo'lsin!",
            "Niyatlaringiz amalga oshsin, yurtingiz va oilangiz tinch bo'lsin!",
        ],
    },
}

# Bayramlar: tugma yozuvi, tabrik oxiridagi so'z, qisqa kod (tugma uchun) va matnlar
OCCASIONS = {
    "ramadan": {"button": "🌙 Ramazon", "closing": "Ramazon muborak!", "code": "R", "audiences": RAMADAN},
    "newyear": {"button": "🎄 Yangi yil", "closing": "Yangi yil muborak!", "code": "N", "audiences": NEWYEAR},
    "birthday": {"button": "🎂 Tug'ilgan kun", "closing": "Tug'ilgan kun muborak!", "code": "B",
                 "audiences": BIRTHDAY},
}
