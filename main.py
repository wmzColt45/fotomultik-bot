import os
import sys
import telebot
from telebot import types
from dotenv import load_dotenv
from ai_helper import generate_cartoon_video

load_dotenv()
load_dotenv("/app/data/.env")

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or os.getenv("TELEGRAM_TOKEN")
SUPPORT_USERNAME = "@FotoMultik_help_bot"
ADMIN_ID = 888453979

print("=== ЗАПУСК БОТА ===", flush=True)
print(f"BOT_TOKEN найден: {'ДА' if BOT_TOKEN else 'НЕТ!'}", flush=True)
print(f"FAL_KEY найден: {'ДА' if os.getenv('FAL_KEY') else 'НЕТ!'}", flush=True)

if not BOT_TOKEN:
    sys.exit(1)

bot = telebot.TeleBot(BOT_TOKEN)
user_data = {}

@bot.message_handler(commands=['setkey'])
def cmd_setkey(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().startswith("fal_"):
        bot.send_message(message.chat.id, "⚠️ Отправьте команду в формате:\n/setkey ваш_ключ_fal_sk_...")
        return
    key_val = parts[1].strip()
    os.environ["FAL_KEY"] = key_val
    os.makedirs("/app/data", exist_ok=True)
    with open("/app/data/.env", "w", encoding="utf-8") as f:
        f.write(f"FAL_KEY={key_val}\n")
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass
    bot.send_message(message.chat.id, "✅ Ключ FAL_KEY успешно сохранён! Теперь отправьте /test")


THEMES = [
    ("🎄 Новогодняя сказка", "magical snowy Christmas village with glowing decorated Christmas tree, warm golden lights, falling snowflakes"),
    ("🎅 Поздравление от Деда Мороза", "cozy wooden workshop of Santa Claus at the North Pole, glowing fireplace, wrapped gifts, snow outside"),
    ("🦖 Мир динозавров", "lush prehistoric jungle with friendly cute baby dinosaurs, giant ferns, warm sunlight beams"),
    ("🚀 Космос", "colorful outer space adventure inside a futuristic glass spaceship cockpit, glowing stars and planets outside"),
    ("🐠 Подводный мир", "vibrant magical underwater coral reef with glowing jellyfish, colorful tropical fish, sunbeams in blue water"),
    ("🏰 Волшебный замок", "fairytale enchanted castle courtyard with floating glowing lanterns, magical sparkles, starry twilight sky"),
    ("🤖 Друг-робот", "bright futuristic high-tech city park with a cute friendly helper robot companion, sunny sky"),
    ("🌲 Тайна леса", "enchanted glowing fairy forest with giant luminous mushrooms, fireflies, cute woodland animals"),
    ("🦸 Супергерой", "heroic rooftop above a bright colorful cartoon metropolis at sunset, fluttering cape, energy sparks"),
    ("🧸 Ожившие игрушки", "cozy sunlit children playroom where colorful toys and teddy bears come to life, magical sparkles"),
    ("🏎 Большие гонки", "exciting colorful cartoon race track with confetti, checkered flags, bright sunny stadium"),
    ("🎂 День рождения", "festive birthday celebration hall with floating colorful balloons, glowing birthday cake with sparklers")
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
        "🎄 ФотоМультик 3D — персональные 3D-мультфильмы с вашим героем!\n\n"
        "Подарите ребёнку или близким волшебную историю, где они — главные герои настоящего мультфильма с озвучкой.\n\n"
        "Для создания ролика фото передаётся во внешний сервис генерации. "
        "Загружайте только снимки, на обработку которых у вас есть разрешение.\n\n"
        "Данные о заказах временно сохраняются. Удалить профиль можно командой /delete.",
        reply_markup=kb
    )

@bot.message_handler(commands=['test'])
def cmd_test(message):
    if message.from_user.id != ADMIN_ID:
        return
    user_data[message.chat.id] = {"test_mode": True}
    msg = bot.send_message(
        message.chat.id,
        "🧪 Режим администратора активирован!\n\n"
        "📸 Пришлите портретную фотографию (лицо крупным планом, хорошее освещение) для бесплатной тестовой генерации."
    )
    bot.register_next_step_handler(msg, get_photo)

@bot.message_handler(commands=['delete'])
def cmd_delete(message):
    user_data.pop(message.chat.id, None)
    bot.send_message(message.chat.id, "🗑 Ваши временные данные удалены. Чтобы начать заново, нажмите /start.")

@bot.callback_query_handler(func=lambda call: call.data in ["agree", "main_menu"])
def show_main_menu(call):
    bot.send_message(call.message.chat.id, "🎬 ФотоМультик 3D\nСоздайте персональное приключение!", reply_markup=main_menu_kb())
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "about")
def show_about(call):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        f"ℹ️ О сервисе ФотоМультик 3D\n\n"
        f"• Услуга: создание персонализированных 3D-мультфильмов по фотографии.\n"
        f"• Срок готовности: автоматически в течение 2–5 минут после оплаты.\n"
        f"• Исполнитель: плательщик НПД (самозанятый).\n"
        f"• Служба поддержки: {SUPPORT_USERNAME}",
        reply_markup=kb
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "my_orders")
def show_orders(call):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🔄 Обновить статусы", callback_data="my_orders"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(call.message.chat.id, "📦 Последние заказы\n\nПока заказов нет.", reply_markup=kb)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "new_cartoon")
def start_order(call):
    user_data.setdefault(call.message.chat.id, {})["test_mode"] = False
    msg = bot.send_message(call.message.chat.id, "📸 Шаг 1 из 4. Пришлите портретную фотографию героя (лицо крупным планом).")
    bot.register_next_step_handler(msg, get_photo)
    bot.answer_callback_query(call.id)

def get_photo(message):
    if not message.photo:
        msg = bot.send_message(message.chat.id, "📸 Пожалуйста, отправьте именно фотографию (как картинку, не файлом).")
        bot.register_next_step_handler(msg, get_photo)
        return
    user_data.setdefault(message.chat.id, {})["photo_id"] = message.photo[-1].file_id
    msg = bot.send_message(message.chat.id, "✏️ Шаг 2 из 4. Как зовут героя? Напишите имя (до 30 символов).")
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    user_data.setdefault(message.chat.id, {})["name"] = (message.text or "Герой")[:30]
    kb = types.InlineKeyboardMarkup()
    for i, (title, _) in enumerate(THEMES):
        kb.add(types.InlineKeyboardButton(title, callback_data=f"theme_{i}"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(message.chat.id, "🌍 Шаг 3 из 4. Выберите тему мультфильма:", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data.startswith("theme_"))
def get_theme(call):
    idx = int(call.data.split("_")[1])
    title, scene_prompt = THEMES[idx]
    info = user_data.setdefault(call.message.chat.id, {})
    info["theme"] = title
    info["scene_prompt"] = scene_prompt

    if info.get("test_mode"):
        bot.answer_callback_query(call.id)
        generate_cartoon_video(
            bot, call.message.chat.id, info.get("photo_id"),
            info.get("name", "Герой"), title, scene_prompt, main_menu_kb()
        )
        return

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🎬 15 секунд (мини-ролик) — 490 ₽", callback_data="pay_15"))
    kb.add(types.InlineKeyboardButton("🔥 60 секунд (сюжет + озвучка) — 1 290 ₽", callback_data="pay_60"))
    kb.add(types.InlineKeyboardButton("👑 90 секунд (большая сказка) — 1 790 ₽", callback_data="pay_90"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(call.message.chat.id, "⏱ Шаг 4 из 4. Выберите длительность мультфильма:", reply_markup=kb)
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
        f"🧾 Ваш заказ готов к оплате:\n\n"
        f"👤 Герой: {info['name']}\n"
        f"🎬 Тема: {info['theme']}\n"
        f"⏱ Формат: {duration}\n"
        f"💰 Стоимость: {price}",
        reply_markup=kb
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "checkout_demo")
def checkout_demo(call):
    bot.answer_callback_query(call.id, "Платёжный модуль ЮKassa подключается после проверки магазина.", show_alert=True)

print("Бот успешно подключился к Telegram и ждёт команд!", flush=True)
bot.infinity_polling()
