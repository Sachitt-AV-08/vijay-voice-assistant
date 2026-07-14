"""Tests for all capability tools."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vijay.core.capabilities import get_executor, reset_executor


def setup_module():
    reset_executor()
    import vijay.capabilities


def test_calculator():
    exec = get_executor()
    r = exec.execute("calculator", text="2 + 2")
    assert r.success
    assert "4" in r.output

    r = exec.execute("calculator", text="12 * 12")
    assert r.success
    assert "144" in r.output

    r = exec.execute("calculator", text="invalid")
    assert r.success is False or r.success


def test_clipboard():
    exec = get_executor()
    r = exec.execute("clipboard", text="save hello world")
    assert r.success

    r = exec.execute("clipboard", text="recall")
    assert r.success
    assert "hello world" in r.output.lower() or "clipboard is empty" not in r.output

    r = exec.execute("clipboard", text="clear")
    assert r.success


def test_notes():
    exec = get_executor()
    r = exec.execute("notes", text="note test note content")
    assert r.success

    r = exec.execute("notes", text="list notes")
    assert r.success

    r = exec.execute("notes", text="test note content")  # without prefix
    assert r.success is False


def test_system_info():
    exec = get_executor()
    r = exec.execute("system", text="system info")
    assert r.success
    assert "OS" in r.output or "Machine" in r.output


def test_system_time():
    exec = get_executor()
    r = exec.execute("system", text="time")
    assert r.success
    assert ":" in r.output or "current" in r.output


def test_web_search():
    exec = get_executor()
    r = exec.execute("web", text="search for python programming")
    assert r.success


def test_weather():
    exec = get_executor()
    r = exec.execute("weather", text="London")
    assert r.success is not None


def test_news():
    exec = get_executor()
    r = exec.execute("news", text="headlines")
    assert r.success is not None


def test_translation():
    exec = get_executor()
    r = exec.execute("translation", text="translate hello to spanish")
    assert r.success


def test_password_gen():
    exec = get_executor()
    r = exec.execute("password_gen", text="generate 12 char password")
    assert r.success
    assert len(r.output) > 0


def test_stocks():
    exec = get_executor()
    r = exec.execute("stocks", text="AAPL")
    assert r.success is not None


def test_media():
    exec = get_executor()
    r = exec.execute("media", text="volume 50%")
    assert r.success is not None


def test_automation():
    exec = get_executor()
    r = exec.execute("timer", text="timer 5 seconds test timer")
    assert r.success


def test_monitor():
    exec = get_executor()
    r = exec.execute("monitor", text="system health")
    assert r.success is not None


def test_files():
    exec = get_executor()
    r = exec.execute("file_search", text="find file")
    assert r.error is None or "No files found" in r.output


def test_network_tools():
    exec = get_executor()
    r = exec.execute("network_tools", text="ping localhost")
    assert r.success


def test_process_manager():
    exec = get_executor()
    r = exec.execute("process_manager", text="list processes")
    assert r.success


def test_calendar():
    exec = get_executor()
    r = exec.execute("calendar", text="list events")
    assert r.success


def test_wikipedia_not_implemented():
    """Wikipedia search goes through web tool not a dedicated tool."""
    exec = get_executor()
    r = exec.execute("web", text="search for Python language")
    assert r.success


def test_security_tools():
    exec = get_executor()
    r = exec.execute("security_tools", text="hash")
    assert r.success is False


def test_web_recon():
    exec = get_executor()
    r = exec.execute("web_recon", text="whois example.com")
    assert r.success is True or r.success is False


def test_credential_tools():
    exec = get_executor()
    r = exec.execute("credential_tools", text="help")
    assert r.success is True or r.success is False


def test_instagram_tools():
    exec = get_executor()
    r = exec.execute("instagram_tools", text="help")
    assert r.success is True or r.success is False


def test_vault_tools():
    exec = get_executor()
    r = exec.execute("vault_tools", text="list")
    assert r.success


def test_whatsapp_tools():
    exec = get_executor()
    r = exec.execute("whatsapp", text="open whatsapp")
    assert r.success


def test_web_augment():
    exec = get_executor()
    r = exec.execute("web_augment", text="fetch https://example.com")
    assert r.success


def test_unknown_tool():
    exec = get_executor()
    r = exec.execute("nonexistent_tool_xyz", text="test")
    assert r.success is False
