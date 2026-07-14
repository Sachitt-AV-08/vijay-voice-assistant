"""Audio capture — VAD-based, config-driven."""

import threading
from typing import Callable, Optional

import numpy as np

from vijay.config import VIJAVConfig, get_config


class AudioCapture:
    def __init__(self, config: Optional[VIJAVConfig] = None):
        self._config = config or get_config()
        self._running = False
        self._callback: Optional[Callable] = None
        self._stream: Optional[threading.Thread] = None
        self._audio_buffer: list = []
        self._lock = threading.Lock()
        self._silence_frames = 0
        self._is_speaking = False

    def start(self, callback: Callable):
        self._callback = callback
        self._running = True
        self._stream = threading.Thread(target=self._read_loop, daemon=True, name="audio-capture")
        self._stream.start()

    def stop(self):
        self._running = False

    def _read_loop(self):
        import sounddevice as sd
        samplerate = self._config.sample_rate
        chunk_duration = 0.05
        chunk_samples = int(samplerate * chunk_duration)
        silence_limit = int(self._config.silence_duration / chunk_duration)

        def callback(indata, frames, time_info, status):
            if not self._running:
                return
            audio = indata[:, 0]
            energy = np.sqrt(np.mean(audio ** 2))
            with self._lock:
                if energy > self._config.vad_threshold:
                    self._audio_buffer.append(audio.copy())
                    self._silence_frames = 0
                    self._is_speaking = True
                elif self._is_speaking:
                    self._audio_buffer.append(audio.copy())
                    self._silence_frames += 1
                    if self._silence_frames > silence_limit:
                        utterance = np.concatenate(self._audio_buffer)
                        self._audio_buffer.clear()
                        self._is_speaking = False
                        t = threading.Thread(
                            target=self._safe_callback,
                            args=(utterance.copy(),),
                            daemon=True
                        )
                        t.start()

        try:
            with sd.InputStream(samplerate=samplerate, channels=1,
                                blocksize=chunk_samples, callback=callback):
                while self._running:
                    threading.Event().wait(0.1)
        except sd.PortAudioError as e:
            import sys
            print(f"[capture] microphone error: {e}", file=sys.stderr)

    def _safe_callback(self, audio):
        if self._callback:
            try:
                self._callback(audio)
            except Exception as e:
                import sys
                print(f"[capture] callback error: {e}", file=sys.stderr)
