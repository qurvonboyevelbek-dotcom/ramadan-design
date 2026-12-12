import asyncio
import glob
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import BufferedInputFile, Message
from aiohttp import web

import renderer

# Token kodda yozilmaydi, serverning maxfiy sozlamasidan olinadi
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. Uni sozlamalarga kiriting.")

BASE = os.path.dirname(os.path.abspath(__file__))

# Fon rasm: GitHub'ga yuklangan rasm (nomi 09A209B0 bilan boshlanadi)
_found = glob.glob(os.path.join(BASE, "09A209B0*")) + glob.glob(os.path.join(BASE, "classic1*"))
if not _found:
    raise RuntimeError("Fon rasm topilmadi. Rasmni GitHub'ga yuklang.")
BACKGROUND = _found[0]

MAIN_TEXT = "sizni kirib kelgan Ramazon oyi bilan tabriklayman!"
WISH_TEXT = "Ushbu muborak oy sizga xotirjamlik, sog'lik va baraka olib kelsin!"

dp = Dispatcher()


@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(
        "Assalomu alaykum! 🌙\n"
        "RAMADAN DESIGN botiga xush kelibsiz.\n\n"
        "Tabrik tayyorlash uchun tabrik kimga atalganini yozing.\n"
        "Masalan: Xurshidbek"
    )


@dp.message()
async def name_handler(message: Message):
    name = (message.text or "").strip()
    if not name or name.startswith("/"):
        await message.answer("Iltimos, ismni matn ko'rinishida yozing. Masalan: Xurshidbek")
        return
    if len(name) > 40:
        await message.answer("Ism juda uzun. Iltimos, 40 belgigacha yozing.")
        return

    wait = await message.answer("Tabrik tayyorlanmoqda... ✨")
    try:
        data = await asyncio.to_thread(
            renderer.render_card, BACKGROUND, name, MAIN_TEXT, WISH_TEXT
        )
        await message.answer_photo(
            BufferedInputFile(data, filename="ramazon_tabrik.jpg"),
            caption="Ramazon muborak! 🌙",
        )
    except Exception:
        logging.exception("Rasm yasashda xato")
        await message.answer("Kechirasiz, rasm yasashda xatolik bo'ldi. Qayta urinib ko'ring.")
    finally:
        try:
            await wait.delete()
        except Exception:
            pass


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
