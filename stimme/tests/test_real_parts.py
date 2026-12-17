"""Uses the real Piper voice + Silero VAD (skipped if no voice is found)."""
import os
from pathlib import Path

import numpy as np
import pytest

from jarvis_stimme.audio import resample
from jarvis_stimme.tts import find_voice
from jarvis_stimme.vad import CHUNK, SileroVAD, TurnDetector

VOICE = find_voice(os.environ.get("JARVIS_TEST_VOICE"))
pytestmark = pytest.mark.skipif(VOICE is None, reason="keine Piper-Stimme gefunden")


def test_piper_voice_and_silero_detect_a_turn():
    from jarvis_stimme.tts import PiperTTS

    tts = PiperTTS(Path(VOICE))
    speech = tts.synth("Hallo Jarvis, wie wird das Wetter morgen?")
    assert len(speech) > tts.sample_rate  # more than a second of audio
    pcm = (resample(speech, tts.sample_rate, 16000) * 30000).astype(np.int16)
    audio = np.concatenate([np.zeros(8000, np.int16), pcm, np.zeros(16000, np.int16)])

    vad, det = SileroVAD(), TurnDetector(end_silence=0.6)
    kinds = []
    for i in range(0, len(audio) - CHUNK, CHUNK):
        c = audio[i:i + CHUNK]
        ev = det.feed(vad(c), c)
        if ev:
            kinds.append((ev.kind, None if ev.audio is None else len(ev.audio)))
    assert [k for k, _ in kinds] == ["start", "end"]
    assert kinds[1][1] >= len(pcm) * 0.8


@pytest.mark.parametrize("delay_ms", [80, 250, 480])
def test_delayed_piper_echo_and_interruption(delay_ms):
    from jarvis_stimme.audio import EchoGuard
    from jarvis_stimme.tts import PiperTTS

    voice = PiperTTS(Path(VOICE))
    speech = voice.synth("Hier ist Jarvis. Das ist eine ganz normale Antwort auf deine Frage. "
                         "Ich erzähle dir jetzt etwas über Berlin.")
    ref = resample(speech, voice.sample_rate, 16000)
    other = resample(voice.synth("Stopp, warte mal, ich habe eine andere Frage. "
                                 "Kannst du mir helfen?"), voice.sample_rate, 16000)
    echo = np.pad(ref, (delay_ms * 16, 0)) * 0.10
    echo += 0.38 * np.roll(echo, 94) + 0.21 * np.roll(echo, 214)
    echo += np.random.default_rng(42).normal(0, 0.0003, len(echo))
    for interrupt in (False, True):
        mic = echo.copy()
        if interrupt:
            length = min(len(other), len(mic) - 16000)
            mic[16000:16000+length] += other[:length] * 0.28
        pcm = np.clip(mic * 32767, -32768, 32767).astype(np.int16)
        guard, vad, detector = EchoGuard(voice.sample_rate), SileroVAD(), TurnDetector()
        starts = []
        for i in range(0, len(pcm)-CHUNK, CHUNK):
            a = round(i * voice.sample_rate / 16000)
            b = round((i+CHUNK) * voice.sample_rate / 16000)
            block = speech[a:b]
            if len(block):
                guard.record(block, True)
            frame = guard.filter(pcm[i:i+CHUNK])
            event = detector.feed(vad(frame), frame, threshold=0.85, min_speech_chunks=11)
            if event and event.kind == "start":
                starts.append(i)
        assert bool(starts) == interrupt
        if starts:
            assert starts[0] >= 16000
