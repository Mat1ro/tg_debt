from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.models import Debt, Debtor
from keyboards.inline import (
    DebtorCB,
    confirm_delete_kb,
    debtor_card_kb,
    debtors_list_kb,
    main_menu_kb,
)
from states.forms import AddDebtorForm

router = Router()


@router.callback_query(DebtorCB.filter(F.action == "list"))
async def list_debtors(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
):
    await state.clear()
    user_id = callback.from_user.id

    result = await session.execute(
        select(Debtor)
        .where(Debtor.user_id == user_id)
        .options(selectinload(Debtor.debts))
        .order_by(Debtor.created_at)
    )
    debtors = result.scalars().all()

    if not debtors:
        text = "У тебя пока нет должников.\nДобавь первого!"
    else:
        total = sum(
            d.amount for debtor in debtors for d in debtor.debts if not d.is_paid
        )
        text = (
            f"\U0001f4cb <b>Твои должники</b>\n\n"
            f"Общая сумма долгов: <b>{total:,.0f} \u20bd</b>"
        )

    await callback.message.edit_text(text, reply_markup=debtors_list_kb(debtors))
    await callback.answer()


@router.callback_query(DebtorCB.filter(F.action == "view"))
async def view_debtor(
    callback: CallbackQuery, callback_data: DebtorCB, session: AsyncSession
):
    result = await session.execute(
        select(Debtor)
        .where(Debtor.id == callback_data.id)
        .options(selectinload(Debtor.debts))
    )
    debtor = result.scalar_one_or_none()
    if not debtor:
        await callback.answer("Должник не найден", show_alert=True)
        return

    unpaid = [d for d in debtor.debts if not d.is_paid]
    total = sum(d.amount for d in unpaid)

    text = f"\U0001f464 <b>{debtor.full_name}</b>\n"
    text += f"Общий долг: <b>{total:,.0f} \u20bd</b>\n\n"

    if unpaid:
        text += "Активные долги (нажми \u2705 для оплаты):\n"
        for d in unpaid:
            date_str = d.created_at.strftime("%d.%m.%Y")
            text += f"\u2022 {d.amount:,.0f} \u20bd — {d.description} ({date_str})\n"
    else:
        text += "Нет активных долгов."

    await callback.message.edit_text(
        text, reply_markup=debtor_card_kb(debtor.id, debtor.debts)
    )
    await callback.answer()


# --- Add debtor flow ---


@router.callback_query(DebtorCB.filter(F.action == "add"))
async def add_debtor_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AddDebtorForm.first_name)
    await callback.message.edit_text("Введи <b>имя</b> нового должника:")
    await callback.answer()


@router.message(AddDebtorForm.first_name)
async def add_debtor_first_name(message: Message, state: FSMContext):
    await state.update_data(first_name=message.text.strip())
    await state.set_state(AddDebtorForm.last_name)
    await message.answer(
        "Введи <b>фамилию</b> (или отправь \u00ab-\u00bb чтобы пропустить):"
    )


@router.message(AddDebtorForm.last_name)
async def add_debtor_last_name(message: Message, state: FSMContext):
    last_name = message.text.strip()
    if last_name == "-":
        last_name = ""
    await state.update_data(last_name=last_name)
    await state.set_state(AddDebtorForm.amount)
    await message.answer("Введи <b>сумму</b> первого долга (число):")


@router.message(AddDebtorForm.amount)
async def add_debtor_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip().replace(",", ".").replace(" ", ""))
        if amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("\u274c Введи корректную сумму (положительное число):")
        return

    await state.update_data(amount=amount)
    await state.set_state(AddDebtorForm.description)
    await message.answer("Введи <b>описание</b> — за что долг:")


@router.message(AddDebtorForm.description)
async def add_debtor_description(
    message: Message, state: FSMContext, session: AsyncSession
):
    data = await state.get_data()
    await state.clear()

    debtor = Debtor(
        user_id=message.from_user.id,
        first_name=data["first_name"],
        last_name=data["last_name"],
    )
    session.add(debtor)
    await session.flush()

    debt = Debt(
        debtor_id=debtor.id,
        amount=data["amount"],
        description=message.text.strip(),
    )
    session.add(debt)
    await session.commit()

    await message.answer(
        f"\u2705 Добавлен должник <b>{debtor.full_name}</b>\n"
        f"Долг: {data['amount']:,.0f} \u20bd — {message.text.strip()}",
        reply_markup=main_menu_kb(),
    )


# --- Delete debtor ---


@router.callback_query(DebtorCB.filter(F.action == "delete"))
async def delete_debtor_ask(
    callback: CallbackQuery, callback_data: DebtorCB, session: AsyncSession
):
    result = await session.execute(
        select(Debtor).where(Debtor.id == callback_data.id)
    )
    debtor = result.scalar_one_or_none()
    if not debtor:
        await callback.answer("Должник не найден", show_alert=True)
        return

    await callback.message.edit_text(
        f"Удалить <b>{debtor.full_name}</b> и все его долги?",
        reply_markup=confirm_delete_kb(debtor.id),
    )
    await callback.answer()


@router.callback_query(DebtorCB.filter(F.action == "confirm_delete"))
async def delete_debtor_confirm(
    callback: CallbackQuery, callback_data: DebtorCB, session: AsyncSession
):
    result = await session.execute(
        select(Debtor).where(Debtor.id == callback_data.id)
    )
    debtor = result.scalar_one_or_none()
    if not debtor:
        await callback.answer("Должник не найден", show_alert=True)
        return

    await session.delete(debtor)
    await session.commit()

    await callback.answer(f"{debtor.full_name} удалён", show_alert=True)

    user_id = callback.from_user.id
    result = await session.execute(
        select(Debtor)
        .where(Debtor.user_id == user_id)
        .options(selectinload(Debtor.debts))
        .order_by(Debtor.created_at)
    )
    debtors = result.scalars().all()

    if debtors:
        total = sum(
            d.amount for debtor in debtors for d in debtor.debts if not d.is_paid
        )
        text = (
            f"\U0001f4cb <b>Твои должники</b>\n\n"
            f"Общая сумма долгов: <b>{total:,.0f} \u20bd</b>"
        )
    else:
        text = "У тебя пока нет должников.\nДобавь первого!"

    await callback.message.edit_text(text, reply_markup=debtors_list_kb(debtors))
