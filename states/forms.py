from aiogram.fsm.state import State, StatesGroup


class AddDebtorForm(StatesGroup):
    first_name = State()
    last_name = State()
    amount = State()
    description = State()


class AddDebtForm(StatesGroup):
    amount = State()
    description = State()
