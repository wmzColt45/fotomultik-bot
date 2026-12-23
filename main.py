import os
import sys
import threading
import telebot
from telebot import types
from dotenv import load_dotenv
from ai_helper import generate_cartoon_video
from themes import THEMES
from payment_service import create_yookassa_payment, check_yookassa_payment

load_dotenv()
load_dotenv("/app/data/.env")

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or os.getenv("TELEGRAM_TOKEN")
SUPPORT_USERNAME = "@FotoMultik_help_bot"
ADMIN_ID = 888453979

if not BOT_TOKEN:
    sys.exit(1)

bot = telebot.TeleBot(BOT_TOKEN)
user_data = {}

def main_menu_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✨ Создать новый мультфильм", callback_data="new_cartoon"))
    kb.add(types.InlineKeyboardButton("🔄 Повторить с теми же данными", callback_data="repeat_data"))
    kb.add(types.InlineKeyboardButton("📦 Мои заказы", callback_data="my_orders"))
    kb.add(types.InlineKeyboardButton("ℹ️ О сервисе и поддержка", callback_data="about"))
    return kb

@bot.message_handler(commands=['setkey'])
def cmd_setkey(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().startswith("fal_"):
        bot.send_message(message.chat.id, "⚠️ Формат: /setkey ваш_ключ_fal_sk_...")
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
    bot.send_message(message.chat.id, "✅ Ключ FAL_KEY сохранён!")

@bot.message_handler(commands=['start'])
def cmd_start(message):
    user_data.setdefault(message.chat.id, {})["test_mode"] = False
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Согласен, продолжить", callback_data="agree"))
    bot.send_message(
        message.chat.id,
        "🎄 ФотоМультик 3D — персональные 3D-мультфильмы с вашим героем!\n\n"
        "Подарите ребёнку или близким волшебную историю, где они — главные герои настоящего мультфильма с озвучкой и обращением по имени.\n\n"
        "Для создания ролика фото передаётся во внешний сервис генерации. Загружайте только снимки, на обработку которых у вас есть разрешение.\n\n"
        "Удалить временные данные можно командой /delete.",
        reply_markup=kb
    )

@bot.message_handler(commands=['test'])
def cmd_test(message):
    if message.from_user.id != ADMIN_ID:
        return
    user_data[message.chat.id] = {"test_mode": True}
    msg = bot.send_message(message.chat.id, "🧪 Режим администратора!\n\n📸 Пришлите портретную фотографию (лицо крупным планом, хорошее освещение).")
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
        f"• Услуга: создание персонализированных 3D-мультфильмов по фотографии с русской озвучкой.\n"
        f"• Срок готовности: автоматически в течение 3–10 минут после оплаты (при высокой нагрузке на нейросети — до 15 минут). Закрывать чат не обязательно — видео придёт сюда уведомлением.\n"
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

@bot.callback_query_handler(func=lambda call: call.data == "repeat_data")
def repeat_data(call):
    info = user_data.get(call.message.chat.id, {})
    if not info.get("photo_id"):
        bot.answer_callback_query(call.id, "Сначала загрузите фото через «Создать новый мультфильм».", show_alert=True)
        return
    info["test_mode"] = False
    send_themes_menu(call.message.chat.id)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "new_cartoon")
def start_order(call):
    user_data.setdefault(call.message.chat.id, {})["test_mode"] = False
    msg = bot.send_message(call.message.chat.id, "📸 Шаг 1 из 5. Пришлите портретную фотографию героя (лицо крупным планом, хорошее освещение).")
    bot.register_next_step_handler(msg, get_photo)
    bot.answer_callback_query(call.id)

def get_photo(message):
    if not message.photo:
        msg = bot.send_message(message.chat.id, "📸 Пожалуйста, отправьте именно фотографию (как картинку, не файлом).")
        bot.register_next_step_handler(msg, get_photo)
        return
    user_data.setdefault(message.chat.id, {})["photo_id"] = message.photo[-1].file_id
    msg = bot.send_message(message.chat.id, "✏️ Шаг 2 из 5. Как зовут героя? Напишите имя (до 30 символов).")
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    user_data.setdefault(message.chat.id, {})["name"] = (message.text or "Герой")[:30]
    send_themes_menu(message.chat.id)

def send_themes_menu(chat_id):
    kb = types.InlineKeyboardMarkup()
    for i, (title, _, _) in enumerate(THEMES):
        kb.add(types.InlineKeyboardButton(title, callback_data=f"theme_{i}"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(chat_id, "🌍 Шаг 3 из 5. Выберите мир приключения:", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data.startswith("theme_"))
def get_theme(call):
    idx = int(call.data.split("_")[1])
    title, scene_prompt, outfit_prompt = THEMES[idx]
    info = user_data.setdefault(call.message.chat.id, {})
    info["theme"] = title
    info["scene_prompt"] = scene_prompt
    info["outfit_prompt"] = outfit_prompt

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🖥 16:9 — горизонтально (ТВ / ноутбук)", callback_data="aspect_16:9"))
    kb.add(types.InlineKeyboardButton("📱 9:16 — вертикально (смартфон)", callback_data="aspect_9:16"))
    bot.send_message(call.message.chat.id, "📐 Шаг 4 из 5. Выберите формат экрана:", reply_markup=kb)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("aspect_"))
def get_aspect(call):
    aspect = call.data.split("_")[1]
    info = user_data.setdefault(call.message.chat.id, {})
    info["aspect"] = aspect

    if info.get("test_mode"):
        bot.answer_callback_query(call.id)
        threading.Thread(
            target=generate_cartoon_video,
            args=(
                bot, call.message.chat.id, info.get("photo_id"),
                info.get("name", "Герой"), info.get("theme"),
                info.get("scene_prompt"), info.get("outfit_prompt"),
                main_menu_kb(), 15, aspect
            ),
            daemon=True
        ).start()
        return

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🎬 15 секунд (мини-история) — 490 ₽", callback_data="pay_15"))
    kb.add(types.InlineKeyboardButton("🔥 60 секунд (сюжет + озвучка) — 1 290 ₽", callback_data="pay_60"))
    kb.add(types.InlineKeyboardButton("👑 90 секунд (большая сказка) — 1 790 ₽", callback_data="pay_90"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(call.message.chat.id, "⏱ Шаг 5 из 5. Выберите длительность мультфильма:", reply_markup=kb)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("pay_"))
def confirm_order(call):
    info = user_data.setdefault(call.message.chat.id, {})
    plans = {
        "pay_15": (15, 490, "15 секунд (мини-история)"),
        "pay_60": (60, 1290, "60 секунд (сюжет + озвучка)"),
        "pay_90": (90, 1790, "90 секунд (большая сказка)")
    }
    sec, price, label = plans[call.data]
    info["duration_sec"] = sec
    info["price"] = price

    desc = f"3D-мультфильм «{info.get('theme', 'Сказка')}» ({label}) для {info.get('name', 'Героя')}"
    pay_id, pay_url = create_yookassa_payment(price, desc, call.from_user.id)

    if not pay_url:
        bot.answer_callback_query(call.id, "⚠️ Проверьте YOOKASSA_SHOP_ID и YOOKASSA_SECRET_KEY на Bothost.", show_alert=True)
        return

    info["payment_id"] = pay_id
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton(f"💳 Оплатить {price} ₽ (СБП / Карта)", url=pay_url))
    kb.add(types.InlineKeyboardButton("✅ Я оплатил — создать мультфильм", callback_data="verify_pay"))
    kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"))
    bot.send_message(
        call.message.chat.id,
        f"🧾 Счёт сформирован:\n\n"
        f"👤 Герой: {info.get('name')}\n"
        f"🌍 Мир: {info.get('theme')}\n"
        f"📐 Формат: {info.get('aspect', '16:9')}\n"
        f"⏱ Длительность: {label}\n"
        f"💰 К оплате: {price} ₽\n\n"
        f"1️⃣ Нажмите кнопку «Оплатить» (доступны СБП и любые карты).\n"
        f"2️⃣ После оплаты вернитесь в бот и нажмите «✅ Я оплатил».",
        reply_markup=kb
    )
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "verify_pay")
def verify_pay(call):
    info = user_data.get(call.message.chat.id, {})
    pay_id = info.get("payment_id")
    if not pay_id:
        bot.answer_callback_query(call.id, "Счёт не найден. Начните заказ заново.", show_alert=True)
        return

    if not check_yookassa_payment(pay_id):
        bot.answer_callback_query(call.id, "⏳ Оплата ещё не поступила. Завершите платёж по ссылке выше и нажмите снова.", show_alert=True)
        return

    info["payment_id"] = None
    bot.answer_callback_query(call.id, "✅ Оплата подтверждена! Запускаем студию...")
    threading.Thread(
        target=generate_cartoon_video,
        args=(
            bot, call.message.chat.id, info.get("photo_id"),
            info.get("name", "Герой"), info.get("theme"),
            info.get("scene_prompt"), info.get("outfit_prompt"),
            main_menu_kb(), info.get("duration_sec", 15), info.get("aspect", "16:9")
        ),
        daemon=True
    ).start()

print("Бот успешно подключился к Telegram и ждёт команд!", flush=True)
bot.infinity_polling()
