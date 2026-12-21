"""One local narrator, gentle original instrumental phrases, and beat timing."""
import asyncio
import json
import tempfile
import wave
from pathlib import Path
import sys

import numpy as np
from kokoro_onnx import Kokoro
from tts_and_qc import (KOKORO_MODEL, KOKORO_VOICES, _proportional_words,
                        _write_wav_from_f32, synthesize_tts_with_fallback, VOICE_PROFILES)

SR = 24000


def chime(track, offset, frequency, level, length):
    start = round(offset * SR)
    part = track[start:start + round(length * SR)]
    t = np.arange(len(part)) / SR
    phase = 2 * np.pi * frequency * t
    envelope = np.minimum(1, t / .018) * np.exp(-4 * t / length)
    envelope *= np.minimum(1, (len(part) / SR - t) / .035)
    part += level * envelope * (np.sin(phase) + .18 * np.sin(2 * phase))


async def andrew_tracks(beats):
    tracks = []
    voice, rate = VOICE_PROFILES['shorts']
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'speech.wav'
        for beat in beats:
            _, words, engine = await synthesize_tts_with_fallback(
                beat['narration'].strip(), wav, voice=voice, rate=rate, target_sr=SR)
            if engine != 'edge-tts':
                return []
            with wave.open(str(wav), 'rb') as f:
                samples = np.frombuffer(f.readframes(f.getnframes()), dtype='<i2').astype(np.float32) / 32768
            tracks.append((samples, words))
    return tracks


def produce(root, portrait=False):
    beats = json.loads((root / 'storyboard.json').read_text())
    if not isinstance(beats, list) or not beats:
        raise ValueError('Expected a list of narrated beats')
    tracks = []
    if portrait:
        try:
            tracks = asyncio.run(asyncio.wait_for(andrew_tracks(beats), timeout=100))
        except (asyncio.TimeoutError, OSError, wave.Error) as exc:
            print('Andrew unavailable:', exc)
    # Keep one voice throughout even when a later network request fails.
    if not tracks:
        voice = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
    narrator = VOICE_PROFILES['shorts'][0] if tracks else 'am_michael'
    chunks, words = [], []
    cursor = 0
    for i, beat in enumerate(beats):
        line = beat['narration'].strip()
        if not line:
            raise ValueError(f'Empty narration at beat {i}')
        if tracks:
            samples, boundaries = tracks[i]
            sr = SR
        else:
            samples, sr = voice.create(line, voice=narrator, speed=1.03 if portrait else .92, lang='en-us')
            boundaries = _proportional_words(line, len(samples) / SR)
        if sr != SR or not len(samples) or not np.isfinite(samples).all() or np.max(np.abs(samples)) < .001:
            raise ValueError(f'Invalid audio at beat {i}')
        pause = max(.3, min(3., float(beat.get('pause', .32 if portrait else .6))))
        start = cursor / SR
        duration = len(samples) / SR
        for word in boundaries:
            words.append(dict(word=word['text'], text=word['text'], start=start+word['start'], end=start+word['end']))
        track = np.pad(samples, (0, round(pause * SR)))
        track *= min(.75 / np.max(np.abs(samples)), .105 / np.sqrt(np.mean(samples**2)))
        # Sparse two-bar motifs alternate with quiet beats. Cues follow speech.
        if i % 2 == 0:
            for j, note in enumerate(((60,64,67,62), (57,60,65,64), (55,62,59,60))[i//2 % 3]):
                chime(track, .12 + j * .68, 440 * 2**((note-69)/12), .021, .92)
        if beat.get('cue') in ('bell', 'pop'):
            chime(track, duration, 784 if beat['cue']=='bell' else 392, .065, min(.45, pause))
        cursor += len(track)
        beat.update(start=start, speech_end=start+duration, end=cursor/SR)
        chunks.append(track)
    timing = dict(duration=cursor/SR, width=720 if portrait else 1280, height=1280 if portrait else 720, fps=24, beats=beats,
                  words=words, voice=narrator, word_timing='edge' if tracks else 'estimated')
    _write_wav_from_f32(np.concatenate(chunks), SR, root/'audio_full_mixed.wav')
    (root/'timings_full.json').write_text(json.dumps(timing))
    print(f'Narration: {cursor/SR:.1f}s, {len(beats)} beats, {narrator}')


if __name__ == '__main__':
    produce(Path(sys.argv[1]), '--portrait' in sys.argv)
