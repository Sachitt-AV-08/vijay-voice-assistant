"""Wake word detection — config-driven keyword spotting."""

import re
from typing import Callable, Optional

from vijay.config import VIJAVConfig, get_config

_WAKE_WORDS = ["hey vijay", "hey vijay", "vijay", "ok vijay"]


class WakeWordDetector:
    def __init__(self, words: Optional[list] = None, config: Optional[VIJAVConfig] = None):
        self.words = words or _WAKE_WORDS
        self._patterns = [re.compile(re.escape(w), re.IGNORECASE) for w in self.words]
        self._listening = False
        self._callback: Optional[Callable] = None

    def start(self, callback: Optional[Callable] = None):
        self._listening = True
        self._callback = callback

    def stop(self):
        self._listening = False

    def deactivate(self):
        self._listening = False

    def check(self, text: str) -> bool:
        if not self._listening:
            return False
        for pat in self._patterns:
            m = pat.search(text)
            if m:
                if self._callback:
                    try:
                        self._callback(text)
                    except Exception:
                        pass
                return True
        return False

    @property
    def is_active(self) -> bool:
        return self._listening
