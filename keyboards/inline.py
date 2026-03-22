from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder


class DebtorCB(CallbackData, prefix="dtr"):
    action: str
    id: int = 0


class DebtCB(CallbackData, prefix="dbt"):
    action: str
    debtor_id: int = 0
    id: int = 0


def main_menu_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="\U0001f4cb Кто должен", callback_data=DebtorCB(action="list"))
    return builder.as_markup()


def debtors_list_kb(debtors: list):
    builder = InlineKeyboardBuilder()
    for debtor in debtors:
        total = sum(d.amount for d in debtor.debts if not d.is_paid)
        label = f"{debtor.full_name} — {total:,.0f} \u20bd"
        builder.button(
            text=label,
            callback_data=DebtorCB(action="view", id=debtor.id),
        )
    builder.button(
        text="\u2795 Добавить человека", callback_data=DebtorCB(action="add")
    )
    builder.adjust(1)
    return builder.as_markup()


def debtor_card_kb(debtor_id: int, debts: list):
    builder = InlineKeyboardBuilder()
    for debt in debts:
        if not debt.is_paid:
            label = f"\u2705 {debt.amount:,.0f} \u20bd — {debt.description}"
            builder.button(
                text=label,
                callback_data=DebtCB(action="pay", debtor_id=debtor_id, id=debt.id),
            )
    builder.button(
        text="\u2795 Добавить долг",
        callback_data=DebtCB(action="add", debtor_id=debtor_id),
    )
    builder.button(
        text="\U0001f4dc История оплат",
        callback_data=DebtCB(action="history", debtor_id=debtor_id),
    )
    builder.button(
        text="\U0001f5d1 Удалить человека",
        callback_data=DebtorCB(action="delete", id=debtor_id),
    )
    builder.button(
        text="\u25c0\ufe0f Назад",
        callback_data=DebtorCB(action="list"),
    )
    builder.adjust(1)
    return builder.as_markup()


def confirm_delete_kb(debtor_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text="Да, удалить",
        callback_data=DebtorCB(action="confirm_delete", id=debtor_id),
    )
    builder.button(
        text="Отмена",
        callback_data=DebtorCB(action="view", id=debtor_id),
    )
    builder.adjust(2)
    return builder.as_markup()


def back_to_debtor_kb(debtor_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text="\u25c0\ufe0f Назад к должнику",
        callback_data=DebtorCB(action="view", id=debtor_id),
    )
    return builder.as_markup()
