[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![COSMIC Ecosystem](https://img.shields.io/badge/COSMIC-Ecosystem-blue.svg)](https://github.com/Sachitt-AV-08)

# VIJAY Voice Assistant

A modular desktop voice assistant with wake word detection, speech-to-text, text-to-speech, and 30+ capabilities. Runs locally with optional cloud backends.

## Features

- **Wake word** — "Hey VIJAY" activates listening via VAD + Whisper STT
- **TTS** — edge-tts, pyttsx3, or print fallback
- **Web search** — DuckDuckGo, Brave, Google fallback
- **System control** — shutdown, restart, lock, volume, screenshots
- **Apps** — open/close any application, type, click, screen recording
- **Files** — search, open, delete, rename across filesystem
- **Information** — weather, news, stocks, time, Wikipedia
- **Productivity** — notes, calendar, reminders, timers
- **Security** — hash verification, vault, password generator
- **Network** — ping, DNS lookup, port check, WHOIS
- **Desktop GUI** — tkinter HUD with tray icon, fullscreen toggle, typewriter responses
- **Compound commands** — "open brave and search for X" parsed and executed sequentially

## Quick start

```bash
pip install vijay-voice-assistant
python -m vijay --text
```

## Install

```bash
pip install vijay-voice-assistant
```

Optional extras:

```bash
pip install vijay-voice-assistant[voice]    # Whisper + edge-tts + sounddevice
pip install vijay-voice-assistant[full]     # psutil, Pillow, wikipedia-api
pip install vijay-voice-assistant[dev]      # pytest
```

## Usage

```bash
# Text mode (no microphone needed)
python -m vijay --text

# Voice mode with wake word
python -m vijay

# HTTP server
python -m vijay --server --port 8765

# Disable wake word, always listening
python -m vijay --no-wake
```

## Configuration

Edit `~/.vijay/vijay.toml`:

```toml
whisper_model = "small"
edge_tts_voice = "en-US-AndrewMultilingualNeural"
vad_threshold = 0.3
tool_default_timeout = 15
```

## Architecture

```
vijay/
├── core/              Intent parsing, command routing, session state
├── voice/             VAD, Whisper STT, edge-tts/pyttsx3 TTS
├── capabilities/      30+ tool modules (web, files, system, security...)
├── skills/            Higher-level skill compositions
├── desktop_app.pyw    tkinter HUD with typewriter, tray, fullscreen
├── server.py          HTTP API server
├── tray.py            Windows system tray (Ctrl+Alt+V hotkey)
├── config.py          TOML config loader
└── coda_bridge.py     CODA ecosystem integration
```

## Tests

```bash
pip install -e ".[dev]"
pytest tests/
```

## License

MIT
