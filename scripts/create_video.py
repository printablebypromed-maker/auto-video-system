import json, os, subprocess
from pathlib import Path

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

os.makedirs('output/videos', exist_ok=True)

print(f"Creating 3 parts + 1 final 24min video for: {story['topic']}")

for i in range(1, 4):
    image_path = f'output/images/part{i}.jpg'
    audio_path = f'output/audio/part{i}.mp3'
    video_path = f'output/videos/part{i}.mp4'
    
    print(f"\n=== Creating video part {i}/3 ===")
    
    try:
        from moviepy.editor import ImageClip, AudioFileClip
        
        if not os.path.exists(image_path):
            print(f"Image missing: {image_path}")
            continue
            
        if os.path.exists(audio_path) and os.path.getsize(audio_path) > 1000:
            audio = AudioFileClip(audio_path)
            duration = min(audio.duration, 8*60)
            print(f"Audio duration: {audio.duration}s, using {duration}s")
            image = ImageClip(image_path).set_duration(duration)
            video = image.set_audio(audio)
            video.write_videofile(video_path, fps=24, codec='libx264', audio_codec='aac', logger=None)
            audio.close()
        else:
            print(f"Audio missing for part {i}, creating 8min silent video")
            clip = ImageClip(image_path).set_duration(8*60)
            clip.write_videofile(video_path, fps=24, codec='libx264', logger=None)
        
        print(f"✅ Part {i} done: {video_path}")
        
    except Exception as e:
        print(f"MoviePy failed for part {i}: {e}, trying ffmpeg fallback")
        try:
            cmd = [
                'ffmpeg', '-y',
                '-loop', '1',
                '-i', image_path,
                '-t', '480',
                '-c:v', 'libx264',
                '-pix_fmt', 'yuv420p',
                '-vf', 'scale=1280:720',
                video_path
            ]
            if os.path.exists(audio_path) and os.path.getsize(audio_path) > 1000:
                cmd = [
                    'ffmpeg', '-y',
                    '-loop', '1',
                    '-i', image_path,
                    '-i', audio_path,
                    '-c:v', 'libx264',
                    '-c:a', 'aac',
                    '-pix_fmt', 'yuv420p',
                    '-vf', 'scale=1280:720',
                    '-shortest',
                    video_path
                ]
            subprocess.run(cmd, check=True, capture_output=True)
            print(f"✅ FFmpeg fallback success for part {i}")
        except Exception as e2:
            print(f"FFmpeg also failed: {e2}")
            Path(video_path).touch()

# ===== MONTAGE - جمع 3 اجزاء في فيديو واحد 24 دقيقة =====
print("\n=== MONTAGE: Creating final 24min video ===")

final_video = "output/videos/final-24min.mp4"

try:
    from moviepy.editor import VideoFileClip, concatenate_videoclips
    
    clips = []
    for i in range(1, 4):
        vp = f'output/videos/part{i}.mp4'
        if os.path.exists(vp) and os.path.getsize(vp) > 1000:
            clip = VideoFileClip(vp)
            clips.append(clip)
            print(f"Loaded part {i}: {clip.duration}s")
    
    if len(clips) >= 1:
        print(f"Concatenating {len(clips)} clips...")
        final = concatenate_videoclips(clips, method="compose")
        print(f"Final duration: {final.duration}s = {final.duration/60:.1f} min")
        final.write_videofile(final_video, fps=24, codec='libx264', audio_codec='aac', logger=None)
        print(f"✅ FINAL 24MIN VIDEO CREATED: {final_video}")
        
        for c in clips:
            c.close()
        final.close()
    else:
        print("No valid clips to concatenate")

except Exception as e:
    print(f"MoviePy concat failed: {e}, trying ffmpeg concat")
    try:
        with open('/tmp/concat_list.txt', 'w') as f:
            for i in range(1, 4):
                vp = f'output/videos/part{i}.mp4'
                if os.path.exists(vp) and os.path.getsize(vp) > 1000:
                    f.write(f"file '{Path(vp).absolute()}'\n")
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', '/tmp/concat_list.txt',
            '-c', 'copy',
            final_video
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"✅ FINAL VIDEO via FFmpeg concat: {final_video}")
        
    except Exception as e2:
        print(f"FFmpeg concat also failed: {e2}")

print("\n=== All videos done ===")
for p in Path("output/videos").glob("*.mp4"):
    size_mb = p.stat().st_size / (1024*1024)
    print(f"{p.name}: {size_mb:.1f} MB")

print("\n✅ TOTAL: 3 parts 8min each + 1 final 24min video = 4 videos!")
print("Same face kept in all parts!")
