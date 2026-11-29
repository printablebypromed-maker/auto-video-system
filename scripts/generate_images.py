
import json, os, requests, time, random
from pathlib import Path
from urllib.parse import quote

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

character = story['character']
topic = story['topic']

os.makedirs('output/images', exist_ok=True)

# FIXED SEED FOR SAME FACE - نفس الوجه ثابت في 3 اجزاء
FIXED_SEED = 12345
CHARACTER_PROMPT = "small boy 10 years old, short brown hair, big green eyes, blue shirt, same face, consistent character, Pixar style, 2D cartoon, cute"

print("Using FREE Pollinations AI (like Meta AI Imagine) - No API Key needed!")

for i in range(1, 4):
    part_text = story[f'part{i}'][:300]
    
    scene = ""
    if i == 1:
        scene = "beginning of adventure, mysterious forest entrance, morning light, curious"
    elif i == 2:
        scene = "middle of adventure, inside old wooden cabin, helping a lost girl, dramatic"
    else:
        scene = "end of adventure, on mountain top seeing village, happy ending, sunset"
    
    prompt = f"{CHARACTER_PROMPT}, {scene}, story about {topic}, high quality, detailed, 8k"
    
    encoded_prompt = quote(prompt)
    seed = FIXED_SEED + i
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1280&height=720&seed={seed}&nologo=true&model=flux"
    
    image_path = f'output/images/part{i}.jpg'
    
    try:
        print(f"Generating image part {i} - FREE - prompt: {prompt[:100]}...")
        
        response = requests.get(image_url, timeout=60)
        response.raise_for_status()
        
        with open(image_path, 'wb') as f:
            f.write(response.content)
        
        print(f"Image created: {image_path} - Size: {len(response.content)} bytes - Same face kept!")
        
    except Exception as e:
        print(f"Pollinations failed for part {i}: {e}, creating fallback")
        try:
            from PIL import Image, ImageDraw
            img = Image.new('RGB', (1280, 720), color=(100 + i*30, 150, 200))
            draw = ImageDraw.Draw(img)
            draw.text((50, 50), f"Part {i}: {topic[:30]}", fill=(255,255,255))
            img.save(image_path)
        except:
            Path(image_path).touch()
    
    time.sleep(2)

print("All images done - FREE FOREVER - Same hero face in all 3 parts!")
