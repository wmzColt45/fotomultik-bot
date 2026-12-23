import os
import time
import threading
import fal_client
from story_service import wait_fal_job, build_story_and_voice

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, outfit_prompt, menu_kb, duration_sec=15, aspect="16:9"):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    num_scenes = max(3, duration_sec // 5)
    target_words = int(duration_sec * 2.2)
    state = {"step": "🧠 Режиссёр ИИ изучает фото и пишет сценарий", "pct": 10, "name_gen": name, "done": False}
    start_ts = time.time()

    status_msg = bot.send_message(
        chat_id,
        f"⏳ Заказ принят в работу! (10%)\n{state['step']}...\n\n"
        f"📌 Ничего нажимать не нужно — процесс запущен.\n"
        f"🕒 Обычное время готовности: 3–10 минут (до 15 мин при высокой нагрузке).\n"
        f"💡 Можете свернуть Telegram — готовый мультфильм придёт сюда сам!"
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
            mins, secs = divmod(int(time.time() - start_ts), 60)
            try:
                bot.edit_message_text(
                    f"⏳ Создаём мультфильм для {state['name_gen']}... ({state['pct']}%)\n"
                    f"📍 Этап: {state['step']}\n"
                    f"⏱ Прошло: {mins} мин {secs:02d} сек (обычно 3–10 мин, до 15 мин)\n\n"
                    f"{tips[tick % len(tips)]}",
                    chat_id, status_msg.message_id
                )
            except Exception:
                pass

    threading.Thread(target=progress_watcher, daemon=True).start()

    try:
        print(f"[1/5] Загружаем фото для {name}...", flush=True)
        file_info = bot.get_file(photo_id)
        photo_url = fal_client.upload(bot.download_file(file_info.file_path), "image/jpeg")

        print("[2/5] Сценарий и озвучка...", flush=True)
        story = build_story_and_voice(photo_url, name, theme_title, scene_prompt, outfit_prompt, num_scenes, target_words, chat_id)
        name_gen = story["name_gen"]
        state["name_gen"] = name_gen
        narration_ru = story["narration_ru"]
        style_bible = story["style_bible"]
        scenes_en = story["scenes_en"]
        audio_url = story["audio_url"]

        state["step"] = f"🎨 Создаём 3D-образ {name_gen} (кадр 1 из {num_scenes})"
        state["pct"] = 30
        print("[3/5] Рисуем 3D-образ героя...", flush=True)
        first_prompt = (
            f"Transform the exact person in this photo into a 3D Pixar Disney animated movie character. "
            f"Strictly preserve their exact face, age, gender, eye shape, nose, smile, hair color and hairstyle so they are 100% recognizable. "
            f"Dress them in: {outfit_prompt}. Scene 1 action: {scenes_en[0]}. Setting: {scene_prompt}. Style: {style_bible}"
        )
        ref_res = wait_fal_job(fal_client.submit("fal-ai/nano-banana-2/edit", arguments={"prompt": first_prompt, "image_urls": [photo_url], "aspect_ratio": aspect}), 120)
        ref_3d_url = ref_res["images"][0]["url"]

        bot.send_photo(chat_id, ref_3d_url, caption=f"✨ Главный герой {name} в 3D-мире «{theme_title}»!\n\n📖 История: «{narration_ru}»")

        frame_urls = [ref_3d_url]
        for idx in range(1, len(scenes_en)):
            state["step"] = f"🎨 Рисуем сцену {idx + 1} из {num_scenes} с сохранением лица {name_gen}"
            state["pct"] = 35 + idx * 10
            print(f"[3/5] Рисуем кадр {idx + 1}...", flush=True)
            next_prompt = (
                f"Keep the exact same 3D animated character from the first reference image (identical face, age, hair, outfit: {outfit_prompt}) "
                f"and continuity from the second reference image. Action: {scenes_en[idx]}. Setting: {scene_prompt}. Style: {style_bible}"
            )
            f_res = wait_fal_job(fal_client.submit("fal-ai/nano-banana-2/edit", arguments={"prompt": next_prompt, "image_urls": [ref_3d_url, frame_urls[-1]], "aspect_ratio": aspect}), 120)
            frame_urls.append(f_res["images"][0]["url"])

        clip_urls = []
        for idx, f_url in enumerate(frame_urls):
            state["step"] = f"🎬 Оживляем сцену {idx + 1} из {len(frame_urls)} в 3D-студии"
            state["pct"] = 60 + idx * 10
            print(f"[4/5] Оживляем сцену {idx + 1}...", flush=True)
            v_h = fal_client.submit("fal-ai/bytedance/seedance/v1/lite/image-to-video", arguments={
                "prompt": f"3D Pixar animation, {scenes_en[idx]}, lively facial expressions, character smiling and moving naturally, smooth camera",
                "image_url": f_url, "duration": "5", "aspect_ratio": aspect, "resolution": "480p"
            })
            clip_urls.append(wait_fal_job(v_h, 240)["video"]["url"])

        state["step"] = "🎞 Склеиваем сцены и накладываем озвучку"
        state["pct"] = 95
        print("[5/5] Финальный монтаж FFmpeg...", flush=True)
        keyframes = [{"url": u, "timestamp": i * 5000, "duration": 5000} for i, u in enumerate(clip_urls)]
        compose_res = wait_fal_job(fal_client.submit("fal-ai/ffmpeg-api/compose", arguments={
            "tracks": [
                {"id": "video_track", "type": "video", "keyframes": keyframes},
                {"id": "voice_track", "type": "audio", "keyframes": [{"url": audio_url, "timestamp": 0, "duration": len(clip_urls) * 5000}]}
            ]
        }), 120)

        final_video_url = compose_res["video_url"]
        state["done"] = True
        bot.send_video(
            chat_id,
            final_video_url,
            caption=f"🎉 Ваш персональный 3D-мультфильм «{theme_title}» для {name_gen} готов!",
            supports_streaming=True,
            reply_markup=menu_kb
        )
        try:
            bot.delete_message(chat_id, status_msg.message_id)
        except Exception:
            pass

    except Exception as e:
        state["done"] = True
        print(f"ОШИБКА ГЕНЕРАЦИИ: {e}", flush=True)
        bot.send_message(chat_id, f"⚠️ Ошибка при сборке мультфильма:\n{str(e)}")
