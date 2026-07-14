# VIJAV Voice Assistant

A modular desktop voice assistant with wake word detection, speech-to-text, text-to-speech, and 30+ capabilities.

## Quick Start

```bash
pip install vijay-voice-assistant
python -m vijay --text
```

## Features

- **Wake word**: "Hey VIJAV" activates listening
- **STT**: Whisper-based speech recognition
- **TTS**: edge-tts / pyttsx3 / print fallback
- **Web search**: DuckDuckGo, Brave, Google fallback
- **System control**: shutdown, restart, lock, volume
- **Apps**: open/close apps, type, click, screenshot
- **Files**: search, open, delete, rename
- **Information**: weather, news, stocks, time, wikipedia
- **Productivity**: notes, calendar, reminders, timers
- **Security**: hash check, vault, password generator
- **Network**: ping, DNS, port check, WHOIS

## Usage

```bash
# Text mode (no microphone needed):
python -m vijay --text

# Voice mode with wake word:
python -m vijay

# Start HTTP server:
python -m vijay --server --port 8765

# Disable wake word, always listening:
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

## Tests

```bash
pip install -e ".[dev]"
pytest tests/
```

## License

MIT
