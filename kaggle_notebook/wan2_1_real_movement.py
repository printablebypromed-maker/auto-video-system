"""
V7 - Kaggle Notebook: Wan 2.1 Real Movement
Run this on Kaggle with GPU P100/T4 (30h/week free)

This notebook:
1. Reads images from GitHub raw URLs (Flux seed 12345, same face)
2. Generates 5s video with Wan 2.1 1.3B: mouth moving, eyes blinking,
   hair moving, legs walking
3. Outputs to /kaggle/working/output/ for download
"""
import os
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote
import requests
import torch
from diffusers import DiffusionPipeline
from PIL import Image

OUTPUT_DIR = Path("/kaggle/working/output")
IMG_DIR = Path("/kaggle/working/images")
TMP_DIR = Path("/kaggle/working/tmp")
for d in (OUTPUT_DIR, IMG_DIR, TMP_DIR):
    d.mkdir(parents=True, exist_ok=True)

GITHUB_REPO = os.getenv("GITHUB_REPO", "printablebypromed-maker/auto-video-system")
GITHUB_RAW = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"
SEED = 12345


def download_image(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 20000:
        return dest
    r = requests.get(url, timeout=240)
    if r.status_code == 200:
        dest.write_bytes(r.content)
    return dest


def load_wan2_1():
    """Load Wan 2.1 1.3B video generation model."""
    print("Loading Wan 2.1 1.3B model...")
    pipe = DiffusionPipeline.from_pretrained(
        "Wan-AI/Wan2.1-T2V-14B-Diffusers",
        torch_dtype=torch.float16,
        variant="fp16",
        use_safetensors=True,
    ).to("cuda")
    return pipe


def generate_video_with_wan2_1(pipe, image_path, prompt, duration_sec=5, out_path="output.mp4"):
    """
    Generate 5-second video from image + prompt with full body movement.
    Wan 2.1 does image-to-video or text-to-video.
    """
    print(f"Generating video: {prompt[:80]}...")
    result = pipe(
        prompt=prompt,
        num_inference_steps=20,
        num_frames=duration_sec * 30,  # 30fps
        guidance_scale=7.5,
        width=512,
        height=512,
    )
    frames = result.frames[0] if hasattr(result, "frames") else result.images
    import cv2
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, 30, (512, 512))
    for frame in frames:
        writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    writer.release()
    return out_path


def main():
    # Load story from GitHub raw
    story_url = f"{GITHUB_RAW}/story.txt"
    r = requests.get(story_url, timeout=30)
    story_text = r.text if r.status_code == 200 else ""

    scenes = []
    for line in story_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 2:
                scenes.append({"prompt": parts[0], "text": parts[1], "keyword": parts[2] if len(parts) > 2 else ""})

    if not scenes:
        print("No scenes found in story.txt")
        return

    pipe = load_wan2_1()

    for i, scene in enumerate(scenes):
        prompt = scene["prompt"]
        text = scene["text"]
        keyword = scene["keyword"]

        # Download source image from GitHub
        img_url = f"{GITHUB_RAW}/scripts/output/images/scene_{i+1}.jpg"
        img_path = IMG_DIR / f"scene_{i+1}.jpg"
        download_image(img_url, img_path)

        # Full body movement prompt
        full_prompt = (
            f"{prompt}, full body, cinematic, photorealistic, "
            f"mouth moving, eyes blinking, hair moving, legs walking, "
            f"natural motion, 4k, detailed faces"
        )

        out = OUTPUT_DIR / f"scene_{i+1}.mp4"
        try:
            generate_video_with_wan2_1(pipe, img_path, full_prompt, duration_sec=5, out_path=str(out))
            print(f"Scene {i+1} video saved: {out}")
        except Exception as e:
            print(f"Scene {i+1} failed: {e}")

    print("All scenes done. Download /kaggle/working/output/*.mp4")


if __name__ == "__main__":
    main()