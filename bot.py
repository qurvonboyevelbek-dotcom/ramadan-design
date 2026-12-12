import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message

# Token kodda yozilmaydi, serverning maxfiy sozlamasidan olinadi
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. Uni sozlamalarga kiriting.")

dp = Dispatcher()


@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(
        "Assalomu alaykum! 🌙\n"
        "RAMADAN DESIGN botiga xush kelibsiz.\n"
        "Tez orada chiroyli Ramazon tabriklarini shu yerda yaratasiz."
    )


async def main():
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
