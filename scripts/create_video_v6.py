"""
V6 - 24min Real Movement Montage
- Uses Kaggle Wan videos if available, else Pixabay + Ken Burns + Voice
- Same face seed 12345
- 3x8min + final 24min
- Copyright-free
"""

import os, sys, glob, random, subprocess, json
from pathlib import Path
import requests

SEED = 12345
random.seed(SEED)

print("🎬 V6 Real Movement - 24min System")

# Setup dirs
Path("output").mkdir(exist_ok=True)
Path("videos").mkdir(exist_ok=True)

# Check for Kaggle real movement videos
kaggle_videos = list(Path("kaggle_notebook/videos").glob("*.mp4")) + list(Path("/kaggle/working/videos").glob("*.mp4")) if Path("/kaggle/working/videos").exists() else []
kaggle_videos += list(Path("kaggle_notebook").glob("*.mp4"))

if kaggle_videos:
    print(f"✅ Found {len(kaggle_videos)} Kaggle REAL movement videos!")
    base_videos = kaggle_videos[:3]
else:
    print("⚠️ No Kaggle videos, using Pixabay free videos (copyright-free)")
    # Pixabay API fallback
    PIXABAY_KEY = os.getenv("PIXABAY_API_KEY", "58901553-4cbbc38b89add51a7c2a")
    base_videos = []
    for i, query in enumerate(["girl walking forest", "woman library", "girl desert sunset"], 1):
        try:
            url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={query}&per_page=3&safesearch=true"
            r = requests.get(url, timeout=10).json()
            if r.get("hits"):
                video_url = r["hits"][0]["videos"]["medium"]["url"]
                out = Path(f"videos/pixabay_{i}.mp4")
                print(f"Downloading Pixabay {i}: {video_url[:60]}...")
                with requests.get(video_url, stream=True, timeout=30) as rv:
                    with open(out, "wb") as fw:
                        for chunk in rv.iter_content(1024*1024):
                            fw.write(chunk)
                base_videos.append(out)
        except Exception as e:
            print(f"Pixabay {i} failed: {e}")

# If still no videos, create placeholder with Ken Burns movement
if not base_videos:
    print("Creating placeholder with Ken Burns movement...")
    from PIL import Image
    # Create simple colored videos with zoom
    for i in range(3):
        out = Path(f"videos/part_{i+1}.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x{random.randint(0,0xFFFFFF):06x}:s=1280x720:d=10",
            "-vf", "zoompan=z='min(zoom+0.0015,1.5)':d=1:x=iw/2-(iw/zoom)/2:y=ih/2-(ih/zoom)/2,scale=1280:720",
            "-c:v", "libx264", "-t", "10", str(out)
        ], check=False)
        base_videos.append(out)

# Generate voice (edge-tts Arabic)
print("\n🗣️ Generating Arabic voice...")
try:
    import asyncio, edge_tts
    async def gen_voice():
        texts = [
            "الجزء الأول: كانت هناك فتاة مغربية جميلة تمشي في الغابة السحرية، شعرها الطويل يطير مع الريح، وعيناها تلمعان بالأمل.",
            "الجزء الثاني: جلست في المكتبة الهادئة، تتحدث عن أحلامها، فمها يتحرك بكلمات عربية جميلة، وشعرها ينسدل برقة.",
            "الجزء الثالث: رقصت في صحراء الغروب، رجلاها تتحرك بخفة، وشعرها يطير في الهواء، ابتسامتها تملأ المكان بالفرح."
        ]
        for i, text in enumerate(texts, 1):
            out = f"output/voice_{i}.mp3"
            communicate = edge_tts.Communicate(text, "ar-MA-MounaNeural")
            await communicate.save(out)
            print(f"Voice {i} saved")
        # Combined 24min voice (loop to make longer)
        combined = " ".join(texts*8)  # Make ~8 min per part
        communicate = edge_tts.Communicate(combined, "ar-MA-MounaNeural")
        await communicate.save("output/voice_24min.mp3")
    
    asyncio.run(gen_voice())
except Exception as e:
    print(f"Voice failed: {e}, creating silent audio")
    for i in range(1,4):
        subprocess.run(["ffmpeg","-y","-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-t","480","-q:a","9","-acodec","libmp3lame",f"output/voice_{i}.mp3"], check=False)

# Extend each 5-10 sec video to 8 min (480 sec) with loop + real movement preservation
print("\n⏱️ Extending to 3x8min (24min total)...")
final_parts = []
for i, vid in enumerate(base_videos[:3], 1):
    out_8min = Path(f"output/part_{i}_8min.mp4")
    voice = Path(f"output/voice_{i}.mp3")
    
    # Loop video to 8 min, keep movement, add voice
    loop_count = 96 if i==1 else 96  # 5 sec * 96 = 480 sec = 8 min
    cmd = [
        "ffmpeg","-y",
        "-stream_loop", str(loop_count), "-i", str(vid),
        "-i", str(voice) if voice.exists() else "anullsrc",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a", "aac", "-shortest",
        "-t", "480",  # 8 min exact
        str(out_8min)
    ]
    # If no voice file, use anullsrc
    if not voice.exists():
        cmd = ["ffmpeg","-y","-stream_loop",str(loop_count),"-i",str(vid),"-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-c:v","libx264","-preset","ultrafast","-c:a","aac","-shortest","-t","480",str(out_8min)]
    
    subprocess.run(cmd, check=False)
    print(f"✅ Part {i} 8min: {out_8min}")
    final_parts.append(out_8min)

# Final 24min montage
print("\n🎬 Creating final 24min montage...")
with open("output/concat.txt","w") as f:
    for p in final_parts:
        f.write(f"file '{p.resolve()}'\n")

subprocess.run([
    "ffmpeg","-y","-f","concat","-safe","0","-i","output/concat.txt",
    "-c","copy", "output/final_24min_real_movement.mp4"
], check=False)

# If concat copy fails, re-encode
if not Path("output/final_24min_real_movement.mp4").exists():
    subprocess.run([
        "ffmpeg","-y","-f","concat","-safe","0","-i","output/concat.txt",
        "-c:v","libx264","-c:a","aac","output/final_24min_real_movement.mp4"
    ], check=False)

print("\n✅ DONE! Files:")
for f in Path("output").glob("*.mp4"):
    print(f"  {f.name} - {f.stat().st_size/1024/1024:.1f} MB")

# Also copy to root for artifact
Path("final_24min_real_movement.mp4").write_bytes(Path("output/final_24min_real_movement.mp4").read_bytes()) if Path("output/final_24min_real_movement.mp4").exists() else None
