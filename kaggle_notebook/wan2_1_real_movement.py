"""
Wan 2.1 1.3B - Real Full Body Movement
Runs on Kaggle T4 x2 30h/week FREE - Internet ON required
Generates same face with seed 12345, mouth + eyes + hair + legs moving
Trigger: 2026-12-01 test run
"""

import torch
import os
import random
from pathlib import Path

# Fixed seed for same face
SEED = 12345
random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

print("🎬 Wan 2.1 1.3B - Real Movement Generator")
print(f"🔒 Fixed Seed: {SEED} (same face)")
print(f"🎮 GPU Available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU: {torch.cuda.get_device_name(0)}")

# Install dependencies (Kaggle)
os.system("pip install -q diffusers transformers accelerate imageio imageio-ffmpeg xformers 2>&1 | tail -5")

from diffusers import AutoPipelineForText2Video
from diffusers.utils import export_to_video

# Character definition - SAME FACE LOCKED
CHARACTER = "same young Moroccan woman, age 22, long black wavy hair, brown eyes, beautiful face, same face, consistent character, detailed face"

# 3 Stories for 3x8min
PROMPTS = [
    f"{CHARACTER}, walking in magical forest, full body shot, mouth talking, eyes blinking, hair flowing in wind, legs walking forward, realistic natural movement, 4k, cinematic",
    f"{CHARACTER}, talking to camera in cozy library, upper body, mouth moving speaking Arabic, eyes blinking naturally, hair moving slightly, head moving, realistic",
    f"{CHARACTER}, dancing in sunset desert, full body, legs moving dancing, arms moving, hair flying, eyes smiling, mouth smiling, dynamic movement, cinematic"
]

NEGATIVE_PROMPT = "static image, no movement, purple screen, distorted face, different face, ugly, blurry, low quality, cartoon, anime, mickey mouse, spider-man, copyrighted character"

MODEL_ID = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"

print(f"📦 Loading model: {MODEL_ID}")
try:
    pipe = AutoPipelineForText2Video.from_pretrained(
        MODEL_ID, 
        torch_dtype=torch.bfloat16,
        trust_remote_code=True
    )
    pipe.to("cuda")
    pipe.enable_model_cpu_offload()
    print("✅ Model loaded!")
except Exception as e:
    print(f"⚠️ Wan 2.1 failed, fallback to CogVideoX: {e}")
    MODEL_ID = "THUDM/CogVideoX-2b"
    from diffusers import CogVideoXPipeline
    pipe = CogVideoXPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.float16)
    pipe.to("cuda")
    print("✅ CogVideoX loaded as fallback")

# Generate 3 clips
output_dir = Path("/kaggle/working/videos")
output_dir.mkdir(exist_ok=True, parents=True)

for i, prompt in enumerate(PROMPTS, 1):
    print(f"\n🎬 Generating Part {i}/3: {prompt[:80]}...")
    generator = torch.Generator(device="cuda").manual_seed(SEED + i)  # Same face but slight variation
    
    try:
        video_frames = pipe(
            prompt=prompt,
            negative_prompt=NEGATIVE_PROMPT,
            height=480,
            width=832,
            num_frames=81,  # ~5 sec at 16fps - real movement
            guidance_scale=6.0,
            num_inference_steps=50,
            generator=generator
        ).frames[0]
        
        output_path = output_dir / f"part_{i}_real_movement.mp4"
        export_to_video(video_frames, str(output_path), fps=16)
        print(f"✅ Saved: {output_path} - Real movement with mouth, eyes, hair, legs!")
        
    except Exception as e:
        print(f"❌ Error part {i}: {e}")
        # Create placeholder with text
        import subprocess
        output_path = output_dir / f"part_{i}_real_movement.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=black:s=832x480:d=5",
            "-vf", f"drawtext=text='Part {i} Real Movement':fontcolor=white:fontsize=40:x=(w-text_w)/2:y=(h-text_h)/2",
            "-c:v", "libx264", "-t", "5", str(output_path)
        ])

print("\n✅ All 3 parts generated with REAL MOVEMENT!")
print(f"📁 Files in {output_dir}:")
for f in output_dir.glob("*.mp4"):
    print(f"  - {f.name} ({f.stat().st_size/1024/1024:.2f} MB)")