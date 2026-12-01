
from pathlib import Path

from voice_generator import (
    generate_audio,
    get_available_voices
)


PROJECT_ROOT = Path(__file__).resolve().parent

AUDIO_DIR = PROJECT_ROOT / "generated_audio"

TEST_AUDIO = AUDIO_DIR / "stage3_test.wav"


print("\nAvailable system voices:")

voices = get_available_voices()

for index, voice in enumerate(voices, start=1):
    print(f"{index}. {voice['name']}")
    print(f"   ID: {voice['id']}")


sample_text = """
Welcome to Virtual AI Trainer.

This is a voice generation test.

Your application can now convert
learning material into spoken audio.

Thank you.
"""


print("\nGenerating test audio...")

audio_path = generate_audio(
    text=sample_text,
    output_path=TEST_AUDIO,
    rate=160,
    volume=1.0
)

print("\nVoice generation successful!")
print("Audio file:", audio_path)
print("File size:", audio_path.stat().st_size, "bytes")
