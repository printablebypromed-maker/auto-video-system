"""
Video Pro - قصة مصورة بالذكاء الاصطناعي، مجانية وتعمل على GitHub Actions (CPU)

المراحل:
  story.txt -> صور (عدة نسخ لكل مشهد) -> picks.txt لاختيار الأفضل
            -> صوت (edge-tts) -> حركة كاميرا + ترجمة -> موسيقى/أجواء
            -> تدريج ألوان + حبيبات + vignette + ضبط مستوى الصوت (FFmpeg)
            -> output/final.mp4  +  output/subtitles.srt
تحريك حقيقي: ضع مقاطعك في clips/scene_N.mp4 فتُستخدم بدل الصورة.
"""
import asyncio
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import edge_tts
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import (
    AudioFileClip, CompositeAudioClip, CompositeVideoClip, ImageClip,
    VideoFileClip, concatenate_videoclips,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
IMG = OUT / "images"
TMP = OUT / "tmp"
for d in (OUT, IMG, TMP):
    d.mkdir(parents=True, exist_ok=True)

W = int(os.getenv("VIDEO_W", 1080))
H = int(os.getenv("VIDEO_H", 1920))
FPS = int(os.getenv("VIDEO_FPS", 30))
VOICE = os.getenv("VOICE", "ar-SA-HamedNeural")
RATE = os.getenv("VOICE_RATE", "-6%")          # أبطأ قليلا = أنسب للقصص
SEED = int(os.getenv("SEED", 42))
VARIANTS = max(1, int(os.getenv("VARIANTS", 1)))
IMG_MODEL = os.getenv("IMG_MODEL", "flux")
GRADE = os.getenv("GRADE", "1") == "1"
OVERLAP = 0.3
FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


# ---------------- القراءة ----------------
def read_story():
    style, character, scenes = "", "", []
    for line in (ROOT / "story.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("#style:"):
            style = line.split(":", 1)[1].strip()
        elif low.startswith("#character:"):
            character = line.split(":", 1)[1].strip()
        elif line.startswith("#"):
            continue
        elif "|" in line:
            p, t = [x.strip() for x in line.split("|", 1)]
            scenes.append((p, t))
    if not scenes:
        sys.exit("story.txt لا يحتوي مشاهد بالصيغة: وصف | جملة")
    return style, character, scenes


def read_picks():
    picks = {}
    f = ROOT / "picks.txt"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(\d+)\s+(\d+)\s*$", line)
            if m:
                picks[int(m.group(1))] = int(m.group(2))
    return picks


# ---------------- الصور ----------------
def make_image(prompt, style, character, idx, variant):
    dest = IMG / f"scene_{idx + 1}_v{variant}.jpg"
    if dest.exists() and dest.stat().st_size > 20_000:
        return dest
    seed = SEED + (variant - 1) * 101
    full = f"{prompt}. {character}. {style}"
    url = (f"https://image.pollinations.ai/prompt/{quote(full)}"
           f"?width=768&height=1344&seed={seed}&model={IMG_MODEL}&nologo=true")
    for attempt in range(1, 6):
        try:
            r = requests.get(url, timeout=180)
            if (r.status_code == 200 and r.headers.get("content-type", "").startswith("image")
                    and len(r.content) > 20_000):
                dest.write_bytes(r.content)
                time.sleep(16)  # حد الطلبات المجهولة ~ طلب كل 15 ثانية
                return dest
            print(f"  محاولة {attempt}: status={r.status_code}")
        except requests.RequestException as e:
            print(f"  محاولة {attempt}: {e}")
        time.sleep(20 * attempt)
    sys.exit(f"فشل توليد صورة المشهد {idx + 1} (نسخة {variant})")


# ---------------- الصوت ----------------
async def _tts(text, dest):
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(dest))


def make_voice(text, idx):
    dest = TMP / f"voice_{idx}.mp3"
    asyncio.run(_tts(text, dest))
    return dest


# ---------------- الترجمة ----------------
def load_font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def shape(text):
    if re.search(r"[\u0600-\u06FF]", text):
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    return text


def caption_array(text):
    font = load_font(int(W * 0.06))
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    max_w, lines, cur = int(W * 0.84), [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if probe.textlength(shape(t), font=font) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lh = int(font.size * 1.45)
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        s = shape(line)
        d.text(((W - d.textlength(s, font=font)) / 2, 20 + i * lh), s, font=font,
               fill="white", stroke_width=5, stroke_fill="black")
    return np.array(img)


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


# ---------------- الحركة ----------------
def cover(clip, factor=1.0):
    return clip.resize(max(W / clip.w, H / clip.h) * factor)


def animate_still(path, dur, idx):
    base = cover(ImageClip(str(path)), 1.0)
    mode = idx % 4
    if mode == 0:      # تقريب بطيء
        c = base.resize(lambda t: 1 + 0.10 * t / dur).set_position("center")
    elif mode == 1:    # تبعيد
        c = base.resize(lambda t: 1.10 - 0.10 * t / dur).set_position("center")
    else:              # تحريك جانبي
        big = cover(ImageClip(str(path)), 1.15)
        ex, y = big.w - W, -(big.h - H) / 2
        if mode == 2:
            c = big.set_position(lambda t: (-ex * t / dur, y))
        else:
            c = big.set_position(lambda t: (-ex + ex * t / dur, y))
    return c.set_duration(dur)


def clip_from_video(path, dur):
    v = VideoFileClip(str(path)).without_audio()
    v = v.subclip(0, dur) if v.duration >= dur else v.loop(duration=dur)
    v = cover(v, 1.0)
    return v.crop(x_center=v.w / 2, y_center=v.h / 2, width=W, height=H).set_position("center")


def build_scene(idx, prompt, text, style, character, variant):
    voice = AudioFileClip(str(make_voice(text, idx)))
    dur = voice.duration + 0.5
    own = ROOT / "clips" / f"scene_{idx + 1}.mp4"
    if own.exists():
        visual = clip_from_video(own, dur)
    else:
        visual = animate_still(IMG / f"scene_{idx + 1}_v{variant}.jpg", dur, idx)
    cap = (ImageClip(caption_array(text), transparent=True)
           .set_duration(dur).set_position(("center", int(H * 0.66))))
    scene = CompositeVideoClip([visual, cap], size=(W, H)).set_duration(dur)
    return scene.set_audio(voice).crossfadein(OVERLAP), dur


# ---------------- التدريج النهائي ----------------
def grade(src, dst):
    if not GRADE or not shutil.which("ffmpeg"):
        shutil.copy(src, dst)
        return
    vf = ("eq=contrast=1.06:saturation=1.08:gamma=0.98,"
          "noise=alls=5:allf=t+u,vignette=angle=PI/5")
    cmd = ["ffmpeg", "-y", "-i", str(src), "-vf", vf,
           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)]
    if subprocess.run(cmd).returncode != 0:
        print("فشل التدريج، سيُستخدم الملف الخام")
        shutil.copy(src, dst)


def mix_audio(final):
    layers = [final.audio]
    music, ambient = ROOT / "assets" / "music.mp3", ROOT / "assets" / "ambient.mp3"
    for path, vol in ((music, 0.10), (ambient, 0.15)):
        if path.exists():
            bg = AudioFileClip(str(path)).volumex(vol)
            if bg.duration < final.duration:
                bg = bg.audio_loop(duration=final.duration)
            layers.append(bg.subclip(0, final.duration).audio_fadeout(2))
    return final.set_audio(CompositeAudioClip(layers)) if len(layers) > 1 else final


def main():
    style, character, scenes = read_story()
    picks = read_picks()

    # 1) توليد كل النسخ
    for i, (p, _) in enumerate(scenes):
        for v in range(1, VARIANTS + 1):
            print(f"صورة: مشهد {i + 1}/{len(scenes)} نسخة {v}/{VARIANTS}")
            make_image(p, style, character, i, v)

    # 2) بناء المشاهد
    clips, durs, srt = [], [], []
    for i, (p, t) in enumerate(scenes):
        v = picks.get(i + 1, 1)
        if v > VARIANTS or not (IMG / f"scene_{i + 1}_v{v}.jpg").exists():
            v = 1
        print(f"مشهد {i + 1}: نسخة {v}")
        c, d = build_scene(i, p, t, style, character, v)
        clips.append(c)
        durs.append(d)

    # 3) ملف الترجمة SRT
    start = 0.0
    for i, ((_, t), d) in enumerate(zip(scenes, durs)):
        end = start + d - 0.4
        srt.append(f"{i + 1}\n{srt_time(start)} --> {srt_time(end)}\n{t}\n")
        start += d - OVERLAP
    (OUT / "subtitles.srt").write_text("\n".join(srt), encoding="utf-8")

    # 4) التجميع والتصدير
    final = mix_audio(concatenate_videoclips(clips, method="compose", padding=-OVERLAP))
    raw = OUT / "raw.mp4"
    final.write_videofile(
        str(raw), fps=FPS, codec="libx264", audio_codec="aac", preset="medium",
        threads=4, ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "20"],
    )
    grade(raw, OUT / "final.mp4")
    print("تم:", OUT / "final.mp4")


if __name__ == "__main__":
    main()
