"""Microphone input and gap-free speaker output (sounddevice / PortAudio)."""

from __future__ import annotations

import queue
import threading
import time
from collections import deque
from typing import Callable

import numpy as np

from .vad import CHUNK, SAMPLE_RATE


def resample(audio: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    if src_rate == dst_rate or len(audio) == 0:
        return audio
    n = int(round(len(audio) * dst_rate / src_rate))
    x_old = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=n, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(audio.dtype)


class EchoGuard:
    """Match mic frames against recent rendered audio, including Bluetooth delay."""

    def __init__(self, rate):
        self.rate = rate
        self.limit = int(rate * 0.8)
        self.frames = deque()
        self.samples = 0
        self.matches = deque(maxlen=6)
        self.lock = threading.Lock()
        self.last = float("-inf")

    def record(self, output, audible):
        # The audio callback only copies a block. Analysis runs on the mic thread.
        now = time.monotonic()
        if not audible and now - self.last > 0.8:
            return
        with self.lock:
            if now - self.last > 0.8:
                self.frames.clear()
                self.samples = 0
            if audible:
                self.last = now
            self.frames.append(output.copy())
            self.samples += len(output)
            while self.samples - len(self.frames[0]) >= self.limit:
                self.samples -= len(self.frames.popleft())

    def filter(self, chunk):
        if time.monotonic() - self.last > 0.8:
            self.matches.clear()
            return chunk
        self.matches.append(self._matches(chunk))
        if sum(self.matches) >= 3 and self.matches[-1]:
            return np.zeros_like(chunk)
        return chunk

    def _matches(self, chunk):
        if time.monotonic() - self.last > 0.8:
            return False
        with self.lock:
            frames = tuple(self.frames)
        if not frames:
            return False
        ref = resample(np.concatenate(frames), self.rate, SAMPLE_RATE)
        n = len(chunk)
        if len(ref) < n:
            return False
        mic = np.diff(chunk.astype(np.float32))
        ref = np.diff(ref)
        n = len(mic)
        power = float(mic @ mic)
        if power < n * 16:
            return False

        # Normalized cross-correlation over every possible delay in the buffer.
        # The valid region is unaffected by circular wraparound.
        size = 1 << (len(ref) - 1).bit_length()
        cross = np.fft.irfft(np.fft.rfft(ref, size) * np.fft.rfft(mic, size).conj(), size)
        sums = np.cumsum(np.r_[0., ref * ref], dtype=np.float64)
        energies = sums[n:] - sums[:-n]
        scores = np.abs(cross[:len(energies)]) / np.sqrt(power * np.maximum(energies, 1e-6))
        lag = int(scores.argmax())
        return scores[lag] >= 0.72


class Player:
    """Plays queued audio chunks back to back. stop() silences it at once (for barge-in)."""

    def __init__(self, sample_rate: int, device=None):
        self.sample_rate = sample_rate
        self.echo = EchoGuard(sample_rate)
        self._segments: deque[list] = deque()  # [audio, pos, on_start]
        self._lock = threading.Lock()
        self.last_sound = 0.0
        self.muted = False
        self._stream = None
        self.switch_output(device)

    @staticmethod
    def outputs():
        import sounddevice as sd

        return [(i, dev["name"]) for i, dev in enumerate(sd.query_devices())
                if dev["max_output_channels"] > 0]

    def switch_output(self, device):
        """Start the replacement before retiring the old stream. Only one drains the queue."""
        import sounddevice as sd

        def callback(outdata, frames, _time, _status):
            self._callback(stream, outdata, frames)

        stream = sd.OutputStream(
            samplerate=self.sample_rate, channels=1, dtype="float32",
            callback=callback, device=device, latency="low", blocksize=0,
        )
        try:
            name = sd.query_devices(stream.device, "output")["name"]
            stream.start()
        except Exception:
            stream.close()
            raise
        with self._lock:
            old, self._stream = self._stream, stream
            self.device = stream.device
            self.output_name = name
            self.system_default = device is None
        if old is not None:
            old.close()

    def _callback(self, stream, outdata, frames):
        out = outdata[:, 0]
        filled = 0
        with self._lock:
            if stream is not self._stream:
                out.fill(0)
                return
            while filled < frames and self._segments:
                seg = self._segments[0]
                audio, pos, on_start = seg
                if pos == 0 and on_start is not None:
                    seg[2] = None
                    try:
                        on_start()
                    except Exception:
                        pass
                n = min(frames - filled, len(audio) - pos)
                out[filled:filled + n] = audio[pos:pos + n]
                filled += n
                seg[1] = pos + n
                if seg[1] >= len(audio):
                    self._segments.popleft()
        if filled < frames:
            out[filled:] = 0.0
        self.echo.record(out, filled > 0)
        if filled:
            self.last_sound = time.monotonic()

    def play(self, audio: np.ndarray, on_start: Callable[[], None] | None = None) -> None:
        if len(audio) == 0:
            return
        with self._lock:
            if not self.muted:
                self._segments.append([audio.astype(np.float32), 0, on_start])

    def set_muted(self, muted: bool):
        with self._lock:
            self.muted = muted
            if muted:
                self._segments.clear()

    def stop(self) -> None:
        with self._lock:
            self._segments.clear()

    @property
    def busy(self) -> bool:
        with self._lock:
            return bool(self._segments)

    def wait(self, timeout: float = 60) -> None:
        end = time.monotonic() + timeout
        while self.busy and time.monotonic() < end:
            time.sleep(0.02)

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


class Microphone:
    """Delivers 32 ms int16 chunks at 16 kHz through a queue."""

    def __init__(self, device=None):
        import sounddevice as sd

        self.chunks: queue.Queue[np.ndarray] = queue.Queue()
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK,
            callback=self._callback, device=device, latency="low",
        )

    def _callback(self, indata, _frames, _time, _status):
        self.chunks.put(indata[:, 0].copy())

    def start(self) -> None:
        self._stream.start()

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()
