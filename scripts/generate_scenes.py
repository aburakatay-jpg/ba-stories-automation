#!/usr/bin/env python3
import sys
import json
import os
import random
import subprocess
import urllib.parse
import requests
import base64
import time


def is_valid_image_response(resp):
    content_type = resp.headers.get("Content-Type", "").lower()
    if len(resp.content) <= 5000:
        return False
    if content_type and not content_type.startswith("image/"):
        return False
    return True


def generate_with_pexels(page=1):
    pexels_key = os.environ.get("PEXELS_API_KEY")
    if not pexels_key:
        return None

    queries = [
        "dark forest night fog",
        "abandoned house creepy night",
        "spooky dark corridor shadows",
        "misty mountain night horror",
    ]
    query = queries[(page - 1) % len(queries)]
    encoded_query = urllib.parse.quote(query)
    url = f"https://api.pexels.com/v1/search?query={encoded_query}&orientation=landscape&per_page=10&page={((page - 1) // len(queries)) + 1}"
    try:
        resp = requests.get(url, headers={"Authorization": pexels_key}, timeout=20)
        if resp.ok:
            photos = resp.json().get("photos", [])
            if photos:
                img_url = photos[(page - 1) % len(photos)]["src"]["landscape"]
                img_resp = requests.get(img_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
                if img_resp.ok and is_valid_image_response(img_resp):
                    return img_resp.content
    except Exception as e:
        print(f"⚠️ Pexels yedek görsel hatası: {e}")
    return None


def create_fallback_image(img_path):
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x0a0a0f:s=1920x1080:d=1",
        "-frames:v", "1",
        img_path,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception as e:
        print(f"⚠️ FFmpeg fallback hatası: {e}")
    return False


def generate_image_ai(prompt, api_key, scene_index=1):
    # Yatay (16:9) video için özel sinematik korku promptu
    enhanced_prompt = (
        f"{prompt}. Dark spooky atmosphere, cinematic horror movie lighting, "
        f"highly detailed, photorealistic, no text, empty background, 16:9 aspect ratio, wide landscape shot."
    )

    if api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-001:predict?key={api_key}"
            payload = {
                "instances": [{"prompt": enhanced_prompt}],
                "parameters": {
                    "sampleCount": 1,
                    "aspectRatio": "16:9",
                    "outputOptions": {"mimeType": "image/jpeg"}
                }
            }
            resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=60)
            if resp.ok:
                b64 = resp.json()["predictions"][0]["bytesBase64Encoded"]
                return base64.b64decode(b64)
            else:
                print(f"⚠️ Imagen API hatası: {resp.status_code} - {resp.text[:200]}")
        except Exception as e:
            print(f"⚠️ Imagen İletişim Hatası: {e}")

    # 1. Yedek Sistem: Pollinations AI (Yatay Format 1920x1080)
    print("🔄 Yedek AI'a (Pollinations) geçiliyor...")
    safe_prompt = urllib.parse.quote(enhanced_prompt[:300])
    seed_value = random.randint(1, 9999999)
    fallback_url = f"https://image.pollinations.ai/prompt/{safe_prompt}?width=1920&height=1080&nologo=true&seed={seed_value}"

    try:
        resp = requests.get(
            fallback_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            timeout=45,
        )
        if resp.ok and is_valid_image_response(resp):
            return resp.content
        print(f"⚠️ Pollinations geçersiz yanıt: {resp.status_code}")
    except Exception as e:
        print(f"⚠️ Pollinations İletişim Hatası: {e}")

    # 2. Yedek Sistem: Pexels
    pexels_bytes = generate_with_pexels(page=scene_index)
    if pexels_bytes:
        print("✅ Pexels yedek görseli kullanılıyor.")
        return pexels_bytes

    return None


def main():
    if len(sys.argv) < 4:
        print("Kullanım: generate_scenes.py <tema_json> <senaryo_txt> <cikti_klasoru>")
        sys.exit(1)

    tema_json = sys.argv[1]
    senaryo_txt = sys.argv[2]
    output_dir = sys.argv[3]
    os.makedirs(output_dir, exist_ok=True)

    gemini_api_key = os.environ.get("GEMINI_API_KEY", "")

    with open(tema_json, "r", encoding="utf-8") as f:
        tema = json.load(f)

    tema_konusu = tema.get("tema", "korku")
    tema_mekani = tema.get("mekan", "karanlık mekan")

    with open(senaryo_txt, "r", encoding="utf-8") as f:
        script = f.read()

    # Senaryoyu kelimelere böl ve 18 eşit sahneye ayır (11 dakikalık video için ideal görsel değişimi)
    words = script.split()
    toplam_sahne = 18
    chunk_size = max(1, len(words) // toplam_sahne)

    kamera_acilari = [
        "Wide tracking shot", "Extreme wide establishing shot",
        "Low angle ominous perspective", "Cinematic drone shot",
        "Eye-level mysterious view", "Over the shoulder eerie shot"
    ]

    for i in range(toplam_sahne):
        chunk_words = " ".join(words[i * chunk_size:(i + 1) * chunk_size][:5])
        sahne_promptu = f"Concept: {tema_konusu} at {tema_mekani}. Element: {chunk_words}. {random.choice(kamera_acilari)}"

        print(f"Sahne {i+1}/{toplam_sahne} üretiliyor...")
        img_path = os.path.join(output_dir, f"scene_{i+1:03d}.jpg")
        image_bytes = generate_image_ai(sahne_promptu, gemini_api_key, scene_index=i + 1)

        if image_bytes:
            with open(img_path, "wb") as f:
                f.write(image_bytes)
            print(f"✅ Kaydedildi: {img_path}")
        else:
            print(f"⚠️ Sahne {i+1} için yerel FFmpeg fallback görseli üretiliyor...")
            create_fallback_image(img_path)

        # API limitine takılmamak için 5 saniye bekle
        time.sleep(5)


if __name__ == "__main__":
    main()
