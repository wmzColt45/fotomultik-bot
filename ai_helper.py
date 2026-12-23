import os
import gc
import time
import fal_client
from story_service import wait_fal_job, build_story_and_voice

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, outfit_prompt, menu_kb, duration_sec=15, aspect="16:9"):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY.")
        return

    num_scenes = max(3, duration_sec // 5)
    target_words = int(duration_sec * 1.8)
    state = {"step": "🧠 Режиссёр ИИ изучает фото и пишет сценарий", "pct": 10, "name_gen": name, "start_ts": time.time()}

    status_msg = bot.send_message(
        chat_id,
        f"⏳ Заказ принят в работу! (10%)\n{state['step']}...\n\n"
        f"📌 Ничего нажимать не нужно — процесс запущен.\n"
        f"🕒 Обычное время готовности: 3–10 минут (до 15 мин при высокой нагрузке).\n"
        f"💡 Можете свернуть Telegram — готовый мультфильм придёт сюда сам!"
    )
    msg_id = status_msg.message_id

    try:
        file_info = bot.get_file(photo_id)
        photo_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(photo_bytes, "image/jpeg")
        del photo_bytes
        gc.collect()

        story = build_story_and_voice(photo_url, name, theme_title, scene_prompt, outfit_prompt, num_scenes, target_words, bot, chat_id, msg_id, state)
        name_gen = story["name_gen"]
        narration_ru = story["narration_ru"]
        style_bible = story["style_bible"]
        scenes_en = story["scenes_en"]
        audio_url = story["audio_url"]
        del story
        gc.collect()

        state["step"] = f"🎨 Создаём 3D-образ {name_gen} (кадр 1 из {num_scenes})"
        state["pct"] = 35
        first_prompt = (
            f"Create a high-end 3D Pixar Disney animated movie frame featuring the EXACT real person from image 1. "
            f"100% realistic facial likeness in 3D: strictly preserve their exact real eye shape, eyebrows, nose bridge, lip shape, jawline, skin tone, exact age, hair texture and hairstyle so any family member immediately recognizes them. "
            f"Dress them in: {outfit_prompt}. Scene 1 action: {scenes_en[0]}. Setting: {scene_prompt}. Style: {style_bible}"
        )
        ref_res = wait_fal_job(fal_client.submit("fal-ai/nano-banana-2/edit", arguments={"prompt": first_prompt, "image_urls": [photo_url], "aspect_ratio": aspect}), 120, bot, chat_id, msg_id, state)
        ref_3d_url = ref_res["images"][0]["url"]
        del ref_res
        gc.collect()

        bot.send_photo(chat_id, ref_3d_url, caption=f"✨ Главный герой {name} в 3D-мире «{theme_title}»!\n\n📖 История: «{narration_ru}»")

        frame_urls = [ref_3d_url]
        for idx in range(1, len(scenes_en)):
            state["step"] = f"🎨 Рисуем сцену {idx + 1} из {num_scenes} с сохранением лица {name_gen}"
            state["pct"] = 35 + int((idx / num_scenes) * 25)
            next_prompt = (
                f"Keep the EXACT real person's facial features, eyes, nose, age and hair from image 1, "
                f"the exact 3D character outfit ({outfit_prompt}) and companion from image 2, "
                f"and visual continuity from image 3. "
                f"Next scene action: {scenes_en[idx]}. Setting: {scene_prompt}. Style: {style_bible}"
            )
            f_res = wait_fal_job(fal_client.submit("fal-ai/nano-banana-2/edit", arguments={"prompt": next_prompt, "image_urls": [photo_url, ref_3d_url, frame_urls[-1]], "aspect_ratio": aspect}), 120, bot, chat_id, msg_id, state)
            frame_urls.append(f_res["images"][0]["url"])
            del f_res
            gc.collect()

        clip_urls = []
        for idx, f_url in enumerate(frame_urls):
            state["step"] = f"🎬 Оживляем сцену {idx + 1} из {len(frame_urls)} в 3D-студии"
            state["pct"] = 60 + int(((idx + 1) / num_scenes) * 33)
            v_h = fal_client.submit("fal-ai/bytedance/seedance/v1/lite/image-to-video", arguments={
                "prompt": f"3D Pixar feature film animation, {scenes_en[idx]}, preserve exact facial structure and likeness without distortion, natural warm smile, smooth cinematic camera",
                "image_url": f_url, "duration": "5", "aspect_ratio": aspect, "resolution": "480p"
            })
            v_res = wait_fal_job(v_h, 240, bot, chat_id, msg_id, state)
            clip_urls.append(v_res["video"]["url"])
            del v_res
            gc.collect()

        state["step"] = "🎞 Склеиваем сцены и накладываем озвучку"
        state["pct"] = 95
        keyframes = [{"url": u, "timestamp": i * 5000, "duration": 5000} for i, u in enumerate(clip_urls)]
        compose_res = wait_fal_job(fal_client.submit("fal-ai/ffmpeg-api/compose", arguments={
            "tracks": [
                {"id": "video_track", "type": "video", "keyframes": keyframes},
                {"id": "voice_track", "type": "audio", "keyframes": [{"url": audio_url, "timestamp": 0, "duration": len(clip_urls) * 5000}]}
            ]
        }), 120, bot, chat_id, msg_id, state)

        final_url = compose_res["video_url"]
        del compose_res
        gc.collect()

        bot.send_video(
            chat_id,
            final_url,
            caption=f"🎉 Ваш персональный 3D-мультфильм «{theme_title}» для {name_gen} готов!",
            supports_streaming=True,
            reply_markup=menu_kb
        )
        try:
            bot.delete_message(chat_id, msg_id)
        except Exception:
            pass

    except Exception as e:
        bot.send_message(chat_id, f"⚠️ Ошибка при сборке мультфильма:\n{str(e)}")
