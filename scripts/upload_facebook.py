import os
from pathlib import Path
import requests

def upload_facebook():
    page_id = os.getenv("FB_PAGE_ID")
    token = os.getenv("FB_ACCESS_TOKEN")
    
    if not all([page_id, token]):
        print("⚠️ Facebook secrets missing, skipping")
        return
    
    video_file = Path("output/final_24min_real_movement.mp4")
    if not video_file.exists():
        files = list(Path("output").glob("*.mp4"))
        video_file = files[0] if files else None
    
    if not video_file:
        print("No video")
        return
    
    url = f"https://graph-video.facebook.com/v19.0/{page_id}/videos"
    files = {"source": open(video_file, "rb")}
    data = {
        "access_token": token,
        "description": "قصة مغربية 24 دقيقة - حركة حقيقية - نفس الوجه - خالي من الحقوق",
        "title": "قصة مغربية - حركة حقيقية"
    }
    
    r = requests.post(url, files=files, data=data)
    print(f"Facebook response: {r.text}")
    if r.status_code == 200:
        print("✅ Facebook Uploaded!")
    else:
        print(f"❌ Facebook failed: {r.text}")

if __name__ == "__main__":
    upload_facebook()
