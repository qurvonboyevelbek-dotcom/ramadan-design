import asyncio
import io
import logging
import os
import random

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiohttp import web
from PIL import Image, ImageDraw, ImageFont

import renderer
import stats
from occasions import OCCASIONS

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


# ---------- Ma'lumotni tugma ichiga yozish va o'qish ----------
# Tugma matni: "amal|oaw|shablon|ism"
#   o - bayram raqami, a - kim uchun raqami, w - matn raqami
# Shunday qilib bot yangilansa ham eski tugmalar ishlayveradi.

CODES = {o["code"]: key for key, o in OCCASIONS.items()}


def tpl_code(tid):
    """Shablon nomini tugmaga sig'adigan qisqa kodga aylantiradi."""
    if "_more_" in tid:
        occ, num = tid.split("_more_", 1)
        return OCCASIONS[occ]["code"] + num
    return tid


def tpl_decode(code):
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
        inline_keyboard=[[InlineKeyboardButton(text="🌙 Tabrik yaratish", callback_data="create")]]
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


def wishes_kb(occ, aud, name):
    count = len(OCCASIONS[occ]["audiences"][aud]["wishes"])
    row = [
        InlineKeyboardButton(text=str(i + 1), callback_data=pack("p", occ, aud, i, None, name))
        for i in range(count)
    ]
    return InlineKeyboardMarkup(inline_keyboard=[row])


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


def build_card_sync(d, template_id):
    occ = OCCASIONS[d["occ"]]
    aud = occ["audiences"][d["aud"]]
    wish = aud["wishes"][d["wish"]]
    return renderer.render_card(template_id, d["name"], aud["main"], wish, occ["closing"])


async def build_card(d, template_id):
    return await asyncio.to_thread(build_card_sync, d, template_id)


PREVIEW_COUNT = 8


def make_previews(d, tpls):
    """Tanlash uchun kichik, raqamli ko'rinishlarni yasaydi."""
    out = []
    for n, t in enumerate(tpls, 1):
        data = build_card_sync(d, t)
        im = Image.open(io.BytesIO(data)).convert("RGB").resize((540, 960), Image.LANCZOS)
        draw = ImageDraw.Draw(im)
        r = 34
        draw.ellipse((16, 16, 16 + 2 * r, 16 + 2 * r), fill=(20, 20, 20), outline=(230, 190, 90), width=4)
        fnt = ImageFont.load_default(size=44)
        draw.text((16 + r, 16 + r), str(n), fill=(255, 255, 255), font=fnt, anchor="mm")
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        out.append(buf.getvalue())
    return out


def choices_kb(d, tpls):
    def cb(act, tpl):
        return pack(act, d["occ"], d["aud"], d["wish"], tpl, d["name"])

    nums = [InlineKeyboardButton(text=str(i + 1), callback_data=cb("v", t)) for i, t in enumerate(tpls)]
    rows = [nums[i:i + 4] for i in range(0, len(nums), 4)]
    rows.append([InlineKeyboardButton(text="🔄 Boshqa variantlar", callback_data=cb("m", None))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_choices(target, d, exclude=None):
    """8 ta dizaynni ko'rsatadi, foydalanuvchi o'zi tanlaydi."""
    wait = await target.answer("Dizaynlar tayyorlanmoqda... ✨ (bir necha soniya)")
    try:
        pool = [t for t in renderer.templates_for(d["occ"]) if t != exclude]
        tpls = random.sample(pool, min(PREVIEW_COUNT, len(pool)))
        previews = await asyncio.to_thread(make_previews, d, tpls)
        await target.answer_media_group(
            [
                InputMediaPhoto(media=BufferedInputFile(p, filename="v%d.jpg" % i))
                for i, p in enumerate(previews, 1)
            ]
        )
        await target.answer("Yoqqan dizayn raqamini tanlang 👇", reply_markup=choices_kb(d, tpls))
    except Exception:
        logging.exception("Variantlarni yasashda xato")
        await target.answer("Kechirasiz, dizaynlarni tayyorlab bo'lmadi. Qayta urinib ko'ring.")
    finally:
        try:
            await wait.delete()
        except Exception:
            pass


async def send_card(target, d, template_id, user_id):
    """Tayyor rasmni yuboradi."""
    wait = await target.answer("Tabrik tayyorlanmoqda... ✨")
    try:
        img = await build_card(d, template_id)
        await target.answer_photo(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption=OCCASIONS[d["occ"]]["closing"] + " ✨",
            reply_markup=result_kb(d, template_id),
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


async def show_wishes(target, occ, aud, name):
    a = OCCASIONS[occ]["audiences"][aud]
    lines = ["Tabrik matnini tanlang:\n"]
    for i, w in enumerate(a["wishes"]):
        lines.append(str(i + 1) + ") " + w + "\n")
    await target.answer("\n".join(lines), reply_markup=wishes_kb(occ, aud, name))


# ---------- Buyruqlar va tugmalar ----------

@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(WELCOME, reply_markup=menu_kb())
    stats.record_user(message.from_user.id)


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
    await callback.message.answer("Tabrik kimga atalgan?", reply_markup=audience_kb(occ))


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
    await state.update_data(occ=occ, aud=aud)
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
    if "occ" not in data or "aud" not in data:
        await message.answer(LOST, reply_markup=menu_kb())
        return
    await show_wishes(message, data["occ"], data["aud"], name)


@dp.callback_query(F.data.startswith("p|"))
async def wish_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_choices(callback.message, d)


@dp.callback_query(F.data.startswith("g|"))
async def again_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_choices(callback.message, d, exclude=d["tpl"])


@dp.callback_query(F.data.startswith("m|"))
async def more_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_choices(callback.message, d)


@dp.callback_query(F.data.startswith("v|"))
async def pick_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d or not d["tpl"]:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await send_card(callback.message, d, d["tpl"], callback.from_user.id)


@dp.callback_query(F.data.startswith("w|"))
async def rewish_handler(callback: CallbackQuery):
    await callback.answer()
    d = unpack(callback.data)
    if not d:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_wishes(callback.message, d["occ"], d["aud"], d["name"])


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
    await run_web_server()
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
