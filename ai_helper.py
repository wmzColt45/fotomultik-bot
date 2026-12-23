import os
import json
import requests
import fal_client

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, outfit_prompt, menu_kb, duration_sec=15, aspect="16:9"):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    num_scenes = max(3, duration_sec // 5)
    target_words = int(duration_sec * 2.3)
    img_size = "1536x1024" if aspect == "16:9" else "1024x1536"

    status_msg = bot.send_message(
        chat_id,
        f"🧠 Этап 1/4: Режиссёр ИИ изучает фото {name} и пишет персональный сценарий ({aspect}, {duration_sec} сек)..."
    )

    try:
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(downloaded_bytes, "image/jpeg")

        # 1. Анализ фото (ребёнок/взрослый, пол, черты лица) + сценарий с обращением по имени
        story_prompt = (
            f"Ты режиссёр анимационной студии Pixar/Disney. Изучи человека на фото: определи точный возраст "
            f"(маленький ребёнок, школьник, подросток или взрослый), пол, причёску и черты лица. "
            f"Имя героя: {name}. Тема мультфильма: {theme_title}. "
            f"Напиши добрый, увлекательный сценарий на русском языке (ровно {target_words} слов), "
            f"адаптированный строго под возраст и пол человека на фото! "
            f"Обязательно включи реплику сказочного друга/спутника с обращением к герою по имени (например: 'Спасибо тебе, {name}!' или 'Вперёд, {name}!'). "
            f"Также составь описание стиля (style_bible_en) и раскадровку из ровно {num_scenes} сцен на английском (scenes_en) "
            f"в мире: {scene_prompt}, где герой одет в: {outfit_prompt}. "
            f"Верни ответ СТРОГО в чистом JSON без markdown:\n"
            f'{{"narration_ru": "текст озвучки", "style_bible_en": "Pixar 3D movie style, warm lighting", "scenes_en": ["scene 1", "scene 2", "scene 3"]}}'
        )
        llm_res = fal_client.subscribe(
            "fal-ai/any-llm/vision",
            arguments={
                "model": "google/gemini-2.5-flash",
                "prompt": story_prompt,
                "image_url": photo_url
            }
        )
        raw_text = llm_res.get("output", "").replace("```json", "").replace("```", "").strip()
        story_data = json.loads(raw_text)
        narration_ru = story_data["narration_ru"]
        style_bible = story_data.get("style_bible_en", "high-end Pixar 3D animated movie, warm volumetric lighting, vibrant colors")
        scenes_en = story_data["scenes_en"][:num_scenes]

        # 2. Создаём эталонный 3D-кадр с точным сохранением лица и тематическим костюмом
        bot.edit_message_text(
            f"🎨 Этап 2/4: Создаём 3D-образ {name} и рисуем {num_scenes} сцен с сохранением лица...",
            chat_id,
            status_msg.message_id
        )
        first_prompt = (
            f"Transform the exact person in this photo into a 3D Pixar Disney animated movie character. "
            f"Strictly preserve their exact face, age, gender, eye shape, nose, smile, hair color and hairstyle so they are 100% recognizable. "
            f"Dress them in: {outfit_prompt}. Scene 1 action: {scenes_en[0]}. Setting: {scene_prompt}. Style: {style_bible}"
        )
        ref_res = fal_client.subscribe(
            "fal-ai/gpt-image-1/edit-image",
            arguments={
                "prompt": first_prompt,
                "image_urls": [photo_url],
                "image_size": img_size,
                "quality": "high"
            }
        )
        ref_3d_url = ref_res["images"][0]["url"]

        bot.send_photo(
            chat_id,
            ref_3d_url,
            caption=f"✨ Главный герой {name} в 3D-мире «{theme_title}»!\n\n📖 Сценарий: «{narration_ru}»"
        )

        # Кадры 2..N с опорой на эталонного героя и предыдущую сцену
        frame_urls = [ref_3d_url]
        for idx in range(1, len(scenes_en)):
            prev_url = frame_urls[-1]
            next_prompt = (
                f"Keep the exact same 3D animated character from the first reference image (identical face, age, hair, outfit: {outfit_prompt}) "
                f"and environment continuity from the second reference image. "
                f"Next scene action: {scenes_en[idx]}. Setting: {scene_prompt}. Style: {style_bible}"
            )
            f_res = fal_client.subscribe(
                "fal-ai/gpt-image-1/edit-image",
                arguments={
                    "prompt": next_prompt,
                    "image_urls": [ref_3d_url, prev_url],
                    "image_size": img_size,
                    "quality": "medium"
                }
            )
            frame_urls.append(f_res["images"][0]["url"])

        # 3. Оживление сцен в Kling + русская озвучка
        bot.edit_message_text(
            f"🎬 Этап 3/4: Оживляем {len(frame_urls)} сцен в 3D-анимацию и записываем голос рассказчика...",
            chat_id,
            status_msg.message_id
        )
        clip_urls = []
        for idx, f_url in enumerate(frame_urls):
            v_res = fal_client.subscribe(
                "fal-ai/kling-video/v1.6/standard/image-to-video",
                arguments={
                    "prompt": f"3D Pixar feature film animation, {scenes_en[idx]}, lively facial expressions, character talking and smiling, smooth cinematic camera",
                    "image_url": f_url,
                    "duration": "5",
                    "aspect_ratio": aspect
                }
            )
            clip_urls.append(v_res["video"]["url"])

        tts_res = fal_client.subscribe(
            "fal-ai/minimax/speech-02-hd",
            arguments={
                "text": narration_ru,
                "voice_setting": {
                    "voice_id": "Russian_Friendly_Storyteller",
                    "speed": 0.98,
                    "vol": 1.0
                },
                "language_boost": "Russian"
            }
        )
        audio_url = tts_res["audio"]["url"]

        # 4. Финальный монтаж
        bot.edit_message_text(
            f"🎞 Этап 4/4: Монтируем финальный мультфильм со звуком...",
            chat_id,
            status_msg.message_id
        )
        video_keyframes = [
            {"url": c_url, "timestamp": i * 5000, "duration": 5000}
            for i, c_url in enumerate(clip_urls)
        ]
        total_ms = len(clip_urls) * 5000

        compose_res = fal_client.subscribe(
            "fal-ai/ffmpeg-api/compose",
            arguments={
                "tracks": [
                    {"id": "video_track", "type": "video", "keyframes": video_keyframes},
                    {"id": "voice_track", "type": "audio", "keyframes": [{"url": audio_url, "timestamp": 0, "duration": total_ms}]}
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
