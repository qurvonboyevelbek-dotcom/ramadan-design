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

# Bayramlar: tugma yozuvi, tabrik oxiridagi so'z va matnlar
OCCASIONS = {
    "ramadan": {"button": "🌙 Ramazon", "closing": "Ramazon muborak!", "audiences": RAMADAN},
    "newyear": {"button": "🎄 Yangi yil", "closing": "Yangi yil muborak!", "audiences": NEWYEAR},
}
