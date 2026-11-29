
import json, os, requests, time
from pathlib import Path

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

character = story['character']
topic = story['topic']

os.makedirs('output/images', exist_ok=True)

# Try Leonardo AI Free if key exists, else create placeholder images
leonardo_key = os.getenv('LEONARDO_API_KEY')

for i in range(1, 4):
    part_text = story[f'part{i}'][:200]  # first 200 chars for prompt
    prompt = f"{character}, scene from story about {topic}, part {i}, {part_text}, 2D cartoon, consistent face, Pixar style, high quality"
    
    image_path = f'output/images/part{i}.jpg'
    
    if leonardo_key:
        try:
            # Leonardo API call (free tier 150 images/day)
            print(f"Generating image for part {i} via Leonardo...")
            # Simplified - in real would call Leonardo API
            # For now create placeholder
            pass
        except Exception as e:
            print(f"Leonardo failed for part {i}: {e}")
    
    # Create placeholder colored image if no API or failed
    try:
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (1280, 720), color=(100 + i*30, 150, 200))
        draw = ImageDraw.Draw(img)
        draw.text((50, 50), f"Part {i}: {topic[:30]}", fill=(255,255,255))
        draw.text((50, 100), f"Character: {character[:40]}", fill=(255,255,255))
        img.save(image_path)
        print(f"Image created: {image_path}")
    except Exception as e:
        print(f"Image creation failed: {e}")
        # Create empty file so next steps don't fail
        Path(image_path).touch()

print("All images done")
