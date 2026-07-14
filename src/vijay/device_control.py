"""Device control — mouse, keyboard, apps, system operations."""

import ctypes, os, re, subprocess, threading, time
import webbrowser
from pathlib import Path
from shutil import which


if os.name == "nt":
    USER32 = ctypes.windll.user32
    KERNEL32 = ctypes.windll.kernel32
else:
    USER32 = None
    KERNEL32 = None

_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_MIDDLEDOWN = 0x0020
_MOUSEEVENTF_MIDDLEUP = 0x0040
_MOUSEEVENTF_WHEEL = 0x0800
_MOUSEEVENTF_ABSOLUTE = 0x8000

_KEY_MAP = {
    "enter": 0x0D, "tab": 0x09, "escape": 0x1B, "space": 0x20,
    "backspace": 0x08, "delete": 0x2E, "up": 0x26, "down": 0x28,
    "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "ctrl": 0x11, "alt": 0x12,
    "shift": 0x10, "win": 0x5B,
    "volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD,
    "media_play_pause": 0xB3, "media_next": 0xB0, "media_prev": 0xB1,
}


def _get_screen_size():
    if USER32:
        return USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
    return 1920, 1080


def mouse_move(x: int, y: int) -> None:
    if USER32:
        USER32.SetCursorPos(x, y)


def mouse_click(x: int | None = None, y: int | None = None) -> None:
    if not USER32:
        return
    if x is not None and y is not None:
        mouse_move(x, y)
    USER32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    USER32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def mouse_double_click(x: int | None = None, y: int | None = None) -> None:
    mouse_click(x, y)
    mouse_click(x, y)


def mouse_right_click(x: int | None = None, y: int | None = None) -> None:
    if not USER32:
        return
    if x is not None and y is not None:
        mouse_move(x, y)
    USER32.mouse_event(_MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    USER32.mouse_event(_MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)


def scroll(clicks: int = 1) -> None:
    if USER32:
        USER32.mouse_event(_MOUSEEVENTF_WHEEL, 0, 0, clicks * 120, 0)


def key_press(key: str) -> None:
    if not USER32:
        return
    vk = _KEY_MAP.get(key.lower())
    if vk:
        USER32.keybd_event(vk, 0, 0, 0)
        USER32.keybd_event(vk, 0, 2, 0)


def type_text(text: str) -> None:
    if not USER32:
        return
    for char in text:
        vk = ord(char.upper())
        shift = char.isupper() or char in "~!@#$%^&*()_+{}|:\"<>?"
        if shift:
            USER32.keybd_event(0x10, 0, 0, 0)
        USER32.keybd_event(vk, 0, 0, 0)
        USER32.keybd_event(vk, 0, 2, 0)
        if shift:
            USER32.keybd_event(0x10, 0, 2, 0)


def hotkey(*keys: str) -> None:
    if not USER32:
        return
    for k in keys:
        vk = _KEY_MAP.get(k.lower(), ord(k.upper()))
        USER32.keybd_event(vk, 0, 0, 0)
    for k in reversed(keys):
        vk = _KEY_MAP.get(k.lower(), ord(k.upper()))
        USER32.keybd_event(vk, 0, 2, 0)


_URL_RE = re.compile(
    r"^(https?://|www\.|ftp://)?[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/[\w\-./?%&=]*)?$", re.IGNORECASE
)


def open_app(name: str) -> str:
    name_lower = name.lower().strip()
    if _URL_RE.match(name_lower):
        return open_website(name_lower)

    def _which(cmd: str) -> str | None:
        result = which(cmd)
        return cmd if result else None

    app_map = {
        "browser": _which("msedge") or _which("chrome") or "start msedge",
        "chrome": _which("chrome") or "start chrome",
        "edge": _which("msedge") or "start msedge",
        "firefox": _which("firefox") or "start firefox",
        "terminal": "cmd",
        "cmd": "cmd",
        "powershell": "powershell",
        "notepad": "notepad",
        "calculator": "calc",
        "explorer": "explorer",
        "file explorer": "explorer",
        "code": "code",
        "vscode": "code",
        "settings": "ms-settings:",
        "control panel": "control",
    }

    if os.name == "nt":
        brave_path = os.path.join(os.environ.get("PROGRAMFILES", "C:\\Program Files"),
                                  "BraveSoftware", "Brave-Browser", "Application", "brave.exe")
        if os.path.isfile(brave_path):
            app_map["brave"] = brave_path
        else:
            app_map["brave"] = "start brave"

    target = app_map.get(name_lower, name)
    try:
        if target.startswith("ms-"):
            subprocess.Popen(["start", target], shell=True)
        elif target.startswith("start "):
            subprocess.Popen(target, shell=True)
        else:
            subprocess.Popen(target)
        return f"opened {name}"
    except Exception as e:
        return f"could not open {name}: {e}"


def close_app(name: str) -> str:
    try:
        subprocess.run(["taskkill", "/f", "/im", f"{name}.exe"], capture_output=True)
        return f"closed {name}"
    except Exception:
        return f"could not close {name}"


def send_keys(text: str) -> None:
    type_text(text)


def press_key(key: str) -> None:
    key_press(key)


def volume(level: str) -> str:
    if not USER32:
        return "volume control not available on this platform"
    try:
        if level.endswith("%"):
            level = level[:-1]
        level = int(level)
        level = max(0, min(100, level))
        KERNEL32.WinExec(f"nircmd setvolume 0 {level}", 0)
        return f"volume set to {level}%"
    except Exception:
        return "could not set volume"


def volume_up() -> None:
    key_press("volume_up")


def volume_down() -> None:
    key_press("volume_down")


def mute() -> None:
    key_press("volume_mute")


def screenshot() -> str:
    from PIL import ImageGrab
    img = ImageGrab.grab()
    path = Path.home() / "Pictures" / "vijay_screenshot.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path))
    return f"screenshot saved to {path}"


_recording = False
_record_thread = None


def screen_record(duration: int = 15, fps: int = 15) -> str:
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        return "ffmpeg not found - install ffmpeg for screen recording"
    out = Path.home() / "Videos" / f"vijay_recording_{int(time.time())}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([
            ffmpeg, "-y", "-f", "gdigrab", "-framerate", str(fps),
            "-offset_x", "0", "-offset_y", "0",
            "-video_size", "desktop",
            "-i", "desktop",
            "-t", str(duration),
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            str(out)
        ], capture_output=True, timeout=duration + 10,
           creationflags=subprocess.CREATE_NO_WINDOW)
        return f"screen recording saved to {out}"
    except subprocess.TimeoutExpired:
        return "screen recording timed out"
    except Exception as e:
        return f"screen recording failed: {e}"


def start_record():
    global _recording, _record_thread
    if _recording:
        return "already recording"
    _recording = True
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        _recording = False
        return "ffmpeg not found"
    out = Path.home() / "Videos" / f"vijay_recording_{int(time.time())}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    def _run():
        global _recording
        try:
            subprocess.run([
                ffmpeg, "-y", "-f", "gdigrab", "-framerate", "15",
                "-offset_x", "0", "-offset_y", "0",
                "-video_size", "desktop",
                "-i", "desktop",
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                str(out)
            ], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except:
            pass
        _recording = False
    _record_thread = threading.Thread(target=_run, daemon=True)
    _record_thread.start()
    return f"recording started -> {out}"


def stop_record() -> str:
    global _recording
    if not _recording:
        return "not recording"
    _recording = False
    if _record_thread and _record_thread.is_alive():
        _record_thread.join(timeout=3)
    return "recording stopped"


def get_system_info() -> dict:
    import psutil
    return {
        "cpu": psutil.cpu_percent(),
        "memory": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage("/").percent,
        "battery": psutil.sensors_battery().percent if psutil.sensors_battery() else None,
    }


def shutdown_system() -> str:
    os.system("shutdown /s /f /t 5")
    return "shutting down in 5 seconds"


def restart_system() -> str:
    os.system("shutdown /r /f /t 5")
    return "restarting in 5 seconds"


def tell_joke() -> str:
    try:
        import json, urllib.request
        r = urllib.request.urlopen("https://v2.jokeapi.dev/joke/Any?type=single", timeout=5)
        data = json.loads(r.read())
        return data.get("joke", "Why did the programmer quit his job? Because he didn't get arrays.")
    except:
        return "Why did the programmer quit his job? Because he didn't get arrays."


def play_music(query: str = "") -> str:
    music_dir = Path.home() / "Music"
    if not music_dir.exists():
        return "no Music directory found"
    files = [f for f in music_dir.iterdir() if f.suffix.lower() in (".mp3", ".wav", ".flac", ".m4a", ".wma")]
    if not files:
        return "no music files found"
    if query:
        files = [f for f in files if query.lower() in f.stem.lower()]
        if not files:
            return f"no music matching '{query}'"
    import random
    song = random.choice(files)
    os.startfile(str(song))
    return f"playing {song.name}"


def wikipedia_search(query: str) -> str:
    try:
        import json, urllib.request, urllib.parse
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"User-Agent": "VIJAY-Assistant/1.0"})
        r = urllib.request.urlopen(req, timeout=5)
        data = json.loads(r.read())
        if data.get("type") == "disambiguation":
            return f"Multiple results found for '{query}'. Please be more specific."
        return data.get("extract", "No information found.")[:500]
    except Exception as e:
        err = str(e)
        if "HTTP Error 404" in err or "Not Found" in err:
            return f"No Wikipedia page found for '{query}'."
        return f"Could not search Wikipedia: {e}"


def greeting() -> str:
    import datetime
    hour = datetime.datetime.now().hour
    if hour < 12: return "Good morning!"
    if hour < 17: return "Good afternoon!"
    if hour < 22: return "Good evening!"
    return "Working late tonight?"


_APP_URLS = {
    "whatsapp": "https://web.whatsapp.com",
    "gmail": "https://mail.google.com",
    "youtube": "https://youtube.com",
    "google": "https://google.com",
    "github": "https://github.com",
    "maps": "https://maps.google.com",
    "calendar": "https://calendar.google.com",
    "drive": "https://drive.google.com",
}


def open_in_browser(app_or_url: str, browser: str | None = None) -> str:
    url = _APP_URLS.get(app_or_url.lower().strip())
    if not url:
        if not app_or_url.startswith("http"):
            url = f"https://{app_or_url}"
        else:
            url = app_or_url
    webbrowser.open(url)
    return f"opened {url}"


def open_website(url: str) -> str:
    return open_in_browser(url)


def search_web(query: str) -> str:
    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
    return f"searched for {query}"


_COMMANDS = {
    "scroll": lambda a: scroll(int(a[0]) if a else 1),
    "click": lambda a: mouse_click(),
    "right click": lambda a: mouse_right_click(),
    "double click": lambda a: mouse_double_click(),
    "type": lambda a: send_keys(" ".join(a)),
    "press": lambda a: press_key(a[0] if a else "enter"),
    "open": lambda a: open_app(" ".join(a)),
    "close": lambda a: close_app(a[0] if a else ""),
    "volume": lambda a: volume(a[0] if a else "50"),
    "volume up": lambda a: volume_up(),
    "volume down": lambda a: volume_down(),
    "mute": lambda a: mute(),
    "screenshot": lambda a: screenshot(),
    "system info": lambda a: get_system_info(),
    "website": lambda a: open_website(" ".join(a)),
    "search": lambda a: search_web(" ".join(a)),
    "go to": lambda a: open_website(" ".join(a)),
    "open website": lambda a: open_website(" ".join(a)),
    "search for": lambda a: search_web(" ".join(a)),
}


def execute_command(cmd_type: str, args: list[str]) -> str | dict:
    handler = _COMMANDS.get(cmd_type)
    if handler:
        result = handler(args)
        if isinstance(result, dict):
            return "\n".join(f"{k}: {v}" for k, v in result.items() if v is not None)
        return str(result)
    return f"unknown command: {cmd_type}"
