from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.models import Debt, Debtor
from keyboards.inline import (
    DebtCB,
    back_to_debtor_kb,
    debtor_card_kb,
    main_menu_kb,
)
from states.forms import AddDebtForm

router = Router()


# --- Add debt to existing debtor ---


@router.callback_query(DebtCB.filter(F.action == "add"))
async def add_debt_start(
    callback: CallbackQuery, callback_data: DebtCB, state: FSMContext
):
    await state.set_state(AddDebtForm.amount)
    await state.update_data(debtor_id=callback_data.debtor_id)
    await callback.message.edit_text("Введи <b>сумму</b> долга (число):")
    await callback.answer()


@router.message(AddDebtForm.amount)
async def add_debt_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip().replace(",", ".").replace(" ", ""))
        if amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("\u274c Введи корректную сумму (положительное число):")
        return

    await state.update_data(amount=amount)
    await state.set_state(AddDebtForm.description)
    await message.answer("Введи <b>описание</b> — за что долг:")


@router.message(AddDebtForm.description)
async def add_debt_description(
    message: Message, state: FSMContext, session: AsyncSession
):
    data = await state.get_data()
    await state.clear()

    debt = Debt(
        debtor_id=data["debtor_id"],
        amount=data["amount"],
        description=message.text.strip(),
    )
    session.add(debt)
    await session.commit()

    result = await session.execute(
        select(Debtor)
        .where(Debtor.id == data["debtor_id"])
        .options(selectinload(Debtor.debts))
    )
    debtor = result.scalar_one()

    await message.answer(
        f"\u2705 Долг добавлен для <b>{debtor.full_name}</b>\n"
        f"{data['amount']:,.0f} \u20bd — {message.text.strip()}",
        reply_markup=main_menu_kb(),
    )


# --- Mark debt as paid ---


@router.callback_query(DebtCB.filter(F.action == "pay"))
async def pay_debt(
    callback: CallbackQuery, callback_data: DebtCB, session: AsyncSession
):
    result = await session.execute(select(Debt).where(Debt.id == callback_data.id))
    debt = result.scalar_one_or_none()
    if not debt:
        await callback.answer("Долг не найден", show_alert=True)
        return

    debt.is_paid = True
    debt.paid_at = datetime.now()
    await session.commit()

    await callback.answer(
        f"Долг {debt.amount:,.0f} \u20bd отмечен как оплаченный!", show_alert=True
    )

    result = await session.execute(
        select(Debtor)
        .where(Debtor.id == callback_data.debtor_id)
        .options(selectinload(Debtor.debts))
    )
    debtor = result.scalar_one()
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
        text += "\U0001f389 Все долги оплачены!"

    await callback.message.edit_text(
        text, reply_markup=debtor_card_kb(debtor.id, debtor.debts)
    )


# --- Payment history ---


@router.callback_query(DebtCB.filter(F.action == "history"))
async def debt_history(
    callback: CallbackQuery, callback_data: DebtCB, session: AsyncSession
):
    result = await session.execute(
        select(Debtor)
        .where(Debtor.id == callback_data.debtor_id)
        .options(selectinload(Debtor.debts))
    )
    debtor = result.scalar_one_or_none()
    if not debtor:
        await callback.answer("Должник не найден", show_alert=True)
        return

    paid = [d for d in debtor.debts if d.is_paid]
    if not paid:
        await callback.answer("Оплаченных долгов пока нет", show_alert=True)
        return

    text = f"\U0001f4dc <b>История оплат — {debtor.full_name}</b>\n\n"
    for d in paid:
        paid_str = d.paid_at.strftime("%d.%m.%Y") if d.paid_at else "\u2014"
        text += f"\u2022 {d.amount:,.0f} \u20bd — {d.description} (оплачено {paid_str})\n"

    total_paid = sum(d.amount for d in paid)
    text += f"\n<b>Итого оплачено: {total_paid:,.0f} \u20bd</b>"

    await callback.message.edit_text(
        text, reply_markup=back_to_debtor_kb(callback_data.debtor_id)
    )
    await callback.answer()
