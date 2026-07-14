"""Media playback and control capability."""

import subprocess
from pathlib import Path
from shutil import which

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("media")
class MediaTool(BaseTool):
    tool_id = "media"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="media",
            description="Play, pause, stop, or control media playback",
            priority=50,
            timeout_seconds=30,
            metadata={"keywords": ["play", "pause", "stop", "music", "video", "media"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        music_dir = Path.home() / "Music"
        videos_dir = Path.home() / "Videos"

        if "pause" in text:
            return _send_media_key("pause")
        if "stop" in text:
            return _send_media_key("stop")
        if "next" in text or "skip" in text:
            return _send_media_key("next")
        if "prev" in text or "back" in text:
            return _send_media_key("prev")
        if "volume" in text:
            return _handle_volume(text)

        if "play" in text:
            for word in ("play ", "play "):
                query = text.replace(word, "", 1).strip() if text.startswith(word) else text
            query = text.replace("play ", "", 1).strip() if text.startswith("play ") else text

            if not query:
                return _play_random_music(music_dir)

            files = list(music_dir.iterdir()) if music_dir.exists() else []
            matches = [f for f in files if f.is_file() and query in f.stem.lower()]
            if matches:
                song = matches[0]
                _open_file(str(song))
                return ToolResult(success=True, output=f"Playing {song.name}")

            vfiles = list(videos_dir.iterdir()) if videos_dir.exists() else []
            vmatches = [f for f in vfiles if f.is_file() and query in f.stem.lower()]
            if vmatches:
                vf = vmatches[0]
                _open_file(str(vf))
                return ToolResult(success=True, output=f"Playing {vf.name}")

            return ToolResult(success=False, output=f"No media found for '{query}'")

        return ToolResult(success=False, output="Say play, pause, stop, next, or volume")


def _send_media_key(action: str) -> ToolResult:
    try:
        if action == "pause":
            subprocess.run(["nircmd", "sendkeypress", "media_play_pause"], capture_output=True)
        elif action == "stop":
            subprocess.run(["nircmd", "sendkeypress", "media_stop"], capture_output=True)
        elif action == "next":
            subprocess.run(["nircmd", "sendkeypress", "media_next"], capture_output=True)
        elif action == "prev":
            subprocess.run(["nircmd", "sendkeypress", "media_prev"], capture_output=True)
        return ToolResult(success=True, output=f"Media {action}")
    except Exception:
        return ToolResult(success=False, output="Media control requires nircmd on Windows")


def _handle_volume(text: str) -> ToolResult:
    try:
        for word in text.split():
            if word.endswith("%"):
                level = word.replace("%", "")
                level = max(0, min(100, int(level)))
                if which("nircmd"):
                    subprocess.run(["nircmd", "setsysvolume", str(level * 65535)], capture_output=True)
                return ToolResult(success=True, output=f"Volume set to {level}%")
        return ToolResult(success=False, output="Specify volume level (e.g., 'volume 50%')")
    except Exception as e:
        return ToolResult(success=False, output=f"Volume error: {e}")


def _play_random_music(music_dir: Path) -> ToolResult:
    if not music_dir.exists():
        return ToolResult(success=False, output="No Music directory found")
    import random
    files = [f for f in music_dir.iterdir() if f.suffix.lower() in (".mp3", ".wav", ".flac", ".m4a")]
    if not files:
        return ToolResult(success=False, output="No music files found")
    song = random.choice(files)
    _open_file(str(song))
    return ToolResult(success=True, output=f"Playing {song.name}")


def _open_file(path: str) -> None:
    import os
    try:
        os.startfile(path)
    except Exception:
        pass
