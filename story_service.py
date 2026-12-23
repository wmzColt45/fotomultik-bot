import json
import time
import socket
import fal_client

socket.setdefaulttimeout(25)

TIPS = [
    "📌 Ничего нажимать не нужно — нейросети уже трудятся над вашим мультфильмом.",
    "💡 Можно свернуть или закрыть Telegram — готовый ролик придёт сюда уведомлением.",
    "✨ Каждый кадр создаётся индивидуально под черты лица вашего героя.",
    "🎬 Студия рендерит плавную 3D-анимацию и сводит звуковую дорожку."
]

def wait_fal_job(handler, timeout_sec=180, bot=None, chat_id=None, msg_id=None, state=None):
    deadline = time.time() + timeout_sec
    last_ui_update = 0
    tick = 0
    while time.time() < deadline:
        now = time.time()
        if bot and state and (now - last_ui_update >= 12):
            last_ui_update = now
            tick += 1
            mins, secs = divmod(int(now - state["start_ts"]), 60)
            try:
                bot.edit_message_text(
                    f"⏳ Создаём мультфильм для {state['name_gen']}... ({state['pct']}%)\n"
                    f"📍 Этап: {state['step']}\n"
                    f"⏱ Прошло: {mins} мин {secs:02d} сек (обычно 3–10 мин, до 15 мин)\n\n"
                    f"{TIPS[tick % len(TIPS)]}",
                    chat_id, msg_id
                )
            except Exception:
                pass
        try:
            status = handler.status(with_logs=False)
            if isinstance(status, fal_client.Completed):
                return handler.get()
        except Exception as e:
            print(f"Повтор проверки статуса через 3 сек: {e}", flush=True)
        time.sleep(3)
    raise TimeoutError(f"Сервер нейросети не ответил за {timeout_sec} сек.")

def build_story_and_voice(photo_url, name, theme_title, scene_prompt, outfit_prompt, num_scenes, target_words, bot, chat_id, msg_id, state):
    story_prompt = (
        f"Ты режиссёр студии Pixar/Disney. Изучи человека на фото: определи точный возраст "
        f"(малыш, школьник, подросток или взрослый), пол, причёску и черты лица. "
        f"Имя героя в именительном падеже: {name}. Тема мультфильма: {theme_title}. "
        f"1) Просклоняй имя '{name}' в родительный падеж (для кого?: Михаил -> Михаила, Анна -> Анны, Артём -> Артёма) в поле name_genitive. "
        f"2) Напиши добрый сценарий на русском языке (ровно {target_words} слов), адаптированный строго под возраст и пол человека на фото, "
        f"обязательно с репликой сказочного друга и обращением к герою по имени (например: 'Спасибо тебе, {name}!' или 'Вперёд, {name}!'). "
        f"3) Составь описание стиля (style_bible_en) и раскадровку из ровно {num_scenes} сцен на английском (scenes_en) "
        f"в мире: {scene_prompt}, где герой одет в: {outfit_prompt}. "
        f"Верни СТРОГО чистый JSON без markdown:\n"
        f'{{"name_genitive": "Михаила", "narration_ru": "текст", "style_bible_en": "Pixar 3D style", "scenes_en": ["s1", "s2", "s3"]}}'
    )
    llm_h = fal_client.submit(
        "fal-ai/any-llm/vision",
        arguments={"model": "google/gemini-2.5-flash", "prompt": story_prompt, "image_url": photo_url}
    )
    llm_res = wait_fal_job(llm_h, 60, bot, chat_id, msg_id, state)
    raw_text = llm_res.get("output", "").replace("```json", "").replace("```", "").strip()
    data = json.loads(raw_text)
    narration_ru = data["narration_ru"]
    state["name_gen"] = data.get("name_genitive", name)
    state["step"] = "🎙 Записываем тёплый голос рассказчика на русском языке"
    state["pct"] = 25

    tts_h = fal_client.submit(
        "fal-ai/minimax/speech-02-turbo",
        arguments={
            "text": narration_ru,
            "voice_setting": {"voice_id": "Russian_BrightHeroine", "speed": 1.0, "vol": 1.0},
            "language_boost": "Russian"
        }
    )
    tts_res = wait_fal_job(tts_h, 40, bot, chat_id, msg_id, state)
    return {
        "name_gen": state["name_gen"],
        "narration_ru": narration_ru,
        "style_bible": data.get("style_bible_en", "high-end Pixar 3D animated movie, warm lighting, vibrant colors"),
        "scenes_en": data["scenes_en"][:num_scenes],
        "audio_url": tts_res["audio"]["url"]
    }
