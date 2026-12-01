
from pathlib import Path

import pyttsx3


def get_available_voices():
    """Return voices installed on the local machine."""
    engine = pyttsx3.init()

    voices = []

    for voice in engine.getProperty("voices"):
        voices.append({
            "id": voice.id,
            "name": voice.name,
            "languages": voice.languages
        })

    engine.stop()
    return voices


def generate_audio(
    text,
    output_path,
    rate=160,
    volume=1.0,
    voice_id=None
):
    """
    Convert text into a WAV audio file.

    Parameters:
        text: Text to convert into speech.
        output_path: Destination WAV file path.
        rate: Speaking speed.
        volume: Volume between 0.0 and 1.0.
        voice_id: Optional installed Windows voice ID.
    """

    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    if not 80 <= rate <= 250:
        raise ValueError("Rate must be between 80 and 250.")

    if not 0.0 <= volume <= 1.0:
        raise ValueError("Volume must be between 0.0 and 1.0.")

    output_path = Path(output_path)

    if output_path.suffix.lower() != ".wav":
        raise ValueError("Output file must have a .wav extension.")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    engine = pyttsx3.init()

    engine.setProperty("rate", rate)
    engine.setProperty("volume", volume)

    if voice_id:
        engine.setProperty("voice", voice_id)

    try:
        engine.save_to_file(
            text,
            str(output_path)
        )

        engine.runAndWait()

    finally:
        engine.stop()

    if not output_path.exists():
        raise RuntimeError("Audio file was not generated.")

    if output_path.stat().st_size == 0:
        raise RuntimeError("Generated audio file is empty.")

    return output_path
