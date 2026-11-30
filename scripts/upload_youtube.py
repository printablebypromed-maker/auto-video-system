import os
from pathlib import Path

# YouTube upload - uses OAuth2 refresh token
# Secrets needed: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN

def upload_youtube():
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")
    
    if not all([client_id, client_secret, refresh_token]):
        print("⚠️ YouTube secrets missing, skipping")
        return
    
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    
    creds = Credentials(
        None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    
    youtube = build("youtube", "v3", credentials=creds)
    
    video_file = Path("output/final_24min_real_movement.mp4")
    if not video_file.exists():
        video_file = list(Path("output").glob("*.mp4"))[0] if list(Path("output").glob("*.mp4")) else None
    
    if not video_file:
        print("No video to upload")
        return
    
    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": "قصة مغربية - حركة حقيقية 24 دقيقة - نفس الوجه",
                "description": "فيديو مولد بالذكاء الاصطناعي - حركة حقيقية فم عينين شعر رجلين - نفس الوجه ثابت - خالي من حقوق الطبع - Free forever",
                "tags": ["قصص", "مغربية", "AI", "حركة حقيقية"],
                "categoryId": "22"
            },
            "status": {"privacyStatus": "public"}
        },
        media_body=MediaFileUpload(str(video_file), chunksize=-1, resumable=True)
    )
    response = request.execute()
    print(f"✅ YouTube Uploaded: https://youtu.be/{response['id']}")

if __name__ == "__main__":
    upload_youtube()
