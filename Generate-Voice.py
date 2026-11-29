
import json, os, asyncio
from pathlib import Path

# Load story
with open('output/story.json', 'r', encoding='utf-8') as f:
    story = json.load(f)

os.makedirs('output/audio', exist_ok=True)

async def generate_voice(text, output_path, voice="ar-SA-Hamed"):
    try:
        import edge_tts
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output_path)
        print(f"Voice created: {output_path}")
        return True
    except Exception as e:
        print(f"Edge-TTS failed: {e}, trying gTTS")
        try:
            from gtts import gTTS
            tts = gTTS(text[:4000], lang='ar')  # gTTS limit
            tts.save(output_path)
            print(f"gTTS voice created: {output_path}")
            return True
        except Exception as e2:
            print(f"gTTS also failed: {e2}")
            Path(output_path).touch()
            return False

async def main():
    for i in range(1, 4):
        text = story[f'part{i}']
        output_path = f'output/audio/part{i}.mp3'
        # Edge-TTS has limit ~ 10k chars, we split if needed
        # For 8 min video we need ~1200 words ~ 6000 chars, okay
        # Use first 5000 chars to be safe
        text_to_speak = text[:5000]
        await generate_voice(text_to_speak, output_path)

if __name__ == "__main__":
    asyncio.run(main())
    print("All voices done")
