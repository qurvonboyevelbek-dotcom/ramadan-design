import asyncio
import logging
import os
import random

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiohttp import web

import renderer
from occasions import OCCASIONS

# Token kodda yozilmaydi, serverning maxfiy sozlamasidan olinadi
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. Uni sozlamalarga kiriting.")

dp = Dispatcher()


class Form(StatesGroup):
    waiting_name = State()


# ---------- Tugmalar ----------

def menu_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🌙 Tabrik yaratish", callback_data="create")]]
    )


def occasion_kb():
    rows = [
        [InlineKeyboardButton(text=o["button"], callback_data="occ:" + key)]
        for key, o in OCCASIONS.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def audience_kb(occ):
    rows = [
        [InlineKeyboardButton(text=a["button"], callback_data="aud:" + key)]
        for key, a in OCCASIONS[occ]["audiences"].items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wishes_kb(count):
    row = [InlineKeyboardButton(text=str(i + 1), callback_data="wish:" + str(i)) for i in range(count)]
    return InlineKeyboardMarkup(inline_keyboard=[row])


def result_kb():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Boshqa dizayn", callback_data="again"),
                InlineKeyboardButton(text="✍️ Boshqa matn", callback_data="rewish"),
            ],
            [InlineKeyboardButton(text="📥 Asl sifatda yuklash", callback_data="download")],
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


async def build_card(data, template_id):
    occ = OCCASIONS[data["occ"]]
    aud = occ["audiences"][data["aud"]]
    wish = aud["wishes"][data["wish"]]
    return await asyncio.to_thread(
        renderer.render_card, template_id, data["name"], aud["main"], wish, occ["closing"]
    )


async def send_card(target, state, data, template_id):
    """Tayyor rasmni yuboradi va oxirgi shablonni eslab qoladi."""
    wait = await target.answer("Tabrik tayyorlanmoqda... ✨")
    try:
        img = await build_card(data, template_id)
        await target.answer_photo(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption=OCCASIONS[data["occ"]]["closing"] + " ✨",
            reply_markup=result_kb(),
        )
        await state.update_data(tpl=template_id)
    except Exception:
        logging.exception("Rasm yasashda xato")
        await target.answer("Kechirasiz, rasm yasashda xatolik bo'ldi. Qayta urinib ko'ring.")
    finally:
        try:
            await wait.delete()
        except Exception:
            pass


async def show_wishes(target, data):
    aud = OCCASIONS[data["occ"]]["audiences"][data["aud"]]
    lines = ["Tabrik matnini tanlang:\n"]
    for i, w in enumerate(aud["wishes"]):
        lines.append(str(i + 1) + ") " + w + "\n")
    await target.answer("\n".join(lines), reply_markup=wishes_kb(len(aud["wishes"])))


def has_data(data, *keys):
    return all(k in data for k in keys)


# ---------- Buyruqlar va tugmalar ----------

@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(WELCOME, reply_markup=menu_kb())


@dp.callback_query(F.data == "create")
async def create_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()
    await callback.message.answer("Qaysi bayram uchun tabrik tayyorlaymiz?", reply_markup=occasion_kb())


@dp.callback_query(F.data.startswith("occ:"))
async def occasion_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    key = callback.data.split(":", 1)[1]
    if key not in OCCASIONS:
        return
    await state.clear()
    await state.update_data(occ=key)
    await callback.message.answer("Tabrik kimga atalgan?", reply_markup=audience_kb(key))


@dp.callback_query(F.data.startswith("aud:"))
async def audience_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    if "occ" not in data:
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    key = callback.data.split(":", 1)[1]
    if key not in OCCASIONS[data["occ"]]["audiences"]:
        return
    await state.update_data(aud=key)
    await state.set_state(Form.waiting_name)
    await callback.message.answer(OCCASIONS[data["occ"]]["audiences"][key]["prompt"])


@dp.message(Form.waiting_name)
async def name_handler(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if not name or name.startswith("/"):
        await message.answer("Iltimos, ismni matn ko'rinishida yozing.")
        return
    if len(name) > 40:
        await message.answer("Ism juda uzun. Iltimos, 40 belgigacha yozing.")
        return
    await state.update_data(name=name)
    await state.set_state(None)
    data = await state.get_data()
    await show_wishes(message, data)


@dp.callback_query(F.data.startswith("wish:"))
async def wish_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    if not has_data(data, "occ", "aud", "name"):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    try:
        idx = int(callback.data.split(":", 1)[1])
        OCCASIONS[data["occ"]]["audiences"][data["aud"]]["wishes"][idx]
    except (ValueError, IndexError):
        return
    await state.update_data(wish=idx)
    data = await state.get_data()
    template_id = random.choice(renderer.templates_for(data["occ"]))
    await send_card(callback.message, state, data, template_id)


@dp.callback_query(F.data == "again")
async def again_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    if not has_data(data, "occ", "aud", "name", "wish"):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    options = [t for t in renderer.templates_for(data["occ"]) if t != data.get("tpl")]
    await send_card(callback.message, state, data, random.choice(options))


@dp.callback_query(F.data == "rewish")
async def rewish_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    if not has_data(data, "occ", "aud", "name"):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    await show_wishes(callback.message, data)


@dp.callback_query(F.data == "download")
async def download_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer("Fayl tayyorlanmoqda...")
    data = await state.get_data()
    if not has_data(data, "occ", "aud", "name", "wish", "tpl"):
        await callback.message.answer(LOST, reply_markup=menu_kb())
        return
    try:
        img = await build_card(data, data["tpl"])
        await callback.message.answer_document(
            BufferedInputFile(img, filename="tabrik.jpg"),
            caption="Asl sifatdagi rasm. Uni saqlab, do'stlaringizga yuborishingiz mumkin. ✨",
        )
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
