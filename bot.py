import asyncio
import io
import logging
import os
import random
import secrets
from collections import OrderedDict
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiohttp import web
from PIL import Image, ImageDraw, ImageFont

import renderer
import stats
from occasions import OCCASIONS

# "Kimga" bosqichi yo'q: hamma uchun bitta umumiy matnlar to'plami.
# (Eski tugmalar ishlashi uchun avvalgi ro'yxat joyida qoladi, yangisi oxiriga qo'shiladi.)
GENERAL = "general"
NAME_PROMPT = (
    "Tabrikda ko'rinadigan ismni yozing. ✍️\n"
    "Masalan: Onajon, Aziz do'stlar yoki Dilnoza ❤️"
)

# Qo'shimcha tayyor tabrik matnlari (bayram nomi -> matnlar ro'yxati)
EXTRA_WISHES = {
    "newyear": [
        "🎄 Yangi yil muborak bo‘lsin! Yangi yil baxt, omad, sog‘lik va quvonchga boy bo‘lsin! ❤️",
        "✨ Kirib kelayotgan yil har bir xonadonga tinchlik, fayz-u baraka va baxt olib kelsin!",
        "🎉 Yangi yilda barcha orzu-niyatlarimiz amalga oshsin, yuzimizdan tabassum arimasin!",
        "❤️ Yangi yil yangi baxtlar, yangi imkoniyatlar va unutilmas lahzalar olib kelsin. Bayram muborak! 🎄",
    ],
}

for _key, _o in OCCASIONS.items():
    _a = _o["audiences"]
    if GENERAL not in _a:
        _a[GENERAL] = {
            "button": "Hamma uchun",
            "prompt": NAME_PROMPT,
            "main": _a["friend"]["main"],
            "wishes": list(_a["friend"]["wishes"]) + [_a["parents"]["wishes"][1]] + EXTRA_WISHES.get(_key, []),
        }

# ---------- Premium dizaynlar ----------
# "<bayram>_premium" papkasiga (masalan ramadan_premium) rasm yuklansa, u premium dizayn bo'ladi.
# Premium dizaynlar REF_GOAL ta do'st taklif qilgan foydalanuvchiga ochiladi.
REF_GOAL = 3


def scan_premium():
    for occ in OCCASIONS:
        folder = os.path.join(renderer.BASE, occ + "_premium")
        if not os.path.isdir(folder):
            continue
        n = 0
        for fn in sorted(os.listdir(folder)):
            if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                n += 1
                renderer.TEMPLATES["%s_prem_%d" % (occ, n)] = {
                    "occasion": occ + "_premium",
                    "auto": True,
                    "path": os.path.join(folder, fn),
                }


# Token kodda yozilmaydi, serverning maxfiy sozlamasidan olinadi
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. Uni sozlamalarga kiriting.")

dp = Dispatcher()
BG_TASKS = set()  # fonda ishlayotgan vazifalar to'xtab qolmasligi uchun

# Statistikani ko'ra oladigan odam(lar) Telegram raqami (Render'da ADMIN_ID)
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_ID", "").replace(" ", "").split(",") if x.isdigit()}

MAX_NAME_CHARS = 24
MAX_NAME_BYTES = 48  # tugma ichiga sig'ishi uchun (Telegram chegarasi 64 bayt)


class Form(StatesGroup):
    waiting_name = State()
    waiting_photo = State()


# ---------- Ma'lumotni tugma ichiga yozish va o'qish ----------
# Tugma matni: "amal|oaw|shablon|ism"
#   o - bayram raqami, a - kim uchun raqami, w - matn raqami
# Shunday qilib bot yangilansa ham eski tugmalar ishlayveradi.

CODES = {o["code"]: key for key, o in OCCASIONS.items()}


def tpl_code(tid):
    """Shablon nomini tugmaga sig'adigan qisqa kodga aylantiradi."""
    if "_prem_" in tid:
        occ, num = tid.split("_prem_", 1)
        return "Q" + OCCASIONS[occ]["code"] + num
    if "_more_" in tid:
        occ, num = tid.split("_more_", 1)
        return OCCASIONS[occ]["code"] + num
    return tid


def tpl_decode(code):
    if len(code) > 2 and code[0] == "Q" and code[2:].isdigit() and code[1] in CODES:
        return CODES[code[1]] + "_prem_" + code[2:]
    if len(code) > 1 and code[1:].isdigit() and code[0] in CODES:
        return CODES[code[0]] + "_more_" + code[1:]
    return code


def pack(act, occ, aud, wish, tpl, name):
    o = list(OCCASIONS).index(occ)
    a = list(OCCASIONS[occ]["audiences"]).index(aud)
    return "%s|%d%d%d|%s|%s" % (act, o, a, wish, tpl_code(tpl) if tpl else "-", name)


def unpack(raw):
    """Tugma matnidan ma'lumotni tiklaydi. Xato bo'lsa None qaytaradi."""
    try:
        act, ids, tpl, name = raw.split("|", 3)
        occ = list(OCCASIONS)[int(ids[0])]
        aud = list(OCCASIONS[occ]["audiences"])[int(ids[1])]
        wish = int(ids[2])
        OCCASIONS[occ]["audiences"][aud]["wishes"][wish]
        renderer.templates_for(occ)  # yangi fonlarni ro'yxatga oladi
        tpl = tpl_decode(tpl)
        if tpl == "-" or tpl not in renderer.TEMPLATES:
            tpl = None
        if not name:
            return None
        return {"act": act, "occ": occ, "aud": aud, "wish": wish, "tpl": tpl, "name": name}
    except (ValueError, IndexError, KeyError):
        return None


def clean_name(name):
    """Apostroflarni bir xil qiladi, harf, raqam va emojidan boshqa belgilarni olib tashlaydi."""
    for ch in ("’", "‘", "ʼ", "ʻ", "`"):
        name = name.replace(ch, "'")
    kept = [ch for ch in name
            if ch.isalpha() or ch.isdigit() or ch in " '-." or renderer.is_emoji_char(ch)]
    return " ".join("".join(kept).split())


# ---------- Tugmalar ----------

def menu_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌙 Tabrik yaratish", callback_data="create")],
            [InlineKeyboardButton(text="🎁 Rasmli tabrikni ochish", callback_data="inv")],
        ]
    )


def occasion_kb():
    rows = [
        [InlineKeyboardButton(text=o["button"], callback_data="o|%d" % i)]
        for i, o in enumerate(OCCASIONS.values())
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def audience_kb(occ):
    o = list(OCCASIONS).index(occ)
    rows = [
        [InlineKeyboardButton(text=a["button"], callback_data="a|%d%d" % (o, i))]
        for i, a in enumerate(OCCASIONS[occ]["audiences"].values())
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wishes_kb(occ, aud, name=None, tpl=None):
    """Matn tugmalari. Ism bo'lmasa: dizayn tanlashga o'tadi; ism bo'lsa: shu dizaynda yangi matn."""
    count = len(OCCASIONS[occ]["audiences"][aud]["wishes"])
    o = list(OCCASIONS).index(occ)
    a = list(OCCASIONS[occ]["audiences"]).index(aud)
    row = []
    for i in range(count):
        if name:
            data = pack("x", occ, aud, i, tpl, name)
        else:
            data = "p|%d%d%d" % (o, a, i)
        row.append(InlineKeyboardButton(text=str(i + 1), callback_data=data))
    return InlineKeyboardMarkup(inline_keyboard=[row[i:i + 4] for i in range(0, len(row), 4)])


def result_kb(d, tpl):
    def cb(act):
        return pack(act, d["occ"], d["aud"], d["wish"], tpl, d["name"])

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Boshqa dizayn", callback_data=cb("g")),
                InlineKeyboardButton(text="✍️ Boshqa matn", callback_data=cb("w")),
            ],
            [InlineKeyboardButton(text="📥 Asl sifatda yuklash", callback_data=cb("d"))],
            [InlineKeyboardButton(text="📸 Rasmli tabrik ⭐", callback_data=cb("f"))],
            [InlineKeyboardButton(text="✨ Yangi tabrik", callback_data="create")],
        ]
    )


# ---------- Yordamchi funksiyalar ----------

WELCOME = (
    "Assalomu alaykum! 🌙\n"
    "RAMADAN DESIGN botiga xush kelibsiz.\n\n"
    "Bu yerda yaqinlaringiz uchun chiroyli, ismli bayram tabriklarini "
    "bir necha soniyada tayyorlaysiz."
)

LOST = "Ma'lumot topilmadi. Iltimos, tabrikni boshidan yarating."


def build_card_sync(d, template_id, photo=None):
    occ = OCCASIONS[d["occ"]]
    aud = occ["audiences"][d["aud"]]
    wish = aud["wishes"][d["wish"]]
    return renderer.render_card(template_id, d["name"], aud["main"], wish, occ["closing"], photo=photo)


async def build_card(d, template_id, photo=None):
    return await asyncio.to_thread(build_card_sync, d, template_id, photo)


PREVIEW_COUNT = 8
SHEETS = {}      # (bayram, sahifa) -> 8 ta dizayn bitta rasmda
FILE_IDS = {}    # Telegram'ga bir marta yuborilgach, qayta yuklamaslik uchun
PHOTO_CARDS = OrderedDict()  # rasmli tabriklar (yuklash tugmasi uchun, oxirgi 40 tasi)
_LOCKS = {}


def parse_ids(ids):
    """"oaw" raqamlarini (bayram, kim uchun, matn) ga aylantiradi."""
    occ = list(OCCASIONS)[int(ids[0])]
    aud = list(OCCASIONS[occ]["audiences"])[int(ids[1])]
    wish = int(ids[2])
    OCCASIONS[occ]["audiences"][aud]["wishes"][wish]
    return occ, aud, wish


def ids_of(occ, aud, wish):
    return "%d%d%d" % (list(OCCASIONS).index(occ), list(OCCASIONS[occ]["audiences"]).index(aud), wish)


def page_templates(occ, page, prem=False):
    tpls = renderer.templates_for(occ + "_premium" if prem else occ)
    pages = max(1, -(-len(tpls) // PREVIEW_COUNT))
    page %= pages
    return page, pages, tpls[page * PREVIEW_COUNT:(page + 1) * PREVIEW_COUNT]


def has_premium(occ):
    return bool(renderer.templates_for(occ + "_premium"))


def make_sheet(occ, tpls):
    """Dizaynlarni raqamlab bitta rasmga joylaydi (ism o'rnida "Ismingiz")."""
    o = OCCASIONS[occ]
    aud = o["audiences"][GENERAL]
    tw, th, gap = 320, 569, 10
    cols = max(1, min(4, len(tpls)))
    rows = max(1, -(-len(tpls) // cols))
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap), (16, 16, 20))
    fnt = ImageFont.load_default(size=40)
    for n, t in enumerate(tpls, 1):
        im = renderer.render_image(t, "Ismingiz", aud["main"], aud["wishes"][0], o["closing"])
        im = im.resize((tw, th), Image.LANCZOS)
        draw = ImageDraw.Draw(im)
        r = 28
        draw.ellipse((10, 10, 10 + 2 * r, 10 + 2 * r), fill=(20, 20, 20), outline=(230, 190, 90), width=3)
        draw.text((10 + r, 10 + r), str(n), fill=(255, 255, 255), font=fnt, anchor="mm")
        c, rw = (n - 1) % cols, (n - 1) // cols
        sheet.paste(im, (gap + c * (tw + gap), gap + rw * (th + gap)))
    buf = io.BytesIO()
    sheet.save(buf, "JPEG", quality=85)
    return buf.getvalue()


async def ensure_sheet(key, occ, chunk):
    """Namuna rasm hali tayyor bo'lmasa yasaydi (bir vaqtda bir marta)."""
    lock = _LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        if key not in SHEETS and key not in FILE_IDS:
            SHEETS[key] = await asyncio.to_thread(make_sheet, occ, chunk)


async def warmup():
    """Bot yonganda har bir bayramning namuna rasmini oldindan tayyorlab qo'yadi."""
    await asyncio.sleep(15)
    for occ in OCCASIONS:
        try:
            page, pages, chunk = page_templates(occ, 0)
            await ensure_sheet((occ, page, False), occ, chunk)
        except Exception:
            logging.exception("Namunani oldindan tayyorlashda xato")
        await asyncio.sleep(2)


def designs_kb(occ, aud, wish, page, pages, chunk, prem=False):
    ids = ids_of(occ, aud, wish)
    nums = [
        InlineKeyboardButton(text=str(i + 1), callback_data="c|%s|%s" % (ids, tpl_code(t)))
        for i, t in enumerate(chunk)
    ]
    rows = [nums[i:i + 4] for i in range(0, len(nums), 4)]
    nxt = "t" if prem else "s"
    if pages > 1:
        rows.append([InlineKeyboardButton(text="🔄 Boshqa dizaynlar", callback_data="%s|%s|%d" % (nxt, ids, page + 1))])
    if prem:
        rows.append([InlineKeyboardButton(text="⬅️ Oddiy dizaynlar", callback_data="s|%s|0" % ids)])
    elif has_premium(occ):
        rows.append([InlineKeyboardButton(text="⭐ Premium dizaynlar", callback_data="t|%s|0" % ids)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_designs(target, occ, aud, wish, page=0, prem=False):
    """Tayyor namuna rasmni yuboradi, foydalanuvchi raqam bilan dizayn tanlaydi."""
    page, pages, chunk = page_templates(occ, page, prem)
    if not chunk:
        await target.answer("Premium dizaynlar tez orada qo'shiladi. ✨")
        return
    key = (occ, page, prem)
    wait = None
    if key not in FILE_IDS and key not in SHEETS:
        wait = await target.answer("Dizaynlar tayyorlanmoqda... ✨")
    try:
        await ensure_sheet(key, occ, chunk)
        photo = FILE_IDS.get(key) or BufferedInputFile(SHEETS[key], filename="dizaynlar.jpg")
        sent = await target.answer_photo(
            photo,
            caption=("⭐ Premium dizaynlar. " if prem else "") + "Yoqqan dizayn raqamini tanlang 👇",
            reply_markup=designs_kb(occ, aud, wish, page, pages, chunk, prem),
        )
        try:
            FILE_IDS[key] = sent.photo[-1].file_id
            SHEETS.pop(key, None)
        except Exception:
            pass
    except Exception:
        logging.exception("Dizaynlarni ko'rsatishda xato")
        await target.answer("Kechirasiz, dizaynlarni ko'rsatib bo'lmadi. Qayta urinib ko'ring.")
    finally:
        if wait:
            try:
                await wait.delete()
            except Exception:
                pass


# ---------- Taklif (referal) ----------
_BOT_USERNAME = []


async def invite_link(bot, uid):
    if not _BOT_USERNAME:
        _BOT_USERNAME.append((await bot.get_me()).username)
    return "https://t.me/%s?start=ref_%d" % (_BOT_USERNAME[0], uid)


async def is_unlocked(uid):
    """Premium dizaynlar ochiqmi (REF_GOAL ta do'st taklif qilinganmi)."""
    if not stats.ENABLED:
        return True
    try:
        return await stats.ref_count(uid) >= REF_GOAL
    except Exception:
        logging.exception("Taklif soni o'qilmadi")
        return False


async def show_invite(target, bot, uid):
    link = await invite_link(bot, uid)
    try:
        count = await stats.ref_count(uid) if stats.ENABLED else 0
    except Exception:
        count = 0
    if count >= REF_GOAL:
        status = "✅ Rasmli tabrik sizga ochiq! Taklif qilganlar: %d" % count
    else:
        status = "Taklif qilganlar: %d/%d" % (count, REF_GOAL)
    text = (
        "🎁 %d ta do'stingizni taklif qiling, ⭐ rasmli tabrik (o'z rasmingiz bilan) ochiladi!\n\n"
        "%s\n\n"
        "Sizning havolangiz:\n%s\n\n"
        "Do'stingiz shu havola orqali botga birinchi marta kirsa, hisobingizga qo'shiladi."
    ) % (REF_GOAL, status, link)
    share_text = "Ismli chiroyli bayram tabriklarini bir zumda yasaydigan bot! 🌙"
    share = "https://t.me/share/url?url=%s&text=%s" % (quote(link, safe=""), quote(share_text, safe=""))
    await target.answer(
        text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📤 Do'stlarga yuborish", url=share)]]
        ),
    )


async def send_card(target, d, template_id, user_id, photo=None):
    """Tayyor rasmni yuboradi."""
    wait = await target.answer("Tabrik tayyorlanmoqda... ✨")
    try:
        img = await build_card(d, template_id, photo)
        if photo:
            token = secrets.token_hex(4)
            PHOTO_CARDS[token] = img
            while len(PHOTO_CARDS) > 40:
                PHOTO_CARDS.popitem(last=False)
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="📥 Asl sifatda yuklash", callback_data="u|" + token)],
                    [InlineKeyboardButton(text="✨ Yangi tabrik", callback_data="create")],
                ]
            )
        else:
            kb = result_kb(d, template_id)
        await target.answer_photo(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption=OCCASIONS[d["occ"]]["closing"] + " ✨",
            reply_markup=kb,
        )
        stats.record_card(user_id, d["occ"], template_id)
    except Exception:
        logging.exception("Rasm yasashda xato")
        await target.answer("Kechirasiz, rasm yasashda xatolik bo'ldi. Qayta urinib ko'ring.")
    finally:
        try:
            await wait.delete()
        except Exception:
            pass


async def show_wishes(target, occ, aud, name=None, tpl=None):
    a = OCCASIONS[occ]["audiences"][aud]
    lines = ["Tabrik matnini tanlang:\n"]
    for i, w in enumerate(a["wishes"]):
        lines.append(str(i + 1) + ") " + w + "\n")
    await target.answer("\n".join(lines), reply_markup=wishes_kb(occ, aud, name, tpl))


# ---------- Buyruqlar va tugmalar ----------

@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext, command: CommandObject):
    await state.clear()
    await message.answer(WELCOME, reply_markup=menu_kb())
    uid = message.from_user.id
    ref = None
    arg = (command.args or "").strip()
    if arg.startswith("ref_") and arg[4:].isdigit():
        ref = int(arg[4:])
    if ref and stats.ENABLED:
        try:
            is_new, count = await stats.register_start(uid, ref)
        except Exception:
            logging.exception("Taklif yozilmadi")
            stats.record_user(uid)
            return
        if count:
            try:
                left = REF_GOAL - count
                msg = "🎉 Havolangiz orqali yangi do'stingiz qo'shildi! (%d/%d)" % (count, REF_GOAL)
                if left <= 0:
                    msg += "\n⭐ Rasmli tabrik sizga ochildi!"
                else:
                    msg += "\nRasmli tabrik ochilishiga yana %d ta do'st qoldi." % left
                await message.bot.send_message(ref, msg)
            except Exception:
                pass
    else:
        stats.record_user(uid)


@dp.callback_query(F.data == "inv")
async def invite_handler(callback: CallbackQuery):
    await callback.answer()
    await show_invite(callback.message, callback.bot, callback.from_user.id)


@dp.message(Command("taklif"))
async def invite_cmd_handler(message: Message):
    await show_invite(message, message.bot, message.from_user.id)


@dp.message(Command("myid"))
async def myid_handler(message: Message):
    await message.answer("Sizning Telegram raqamingiz: %d" % message.from_user.id)


@dp.message(Command("stats"))
async def stats_handler(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        text = await stats.report({k: o["button"] for k, o in OCCASIONS.items()})
    except Exception as e:
        logging.exception("Statistika o'qilmadi")
        text = "Statistikani o'qib bo'lmadi.\nSabab: %s: %s" % (type(e).__name__, str(e)[:200])
    await message.answer(text)


# ---------- Hammaga xabar yuborish (faqat admin) ----------

PENDING = {}  # admin raqami -> yuboriladigan matn (tasdiqlashni kutmoqda)


def confirm_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Yuborish", callback_data="bc|y"),
                InlineKeyboardButton(text="❌ Bekor qilish", callback_data="bc|n"),
            ]
        ]
    )


@dp.message(Command("send"))
async def send_handler(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.clear()
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Hammaga xabar yuborish uchun buyruqdan keyin matnni yozing.\n\n"
            "Masalan:\n/send Assalomu alaykum! Yangi dizaynlar qo'shildi 🎨"
        )
        return
    text = parts[1].strip()
    if len(text) > 3500:
        await message.answer("Matn juda uzun. Iltimos, qisqartiring.")
        return
    try:
        count = len(await stats.all_users())
    except Exception as e:
        logging.exception("Foydalanuvchilar ro'yxati o'qilmadi")
        await message.answer("Ro'yxatni o'qib bo'lmadi.\nSabab: %s: %s" % (type(e).__name__, str(e)[:200]))
        return
    PENDING[message.from_user.id] = text
    await message.answer(
        "Mana shu xabar %d ta foydalanuvchiga yuboriladi:\n\n%s" % (count, text),
        reply_markup=confirm_kb(),
    )


async def broadcast(bot, admin_id, text):
    ok = blocked = failed = 0
    try:
        users = await stats.all_users()
    except Exception:
        logging.exception("Foydalanuvchilar ro'yxati o'qilmadi")
        await bot.send_message(admin_id, "Ro'yxatni o'qib bo'lmadi, xabar yuborilmadi.")
        return
    for uid in users:
        try:
            await bot.send_message(uid, text)
            ok += 1
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
            try:
                await bot.send_message(uid, text)
                ok += 1
            except Exception:
                failed += 1
        except TelegramForbiddenError:
            blocked += 1  # foydalanuvchi botni to'xtatgan
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)  # Telegram chegarasidan oshmaslik uchun
    await bot.send_message(
        admin_id,
        "Yuborish tugadi ✅\nYetkazildi: %d\nBotni to'xtatganlar: %d\nXato: %d" % (ok, blocked, failed),
    )


@dp.callback_query(F.data.startswith("bc|"))
async def broadcast_handler(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer()
        return
    text = PENDING.pop(callback.from_user.id, None)
    if callback.data == "bc|n":
        await callback.answer("Bekor qilindi")
        return
    if not text:
        await callback.answer()
        await callback.message.answer("Xabar topilmadi. /send ni qaytadan yozing.")
        return
    await callback.answer("Yuborish boshlandi")
    await callback.message.edit_reply_markup(reply_markup=None)
    task = asyncio.create_task(broadcast(callback.bot, callback.from_user.id, text))
    BG_TASKS.add(task)
    task.add_done_callback(BG_TASKS.discard)


@dp.callback_query(F.data == "create")
async def create_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()
    await callback.message.answer("Qaysi bayram uchun tabrik tayyorlaymiz?", reply_markup=occasion_kb())


@dp.callback_query(F.data.startswith("o|"))
async def occasion_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    try:
        occ = list(OCCASIONS)[int(callback.data.split("|", 1)[1])]
    except (ValueError, IndexError):
        return
    await state.clear()
    await show_wishes(callback.message, occ, GENERAL)


@dp.callback_query(F.data.startswith("a|"))
async def audience_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    try:
        ids = callback.data.split("|", 1)[1]
        occ = list(OCCASIONS)[int(ids[0])]
        aud = list(OCCASIONS[occ]["audiences"])[int(ids[1])]
    except (ValueError, IndexError):
        return
    await state.clear()
    await show_wishes(callback.message, occ, aud)


@dp.callback_query(F.data.startswith("p|"))
async def wish_handler(callback: CallbackQuery):
    await callback.answer()
    parts = callback.data.split("|", 3)
    if len(parts) == 4:
        # eski tugma (ism bilan): oldingidek tasodifiy dizaynda yasaydi
        d = unpack(callback.data)
        if not d:
            await callback.message.answer(LOST, reply_markup=menu_kb())
            return
        tpl = random.choice(renderer.templates_for(d["occ"]))
        await send_card(callback.message, d, tpl, callback.from_user.id)
        return
    try:
        occ, aud, wish = parse_ids(parts[1])
    except (ValueError, IndexError, KeyError):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_designs(callback.message, occ, aud, wish, 0)


@dp.callback_query(F.data.startswith("s|"))
async def page_handler(callback: CallbackQuery):
    await callback.answer()
    try:
        _, ids, page = callback.data.split("|", 2)
        occ, aud, wish = parse_ids(ids)
        page = int(page)
    except (ValueError, IndexError, KeyError):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_designs(callback.message, occ, aud, wish, page)


@dp.callback_query(F.data.startswith("t|"))
async def premium_page_handler(callback: CallbackQuery):
    await callback.answer()
    try:
        _, ids, page = callback.data.split("|", 2)
        occ, aud, wish = parse_ids(ids)
        page = int(page)
    except (ValueError, IndexError, KeyError):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    if not await is_unlocked(callback.from_user.id):
        await callback.message.answer("🔒 Premium dizaynlar hali yopiq.")
        await show_invite(callback.message, callback.bot, callback.from_user.id)
        return
    await show_designs(callback.message, occ, aud, wish, page, prem=True)


@dp.callback_query(F.data.startswith("c|"))
async def design_pick_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    try:
        _, ids, code = callback.data.split("|", 2)
        occ, aud, wish = parse_ids(ids)
        renderer.templates_for(occ)
        tpl = tpl_decode(code)
        if tpl not in renderer.TEMPLATES:
            raise KeyError(tpl)
    except (ValueError, IndexError, KeyError):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    if "_prem_" in tpl and not await is_unlocked(callback.from_user.id):
        await callback.message.answer("🔒 Bu premium dizayn hali yopiq.")
        await show_invite(callback.message, callback.bot, callback.from_user.id)
        return
    await state.clear()
    await state.update_data(occ=occ, aud=aud, wish=wish, tpl=tpl)
    await state.set_state(Form.waiting_name)
    await callback.message.answer(OCCASIONS[occ]["audiences"][aud]["prompt"])


@dp.message(Form.waiting_name)
async def name_handler(message: Message, state: FSMContext):
    name = clean_name(message.text or "")
    if not name or name.startswith("/"):
        await message.answer("Iltimos, ismni matn ko'rinishida yozing.")
        return
    if len(name) > MAX_NAME_CHARS or len(name.encode("utf-8")) > MAX_NAME_BYTES:
        await message.answer("Ism juda uzun. Iltimos, qisqaroq yozing (24 belgigacha, emoji ham hisobga olinadi).")
        return
    data = await state.get_data()
    await state.clear()
    if not all(k in data for k in ("occ", "aud", "wish", "tpl")):
        await message.answer(LOST, reply_markup=menu_kb())
        return
    d = {"occ": data["occ"], "aud": data["aud"], "wish": data["wish"], "name": name, "tpl": data["tpl"]}

    def cb(act):
        return pack(act, d["occ"], d["aud"], d["wish"], d["tpl"], d["name"])

    await message.answer(
        "Tabrikni qanday tayyorlaymiz?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="📸 Rasm bilan ⭐", callback_data=cb("f"))],
                [InlineKeyboardButton(text="🖼 Rasmsiz", callback_data=cb("x"))],
            ]
        ),
    )


@dp.callback_query(F.data.startswith("f|"))
async def photo_ask_handler(callback: CallbackQuery, state: FSMContext):
    """Rasmli tabrik (premium): foydalanuvchidan rasm so'raydi."""
    await callback.answer()
    d = unpack(callback.data)
    if not d or not d["tpl"]:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    if not await is_unlocked(callback.from_user.id):
        await callback.message.answer("🔒 Rasmli tabrik premium. Uni ochish uchun do'stlaringizni taklif qiling.")
        await show_invite(callback.message, callback.bot, callback.from_user.id)
        return
    await state.clear()
    await state.update_data(occ=d["occ"], aud=d["aud"], wish=d["wish"], tpl=d["tpl"], name=d["name"])
    await state.set_state(Form.waiting_photo)
    await callback.message.answer(
        "O'z rasmingizni yuboring 📸\n"
        "Yuzingiz aniq ko'rinadigan, oddiy rasm yaxshi chiqadi. Rasm tabrikda oltin ramkali doira ichida turadi."
    )


@dp.message(Form.waiting_photo, F.photo)
async def photo_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    if not all(k in data for k in ("occ", "aud", "wish", "tpl", "name")):
        await message.answer(LOST, reply_markup=menu_kb())
        return
    try:
        buf = io.BytesIO()
        await message.bot.download(message.photo[-1], destination=buf)
        photo = buf.getvalue()
    except Exception:
        logging.exception("Rasmni yuklab bo'lmadi")
        await message.answer("Rasmni olib bo'lmadi. Iltimos, qayta urinib ko'ring.")
        return
    d = {"occ": data["occ"], "aud": data["aud"], "wish": data["wish"], "name": data["name"], "tpl": data["tpl"]}
    await send_card(message, d, data["tpl"], message.from_user.id, photo=photo)


@dp.message(Form.waiting_photo)
async def photo_wrong_handler(message: Message):
    await message.answer("Iltimos, rasm yuboring 📸 (fayl emas, oddiy rasm ko'rinishida).")


@dp.callback_query(F.data.startswith("g|"))
async def again_handler(callback: CallbackQuery):
    """Shu ism va matn bilan boshqa tasodifiy dizayn."""
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    options = [t for t in renderer.templates_for(d["occ"]) if t != d["tpl"]]
    await send_card(callback.message, d, random.choice(options), callback.from_user.id)


@dp.callback_query(F.data.startswith("w|"))
async def rewish_handler(callback: CallbackQuery):
    """Shu ism va dizaynda boshqa matn tanlash."""
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_wishes(callback.message, d["occ"], d["aud"], d["name"], d["tpl"])


@dp.callback_query(F.data.startswith("x|"))
async def newwish_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d or not d["tpl"]:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await send_card(callback.message, d, d["tpl"], callback.from_user.id)


@dp.callback_query(F.data.startswith("d|"))
async def download_handler(callback: CallbackQuery):
    await callback.answer("Fayl tayyorlanmoqda...")
    d = unpack(callback.data)
    if not d or not d["tpl"]:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    try:
        img = await build_card(d, d["tpl"])
        await callback.message.answer_document(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption="Asl sifatdagi rasm. Uni saqlab, do'stlaringizga yuborishingiz mumkin. ✨",
        )
        stats.record_download(callback.from_user.id)
    except Exception:
        logging.exception("Faylni yuborishda xato")
        await callback.message.answer("Kechirasiz, faylni yuborib bo'lmadi. Qayta urinib ko'ring.")


@dp.callback_query(F.data.startswith("u|"))
async def photo_download_handler(callback: CallbackQuery):
    """Rasmli tabrikni asl sifatda fayl qilib yuboradi."""
    img = PHOTO_CARDS.get(callback.data[2:])
    if not img:
        await callback.answer()
        await callback.message.answer("Bu tabrik eskirgan. Iltimos, rasmli tabrikni qaytadan yarating.")
        return
    await callback.answer("Fayl tayyorlanmoqda...")
    try:
        await callback.message.answer_document(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption="Asl sifatdagi rasm. Uni saqlab, do'stlaringizga yuborishingiz mumkin. ✨",
        )
        stats.record_download(callback.from_user.id)
    except Exception:
        logging.exception("Faylni yuborishda xato")
        await callback.message.answer("Kechirasiz, faylni yuborib bo'lmadi. Qayta urinib ko'ring.")


@dp.message()
async def other_handler(message: Message):
    await message.answer("Tabrik yaratish uchun tugmani bosing 👇", reply_markup=menu_kb())


# ---------- Server (bot uxlab qolmasligi uchun) ----------

async def health(request):
    return web.Response(text="RAMADAN DESIGN ishlayapti")


async def run_web_server():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    scan_premium()
    await run_web_server()
    bot = Bot(token=TOKEN)
    task = asyncio.create_task(warmup())
    BG_TASKS.add(task)
    task.add_done_callback(BG_TASKS.discard)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
