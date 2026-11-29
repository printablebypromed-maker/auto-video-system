
import json, os
from pathlib import Path

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

topic = story['topic']

# Check if YouTube credentials exist
client_id = os.getenv('YOUTUBE_CLIENT_ID')
client_secret = os.getenv('YOUTUBE_CLIENT_SECRET')
refresh_token = os.getenv('YOUTUBE_REFRESH_TOKEN')

if not all([client_id, client_secret, refresh_token]):
    print("YouTube credentials not set, skipping upload. Videos are ready in output/videos/")
    print("To enable auto-upload, set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN in GitHub Secrets")
    exit(0)

print("YouTube upload would happen here...")
print("For now, videos are ready in output/videos/ - you can manually upload or setup YouTube API")
# Real upload code would use google-api-python-client
# This is placeholder to avoid breaking the workflow

for i in range(1, 4):
    video_path = f'output/videos/part{i}.mp4'
    if os.path.exists(video_path):
        print(f"Ready to upload: {video_path} - Title: {topic} - الجزء {i}")

print("Upload step done")
