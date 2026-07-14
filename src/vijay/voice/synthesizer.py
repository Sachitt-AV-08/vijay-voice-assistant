"""Text-to-speech — edge-tts primary, pyttsx3 fallback, print final fallback."""

import asyncio, hashlib, os, shutil, subprocess, threading, sys
from pathlib import Path
from typing import Optional

from vijay.config import VIJAVConfig, get_config

_CACHE_DIR = Path.home() / ".vijay_tts_cache"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)
_MAX_CACHE = 200


class Synthesizer:
    def __init__(self, config: Optional[VIJAVConfig] = None, voice: str = ""):
        cfg = config or get_config()
        self.voice = voice or cfg.edge_tts_voice
        self._lock = threading.Lock()

    def _cache_key(self, text: str) -> str:
        return hashlib.md5((self.voice + text).encode()).hexdigest()

    def _mp3_cache_path(self, key: str) -> Path:
        return _CACHE_DIR / f"{key}.mp3"

    def speak(self, text: str, play: bool = True) -> Optional[bytes]:
        if not text:
            return None
        key = self._cache_key(text)
        cached = self._mp3_cache_path(key)
        if cached.exists():
            audio_bytes = cached.read_bytes()
        else:
            audio_bytes = self._generate(text)
            if audio_bytes:
                with self._lock:
                    cached.write_bytes(audio_bytes)
                    self._trim_cache()
        if play and audio_bytes:
            self._play(audio_bytes)
        return audio_bytes

    async def _generate_async(self, text: str) -> bytes:
        import edge_tts
        communicate = edge_tts.Communicate(text, self.voice)
        return b"".join([
            chunk["data"] async for chunk in communicate.stream()
            if chunk["type"] == "audio"
        ])

    def _generate(self, text: str) -> Optional[bytes]:
        try:
            return asyncio.run(asyncio.wait_for(self._generate_async(text), timeout=15))
        except Exception:
            return self._generate_pyttsx3(text)

    def _generate_pyttsx3(self, text: str) -> Optional[bytes]:
        try:
            import pyttsx3
            import io
            import wave
            engine = pyttsx3.init()
            engine.setProperty('rate', 180)
            temp_path = _CACHE_DIR / f"_pyttsx3_{self._cache_key(text)}.wav"
            engine.save_to_file(text, str(temp_path))
            engine.runAndWait()
            if temp_path.exists():
                data = temp_path.read_bytes()
                temp_path.unlink(missing_ok=True)
                return data
            return None
        except Exception:
            print(f"[tts] pyttsx3 fallback failed, printing instead", file=sys.stderr)
            print(f"[VIJAY] {text}")
            return None

    def _play(self, audio_bytes: bytes):
        if os.name != "nt":
            return
        is_wav = audio_bytes[:4] == b"RIFF"
        suffix = ".wav" if is_wav else ".mp3"
        tmp = _CACHE_DIR / f"_play_{self._cache_key('')}{suffix}"
        with self._lock:
            tmp.write_bytes(audio_bytes)
        if not is_wav:
            ffmpeg = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
            if ffmpeg:
                wav_tmp = tmp.with_suffix(".wav")
                try:
                    subprocess.run(
                        [ffmpeg, "-y", "-i", str(tmp), str(wav_tmp)],
                        capture_output=True, timeout=30
                    )
                    tmp = wav_tmp
                except Exception:
                    pass
        import winsound
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
            winsound.PlaySound(str(tmp), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            os.startfile(tmp)
        threading.Timer(5.0, lambda: tmp.unlink(missing_ok=True)).start()

    def _trim_cache(self):
        files = sorted(_CACHE_DIR.glob("*.mp3"),
                       key=lambda f: f.stat().st_mtime)
        while len(files) > _MAX_CACHE:
            files[0].unlink(missing_ok=True)
            files = files[1:]

    def stop(self):
        if os.name == "nt":
            import winsound
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass

    def speak_sentences(self, text: str):
        if not text:
            return
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        for sentence in sentences:
            s = sentence.strip()
            if s:
                self.speak(s, play=True)
