import os
import fal_client

def generate_cartoon_video(bot, chat_id, photo_id, name, theme_title, scene_prompt, menu_kb):
    if not os.getenv("FAL_KEY"):
        bot.send_message(chat_id, "❌ Ошибка: сервер не видит FAL_KEY. Проверьте файл .env на Bothost.")
        return

    status_msg = bot.send_message(
        chat_id,
        f"🎨 Шаг 1/2: Превращаем {name} в 3D-персонажа мультфильма Pixar...\nОбычно занимает 10–15 секунд."
    )

    try:
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        photo_url = fal_client.upload(downloaded_bytes, "image/jpeg")

        img_prompt = (
            f"3D Pixar Disney animated movie still, cute stylized 3D cartoon character portrait of this person, "
            f"expressive big eyes, warm joyful smile, set in {scene_prompt}, cinematic volumetric lighting, "
            f"masterpiece 3D render, vibrant colors, 8k"
        )
        img_result = fal_client.subscribe(
            "fal-ai/flux-pulid",
            arguments={
                "prompt": img_prompt,
                "reference_image_url": photo_url,
                "id_weight": 0.9,
                "image_size": "portrait_4_3"
            }
        )
        cartoon_url = img_result["images"][0]["url"]

        bot.send_photo(
            chat_id,
            cartoon_url,
            caption=f"✨ 3D-образ героя {name} готов! Начинаем анимацию сцены..."
        )

        bot.edit_message_text(
            f"🎬 Шаг 2/2: Оживляем 3D-сцену «{theme_title}»...\nНейросеть рендерит плавную анимацию (30–60 сек).",
            chat_id,
            status_msg.message_id
        )

        vid_prompt = (
            f"3D Pixar animation, the cute 3D character smiles warmly, looks around in wonder and waves happily, "
            f"gentle camera movement, magical floating sparkles, {scene_prompt}, smooth high quality animation"
        )
        vid_result = fal_client.subscribe(
            "fal-ai/minimax/video-01/image-to-video",
            arguments={
                "prompt": vid_prompt,
                "image_url": cartoon_url
            }
        )
        video_url = vid_result["video"]["url"]

        bot.send_video(
            chat_id,
            video_url,
            caption=f"🎉 Ваш 3D-мультфильм «{theme_title}» для героя {name} готов!",
            reply_markup=menu_kb
        )
        bot.delete_message(chat_id, status_msg.message_id)

    except Exception as e:
        bot.send_message(
            chat_id,
            f"⚠️ Не удалось завершить генерацию:\n{str(e)}\n\n"
            f"Если в ошибке указано 'Exhausted balance', пополните баланс в разделе Billing на Fal.ai."
        )
