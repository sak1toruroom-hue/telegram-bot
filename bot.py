import asyncio
import logging
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.types import CallbackQuery

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Настройки бота
BOT_TOKEN = "8715645891:AAGZBpcA9STu-4dSYhlglG4L7lWCCGk7TGA"
ADMIN_ID = 5154295071  # Ваш Telegram ID
CHANNEL_USERNAME = "@omgdie"

# Создаем бота и диспетчер
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Продукты (цена в звездах)
PRODUCTS = {
    "early_access": {
        "name": "Ранний доступ",
        "price": 50,
        "description": "Получите ранний доступ к эксклюзивному контенту"
    }
}


# ==================== БАЗА ДАННЫХ ====================

def init_db():
    """Инициализация базы данных"""
    conn = sqlite3.connect('payments.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            product_id TEXT NOT NULL,
            product_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()
    logger.info("База данных инициализирована")


def save_payment(user_id, username, first_name, last_name, product_id, product_name, price):
    """Сохранить платеж в базу данных"""
    conn = sqlite3.connect('payments.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO payments (user_id, username, first_name, last_name, product_id, product_name, price)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, username, first_name, last_name, product_id, product_name, price))
    conn.commit()
    payment_id = cursor.lastrowid
    conn.close()
    logger.info(f"Платеж #{payment_id} сохранен в базу данных")
    return payment_id


def get_all_payments():
    """Получить все платежи"""
    conn = sqlite3.connect('payments.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM payments ORDER BY date DESC')
    payments = cursor.fetchall()
    conn.close()
    return payments


def get_payment_stats():
    """Получить статистику платежей"""
    conn = sqlite3.connect('payments.db')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*), SUM(price) FROM payments')
    count, total = cursor.fetchone()
    conn.close()
    return count or 0, total or 0


# ==================== КОМАНДЫ ====================

@dp.message(Command("start"))
async def start_command(message: Message):
    """Обработчик команды /start"""
    logger.info(f"Получена команда /start от пользователя {message.from_user.id}")
    
    # Если это админ, показываем админ-панель
    if message.from_user.id == ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton(text="📋 Все чеки", callback_data="admin_payments")],
            [InlineKeyboardButton(text="⭐ Купить продукт", callback_data="show_products")]
        ]
        reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
        
        welcome_text = (
            f"👑 Админ-панель\n\n"
            f"Канал: {CHANNEL_USERNAME}\n\n"
            "Выберите действие:"
        )
    else:
        keyboard = [
            [InlineKeyboardButton(text="⭐ Оплатить", callback_data="show_products")]
        ]
        reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
        
        welcome_text = (
            f"⭐ Данный бот создан для канала {CHANNEL_USERNAME}\n\n"
            "Здесь вы можете оплатить звездами продукт."
        )
    
    await message.answer(welcome_text, reply_markup=reply_markup)
    logger.info("Отправлено приветственное сообщение")


@dp.message(Command("admin"))
async def admin_command(message: Message):
    """Админ-панель"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У вас нет доступа к админ-панели")
        return
    
    keyboard = [
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📋 Все чеки", callback_data="admin_payments")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_start")]
    ]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await message.answer("👑 Админ-панель\n\nВыберите действие:", reply_markup=reply_markup)


# ==================== АДМИН ПАНЕЛЬ ====================

@dp.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    """Показать статистику"""
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    await callback.answer()
    
    count, total = get_payment_stats()
    
    stats_text = (
        f"📊 Статистика продаж\n\n"
        f"💰 Всего продаж: {count}\n"
        f"⭐ Общий доход: {total} Stars\n"
        f"💵 Примерно: ${total * 0.015:.2f} USD"
    )
    
    keyboard = [
        [InlineKeyboardButton(text="📋 Все чеки", callback_data="admin_payments")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_start")]
    ]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await callback.message.edit_text(stats_text, reply_markup=reply_markup)


@dp.callback_query(F.data == "admin_payments")
async def admin_payments(callback: CallbackQuery):
    """Показать все платежи"""
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    await callback.answer()
    
    payments = get_all_payments()
    
    if not payments:
        text = "📋 Чеки покупок\n\nПока нет покупок"
    else:
        text = f"📋 Чеки покупок (всего: {len(payments)})\n\n"
        
        # Показываем последние 10 платежей
        for payment in payments[:10]:
            payment_id, user_id, username, first_name, last_name, product_id, product_name, price, date = payment
            username_str = f"@{username}" if username else "Нет username"
            full_name = f"{first_name} {last_name or ''}".strip()
            
            text += (
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"🧾 Чек #{payment_id}\n"
                f"👤 {full_name}\n"
                f"🆔 {username_str} (ID: {user_id})\n"
                f"📦 {product_name}\n"
                f"⭐ {price} Stars\n"
                f"📅 {date}\n"
            )
        
        if len(payments) > 10:
            text += f"\n... и еще {len(payments) - 10} покупок"
    
    keyboard = [
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_start")]
    ]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await callback.message.edit_text(text, reply_markup=reply_markup)


@dp.callback_query(F.data == "back_to_start")
async def back_to_start(callback: CallbackQuery):
    """Вернуться в главное меню"""
    await callback.answer()
    
    if callback.from_user.id == ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton(text="📋 Все чеки", callback_data="admin_payments")],
            [InlineKeyboardButton(text="⭐ Купить продукт", callback_data="show_products")]
        ]
        reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
        
        welcome_text = (
            f"👑 Админ-панель\n\n"
            f"Канал: {CHANNEL_USERNAME}\n\n"
            "Выберите действие:"
        )
    else:
        keyboard = [
            [InlineKeyboardButton(text="⭐ Оплатить", callback_data="show_products")]
        ]
        reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
        
        welcome_text = (
            f"⭐ Данный бот создан для канала {CHANNEL_USERNAME}\n\n"
            "Здесь вы можете оплатить звездами продукт."
        )
    
    await callback.message.edit_text(welcome_text, reply_markup=reply_markup)


# ==================== ПОКУПКА ====================

@dp.callback_query(F.data == "show_products")
async def show_products(callback: CallbackQuery):
    """Показать список продуктов"""
    logger.info(f"Нажата кнопка 'Оплатить' пользователем {callback.from_user.id}")
    await callback.answer()
    
    keyboard = []
    for product_id, product in PRODUCTS.items():
        button_text = f"⭐ {product['price']} Звезд - {product['name']}"
        keyboard.append([InlineKeyboardButton(text=button_text, callback_data=f"buy_{product_id}")])
    
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await callback.message.edit_text(
        "⭐ Выберите продукт:",
        reply_markup=reply_markup
    )
    logger.info("Показан список продуктов")


@dp.callback_query(F.data.startswith("buy_"))
async def buy_product(callback: CallbackQuery):
    """Создать инвойс для оплаты"""
    logger.info(f"Выбран продукт: {callback.data}")
    await callback.answer()
    
    # Получаем ID продукта из callback_data
    product_id = callback.data.replace("buy_", "")
    product = PRODUCTS.get(product_id)
    
    if not product:
        await callback.message.edit_text("❌ Продукт не найден")
        logger.error(f"Продукт не найден: {product_id}")
        return
    
    # Создаем инвойс
    prices = [LabeledPrice(label=product['name'], amount=product['price'])]
    
    logger.info(f"Отправка инвойса для продукта {product['name']}")
    await bot.send_invoice(
        chat_id=callback.message.chat.id,
        title=product['name'],
        description=product['description'],
        payload=product_id,  # Сохраняем ID продукта для обработки платежа
        currency="XTR",  # XTR = Telegram Stars
        prices=prices,
        provider_token=""  # Для Stars пусто
    )
    logger.info("Инвойс отправлен")


@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_query: PreCheckoutQuery):
    """Обработка pre-checkout запроса"""
    await bot.answer_pre_checkout_query(
        pre_checkout_query.id,
        ok=True
    )


@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    """Обработка успешного платежа"""
    payment = message.successful_payment
    user = message.from_user
    
    # Получаем информацию о продукте
    product_id = payment.invoice_payload
    product = PRODUCTS.get(product_id)
    
    # Сохраняем платеж в базу данных
    payment_id = save_payment(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        product_id=product_id,
        product_name=product['name'],
        price=product['price']
    )
    
    # Отправляем подтверждение пользователю
    await message.answer(
        f"✅ Успешно оплатили продукт\n"
        f"🧾 Номер чека: #{payment_id}\n"
        f"📦 {product['name']}\n"
        f"⭐ {product['price']} Stars\n\n"
        f"Ваш ID: {user.id}"
    )
    
    # Уведомляем администратора о покупке
    username_str = f"@{user.username}" if user.username else "Нет username"
    full_name = f"{user.first_name} {user.last_name or ''}".strip()
    
    admin_message = (
        f"🔔 НОВАЯ ПОКУПКА!\n\n"
        f"🧾 Чек #{payment_id}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Покупатель: {full_name}\n"
        f"🆔 {username_str}\n"
        f"📱 ID: {user.id}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 Продукт: {product['name']}\n"
        f"⭐ Цена: {product['price']} Stars\n"
        f"💵 ~${product['price'] * 0.015:.2f} USD\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    
    try:
        # Отправляем уведомление админу
        await bot.send_message(chat_id=ADMIN_ID, text=admin_message)
        logger.info(f"Уведомление о покупке #{payment_id} отправлено админу")
    except Exception as e:
        logger.error(f"Не удалось отправить уведомление админу: {e}")


async def main():
    """Запуск бота"""
    # Инициализируем базу данных
    init_db()
    
    logger.info("Бот запущен!")
    logger.info(f"Админ ID: {ADMIN_ID}")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
