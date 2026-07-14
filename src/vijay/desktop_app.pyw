"""VIJAV Desktop App — minimal GUI with voice activation."""

import os
import sys
import threading
import time
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import scrolledtext
    HAS_TK = True
except ImportError:
    HAS_TK = False


class VIJAVApp:
    def __init__(self, voice_pipeline=None):
        self._voice = voice_pipeline
        self._root = None
        self._text = None
        self._input_var = None
        self._running = False

    def start(self):
        if not HAS_TK:
            print("tkinter not available — run in CLI mode: python -m vijay --text")
            return
        self._running = True
        self._root = tk.Tk()
        self._root.title("VIJAV Voice Assistant")
        self._root.geometry("600x500")
        self._root.minsize(400, 300)

        frame = tk.Frame(self._root)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self._text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, font=("Consolas", 10))
        self._text.pack(fill=tk.BOTH, expand=True)
        self._text.insert(tk.END, "VIJAV Voice Assistant\n" + "=" * 40 + "\n")
        self._text.config(state=tk.DISABLED)

        bottom = tk.Frame(self._root)
        bottom.pack(fill=tk.X, padx=10, pady=(0, 10))

        self._input_var = tk.StringVar()
        entry = tk.Entry(bottom, textvariable=self._input_var, font=("Consolas", 10))
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        entry.bind("<Return>", self._on_submit)

        send_btn = tk.Button(bottom, text="Send", command=self._on_send)
        send_btn.pack(side=tk.RIGHT, padx=(5, 0))

        if self._voice:
            voice_btn = tk.Button(bottom, text="Voice", command=self._on_voice)
            voice_btn.pack(side=tk.RIGHT, padx=(5, 0))

        self._root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._root.mainloop()

    def _log(self, message: str):
        if self._text:
            self._text.config(state=tk.NORMAL)
            self._text.insert(tk.END, f"\n{message}")
            self._text.see(tk.END)
            self._text.config(state=tk.DISABLED)

    def _on_submit(self, event=None):
        self._on_send()

    def _on_send(self):
        text = self._input_var.get().strip()
        if not text:
            return
        self._input_var.set("")
        self._log(f">>> {text}")
        self._process_text(text)

    def _on_voice(self):
        if not self._voice:
            self._log("Voice not available")
            return
        self._log("Listening...")
        def listen_and_process():
            try:
                text = self._voice.listen()
                if text:
                    self._root.after(0, lambda: self._log(f">>> {text}"))
                    result = self._voice.process(text)
                    self._root.after(0, lambda: self._log(result))
            except Exception as e:
                self._root.after(0, lambda: self._log(f"Error: {e}"))
        threading.Thread(target=listen_and_process, daemon=True).start()

    def _process_text(self, text: str):
        from vijay.core.engine import get_engine
        engine = get_engine()
        response = engine.process(text)
        self._log(str(response))
        try:
            from vijay.voice.synthesizer import speak
            speak(str(response))
        except Exception:
            pass

    def _on_close(self):
        self._running = False
        if self._root:
            self._root.destroy()

    def stop(self):
        self._on_close()


def run_desktop():
    app = VIJAVApp()
    app.start()


if __name__ == "__main__":
    run_desktop()
