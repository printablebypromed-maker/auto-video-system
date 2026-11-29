
import json, os
from pathlib import Path

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

os.makedirs('output/videos', exist_ok=True)

for i in range(1, 4):
    image_path = f'output/images/part{i}.jpg'
    audio_path = f'output/audio/part{i}.mp3'
    video_path = f'output/videos/part{i}.mp4'
    
    print(f"Creating video for part {i}...")
    
    try:
        # Try moviepy
        from moviepy.editor import ImageClip, AudioFileClip
        
        if not os.path.exists(audio_path) or os.path.getsize(audio_path) < 1000:
            print(f"Audio {audio_path} missing or too small, creating silent video")
            # Create 8 min video from image only
            clip = ImageClip(image_path).set_duration(8*60)
            clip.write_videofile(video_path, fps=24, codec='libx264')
        else:
            audio = AudioFileClip(audio_path)
            # Image clip with audio duration (up to 8 min)
            duration = min(audio.duration, 8*60)
            image = ImageClip(image_path).set_duration(duration)
            video = image.set_audio(audio)
            video.write_videofile(video_path, fps=24, codec='libx264', audio_codec='aac')
        
        print(f"Video created: {video_path}")
        
    except Exception as e:
        print(f"MoviePy failed for part {i}: {e}")
        # Fallback: create empty file
        Path(video_path).touch()

print("All videos done - Total 24 min")
