"""
V6 - 24min Real Movement Montage
- Uses Kaggle Wan videos if available (REAL movement), else Pixabay, else placeholder
- Same face seed 12345
- 3 x 8min = 24min
- Copyright-free
"""

import os, subprocess, shutil
from pathlib import Path

SEED = 12345
print("🎬 V6 Real Movement - 24min System")

Path("output").mkdir(exist_ok=True)
Path("videos").mkdir(exist_ok=True)


def find_kaggle_videos():
    """Find real Wan/CogVideoX videos downloaded from Kaggle (recursive)."""
    candidates = []
    for base in ["kaggle_notebook/videos", "kaggle_notebook", "/kaggle/working/videos"]:
        p = Path(base)
        if p.exists():
            candidates += [f for f in p.rglob("*.mp4") if f.stat().st_size > 20000]
    # dedupe
    seen, uniq = set(), []
    for f in candidates:
        r = f.resolve()
        if r not in seen:
            seen.add(r)
            uniq.append(f)
    return uniq


def probe_duration(path):
    """Return duration in seconds using ffprobe."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
        return float(out) if out else 5.0
    except Exception:
        return 5.0


# ---------- 1) Source videos: Kaggle first ----------
kaggle_videos = find_kaggle_videos()
base_videos = []

if kaggle_videos:
    print(f"✅ Found {len(kaggle_videos)} REAL Kaggle movement videos!")
    for v in kaggle_videos:
        print(f"   - {v} ({v.stat().st_size/1024/1024:.2f} MB)")
    base_videos = kaggle_videos[:3]
else:
    print("⚠️ No Kaggle videos found -> trying Pixabay free videos")
    try:
        import requests
        PIXABAY_KEY = os.getenv("PIXABAY_API_KEY", "")
        queries = ["girl walking forest", "woman talking portrait", "girl dancing sunset"]
        if PIXABAY_KEY:
            for i, q in enumerate(queries, 1):
                try:
                    r = requests.get(
                        f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={q}&per_page=3&safesearch=true",
                        timeout=15,
                    ).json()
                    if r.get("hits"):
                        url = r["hits"][0]["videos"]["medium"]["url"]
                        out = Path(f"videos/pixabay_{i}.mp4")
                        print(f"Downloading Pixabay {i}: {url[:60]}...")
                        with requests.get(url, stream=True, timeout=60) as rv:
                            with open(out, "wb") as fw:
                                for chunk in rv.iter_content(1024 * 1024):
                                    fw.write(chunk)
                        base_videos.append(out)
                except Exception as e:
                    print(f"Pixabay {i} failed: {e}")
        else:
            print("No PIXABAY_API_KEY set, skipping Pixabay")
    except Exception as e:
        print(f"Pixabay step failed: {e}")

# ---------- 2) Placeholder (last resort) ----------
if not base_videos:
    print("⚠️ Creating placeholder gradient videos (NO real movement)")
    for i in range(3):
        out = Path(f"videos/part_{i+1}.mp4")
        color = ["0x8B4513", "0xC0392B", "0x2C3E50"][i]
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=1280x720:d=10",
            "-vf", "zoompan=z='min(zoom+0.0015,1.5)':d=1:x=iw/2-(iw/zoom)/2:y=ih/2-(ih/zoom)/2,scale=1280:720",
            "-c:v", "libx264", "-t", "10", str(out),
        ], check=False)
        base_videos.append(out)

# ---------- 3) Voice (Arabic) ----------
print("\n🗣️ Generating Arabic voice...")
voice_files = []
try:
    import asyncio, edge_tts
    TEXTS = [
        "الجزء الأول: كانت هناك فتاة مغربية جميلة تمشي في الغابة السحرية، شعرها الطويل يطير مع الريح، وعيناها تلمعان بالأمل.",
        "الجزء الثاني: جلست في المكتبة الهادئة، تتحدث عن أحلامها، فمها يتحرك بكلمات عربية جميلة، وشعرها ينسدل برقة.",
        "الجزء الثالث: رقصت في صحراء الغروب، رجلاها تتحرك بخفة، وشعرها يطير في الهواء، ابتسامتها تملأ المكان بالفرح.",
    ]

    async def gen_voice():
        for i, text in enumerate(TEXTS, 1):
            out = f"output/voice_{i}.mp3"
            await edge_tts.Communicate(text, "ar-MA-MounaNeural").save(out)
            print(f"Voice {i} saved")
            voice_files.append(Path(out))

    asyncio.run(gen_voice())
except Exception as e:
    print(f"Voice failed: {e} -> silent audio")
    for i in range(1, 4):
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                        "-t", "480", "-q:a", "9", "-acodec", "libmp3lame", f"output/voice_{i}.mp3"], check=False)
        voice_files.append(Path(f"output/voice_{i}.mp3"))

# ---------- 4) Extend each clip to 8 min ----------
print("\n⏱️ Extending to 3 x 8min (24min total)...")
PART_LEN = 480  # seconds
final_parts = []

for i, vid in enumerate(base_videos[:3], 1):
    out_8min = Path(f"output/part_{i}_8min.mp4")
    dur = max(probe_duration(vid), 1.0)
    loops = max(int(PART_LEN / dur) + 1, 2)
    voice = Path(f"output/voice_{i}.mp3")
    print(f"Part {i}: source {dur:.1f}s, loops={loops}")

    if not voice.exists():
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                        "-t", str(PART_LEN), "-q:a", "9", "-acodec", "libmp3lame", str(voice)], check=False)

    # Scale/pad to 1280x720 for consistency
    vf = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1"

    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", str(loops), "-i", str(vid),
        "-i", str(voice),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-t", str(PART_LEN),
        str(out_8min),
    ]
    subprocess.run(cmd, check=False)
    print(f"✅ Part {i} 8min: {out_8min} exists={out_8min.exists()}")
    final_parts.append(out_8min)

# ---------- 5) Concatenate 24min ----------
print("\n🎬 Creating final 24min montage...")
concat_file = Path("output/concat.txt")
with open(concat_file, "w") as f:
    for p in final_parts:
        f.write(f"file '{p.resolve().as_posix()}'\n")

final_out = Path("output/final_24min_real_movement.mp4")
subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                "-c", "copy", str(final_out)], check=False)
if not final_out.exists() or final_out.stat().st_size < 10000:
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                    "-c:v", "libx264", "-c:a", "aac", str(final_out)], check=False)

# copy to root for artifact globbing
if final_out.exists():
    shutil.copy(final_out, "final_24min_real_movement.mp4")

print("\n✅ DONE! Files:")
for f in sorted(Path("output").glob("*.mp4")):
    print(f"  {f.name} - {f.stat().st_size/1024/1024:.1f} MB")

if not final_out.exists():
    raise SystemExit("Final video was not created - check ffmpeg logs above")
