#!/usr/bin/env python3
import os
import sys
import re

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def get_credentials():
    # scopes belirtilmezse Google, refresh_token'ın sahip olduğu orijinal yetkilerle
    # (youtube.upload veya youtube) token yeniler ve 'invalid_scope' hatasını önler.
    return Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )

def main():
    if len(sys.argv) not in (5, 6):
        print("Kullanım: upload_youtube.py <video.mp4> <baslik.txt> <aciklama.txt> [thumbnail.jpg] <playlist_id.txt>")
        sys.exit(1)

    if len(sys.argv) == 6:
        video_path, title_path, description_path, thumbnail_path, playlist_path = sys.argv[1:6]
    else:
        video_path, title_path, description_path, playlist_path = sys.argv[1:5]
        thumbnail_path = None

    with open(title_path, "r", encoding="utf-8") as f:
        title = f.read().strip()
    with open(description_path, "r", encoding="utf-8") as f:
        description = f.read().strip()
    with open(playlist_path, "r", encoding="utf-8") as f:
        playlist_id = f.read().strip()

    # --- DİNAMİK ETİKET (TAG) SİSTEMİ ---
    # Açıklama metnindeki #hashtag kelimelerini bulur ve başındaki # işaretini atarak listeler.
    hashtags = re.findall(r'#(\w+)', description)
    base_tags = ["korku", "paranormal", "gerçek hikaye", "shorts"]
    # Temel etiketler ile yeni bulunanları birleştir, tekrarları sil, en fazla 15 tanesini al
    all_tags = list(set(base_tags + hashtags))[:15]

    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": all_tags,
            "categoryId": "24",
        },
        "status": {"privacyStatus": "public"},
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    try:
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(f"Yükleniyor: %{int(status.progress() * 100)}")
    except Exception as e:
        err_msg = str(e)
        if "invalid_grant" in err_msg:
            print("❌ YouTube OAuth Refresh Token geçersiz veya süresi dolmuş (invalid_grant). "
                  "Google Cloud OAuth uygulamasını 'Production' moduna alıp get_youtube_refresh_token.py ile yeni token üretin.")
        raise

    video_id = response["id"]

    if thumbnail_path and os.path.exists(thumbnail_path) and os.path.getsize(thumbnail_path) > 1000:
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg"),
            ).execute()
            print("Thumbnail set edildi.")
        except Exception as e:
            print(f"⚠️ Thumbnail ayarlanamadı (video yüklendi, akış devam ediyor): {e}")

    if playlist_id:
        try:
            youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {"kind": "youtube#video", "videoId": video_id},
                    }
                },
            ).execute()
            print(f"Playlist'e eklendi: {playlist_id}")
        except Exception as e:
            print(f"⚠️ Playlist'e eklenemedi (video yüklendi, akış devam ediyor): {e}")

    print(f"OK: https://youtube.com/watch?v={video_id}")

if __name__ == "__main__":
    main()
