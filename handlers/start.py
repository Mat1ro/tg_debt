from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from keyboards.inline import main_menu_kb

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "<b>Привет!</b>\n\n"
        "Я помогу тебе отслеживать долги — "
        "записывай, кто и сколько тебе должен, "
        "отмечай оплаты и не теряй из виду ни одного должника.\n\n"
        "Нажми кнопку ниже, чтобы начать:",
        reply_markup=main_menu_kb(),
    )
