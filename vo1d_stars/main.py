import asyncio
import logging
import os
from decimal import Decimal

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
)
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
USDT_ADDRESS = os.getenv("USDT_ADDRESS", "TSUPwaS5aBogLEFqF2oBz6WEqbbaUtArTX")
TON_ADDRESS = os.getenv("TON_ADDRESS", "UQDCkUAmp9P5hnUJvkntCM6kAV-6Xk4WwA_CB3pkumwOuO6G")
PRICE_RUB = Decimal(os.getenv("PRICE_RUB", "1"))

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class OrderState(StatesGroup):
    choosing_amount = State()
    choosing_method = State()
    waiting_payment = State()
    waiting_tx = State()


# ---------- Клавиатуры ----------

def main_menu_kb() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⭐ Купить звёзды")],
            [KeyboardButton(text="💰 Прайс"), KeyboardButton(text="🆘 Поддержка")],
        ],
        resize_keyboard=True,
    )
    return kb


def amount_kb() -> InlineKeyboardMarkup:
    buttons = []
    for amount in [50, 100, 250, 500, 1000, 2500, 5000]:
        price = amount * PRICE_RUB
        buttons.append([InlineKeyboardButton(
            text=f"{amount} ⭐ — {price} ₽",
            callback_data=f"amount:{amount}"
        )])
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def pay_method_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💵 USDT (TRC20)", callback_data="pay:trc20")],
        [InlineKeyboardButton(text="💎 Gram (TON)", callback_data="pay:gram")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")],
    ])


def confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил(а)", callback_data="paid")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")],
    ])


# ---------- Хендлеры ----------

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    text = (
        "👋 <b>Добро пожаловать в VO1D Stars!</b>\n\n"
        f"⭐️ Курс: <b>{PRICE_RUB} ₽ за 1 звезду</b> — самые низкие!\n"
        "💳 Оплата: USDT TRC20 / Gram (TON)\n\n"
        "Нажмите <b>«Купить звёзды»</b>, чтобы оформить заказ."
    )
    await message.answer(text, parse_mode="HTML", reply_markup=main_menu_kb())


@dp.message(F.text == "💰 Прайс")
async def cmd_price(message: Message):
    text = (
        "💰 <b>Прайс-лист</b>\n\n"
        f"1 ⭐ = <b>{PRICE_RUB} ₽</b>\n"
        "50 ⭐ = 50 ₽\n"
        "100 ⭐ = 100 ₽\n"
        "250 ⭐ = 250 ₽\n"
        "500 ⭐ = 500 ₽\n"
        "1000 ⭐ = 1000 ₽\n"
        "2500 ⭐ = 2500 ₽\n"
        "5000 ⭐ = 5000 ₽\n\n"
        "🎁 Большие объёмы — по договорённости."
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "🆘 Поддержка")
async def cmd_support(message: Message):
    await message.answer(
        "🆘 Поддержка: напишите администратору @ваш_ник\n"
        "Или оформите заказ через кнопку «Купить звёзды»."
    )


@dp.message(F.text == "⭐ Купить звёзды")
async def buy_stars(message: Message, state: FSMContext):
    await state.set_state(OrderState.choosing_amount)
    await message.answer(
        "Выберите количество звёзд:",
        reply_markup=amount_kb()
    )


@dp.callback_query(F.data.startswith("amount:"))
async def choose_amount(call: CallbackQuery, state: FSMContext):
    amount = int(call.data.split(":")[1])
    price = amount * PRICE_RUB
    await state.update_data(amount=amount, price=str(price))
    await state.set_state(OrderState.choosing_method)
    await call.message.edit_text(
        f"Вы выбрали: <b>{amount} ⭐</b>\n"
        f"К оплате: <b>{price} ₽</b>\n\n"
        "Выберите способ оплаты:",
        parse_mode="HTML",
        reply_markup=pay_method_kb()
    )
    await call.answer()


@dp.callback_query(F.data.startswith("pay:"))
async def choose_method(call: CallbackQuery, state: FSMContext):
    method = call.data.split(":")[1]
    data = await state.get_data()
    amount = data.get("amount")
    price = data.get("price")

    if method == "trc20":
        address = USDT_ADDRESS
        network = "USDT TRC20"
        note = "Отправьте USDT (TRC20) на адрес:"
    else:
        address = TON_ADDRESS
        network = "Gram (TON)"
        note = "Отправьте Gram/TON на адрес:"

    await state.update_data(method=network, address=address)
    await state.set_state(OrderState.waiting_payment)

    text = (
        f"🧾 <b>Заказ #{call.from_user.id}</b>\n\n"
        f"⭐️ Звёзд: <b>{amount}</b>\n"
        f"💵 Сумма: <b>{price} ₽</b>\n"
        f"🌐 Сеть: <b>{network}</b>\n\n"
        f"{note}\n"
        f"<code>{address}</code>\n\n"
        "⚠️ <b>Важно:</b> отправляйте точную сумму и только в указанной сети.\n"
        "После оплаты нажмите кнопку ниже."
    )
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=confirm_kb())
    await call.answer()


@dp.callback_query(F.data == "paid")
async def paid_click(call: CallbackQuery, state: FSMContext):
    await state.set_state(OrderState.waiting_tx)
    await call.message.edit_text(
        "✅ Отлично! Отправьте <b>хеш транзакции</b> (или скриншот в чат) "
        "для подтверждения оплаты.\n\n"
        "После этого заявка уйдёт администратору.",
        parse_mode="HTML"
    )
    await call.answer()


@dp.message(OrderState.waiting_tx)
async def receive_tx(message: Message, state: FSMContext):
    data = await state.get_data()
    amount = data.get("amount")
    price = data.get("price")
    method = data.get("method")
    address = data.get("address")
    tx = message.text or "[скриншот]"

    await state.clear()

    # Сообщение пользователю
    await message.answer(
        "📨 <b>Заявка отправлена администратору!</b>\n"
        "Ожидайте, пожалуйста — с вами свяжутся в ближайшее время.",
        parse_mode="HTML",
        reply_markup=main_menu_kb()
    )

    # Уведомление админу
    if ADMIN_ID:
        admin_text = (
            "🔔 <b>НОВАЯ ЗАЯВКА</b>\n\n"
            f"👤 Пользователь: {message.from_user.full_name} "
            f"(@{message.from_user.username or 'нет'})\n"
            f"🆔 ID: <code>{message.from_user.id}</code>\n\n"
            f"⭐️ Звёзд: <b>{amount}</b>\n"
            f"💵 Сумма: <b>{price} ₽</b>\n"
            f"🌐 Способ: <b>{method}</b>\n"
            f"📍 Адрес: <code>{address}</code>\n"
            f"🔗 Транзакция: <code>{tx}</code>\n\n"
            f"💬 Связаться: /reply_{message.from_user.id}"
        )
        try:
            await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")
        except Exception as e:
            logging.error(f"Не удалось отправить админу: {e}")


@dp.callback_query(F.data == "cancel")
async def cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("❌ Заказ отменён.")
    await call.answer()


@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        "🛠 <b>Админ-панель</b>\n\n"
        f"Курс: {PRICE_RUB} ₽/⭐\n"
        f"USDT TRC20: <code>{USDT_ADDRESS}</code>\n"
        f"TON: <code>{TON_ADDRESS}</code>\n\n"
        "Заявки приходят автоматически."
    )


# ---------- Запуск ----------

async def main():
    logging.info("Бот VO1D запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
