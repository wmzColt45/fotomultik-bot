import os
import json
import requests
import fal_client

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, menu_kb, duration_sec=15):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    # Количество 5-секундных сцен под длительность (для теста 15 сек = 3 сцены, для 60 сек = 12, для 90 сек = 18)
    num_scenes = max(3, duration_sec // 5)
    target_words = int(duration_sec * 2.4)

    status_msg = bot.send_message(
        chat_id,
        f"🧠 Этап 1/4: Режиссёр ИИ изучает фото {name} и пишет персональный сценарий ({duration_sec} сек)..."
    )

    try:
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(downloaded_bytes, "image/jpeg")

        # 1. Глубокий анализ фото (возраст, пол, черты лица, одежда) + сценарий + раскадровка
        story_prompt = (
            f"Ты профессиональный режиссёр и сценарист мультфильмов Pixar/Disney. "
            f"Внимательно изучи человека на фото: определи точный возраст (малыш, школьник, подросток или взрослый), "
            f"пол, причёску, цвет волос и особенности внешности. Имя главного героя: {name}. Тема: {theme_title}. "
            f"Напиши трогательный, захватывающий сценарий на русском языке с завязкой, волшебным событием и добрым финалом, "
            f"адаптированный строго под возраст и пол человека на фото! "
            f"Длина текста озвучки: ровно {target_words} слов (чтобы диктор прочитал ровно за {duration_sec} секунд). "
            f"Также создай единое описание визуального стиля мира (style_bible_en) и раскадровку из ровно {num_scenes} сцен "
            f"на английском языке (scenes_en), где в каждой сцене главный герой активно действует в локации: {scene_prompt}. "
            f"Верни ответ СТРОГО в чистом JSON без markdown:\n"
            f'{{"narration_ru": "текст озвучки", "style_bible_en": "lighting, colors, Pixar 3D style", "scenes_en": ["scene 1", "scene 2", ...]}}'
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
        style_bible = story_data.get("style_bible_en", "warm cinematic Pixar 3D lighting, vibrant colors, 8k")
        scenes_en = story_data["scenes_en"][:num_scenes]

        # 2. Создаём эталонный 3D-образ героя с максимальным сходством лица (1-й кадр)
        bot.edit_message_text(
            f"🎨 Этап 2/4: Создаём эталонный 3D-образ {name} и рисуем {num_scenes} сцен с сохранением лица...",
            chat_id,
            status_msg.message_id
        )
        first_prompt = (
            f"Transform the exact person from this photo into a high-end 3D Pixar Disney movie character. "
            f"Strictly keep their exact facial structure, age, gender, eye shape, nose, smile, hair color and hairstyle. "
            f"Scene 1 action: {scenes_en[0]}. Environment: {scene_prompt}. Style: {style_bible}. Vertical 9:16 framing"
        )
        ref_res = fal_client.subscribe(
            "fal-ai/gpt-image-1/edit-image",
            arguments={
                "prompt": first_prompt,
                "image_urls": [photo_url],
                "image_size": "1024x1536",
                "quality": "high"
            }
        )
        ref_3d_url = ref_res["images"][0]["url"]

        bot.send_photo(
            chat_id,
            ref_3d_url,
            caption=f"✨ Главный герой {name} в 3D готов!\n\n📖 История: «{narration_ru}»"
        )

        # Все остальные сцены рисуем с опорой сразу на эталонного 3D-героя и предыдущий кадр (непрерывность сюжета)
        frame_urls = [ref_3d_url]
        for idx in range(1, len(scenes_en)):
            prev_url = frame_urls[-1]
            scene_img_prompt = (
                f"Maintain the exact same 3D animated character from the first reference image (identical face, age, hair, outfit) "
                f"and visual continuity with the second reference image. "
                f"Next scene action: {scenes_en[idx]}. Environment: {scene_prompt}. Style: {style_bible}. Vertical 9:16"
            )
            f_res = fal_client.subscribe(
                "fal-ai/gpt-image-1/edit-image",
                arguments={
                    "prompt": scene_img_prompt,
                    "image_urls": [ref_3d_url, prev_url],
                    "image_size": "1024x1536",
                    "quality": "medium"
                }
            )
            frame_urls.append(f_res["images"][0]["url"])

        # 3. Оживляем каждую сцену в Kling + генерируем профессиональную русскую озвучку
        bot.edit_message_text(
            f"🎬 Этап 3/4: Оживляем все {len(frame_urls)} сцен в 3D-анимацию и записываем голос рассказчика...",
            chat_id,
            status_msg.message_id
        )
        clip_urls = []
        for idx, f_url in enumerate(frame_urls):
            v_res = fal_client.subscribe(
                "fal-ai/kling-video/v1.6/standard/image-to-video",
                arguments={
                    "prompt": f"3D Pixar feature film animation, {scenes_en[idx]}, expressive facial acting, fluid natural motion, dynamic cinematic camera movement",
                    "image_url": f_url,
                    "duration": "5",
                    "aspect_ratio": "9:16"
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

        # 4. Финальный автомонтаж всех сцен и звуковой дорожки
        bot.edit_message_text(
            f"🎞 Этап 4/4: Монтируем готовый мультфильм со звуком...",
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
