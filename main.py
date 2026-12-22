import os
import sys
import telebot
from telebot import types
from dotenv import load_dotenv
import fal_client

load_dotenv()
load_dotenv("/app/data/.env")

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or os.getenv("TELEGRAM_TOKEN")
SUPPORT_USERNAME = "@FotoMultik_help_bot"

print("=== ЗАПУСК БОТА ===", flush=True)
print(f"BOT_TOKEN найден: {'ДА' if BOT_TOKEN else 'НЕТ!'}", flush=True)
print(f"FAL_KEY найден: {'ДА' if os.getenv('FAL_KEY') else 'НЕТ!'}", flush=True)

if not BOT_TOKEN:
    print("ОШИБКА: Токен бота не найден в настройках сервера!", flush=True)
    sys.exit(1)

bot = telebot.TeleBot(BOT_TOKEN)
user_data = {}

THEMES = [
    ("🎄 Новогодняя сказка", "magical snowy Christmas village with glowing decorated Christmas tree, warm golden lights, falling snowflakes, festive winter magic"),
    ("🎅 Поздравление от Деда Мороза", "cozy wooden workshop of Santa Claus at the North Pole, glowing fireplace, wrapped gifts, snow outside the window, festive holiday atmosphere"),
    ("🦖 Мир динозавров", "lush prehistoric jungle with friendly cute baby dinosaurs, giant ferns, warm sunlight beams, adventure atmosphere"),
    ("🚀 Космос", "colorful outer space adventure inside a futuristic glass spaceship cockpit, glowing stars, colorful nebulae and planets outside"),
    ("🐠 Подводный мир", "vibrant magical underwater coral reef with glowing jellyfish, colorful tropical fish, sunbeams piercing through crystal blue water"),
    ("🏰 Волшебный замок", "fairytale enchanted castle courtyard with floating glowing lanterns, magical sparkles, majestic towers under a starry twilight sky"),
    ("🤖 Друг-робот", "bright futuristic high-tech city park with a cute friendly helper robot companion, sunny sky, joyful sci-fi adventure"),
    ("🌲 Тайна леса", "enchanted glowing fairy forest with giant luminous mushrooms, fireflies, cute woodland animals, magical golden hour light"),
    ("🦸 Супергерой", "heroic rooftop above a bright colorful cartoon metropolis at sunset, fluttering cape, glowing energy sparks, epic adventure"),
    ("🧸 Ожившие игрушки", "cozy sunlit children playroom where colorful toys and teddy bears come to life, magical sparkles, warm joyful mood"),
    ("🏎 Большие гонки", "exciting colorful cartoon race track with confetti, checkered flags, bright sunny stadium, dynamic speed"),
    ("🎂 День рождения", "festive birthday celebration hall with floating colorful balloons, glowing birthday cake with sparklers, confetti in the air")
]

def main_menu_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✨ Создать новый мультфильм", callback_data="new_cartoon"))
    kb.add(types.InlineKeyboardButton("📦 Мои заказы", callback_data="my_orders"))
    kb.add(types.InlineKeyboardButton("ℹ️ О сервисе и поддержка", callback_data="about"))
    return kb

@bot.message_handler(commands=['start'])
def cmd_start(message):
    user_data.setdefault(message.chat.id, {})["test_mode"] = False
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

@bot.message_handler(commands=['test'])
def cmd_test(message):
    user_data[message.chat.id] = {"test_mode": True}
    msg = bot.send_message(
        message.chat.id,
        "🧪 <b>Режим администратора активирован!</b>\n\n"
        "📸 Пришлите портретную фотографию (лицо крупным планом, хорошее освещение) для бесплатной тестовой генерации 3D-мультика.",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, get_photo)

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
    user_data.setdefault(call.message.chat.id, {})["test_mode"] = False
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
    file_id = message.photo[-1].file_id
    user_data.setdefault(message.chat.id, {})["photo_id"] = file_id

    msg = bot.send_message(
        message.chat.id,
        "✏️ <b>Шаг 2 из 4.</b> Как зовут героя? Напишите имя (до 30 символов).",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    user_data.setdefault(message.chat.id, {})["name"] = (message.text or "Герой")[:30]
    kb = types.InlineKeyboardMarkup()
    for i, (title, _) in enumerate(THEMES):
        kb.add(types.InlineKeyboardButton(title, callback_data=f"theme_{i}"))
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
    title, scene_prompt = THEMES[idx]
    info = user_data.setdefault(call.message.chat.id, {})
    info["theme"] = title
    info["scene_prompt"] = scene_prompt

    if info.get("test_mode"):
        bot.answer_callback_query(call.id)
        run_ai_generation(call.message.chat.id)
        return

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
    info = user_data.get(call.message.chat.id, {"name": "Герой", "theme": "🎄 Новогодняя сказка"})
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

def run_ai_generation(chat_id):
    info = user_data.get(chat_id, {})
    photo_id = info.get("photo_id")
    name = info.get("name", "Герой")
