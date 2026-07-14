"""Speech-to-text — Whisper-based transcription, config-driven."""

import threading
from typing import Optional

import numpy as np

from vijay.config import VIJAVConfig, get_config


class Transcriber:
    def __init__(self, config: Optional[VIJAVConfig] = None):
        cfg = config or get_config()
        self.model_name = cfg.whisper_model
        self.device = cfg.whisper_device
        self._model = None
        self._processor = None
        self._backend = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            self._backend = "broken"
            try:
                import whisper
                self._model = whisper.load_model(self.model_name, device=self.device)
                self._backend = "whisper"
            except Exception:
                try:
                    from transformers import WhisperForConditionalGeneration, WhisperProcessor
                    model_id = f"openai/whisper-{self.model_name}"
                    self._model = WhisperForConditionalGeneration.from_pretrained(model_id)
                    self._processor = WhisperProcessor.from_pretrained(model_id)
                    self._backend = "transformers"
                except Exception as e:
                    print(f"[transcriber] failed to load: {e}")

    def transcribe(self, audio: np.ndarray, samplerate: int = 16000) -> str:
        self._load()
        if self._backend == "broken":
            return ""
        if self._backend == "whisper":
            result = self._model.transcribe(audio, language="en")
            return result.get("text", "").strip()
        else:
            import torch
            inputs = self._processor(audio, sampling_rate=samplerate, return_tensors="pt")
            with torch.no_grad():
                gen = self._model.generate(inputs.input_features)
            return self._processor.batch_decode(gen, skip_special_tokens=True)[0].strip()

    def transcribe_file(self, path: str) -> str:
        import soundfile as sf
        audio, sr = sf.read(str(path))
        if sr != 16000:
            import scipy.signal
            audio = scipy.signal.resample(audio, int(len(audio) * 16000 / sr))
            sr = 16000
        return self.transcribe(audio, sr)
