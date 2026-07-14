"""Voice pipeline — EventBus-driven, config-aware, with MemoryService."""

import queue
import threading
import time
from typing import Optional

from vijay.config import VIJAVConfig, get_config
from vijay.core.bus import EventType, get_event_bus, emit
from vijay.core.capabilities import ToolExecutor, get_executor
from vijay.core.engine import MultiEngine
from vijay.core.memory import MemoryService
from vijay.core.router import route
from vijay.voice.capture import AudioCapture
from vijay.voice.transcriber import Transcriber
from vijay.voice.synthesizer import Synthesizer
from vijay.voice.wake import WakeWordDetector


class VoicePipeline:
    def __init__(self, config: Optional[VIJAVConfig] = None):
        self._config = config or get_config()
        self.capture = AudioCapture(config=self._config)
        self.transcriber = Transcriber(config=self._config)
        self.synthesizer = Synthesizer(config=self._config)
        self.wake = WakeWordDetector(config=self._config)
        self.memory = MemoryService(config=self._config)
        self.executor = ToolExecutor(config=self._config)
        self.engine = MultiEngine(config=self._config)
        self.engine.discover()
        self._cmd_queue: queue.Queue = queue.Queue(maxsize=1)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._cmd_worker_thread: Optional[threading.Thread] = None
        self._bus = get_event_bus()

    def start(self):
        if self._running:
            return
        self._running = True
        self.memory.start()
        self._cmd_worker_thread = threading.Thread(target=self._cmd_worker, daemon=True, name="cmd-worker")
        self._cmd_worker_thread.start()
        self._bus.subscribe(EventType.VOICE_COMMAND_END, self._on_command_end)
        self._thread = threading.Thread(target=self._loop, daemon=True, name="voice-pipeline")
        self._thread.start()

    def stop(self):
        self._running = False
        self.memory.stop()
        self.capture.stop()
        self._bus.unsubscribe(EventType.VOICE_COMMAND_END, self._on_command_end)
        for t in (self._cmd_worker_thread, self._thread):
            if t and t.is_alive():
                t.join(timeout=2.0)

    def _loop(self):
        emit(EventType.STATUS_CHANGE, {"component": "voice", "status": "listening"})
        self.wake.start(callback=self._on_wake)
        self.capture.start(callback=self._on_audio)
        while self._running:
            time.sleep(0.1)

    def _on_audio(self, audio):
        expected = int(self._config.sample_rate * self._config.min_audio_duration)
        if len(audio) < expected:
            return
        emit(EventType.VOICE_STT_START, {})
        text = self.transcriber.transcribe(audio)
        emit(EventType.VOICE_STT_RESULT, {"text": text})
        if not text or len(text) < self._config.min_text_length:
            return
        if self.wake.is_active:
            if self.wake.check(text):
                self.wake.deactivate()
                stripped = self._strip_wake_word(text)
                if stripped:
                    self._enqueue_command(stripped)
                else:
                    threading.Thread(
                        target=lambda: self.synthesizer.speak("Yes?"),
                        daemon=True
                    ).start()
        else:
            self._enqueue_command(text)

    def _enqueue_command(self, text: str):
        while not self._cmd_queue.empty():
            try:
                self._cmd_queue.get_nowait()
            except queue.Empty:
                break
        self._cmd_queue.put(text)

    def _cmd_worker(self):
        while self._running:
            try:
                text = self._cmd_queue.get(timeout=0.5)
                self._process_command(text)
            except queue.Empty:
                continue

    def _on_wake(self, text: str):
        pass

    def _strip_wake_word(self, text: str) -> str:
        for w in self.wake.words:
            if text.lower().startswith(w):
                stripped = text[len(w):].strip().lstrip(" ,.!").strip()
                return stripped or ""
        return text

    def _process_command(self, text: str):
        self.synthesizer.stop()
        emit(EventType.VOICE_COMMAND_START, {"text": text})
        response = route(
            text,
            executor=self.executor,
            memory=self.memory,
            engine=self.engine,
            config=self._config,
        )
        if response:
            self.synthesizer.speak_sentences(response)

    def _on_command_end(self, event):
        text = event.data.get("text", "")
        if text:
            self.memory.submit(text, "command")

    @property
    def is_running(self) -> bool:
        return self._running
