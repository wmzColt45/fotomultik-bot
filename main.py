import os
import telebot
from telebot import types

# Токен подтягивается автоматически из раздела "Переменные окружения" на Bothost
BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPPORT_USERNAME = "@SUPPORT_USERNAME = "@FotoMultik_help_bot"
"  # Замените на ваш @username в Telegram

bot = telebot.TeleBot(BOT_TOKEN)
user_data = {}

THEMES = [
    "🎄 Новогодняя сказка",
    "🎅 Поздравление от Деда Мороза",
    "🦖 Мир динозавров",
    "🚀 Космос",
    "🐠 Подводный мир",
    "🏰 Волшебный замок",
    "🤖 Друг-робот",
    "🌲 Тайна леса",
    "🦸 Супергерой",
    "🧸 Ожившие игрушки",
    "🏎 Большие гонки",
    "🎂 День рождения"
]

def main_menu_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✨ Создать новый мультфильм", callback_data="new_cartoon"))
    kb.add(types.InlineKeyboardButton("📦 Мои заказы", callback_data="my_orders"))
    kb.add(types.InlineKeyboardButton("ℹ️ О сервисе и поддержка", callback_data="about"))
    return kb

@bot.message_handler(commands=['start'])
def cmd_start(message):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Согласен, продолжить", callback_data="agree"))
    bot.send_message(
        message.chat.id,
        "🎄 <b>ФотоМультик 3D — персональные 3D-мультфильмы с вашим героем!</b>\n\n"
        "Подарите ребёнку или близким волшебную историю, где они — главные герои настоящего мультфильма с озвучкой.\n\n"
        "Для создания ролика фото передаётся во внешний сервис генерации. "
        "Загружайте только снимки, на обработку которых у вас есть разрешение.\n\n"
        "Данные о заказах временно сохраняются. Удалить профиль можно командой /delete.",
        reply_markup=kb,
        parse_mode="HTML"
    )

@bot.message_handler(commands=['delete'])
def cmd_delete(message):
    user_data.pop(message.chat.id, None)
    bot.send_message(
        message.chat.id,
        "🗑 Ваши временные данные успешно удалены. Чтобы начать заново, нажмите /start."
    )

@bot.callback_query_handler(func=lambda call: call.data in ["agree", "main_menu"])
def show_main_menu(call):
    bot.send_message(
        call.message.chat.id,
        "🎬 <b>ФотоМультик 3D</b>\nСоздайте персональное приключение для ребёнка!",
        reply_markup=main_menu_kb(),
        parse_mode="HTML"
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "about")
def show_about(call):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        f"ℹ️ <b>О сервисе ФотоМультик 3D</b>\n\n"
        f"• Услуга: создание персонализированных 3D-мультфильмов по фотографии.\n"
        f"• Срок готовности: автоматически в течение 2–5 минут после оплаты.\n"
        f"• Исполнитель: плательщик НПД (самозанятый).\n"
        f"• Служба поддержки: {SUPPORT_USERNAME}",
        reply_markup=kb,
        parse_mode="HTML"
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "my_orders")
def show_orders(call):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🔄 Обновить статусы", callback_data="my_orders"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        "📦 <b>Последние заказы</b>\n\nПока заказов нет.",
        reply_markup=kb,
        parse_mode="HTML"
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "new_cartoon")
def start_order(call):
    msg = bot.send_message(
        call.message.chat.id,
        "📸 <b>Шаг 1 из 4.</b> Пришлите портретную фотографию героя (хорошее освещение, лицо крупным планом, без очков).",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, get_photo)
    bot.answer_callback_query(call.id)

def get_photo(message):
    if not message.photo:
        msg = bot.send_message(message.chat.id, "📸 Пожалуйста, отправьте именно фотографию (как картинку, не файлом).")
        bot.register_next_step_handler(msg, get_photo)
        return
    msg = bot.send_message(
        message.chat.id,
        "✏️ <b>Шаг 2 из 4.</b> Как зовут героя? Напишите имя (до 30 символов).",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    user_data[message.chat.id] = {"name": (message.text or "Герой")[:30]}
    kb = types.InlineKeyboardMarkup()
    for i, t in enumerate(THEMES):
        kb.add(types.InlineKeyboardButton(t, callback_data=f"theme_{i}"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        message.chat.id,
        "🌍 <b>Шаг 3 из 4.</b> Выберите тему мультфильма:",
        reply_markup=kb,
        parse_mode="HTML"
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("theme_"))
def get_theme(call):
    idx = int(call.data.split("_")[1])
    user_data.setdefault(call.message.chat.id, {})["theme"] = THEMES[idx]
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🎬 15 секунд (мини-ролик) — 490 ₽", callback_data="pay_15"))
    kb.add(types.InlineKeyboardButton("🔥 60 секунд (сюжет + озвучка) — 1 290 ₽", callback_data="pay_60"))
    kb.add(types.InlineKeyboardButton("👑 90 секунд (большая сказка) — 1 790 ₽", callback_data="pay_90"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        "⏱ <b>Шаг 4 из 4.</b> Выберите длительность мультфильма:",
        reply_markup=kb,
        parse_mode="HTML"
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("pay_"))
def confirm_order(call):
    info = user_data.get(call.message.chat.id, {"name": "Герой", "theme": "Новогодняя сказка"})
    prices = {
        "pay_15": ("15 секунд (мини-ролик)", "490 ₽"),
        "pay_60": ("60 секунд (сюжет + озвучка)", "1 290 ₽"),
        "pay_90": ("90 секунд (большая сказка)", "1 790 ₽")
    }
    duration, price = prices[call.data]
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton(f"💳 Оплатить {price}", callback_data="checkout_demo"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        f"🧾 <b>Ваш заказ готов к оплате:</b>\n\n"
        f"👤 Герой: <b>{info['name']}</b>\n"
        f"🎬 Тема: <b>{info['theme']}</b>\n"
        f"⏱ Формат: <b>{duration}</b>\n"
        f"💰 Стоимость: <b>{price}</b>",
        reply_markup=kb,
        parse_mode="HTML"
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "checkout_demo")
def checkout_demo(call):
    bot.answer_callback_query(
        call.id,
        "Платёжный модуль ЮKassa подключается после проверки магазина.",
        show_alert=True
    )

bot.infinity_polling()
