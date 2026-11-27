#!/usr/bin/env python3
import json
import os
import random
import time
import requests

os.makedirs("output", exist_ok=True)
MODELS = [
    "gemini-3.6-flash",
    "gemini-2.5-flash",
]


def call_gemini(prompt, temperature=0.8, max_tokens=4096, max_retries=5):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY bulunamadı!")

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens
        },
        "safetySettings": [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
        ]
    }

    last_error = "Gemini API'ye ulaşılamadı."
    for model in MODELS:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(max_retries):
            try:
                resp = requests.post(f"{api_url}?key={api_key}", json=payload, timeout=180)
            except requests.RequestException as e:
                last_error = f"Ağ/zaman aşımı hatası ({model}): {e}"
                print(f"⚠️ {last_error} (Deneme {attempt+1}/{max_retries})")
                time.sleep(15)
                continue

            if resp.status_code in [429, 503]:
                last_error = f"API meşgul ({model}): {resp.status_code}"
                print(f"⏳ {last_error}, 30s bekleniyor... (Deneme {attempt+1}/{max_retries})")
                time.sleep(30)
                continue
            if resp.status_code == 404:
                last_error = f"Model bulunamadı ({model}): {resp.text}"
                print(f"⚠️ {last_error}. Yedek modele geçiliyor...")
                break
            if not resp.ok:
                last_error = f"Gemini API hatası ({model}): {resp.status_code} - {resp.text}"
                print(f"⚠️ {last_error}")
                time.sleep(10)
                continue

            try:
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except Exception as e:
                last_error = f"API geçerli metin döndürmedi ({model}): {e}"
                print(f"⚠️ {last_error}")

    raise RuntimeError(last_error)

def generate_dynamic_context():
    mekanlar = [
        "Anadolu'da terk edilmiş dağ köyü",
        "Karadeniz yaylasında sisli bir orman evi",
        "Eski bir Osmanlı hanı kalıntısı",
        "Kapanmış bir linyit madeni ocağı",
        "Gece yarısı tenha bir taşra tren istasyonu"
    ]
    nesneler = ["üzeri mühürlü eski sandık", "kayıp bir günlük", "antika cep saati", "eski aile fotoğrafı"]
    kavramlar = ["eski lanetler", "cin ve doğaüstü varlık rivayetleri", "köye çöken tekinsiz sis", "unutulmuş sırlar"]
    
    mekan = random.choice(mekanlar)
    nesne = random.choice(nesneler)
    kavram = random.choice(kavramlar)
    
    return {
        "tema": f"{kavram}, Odak: {nesne}",
        "mekan": mekan,
        "playlist_id": "",
        "anlatici": "erkek",
        "prompt_context": f"Mekan: {mekan}. Odak Nesne: {nesne}. Olay/Tema: {kavram}."
    }

def parse_long_response(raw_text):
    baslik = ""
    senaryo = ""
    aciklama = ""

    if "===BASLIK===" in raw_text and "===SENARYO===" in raw_text:
        parts = raw_text.split("===BASLIK===", 1)[1]
        baslik_part, rest = parts.split("===SENARYO===", 1)
        baslik = baslik_part.strip()

        if "===ACIKLAMA===" in rest:
            senaryo_part, aciklama_part = rest.split("===ACIKLAMA===", 1)
            senaryo = senaryo_part.strip()
            aciklama = aciklama_part.strip()
        else:
            senaryo = rest.strip()
    else:
        # Etiketler gelmediyse temiz ayıkla
        lines = [l.strip() for l in raw_text.split('\n') if l.strip()]
        if lines:
            baslik = lines[0]
            senaryo = "\n\n".join(lines[1:])
        else:
            baslik = "Anadolu'da Yaşanan Gizemli Gece"
            senaryo = raw_text.strip()

    # Başlık temizliği (Tırnak, yıldız, parantez artıklarını kaldır)
    baslik = baslik.replace('"', '').replace('*', '').replace('#', '').strip()
    baslik_lines = [l.strip() for l in baslik.split('\n') if l.strip()]
    if baslik_lines:
        baslik = baslik_lines[0]
        
    for prefix in ["Başlık:", "İşte Başlık:", "Video Başlığı:"]:
        if baslik.lower().startswith(prefix.lower()):
            baslik = baslik[len(prefix):].strip()

    # Eğer model yine 'Iss' gibi anlamsız 5 karakterden kısa bir şey verirse kurtar
    if len(baslik) < 8:
        baslik = "Karanlık Köyün Derinliklerinde Yaşanan Korkunç Olay"

    # Senaryo temizliği
    senaryo = senaryo.replace('*', '').strip()

    if not aciklama:
        aciklama = f"{baslik}\n\nBu videoda yaşanan esrarengiz olayları dinleyeceksiniz. İyi seyirler.\n\n#korkuhikayeleri #korku #paranormal"

    return baslik, senaryo, aciklama

def main():
    context = generate_dynamic_context()
    
    prompt = (
        f"Sen Türkçe korku hikayeleri anlatan popüler bir YouTube kanalı için 8-10 dakikalık uzun video içeriği üreten profesyonel bir yazarsın.\n"
        f"KONU VE BAĞLAM: {context['prompt_context']}\n\n"
        f"KURALLAR:\n"
        f"1. Başlık YouTube'da doğrudan merak uyandıran, 6-10 kelimelik eksiksiz bir Türkçe cümle/ifade olmalıdır (Örn: 'Anadolu'da Issız Bir Köyde Gece Nöbetinde Yaşananlar'). ASLA yarım kelime bırakma.\n"
        f"2. Senaryo en az 1100-1400 kelime uzunluğunda, sürükleyici, giriş-gelişme-sonuç yapısına sahip olmalıdır.\n\n"
        f"Lütfen yanıtını AYNEN şu etiketlerle formatla:\n\n"
        f"===BASLIK===\n"
        f"Tam ve eksiksiz video başlığı\n"
        f"===SENARYO===\n"
        f"Hikaye metni\n"
        f"===ACIKLAMA===\n"
        f"Video açıklaması ve etiketler\n"
    )

    raw_text = call_gemini(prompt, temperature=0.85, max_tokens=4096)
    baslik, senaryo, aciklama = parse_long_response(raw_text)

    with open("output/senaryo.txt", "w", encoding="utf-8") as f:
        f.write(senaryo)
        
    with open("output/baslik.txt", "w", encoding="utf-8") as f:
        f.write(baslik)
        
    with open("output/aciklama.txt", "w", encoding="utf-8") as f:
        f.write(aciklama)
        
    tema_ciktisi = {
        "tema": context["tema"],
        "mekan": context["mekan"],
        "anlatici": context["anlatici"]
    }
    with open("output/tema.json", "w", encoding="utf-8") as f:
        json.dump(tema_ciktisi, f, ensure_ascii=False)
        
    with open("output/playlist_id.txt", "w", encoding="utf-8") as f:
        f.write(context.get("playlist_id", ""))

    print(f"✅ Uzun Video Hazır: Başlık -> '{baslik}' | Kelime Sayısı -> {len(senaryo.split())}")

if __name__ == "__main__":
    main()
