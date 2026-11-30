"""
قصة مصورة بالذكاء الاصطناعي - مجانية 100% وتعمل على GitHub Actions (CPU فقط)

  story.txt  ->  صور (Pollinations/Flux، بلا مفتاح)  ->  صوت (edge-tts)
             ->  حركة كاميرا + ترجمة + موسيقى (MoviePy/FFmpeg)  ->  output/final.mp4

تحريك حقيقي لحركات الجسم؟ ضع مقاطعك المولّدة (Kling/Hailuo/...) في clips/scene_1.mp4 ...
وسيستخدمها السكربت بدل الصورة الثابتة لذلك المشهد.
"""
import asyncio
import os
import re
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
SEED = int(os.getenv("SEED", 42))
IMG_MODEL = os.getenv("IMG_MODEL", "flux")

# خطوط لاتينية
LATIN_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
# خطوط عربية (Noto يدعم أشكال العرض العربية)
ARABIC_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


# ---------------- القصة ----------------
def read_story():
    style, character, scenes = "", "", []
    for line in (ROOT / "story.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith("#style:"):
            style = line.split(":", 1)[1].strip()
        elif line.lower().startswith("#character:"):
            character = line.split(":", 1)[1].strip()
        elif line.startswith("#"):
            continue
        elif "|" in line:
            p, t = [x.strip() for x in line.split("|", 1)]
            scenes.append((p, t))
    if not scenes:
        sys.exit("story.txt لا يحتوي مشاهد بالصيغة: وصف | جملة")
    return style, character, scenes


# ---------------- الصور ----------------
def make_image(prompt, style, character, idx):
    dest = IMG / f"scene_{idx + 1}.jpg"
    if dest.exists() and dest.stat().st_size > 20_000:
        return dest
    full = f"{prompt}. {character}. {style}"
    url = (f"https://image.pollinations.ai/prompt/{quote(full)}"
           f"?width=768&height=1344&seed={SEED}&model={IMG_MODEL}&nologo=true")
    for attempt in range(1, 6):
        try:
            r = requests.get(url, timeout=180)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") \
                    and len(r.content) > 20_000:
                dest.write_bytes(r.content)
                time.sleep(16)  # الحد المجاني للطلبات المجهولة تقريبا طلب كل 15 ثانية
                return dest
            print(f"  محاولة {attempt}: status={r.status_code}")
        except requests.RequestException as e:
            print(f"  محاولة {attempt}: {e}")
        time.sleep(20 * attempt)
    sys.exit(f"فشل توليد صورة المشهد {idx + 1}")


# ---------------- الصوت ----------------
async def _tts(text, dest):
    await edge_tts.Communicate(text, VOICE).save(str(dest))


def make_voice(text, idx):
    dest = TMP / f"voice_{idx}.mp3"
    asyncio.run(_tts(text, dest))
    return dest


# ---------------- الترجمة ----------------
def load_font(size, arabic=False):
    for p in (ARABIC_FONTS if arabic else LATIN_FONTS):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def shape(text):
    if ARABIC_RE.search(text):
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    return text


def caption_array(text):
    is_ar = bool(ARABIC_RE.search(text))
    font = load_font(int(W * 0.062), arabic=is_ar)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    max_w, lines, cur = int(W * 0.84), [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if probe.textlength(shape(t), font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lh = int(font.size * 1.5)
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        s = shape(line)
        d.text(((W - d.textlength(s, font=font)) / 2, 20 + i * lh), s, font=font,
               fill="white", stroke_width=6, stroke_fill="black")
    return np.array(img)


# ---------------- الحركة ----------------
def cover(clip, factor=1.0):
    s = max(W / clip.w, H / clip.h) * factor
    return clip.resize(s)


def animate_still(path, dur, idx):
    base = cover(ImageClip(str(path)), 1.0).set_duration(dur)
    mode = idx % 4
    if mode == 0:      # zoom in
        c = base.resize(lambda t: 1 + 0.10 * t / dur).set_position("center")
    elif mode == 1:    # zoom out
        c = base.resize(lambda t: 1.10 - 0.10 * t / dur).set_position("center")
    elif mode == 2:    # pan يمين
        big = cover(ImageClip(str(path)), 1.15).set_duration(dur)
        ex = max(big.w - W, 1)
        y = -(max(big.h - H, 0)) / 2
        c = big.set_position(lambda t: (-ex * min(t / dur, 1), y))
    else:              # pan يسار
        big = cover(ImageClip(str(path)), 1.15).set_duration(dur)
        ex = max(big.w - W, 1)
        y = -(max(big.h - H, 0)) / 2
        c = big.set_position(lambda t: (-ex + ex * min(t / dur, 1), y))
    return c.set_duration(dur)


def clip_from_video(path, dur):
    v = VideoFileClip(str(path)).without_audio()
    v = v.subclip(0, dur) if v.duration >= dur else v.loop(duration=dur)
    v = cover(v, 1.0)
    return v.crop(x_center=v.w / 2, y_center=v.h / 2, width=W, height=H).set_position("center")


def build_scene(idx, prompt, text, style, character):
    voice = AudioFileClip(str(make_voice(text, idx)))
    dur = max(voice.duration + 0.6, 1.0)
    own = ROOT / "clips" / f"scene_{idx + 1}.mp4"
    if own.exists():
        visual = clip_from_video(own, dur)
    else:
        visual = animate_still(make_image(prompt, style, character, idx), dur, idx)
    cap = (ImageClip(caption_array(text), transparent=True)
           .set_duration(dur).set_position(("center", int(H * 0.66))))
    scene = CompositeVideoClip([visual, cap], size=(W, H)).set_duration(dur)
    return scene.set_audio(voice).crossfadein(0.25)


def main():
    style, character, scenes = read_story()
    clips = []
    for i, (p, t) in enumerate(scenes):
        print(f"مشهد {i + 1}/{len(scenes)}")
        clips.append(build_scene(i, p, t, style, character))

    final = concatenate_videoclips(clips, method="compose")

    music = ROOT / "assets" / "music.mp3"
    if music.exists():
        try:
            bg = AudioFileClip(str(music)).volumex(0.10)
            if bg.duration < final.duration:
                bg = bg.audio_loop(duration=final.duration)
            bg = bg.subclip(0, final.duration).audio_fadeout(2)
            final = final.set_audio(CompositeAudioClip([final.audio, bg]))
        except Exception as e:
            print("تجاهل الموسيقى:", e)

    final.write_videofile(
        str(OUT / "final.mp4"), fps=FPS, codec="libx264", audio_codec="aac",
        preset="medium", threads=4,
        ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "20"],
    )
    print("تم:", OUT / "final.mp4")


if __name__ == "__main__":
    main()
