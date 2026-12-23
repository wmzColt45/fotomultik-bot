import os
import json
import requests
import fal_client

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, menu_kb):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    status_msg = bot.send_message(
        chat_id,
        f"🧠 Шаг 1/4: Анализируем фото {name} (возраст, пол, внешность) и пишем персональный сценарий..."
    )

    try:
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(downloaded_bytes, "image/jpeg")

        # 1. Анализ фото (ребёнок или взрослый, пол, внешность) + генерация сценария из 3 сцен
        story_prompt = (
            f"Посмотри на человека на фото. Определи его примерный возраст (маленький ребёнок, подросток или взрослый), "
            f"пол и ключевые черты внешности (цвет волос, причёска, одежда). "
            f"Имя героя: {name}. Тема мультфильма: {theme_title}. "
            f"Напиши добрый захватывающий мини-сценарий на русском языке для 15-секундного 3D-мультфильма (ровно 35–42 слова, "
            f"чтобы диктор прочитал за 14 секунд), адаптированный строго под возраст и пол человека на фото! "
            f"Также напиши 3 коротких промпта на английском для 3 сцен этого сюжета в мире: {scene_prompt}. "
            f"Верни ответ СТРОГО в формате JSON без markdown:\n"
            f'{{"narration_ru": "текст озвучки на русском", "scenes_en": ["scene 1 action", "scene 2 action", "scene 3 action"]}}'
        )
        llm_res = fal_client.subscribe(
            "fal-ai/any-llm/vision",
            arguments={
                "model": "google/gemini-2.5-flash",
                "prompt": story_prompt,
                "image_url": photo_url
            }
        )
        raw_text = llm_res.get("output", "").strip()
        raw_text = raw_text.replace("```json", "").replace("```", "").strip()
        story_data = json.loads(raw_text)
        narration_ru = story_data["narration_ru"]
        scenes_en = story_data["scenes_en"][:3]

        # 2. Создаём эталонный 3D-образ героя (100% сходство лица)
        bot.edit_message_text(
            f"🎨 Шаг 2/4: Создаём эталонный 3D-образ героя {name} и 3 кадра сюжета...",
            chat_id,
            status_msg.message_id
        )
        base_3d_prompt = (
            f"Turn the exact person in this photo into a 3D Pixar Disney animated movie character. "
            f"Strictly preserve their exact face, age, gender, eye shape, nose, smile, hair color and hairstyle. "
            f"Action: {scenes_en[0]}. Setting: {scene_prompt}. Cinematic lighting, vibrant 3D render, 9:16 vertical"
        )
        ref_res = fal_client.subscribe(
            "fal-ai/gpt-image-1/edit-image",
            arguments={
                "prompt": base_3d_prompt,
                "image_urls": [photo_url],
                "image_size": "1024x1536",
                "quality": "medium"
            }
        )
        ref_3d_url = ref_res["images"][0]["url"]

        bot.send_photo(
            chat_id,
            ref_3d_url,
            caption=f"✨ Главный герой {name} в 3D готов!\n\n📖 Сюжет: «{narration_ru}»"
        )

        # Генерируем кадры 2 и 3 по эталонному 3D-персонажу для полного постоянства внешности
        frame_urls = [ref_3d_url]
        for idx in range(1, 3):
            next_prompt = (
                f"Keep the exact same 3D animated character from the reference image (same face, hair, clothes, age). "
                f"New scene action: {scenes_en[idx]}. Setting: {scene_prompt}. Pixar 3D movie style, 9:16 vertical"
            )
            f_res = fal_client.subscribe(
                "fal-ai/gpt-image-1/edit-image",
                arguments={
                    "prompt": next_prompt,
                    "image_urls": [ref_3d_url],
                    "image_size": "1024x1536",
                    "quality": "medium"
                }
            )
            frame_urls.append(f_res["images"][0]["url"])

        # 3. Оживляем все 3 сцены в видео (по 5 секунд каждая = 15 секунд)
        bot.edit_message_text(
            f"🎬 Шаг 3/4: Оживляем все 3 сцены и записываем русский голос рассказчика...",
            chat_id,
            status_msg.message_id
        )
        clip_urls = []
        for idx, f_url in enumerate(frame_urls):
            v_res = fal_client.subscribe(
                "fal-ai/kling-video/v1.6/standard/image-to-video",
                arguments={
                    "prompt": f"3D Pixar animation, {scenes_en[idx]}, natural character movement, expressive emotion, smooth cinematic camera",
                    "image_url": f_url,
                    "duration": "5",
                    "aspect_ratio": "9:16"
                }
            )
            clip_urls.append(v_res["video"]["url"])

        # Озвучка сюжета на русском языке
        tts_res = fal_client.subscribe(
            "fal-ai/minimax/speech-02-hd",
            arguments={
                "text": narration_ru,
                "voice_setting": {
                    "voice_id": "Russian_Friendly_Storyteller",
                    "speed": 1.0,
                    "vol": 1.0
                },
                "language_boost": "Russian"
            }
        )
        audio_url = tts_res["audio"]["url"]

        # 4. Склеиваем 3 клипа + накладываем русский голос рассказчика
        bot.edit_message_text(
            f"🎞 Шаг 4/4: Монтируем финальный мультфильм со звуком...",
            chat_id,
            status_msg.message_id
        )
        compose_res = fal_client.subscribe(
            "fal-ai/ffmpeg-api/compose",
            arguments={
                "tracks": [
                    {
                        "id": "video_track",
                        "type": "video",
                        "keyframes": [
                            {"url": clip_urls[0], "timestamp": 0, "duration": 5000},
                            {"url": clip_urls[1], "timestamp": 5000, "duration": 5000},
                            {"url": clip_urls[2], "timestamp": 10000, "duration": 5000}
                        ]
                    },
                    {
                        "id": "voice_track",
                        "type": "audio",
                        "keyframes": [
                            {"url": audio_url, "timestamp": 0, "duration": 15000}
                        ]
                    }
                ]
            }
        )
        final_video_url = compose_res["video_url"]

        video_bytes = requests.get(final_video_url).content
        bot.send_video(
            chat_id,
            video_bytes,
            caption=f"🎉 Ваш персональный 3D-мультфильм «{theme_title}» для героя {name} готов!",
            supports_streaming=True,
            reply_markup=menu_kb
        )
        bot.delete_message(chat_id, status_msg.message_id)

    except Exception as e:
        bot.send_message(
            chat_id,
            f"⚠️ Ошибка при сборке мультфильма:\n{str(e)}"
        )

