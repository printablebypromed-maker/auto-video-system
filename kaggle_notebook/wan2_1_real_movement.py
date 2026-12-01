"""
Wan 2.1 1.3B - Real Full Body Movement  (T4-optimized)
Runs on Kaggle T4 GPU. Internet ON required.
Same face via seed 12345. Outputs to /kaggle/working/videos/ (downloaded as kernel output).
"""

import os
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

import torch
import random
import traceback
from pathlib import Path

SEED = 12345
random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

print("🎬 Wan 2.1 1.3B - Real Movement Generator (T4 optimized)")
print(f"🔒 Seed: {SEED}")
print(f"🎮 CUDA: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"VRAM: {torch.cuda.get_device_properties(0).total_memory/1024**3:.1f} GB")

# --- Install deps ---
os.system("pip install -q --upgrade 'diffusers>=0.33.0' transformers accelerate imageio imageio-ffmpeg ftfy sentencepiece 2>&1 | tail -5")

from diffusers import AutoPipelineForText2Video
from diffusers.utils import export_to_video

CHARACTER = ("same young Moroccan woman, age 22, long black wavy hair, brown eyes, "
             "beautiful consistent face, same face, detailed face, photorealistic")

PROMPTS = [
    f"{CHARACTER}, walking in magical forest, full body shot, legs walking forward, feet moving, "
    f"mouth talking lips moving, eyes blinking naturally, hair flowing in wind, realistic natural movement, 4k, cinematic",

    f"{CHARACTER}, talking to camera in cozy library, upper body, mouth moving speaking, "
    f"lips moving, eyes blinking naturally, hair moving slightly, head moving, realistic motion, cinematic",

    f"{CHARACTER}, dancing in sunset desert, full body, legs dancing, arms swinging, "
    f"hair flying, eyes smiling, mouth smiling, dynamic realistic movement, cinematic",
]

NEGATIVE_PROMPT = ("static image, no movement, frozen, distorted face, different face, extra limbs, "
                   "ugly, blurry, low quality, cartoon, anime, watermark, text")

output_dir = Path("/kaggle/working/videos")
output_dir.mkdir(exist_ok=True, parents=True)

def build_pipe():
    """Try Wan 2.1 first, then CogVideoX fallback. float16 for T4."""
    try:
        print("📦 Loading Wan2.1-T2V-1.3B ...")
        p = AutoPipelineForText2Video.from_pretrained(
            "Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
            torch_dtype=torch.float16,
            variant="fp16",
        )
        p.enable_model_cpu_offload()
        try:
            p.vae.enable_tiling()
        except Exception:
            pass
        try:
            p.enable_vae_slicing()
        except Exception:
            pass
        print("✅ Wan 2.1 loaded")
        return p, "wan"
    except Exception as e:
        print(f"⚠️ Wan load failed: {e}")
        traceback.print_exc()

    print("📦 Falling back to CogVideoX-2b ...")
    from diffusers import CogVideoXPipeline
    p = CogVideoXPipeline.from_pretrained("THUDM/CogVideoX-2b", torch_dtype=torch.float16)
    p.enable_model_cpu_offload()
    print("✅ CogVideoX loaded")
    return p, "cog"

pipe, kind = build_pipe()

for i, prompt in enumerate(PROMPTS, 1):
    out_path = output_dir / f"part_{i}_real_movement.mp4"
    if out_path.exists() and out_path.stat().st_size > 10000:
        print(f"⏭️ Part {i} already exists, skipping")
        continue

    print(f"\n🎬 Part {i}/3: {prompt[:70]}...")
    gen = torch.Generator(device="cuda").manual_seed(SEED + i)
    try:
        kwargs = dict(
            prompt=prompt,
            negative_prompt=NEGATIVE_PROMPT,
            num_inference_steps=30,
            generator=gen,
        )
        if kind == "wan":
            kwargs.update(height=480, width=832, num_frames=81)  # ~5s @16fps
        else:
            kwargs.update(num_frames=49)

        frames = pipe(**kwargs).frames[0]
        export_to_video(frames, str(out_path), fps=16)
        print(f"✅ Saved {out_path} ({out_path.stat().st_size/1024/1024:.2f} MB)")
    except Exception as e:
        print(f"❌ Part {i} failed: {e}")
        traceback.print_exc()
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass

print("\n📁 Output files:")
for f in sorted(output_dir.glob("*.mp4")):
    print(f"  - {f.name}  {f.stat().st_size/1024/1024:.2f} MB")

n_ok = len(list(output_dir.glob("*.mp4")))
print(f"\n✅ DONE. {n_ok}/3 videos generated.")
if n_ok == 0:
    raise SystemExit("No videos generated - check logs above for the real error")
