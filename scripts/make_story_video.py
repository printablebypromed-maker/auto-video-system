"""
V6 Ultimate Free
================
خلفية فيديو متحركة حقيقية (Pixabay)  +  نفس وجه البطل (Flux seed ثابت)
+  حركة فم اختيارية (Wav2Lip / SadTalker)  +  حركة كاميرا 3D/Parallax
+  صوت (edge-tts)  +  ترجمة عربية  ->  output/final.mp4

story.txt format:
    #style: ...
    #character: ...
    prompt | narration | background keyword

Environment variables:
    SEED              رقم البذرة لتثبيت الوجه (default 12345)
    PIXABAY_API_KEY   مفتاح Pixabay Videos
    SCENE_SECONDS     مدة كل مشهد بالثواني (0 = تلقائي حسب الصوت)
    LIPSYNC_CMD       أمر خارجي لتحريك الفم، يستخدم {face} {wav} {out}
    VOICE             صوت edge-tts (default ar-SA-HamedNeural)
    VIDEO_W/H/FPS     أبعاد ومعدل الإطارات
"""
import asyncio
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from moviepy.audio.AudioClip import AudioClip
from moviepy.editor import (
    AudioFileClip, CompositeAudioClip, CompositeVideoClip, ImageClip,
    VideoFileClip, concatenate_videoclips,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
IMG = OUT / "images"
TMP = OUT / "tmp"
BG = OUT / "backgrounds"
for d in (OUT, IMG, TMP, BG):
    d.mkdir(parents=True, exist_ok=True)

W = int(os.getenv("VIDEO_W", 1080))
H = int(os.getenv("VIDEO_H", 1920))
FPS = int(os.getenv("VIDEO_FPS", 30))
VOICE = os.getenv("VOICE", "ar-SA-HamedNeural")
SEED = int(os.getenv("SEED", "12345"))
IMG_MODEL = os.getenv("IMG_MODEL", "flux")
PIXABAY_KEY = os.getenv("PIXABAY_API_KEY", "58901553-4cbbc38b89add51a7c2a")
SCENE_SECONDS = float(os.getenv("SCENE_SECONDS", "0"))

LATIN_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
ARABIC_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS


# ------------------------------------------------------------------ القصة
def read_story():
    style, character, scenes = "", "", []
    for raw in (ROOT / "story.txt").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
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
            parts = [p.strip() for p in line.split("|")]
            prompt = parts[0]
            text = parts[1] if len(parts) > 1 else ""
            keyword = parts[2] if len(parts) > 2 else ""
            if prompt and text:
                scenes.append((prompt, text, keyword))
    if not scenes:
        sys.exit("story.txt لا يحتوي مشاهد بالصيغة: وصف | جملة | كلمة_مفتاحية")
    return style, character, scenes


# ------------------------------------------------------------------ الصور
def make_image(prompt, style, character, idx):
    """Pollinations Flux - نفس seed في كل المشاهد => نفس الوجه."""
    dest = IMG / f"scene_{idx + 1}.jpg"
    if dest.exists() and dest.stat().st_size > 20_000:
        return dest
    full = ". ".join(x for x in (character, prompt, style) if x)
    url = (f"https://image.pollinations.ai/prompt/{quote(full)}"
           f"?seed={SEED}&width={W}&height={H}&model={IMG_MODEL}&nologo=true")
    for attempt in range(1, 6):
        try:
            r = requests.get(url, timeout=240)
            ctype = r.headers.get("content-type", "")
            if r.status_code == 200 and ctype.startswith("image") and len(r.content) > 20_000:
                dest.write_bytes(r.content)
                print(f"  صورة {idx + 1} جاهزة ({len(r.content) // 1024} KB)")
                time.sleep(16)  # حد الطلبات المجهولة ~15 ثانية
                return dest
            print(f"  محاولة {attempt}: status={r.status_code} type={ctype}")
        except requests.RequestException as e:
            print(f"  محاولة {attempt}: {e}")
        time.sleep(20 * attempt)
    sys.exit(f"فشل توليد صورة المشهد {idx + 1}")


# ------------------------------------------------------- خلفية فيديو Pixabay
def _pick_video(hit):
    vids = hit.get("videos") or {}
    for name in ("large", "medium", "small", "tiny"):
        v = vids.get(name) or {}
        url = v.get("url")
        if url and int(v.get("width") or 0) >= 640:
            return url
    return None


def fetch_background(keyword, idx):
    """يجيب أول فيديو متحرك مناسب من Pixabay وينزّله (مع تخزين مؤقت)."""
    dest = BG / f"bg_{idx + 1}.mp4"
    if dest.exists() and dest.stat().st_size > 150_000:
        return dest
    if not keyword or not PIXABAY_KEY:
        return None

    hits = []
    for orientation in ("vertical", "horizontal"):
        try:
            r = requests.get(
                "https://pixabay.com/api/videos/",
                params={"key": PIXABAY_KEY, "q": keyword, "per_page": 3,
                        "video_type": "film", "safesearch": "true",
                        "orientation": orientation},
                timeout=60,
            )
            if r.status_code != 200:
                print(f"  pixabay status={r.status_code} {r.text[:120]}")
                continue
            hits = r.json().get("hits") or []
            if hits:
                break
        except requests.RequestException as e:
            print("  pixabay err:", e)
    if not hits:
        print(f"  لا توجد خلفية متحركة لـ '{keyword}'، سنستخدم ضبابية الصورة")
        return None

    for hit in hits:
        url = _pick_video(hit)
        if not url:
            continue
        try:
            with requests.get(url, stream=True, timeout=180) as r:
                if r.status_code != 200:
                    continue
                with open(dest, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
            if dest.stat().st_size > 150_000:
                print(f"  خلفية متحركة {idx + 1}: {keyword} "
                      f"({dest.stat().st_size // 1024} KB)")
                return dest
            dest.unlink(missing_ok=True)
        except requests.RequestException as e:
            print("  تنزيل الخلفية فشل:", e)
    return None


def cover_pil(path, w, h):
    im = Image.open(path).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), RESAMPLE)
    left, top = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((left, top, left + w, top + h))


# ------------------------------------------------------------------ الصوت
async def _tts(text, dest):
    import edge_tts
    await edge_tts.Communicate(text, VOICE).save(str(dest))


def make_voice(text, idx):
    dest = TMP / f"voice_{idx + 1}.mp3"
    asyncio.run(_tts(text, dest))
    return dest


def pad_audio(clip, dur):
    """يمدّ الصوت بالصمت حتى المدة المطلوبة."""
    if clip.duration >= dur - 0.05:
        return clip
    n = getattr(clip, "nchannels", 1) or 1
    frame = (lambda t: 0.0) if n == 1 else (lambda t: [0.0, 0.0])
    silence = AudioClip(frame, duration=dur - clip.duration, fps=clip.fps or 44100)
    return CompositeAudioClip([clip, silence.set_start(clip.duration)])


# ------------------------------------------------------- تحريك الفم (اختياري)
def try_lipsync(face, wav, idx, dur):
    """
    يشغّل Wav2Lip/SadTalker إذا كانت البيئة جاهزة عبر متغير LIPSYNC_CMD.
    مثال:
        LIPSYNC_CMD="python /opt/Wav2Lip/inference.py --checkpoint_path /opt/w2l.pth
                     --face {face} --audio {wav} --outfile {out}"
    يشتغل على GPU فقط. على GitHub Actions (CPU) يرجع None تلقائياً.
    """
    out = TMP / f"lip_{idx + 1}.mp4"
    if out.exists() and out.stat().st_size > 10_000:
        return out
    cmd_tpl = os.getenv("LIPSYNC_CMD", "").strip()
    if not cmd_tpl:
        return None
    cmd = cmd_tpl.format(face=str(face), wav=str(wav), out=str(out))
    print("  محاولة تحريك الفم...")
    try:
        subprocess.run(cmd, shell=True, check=True, timeout=7200)
    except (subprocess.SubprocessError, OSError) as e:
        print("  lip-sync فشل (سيعود Ken Burns):", e)
        return None
    return out if out.exists() and out.stat().st_size > 10_000 else None


# ----------------------------------------------------- الطبقات والحركة 3D
def background_layer(bg_path, img_path, dur, idx):
    """فيديو خلفية متحرك مع زوم بطيء + انزلاق (parallax)."""
    base = None
    if bg_path is not None:
        try:
            base = VideoFileClip(str(bg_path)).without_audio()
            if base.duration < dur:
                base = base.loop(duration=dur)
            else:
                base = base.subclip(0, dur)
        except Exception as e:
            print("  تعذّر فتح فيديو الخلفية:", e)
            base = None

    if base is None:
        # ضبابية الصورة نفسها كخلفية + حركة كاميرا
        blurred = TMP / f"bgblur_{idx + 1}.jpg"
        if not blurred.exists():
            im = cover_pil(str(img_path), W, H).filter(ImageFilter.GaussianBlur(28))
            im.save(blurred, quality=88)
        base = ImageClip(str(blurred)).set_duration(dur)

    s = max(W / base.w, H / base.h) * 1.14
    base = base.resize(s)
    ex = max((base.w - W) / 2, 1)
    ey = max((base.h - H) / 2, 1)
    d = 1 if idx % 2 == 0 else -1
    zoom = 1.0 + 0.02
    base = base.resize(lambda t: 1.0 + (zoom - 1.0) * min(t / dur, 1.0))
    base = base.set_position(
        lambda t: (-ex + d * ex * 0.55 * min(t / dur, 1.0), -ey)
    )
    return base.set_duration(dur)


def _rounded_mask(w, h, radius=48, feather=26):
    m = Image.new("L", (w + 2 * feather, h + 2 * feather), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        (feather, feather, feather + w, feather + h), radius=radius, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(feather * 0.5))
    return np.array(m, dtype=float) / 255.0


def character_layer(img_path, dur, idx):
    """البطل كطبقة أمامية بحواف ناعمة، مع انزلاق معاكس للخلفية (3D parallax)."""
    cw, ch = int(W * 0.90), int(H * 0.56)
    card = np.array(cover_pil(str(img_path), cw, ch))
    mask = _rounded_mask(cw, ch)

    clip = (ImageClip(card, duration=dur)
            .set_position(("center", int(H * 0.14)))
            .set_mask(ImageClip(mask, ismask=True, duration=dur)))

    d = -1 if idx % 2 == 0 else 1
    drift = int(H * 0.012)
    clip = clip.set_position(
        lambda t, p=clip.pos: (p[0], p[1] + d * drift * min(t / dur, 1.0))
    ) if False else clip.on_color(size=(W, H), color=(0, 0, 0), pos=("center", int(H * 0.14)))
    return clip.set_duration(dur)


def lip_layer(path, dur):
    """مقطع Wav2Lip جاهز -> إطاره فوق الخلفية."""
    v = VideoFileClip(str(path)).without_audio()
    if v.duration < dur:
        v = v.loop(duration=dur)
    else:
        v = v.subclip(0, dur)
    s = min((W * 0.86) / v.w, (H * 0.5) / v.h)
    v = v.resize(s)
    return v.set_position(("center", int(H * 0.17))).set_duration(dur)


# ------------------------------------------------------------------ الترجمة
def load_font(size, arabic=False):
    for p in (ARABIC_FONTS if arabic else LATIN_FONTS):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def shape(text):
    if ARABIC_RE.search(text):
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    return text


def caption_array(text):
    is_ar = bool(ARABIC_RE.search(text))
    font = load_font(int(W * 0.060), arabic=is_ar)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    max_w, lines, cur = int(W * 0.84), [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if probe.textlength(shape(trial), font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)

    lh = int(font.size * 1.5)
    img = Image.new("RGBA", (W, lh * len(lines) + 44), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        s = shape(line)
        x = (W - draw.textlength(s, font=font)) / 2
        draw.text((x, 22 + i * lh), s, font=font, fill="white",
                  stroke_width=6, stroke_fill="black")
    return np.array(img)


# ------------------------------------------------------------------ المشهد
def build_scene(idx, prompt, text, keyword, style, character):
    face = make_image(prompt, style, character, idx)
    wav = make_voice(text, idx)
    voice = AudioFileClip(str(wav))

    dur = voice.duration + 0.9
    if SCENE_SECONDS > 0:
        dur = max(dur, SCENE_SECONDS)
        if voice.duration < SCENE_SECONDS - 3:
            print(f"  تنبيه: المشهد {idx + 1} فيه {SCENE_SECONDS - voice.duration:.0f}ث صمت")

    bg = fetch_background(keyword, idx)
    layers = [background_layer(bg, face, dur, idx)]

    lip = try_lipsync(face, wav, idx, dur)
    layers.append(lip_layer(lip, dur) if lip else character_layer(face, dur, idx))

    layers.append(
        ImageClip(caption_array(text), transparent=True)
        .set_duration(dur)
        .set_position(("center", int(H * 0.735)))
    )

    scene = CompositeVideoClip(layers, size=(W, H)).set_duration(dur)
    return scene.set_audio(pad_audio(voice, dur)).crossfadein(0.3)


def main():
    style, character, scenes = read_story()
    print(f"عدد المشاهد: {len(scenes)} | seed={SEED} | "
          f"مدة المشهد: {'تلقائي' if SCENE_SECONDS == 0 else f'{SCENE_SECONDS}ث'}")

    clips = []
    for i, (prompt, text, keyword) in enumerate(scenes):
        print(f"\n=== مشهد {i + 1}/{len(scenes)} ===")
        clips.append(build_scene(i, prompt, text, keyword, style, character))

    try:
        final = concatenate_videoclips(clips, method="chain")
    except Exception as e:
        print("chain فشل، نستعمل compose:", e)
        final = concatenate_videoclips(clips, method="compose")

    music = ROOT / "assets" / "music.mp3"
    if music.exists():
        try:
            bgm = AudioFileClip(str(music)).volumex(0.10)
            if bgm.duration < final.duration:
                bgm = bgm.audio_loop(duration=final.duration)
            bgm = bgm.subclip(0, final.duration).audio_fadeout(2)
            final = final.set_audio(CompositeAudioClip([final.audio, bgm]))
        except Exception as e:
            print("تجاهل الموسيقى:", e)

    print(f"\nالمدة النهائية: {final.duration / 60:.1f} دقيقة - بدء الرندر...")
    final.write_videofile(
        str(OUT / "final.mp4"), fps=FPS, codec="libx264", audio_codec="aac",
        preset="medium", threads=4,
        ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "20"],
    )
    print("تم:", OUT / "final.mp4")


if __name__ == "__main__":
    main()
