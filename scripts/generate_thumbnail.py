#!/usr/bin/env python3
import sys
import json
import os
import subprocess
import urllib.parse
import time
import requests


def is_valid_image_response(response):
    content_type = response.headers.get("Content-Type", "").lower()
    if len(response.content) <= 5000:
        return False
    if content_type and not content_type.startswith("image/"):
        return False
    return True


def generate_with_pollinations(prompt, output_path):
    safe_prompt = urllib.parse.quote(prompt[:400])
    seed = int(time.time())
    url = f"https://image.pollinations.ai/prompt/{safe_prompt}?width=1920&height=1080&nologo=true&seed={seed}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    for attempt in range(2):
        try:
            response = requests.get(url, headers=headers, timeout=35)
            response.raise_for_status()
            if is_valid_image_response(response):
                with open(output_path, "wb") as f:
                    f.write(response.content)
                print("✅ Kapak fotoğrafı Pollinations AI ile üretildi!")
                return True
            print(f"⚠️ Pollinations geçersiz görsel döndürdü (Deneme {attempt + 1}).")
        except Exception as e:
            print(f"⚠️ Pollinations hatası (Deneme {attempt + 1}): {e}")
        time.sleep(4)
    return False


def generate_with_pexels(query, output_path):
    pexels_key = os.environ.get("PEXELS_API_KEY")
    if not pexels_key:
        return False

    print(f"🔍 Yedek (Pexels) ile kapak fotoğrafı aranıyor: '{query}'")
    encoded_query = urllib.parse.quote(query)
    url = f"https://api.pexels.com/v1/search?query={encoded_query}&orientation=landscape&per_page=5"
    headers = {"Authorization": pexels_key}

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.ok:
            photos = resp.json().get("photos", [])
            if photos:
                img_url = photos[0]["src"]["landscape"]
                img_resp = requests.get(
                    img_url,
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=30,
                )
                if img_resp.ok and is_valid_image_response(img_resp):
                    with open(output_path, "wb") as f:
                        f.write(img_resp.content)
                    print("✅ Kapak fotoğrafı Pexels ile oluşturuldu!")
                    return True
    except Exception as e:
        print(f"⚠️ Pexels kapak fotoğrafı hatası: {e}")
    return False


def create_fallback_thumbnail(output_path):
    print("⚠️ Güvenlik kapak fotoğrafı (FFmpeg Fallback) oluşturuluyor...")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x0a0a0f:s=1920x1080:d=1",
        "-frames:v", "1",
        output_path,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"✅ Güvenlik kapak fotoğrafı oluşturuldu: {output_path}")
        return True
    except Exception as e:
        print(f"❌ FFmpeg fallback hatası: {e}")
    return False


def get_thumbnail(prompt, output_path):
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    print("🖼️ Kapak fotoğrafı üretiliyor...")

    if generate_with_pollinations(prompt, output_path):
        return True

    if generate_with_pexels("dark spooky horror night forest", output_path):
        return True

    if create_fallback_thumbnail(output_path):
        return True

    print("❌ Kapak fotoğrafı hiçbir yöntemle üretilemedi!")
    sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Kullanım: python generate_thumbnail.py <tema.json> <baslik.txt> <output.jpg>")
        sys.exit(1)

    tema_file = sys.argv[1]
    baslik_file = sys.argv[2]
    output_file = sys.argv[3]

    try:
        with open(tema_file, "r", encoding="utf-8") as f:
            tema_data = json.load(f)
            konsept = tema_data.get("tema", "Korku hikayesi")
            mekan = tema_data.get("mekan", "Karanlık bir yer")
    except Exception:
        konsept = "Korku hikayesi"
        mekan = "Karanlık bir yer"

    prompt = (
        f"Concept: {konsept} at {mekan}. YouTube thumbnail, highly detailed, extreme contrast, "
        f"mysterious, terrifying, cinematic lighting, dark spooky atmosphere, focal point on a "
        f"creeping silhouette or creepy object, vivid colors in shadows, photorealistic, no text, "
        f"16:9 aspect ratio."
    )

    get_thumbnail(prompt, output_file)
