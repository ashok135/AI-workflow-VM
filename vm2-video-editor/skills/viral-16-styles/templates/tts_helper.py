import sys
from pathlib import Path
sys.path.insert(0, "/data/workspace/video-editor")
from tts_and_qc import synthesize_tts_with_fallback


async def synth_beat(wav_path: str, text: str, voice: str, rate: str, sr: int = 24000):
    dur, words, engine = await synthesize_tts_with_fallback(
        text, Path(wav_path), None, voice=voice, rate=rate, target_sr=sr
    )
    beat_words = [
        {"word": w["text"], "local_start": w["start"], "local_end": w["end"]}
        for w in words
    ]
    return wav_path, dur, beat_words
