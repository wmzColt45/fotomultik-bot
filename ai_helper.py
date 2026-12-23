import os
import json
import time
import asyncio
import threading
import requests
import fal_client
import edge_tts

def wait_fal_job(handler, timeout_sec=180):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        status = handler.status(with_logs=False)
        if isinstance(status, fal_client.Completed):
            return handler.get()
        time.sleep(3)
    raise TimeoutError(f"Сервер нейросети не ответил за {timeout_sec} сек. Попробуйте повторить через минуту.")

async def _make_voice(text, out_path):
    communicate = edge_tts.Communicate(text, "ru-RU-SvetlanaNeural", rate="-4%")
    await communicate.save(out_path)

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, outfit_prompt, menu_kb, duration_sec=15, aspect="16:9"):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    num_scenes = max(3, duration_sec // 5)
    target_words = int(duration_sec * 2.2)

    state = {"step": "🧠 Режиссёр ИИ изучает фото и пишет персональный сценарий", "pct": 10, "done": False}
    start_ts = time.time()

    status_msg = bot.send_message(
        chat_id,
        f"⏳ Заказ принят в работу! (10%)\n"
        f"{state['step']}...\n\n"
        f"📌 Пожалуйста, ничего не нажимайте — процесс уже запущен.\n"
        f"🕒 Обычное время готовности: 3–10 минут (при высокой нагрузке до 15 мин).\n"
        f"💡 Можете спокойно свернуть Telegram — готовый мультфильм придёт сюда сам!"
    )

    def progress_watcher():
        tips = [
            "📌 Ничего нажимать не нужно — нейросети уже трудятся над вашим мультфильмом.",
            "💡 Можно свернуть или закрыть Telegram — видео придёт сюда уведомлением.",
            "✨ Каждый кадр создаётся индивидуально под черты лица вашего героя.",
            "🎬 Студия рендерит плавную 3D-анимацию и сводит звуковую дорожку."
        ]
        tick = 0
        while not state["done"]:
            time.sleep(15)
            if state["done"]:
                break
            tick += 1
            elapsed = int(time.time() - start_ts)
            mins, secs = divmod(elapsed, 60)
            tip = tips[tick % len(tips)]
            try:
                bot.edit_message_text(
                    f"⏳ Создаём ваш мультфильм для {name}... ({state['pct']}%)\n"
                    f"📍 Текущий этап: {state['step']}\n"
                    f"⏱ Прошло времени: {mins} мин {secs:02d} сек (обычно 3–10 мин, до 15 мин)\n\n"
                    f"{tip}",
                    chat_id,
                    status_msg.message_id
                )
            except Exception:
                pass

    threading.Thread(target=progress_watcher, daemon=True).start()

    try:
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(downloaded_bytes, "image/jpeg")

        # 1. Анализ фото и сценарий с обращением по имени
        story_prompt = (
            f"Ты режиссёр анимационной студии Pixar/Disney. Изучи человека на фото: определи точный возраст "
            f"(маленький ребёнок, школьник, подросток или взрослый), пол, причёску и черты лица. "
            f"Имя героя: {name}. Тема мультфильма: {theme_title}. "
            f"Напиши добрый, увлекательный сценарий на русском языке (ровно {target_words} слов), "
            f"адаптированный строго под возраст и пол человека на фото! "
            f"Обязательно включи реплику сказочного друга с обращением к герою по имени (например: 'Спасибо тебе, {name}!' или 'Вперёд, {name}!'). "
            f"Также составь описание стиля (style_bible_en) и раскадровку из ровно {num_scenes} сцен на английском (scenes_en) "
            f"в мире: {scene_prompt}, где герой одет в: {outfit_prompt}. "
            f"Верни ответ СТРОГО в чистом JSON без markdown:\n"
            f'{{"narration_ru": "текст озвучки", "style_bible_en": "Pixar 3D movie style, warm lighting", "scenes_en": ["scene 1", "scene 2", "scene 3"]}}'
        )
        llm_h = fal_client.submit(
            "fal-ai/any-llm/vision",
            arguments={
                "model": "google/gemini-2.5-flash",
                "prompt": story_prompt,
                "image_url": photo_url
            }
        )
        llm_res = wait_fal_job(llm_h, timeout_sec=60)
        raw_text = llm_res.get("output", "").replace("```json", "").replace("```", "").strip()
        story_data = json.loads(raw_text)
        narration_ru = story_data["narration_ru"]
        style_bible = story_data.get("style_bible_en", "high-end Pixar 3D animated movie, warm volumetric lighting, vibrant colors")
        scenes_en = story_data["scenes_en"][:num_scenes]

        # 2. Мгновенная и бесплатная русская озвучка через Edge TTS (1.5 секунды, без очередей!)
        state["step"] = "🎙 Записываем тёплый голос рассказчика на русском языке"
        state["pct"] = 25
        voice_file = f"/tmp/voice_{chat_id}_{int(time.time())}.mp3"
        asyncio.run(_make_voice(narration_ru, voice_file))
        with open(voice_file, "rb") as vf:
            audio_url = fal_client.upload(vf.read(), "audio/mpeg")
        os.remove(voice_file)

        # 3. Рисуем эталонный 3D-образ и все сцены с сохранением лица
        state["step"] = f"🎨 Художники ИИ создают 3D-образ {name} (сцена 1 из {num_scenes})"
        state["pct"] = 40
        first_prompt = (
            f"Transform the exact person in this photo into a 3D Pixar Disney animated movie character. "
            f"Strictly preserve their exact face, age, gender, eye shape, nose, smile, hair color and hairstyle so they are 100% recognizable. "
            f"Dress them in: {outfit_prompt}. Scene 1 action: {scenes_en[0]}. Setting: {scene_prompt}. Style: {style_bible}"
        )
        ref_h = fal_client.submit(
            "fal-ai/nano-banana-2/edit",
            arguments={
                "prompt": first_prompt,
                "image_urls": [photo_url],
                "aspect_ratio": aspect
            }
        )
        ref_res = wait_fal_job(ref_h, timeout_sec=120)
        ref_3d_url = ref_res["images"][0]["url"]

        bot.send_photo(
            chat_id,
            ref_3d_url,
            caption=f"✨ Главный герой {name} в 3D-мире «{theme_title}»!\n\n📖 История: «{narration_ru}»"
        )

        frame_urls = [ref_3d_url]
        for idx in range(1, len(scenes_en)):
            state["step"] = f"🎨 Рисуем сцену {idx + 1} из {num_scenes} с сохранением внешности {name}"
            state["pct"] = 40 + idx * 10
            prev_url = frame_urls[-1]
            next_prompt = (
                f"Keep the exact same 3D animated character from the first reference image (identical face, age, hair, outfit: {outfit_prompt}) "
                f"and environment continuity from the second reference image. "
                f"Next scene action: {scenes_en[idx]}. Setting: {scene_prompt}. Style: {style_bible}"
            )
            f_h = fal_client.submit(
                "fal-ai/nano-banana-2/edit",
                arguments={
                    "prompt": next_prompt,
                    "image_urls": [ref_3d_url, prev_url],
                    "aspect_ratio": aspect
                }
            )
            f_res = wait_fal_job(f_h, timeout_sec=120)
            frame_urls.append(f_res["images"][0]["url"])

        # 4. Параллельное быстрое 3D-оживление сцен (Seedance 1.0 Lite)
        state["step"] = f"🎬 Оживляем все {len(frame_urls)} сцен в 3D-студии"
        state["pct"] = 75
        handlers = []
        for idx, f_url in enumerate(frame_urls):
            h = fal_client.submit(
                "fal-ai/bytedance/seedance/v1/lite/image-to-video",
                arguments={
                    "prompt": f"3D Pixar feature film animation, {scenes_en[idx]}, lively facial expressions, character smiling and moving naturally, smooth cinematic camera",
                    "image_url": f_url,
                    "duration": "5",
                    "aspect_ratio": aspect,
                    "resolution": "720p"
                }
            )
            handlers.append(h)

        clip_urls = [wait_fal_job(h, timeout_sec=240)["video"]["url"] for h in handlers]

        # 5. Финальный монтаж видео и русской озвучки
        state["step"] = "🎞 Склеиваем сцены и накладываем русскую озвучку"
        state["pct"] = 95
        video_keyframes = [
            {"url": c_url, "timestamp": i * 5000, "duration": 5000}
            for i, c_url in enumerate(clip_urls)
        ]
        total_ms = len(clip_urls) * 5000

        comp_h = fal_client.submit(
            "fal-ai/ffmpeg-api/compose",
            arguments={
                "tracks": [
                    {"id": "video_track", "type": "video", "keyframes": video_keyframes},
                    {"id": "voice_track", "type": "audio", "keyframes": [{"url": audio_url, "timestamp": 0, "duration": total_ms}]}
                ]
            }
        )
        compose_res = wait_fal_job(comp_h, timeout_sec=120)
        final_video_url = compose_res["video_url"]

        video_bytes = requests.get(final_video_url).content
        state["done"] = True
        bot.send_video(
            chat_id,
            video_bytes,
            caption=f"🎉 Ваш персональный 3D-мультфильм «{theme_title}» для героя {name} готов!",
            supports_streaming=True,
            reply_markup=menu_kb
        )
        try:
            bot.delete_message(chat_id, status_msg.message_id)
        except Exception:
            pass

    except Exception as e:
        state["done"] = True
        bot.send_message(
            chat_id,
            f"⚠️ Ошибка при сборке мультфильма:\n{str(e)}"
        )
