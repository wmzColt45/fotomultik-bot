import os
import json
import time
import asyncio
import fal_client
import edge_tts

def wait_fal_job(handler, timeout_sec=180):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        status = handler.status(with_logs=False)
        if isinstance(status, fal_client.Completed):
            return handler.get()
        time.sleep(3)
    raise TimeoutError(f"Сервер нейросети не ответил за {timeout_sec} сек. Попробуйте через минуту.")

async def _make_voice(text, out_path):
    communicate = edge_tts.Communicate(text, "ru-RU-SvetlanaNeural", rate="-4%")
    await communicate.save(out_path)

def build_story_and_voice(photo_url, name, theme_title, scene_prompt, outfit_prompt, num_scenes, target_words, chat_id):
    story_prompt = (
        f"Ты режиссёр студии Pixar/Disney. Изучи человека на фото: определи точный возраст "
        f"(малыш, школьник, подросток или взрослый), пол, причёску и черты лица. "
        f"Имя героя: {name}. Тема мультфильма: {theme_title}. "
        f"1) Просклоняй имя '{name}' в родительный падеж (для кого?: Михаил -> Михаила, Анна -> Анны) в поле name_genitive. "
        f"2) Напиши добрый сценарий на русском языке (ровно {target_words} слов), адаптированный под возраст и пол человека на фото, "
        f"обязательно с репликой сказочного друга и обращением по имени (например: 'Спасибо тебе, {name}!'). "
        f"3) Составь описание стиля (style_bible_en) и раскадровку из ровно {num_scenes} сцен на английском (scenes_en) "
        f"в мире: {scene_prompt}, где герой одет в: {outfit_prompt}. "
        f"Верни СТРОГО чистый JSON без markdown:\n"
        f'{{"name_genitive": "Михаила", "narration_ru": "текст", "style_bible_en": "Pixar 3D style", "scenes_en": ["s1", "s2", "s3"]}}'
    )
    llm_h = fal_client.submit(
        "fal-ai/any-llm/vision",
        arguments={"model": "google/gemini-2.5-flash", "prompt": story_prompt, "image_url": photo_url}
    )
    llm_res = wait_fal_job(llm_h, timeout_sec=60)
    raw_text = llm_res.get("output", "").replace("```json", "").replace("```", "").strip()
    data = json.loads(raw_text)

    narration_ru = data["narration_ru"]
    voice_file = f"/tmp/voice_{chat_id}_{int(time.time())}.mp3"
    asyncio.run(_make_voice(narration_ru, voice_file))
    with open(voice_file, "rb") as vf:
        audio_url = fal_client.upload(vf.read(), "audio/mpeg")
    os.remove(voice_file)

    return {
        "name_gen": data.get("name_genitive", name),
        "narration_ru": narration_ru,
        "style_bible": data.get("style_bible_en", "high-end Pixar 3D animated movie, warm lighting, vibrant colors"),
        "scenes_en": data["scenes_en"][:num_scenes],
        "audio_url": audio_url
    }
