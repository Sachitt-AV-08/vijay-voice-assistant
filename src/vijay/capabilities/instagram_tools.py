"""Instagram tools — login via curl_cffi Chrome impersonation, DM reading, session management."""

import json
import re
import time
from pathlib import Path
from typing import Optional

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry
from vijay.capabilities.email_tool import _encrypt_value, _decrypt_value

_SESSION_FILE = Path.home() / ".vijay" / "instagram_session.json"
_MAX_SESSION_AGE = 86400


class InstagramClient:
    def __init__(self):
        self._session = None
        self._username = ""
        self._user_id = ""

    def _make_session(self):
        from curl_cffi import requests
        s = requests.Session()
        s.impersonate = "chrome120"
        return s

    def login(self, username: str, password: str) -> str:
        s = self._make_session()
        r = s.get("https://www.instagram.com/accounts/login/")
        csrf = r.cookies.get("csrftoken", "")
        if not csrf:
            return "Failed to get CSRF token"

        ts = int(time.time())
        enc_pwd = f"#PWD_INSTAGRAM_BROWSER:0:{ts}:{password}"
        headers = {
            "X-CSRFToken": csrf,
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": "https://www.instagram.com/accounts/login/",
        }
        data = {
            "username": username,
            "enc_password": enc_pwd,
            "queryParams": "{}",
            "optIntoOneTap": "false",
            "stopDeletionNonce": "",
            "trustedDeviceRecords": "{}",
        }
        r2 = s.post("https://www.instagram.com/accounts/login/ajax/", data=data, headers=headers, timeout=15)
        try:
            resp = r2.json()
        except Exception:
            return f"Login failed: {r2.status_code}"

        if resp.get("authenticated"):
            self._session = s
            self._username = username
            self._user_id = str(resp.get("userId", ""))
            self._save_session()
            return f"Logged in as {username}"

        if "checkpoint" in str(resp).lower():
            url = resp.get("checkpoint_url", "")
            return f"Checkpoint triggered. Open {url} in browser"
        msg = resp.get("message", resp.get("error_type", "Login failed"))
        return f"Login failed: {msg}"

    def get_dms(self, limit: int = 20) -> str:
        if not self._load_session():
            return "Not logged in"
        try:
            r = self._session.get(
                f"https://www.instagram.com/direct_v2/web/threads/?limit={limit}",
                timeout=15
            )
            data = r.json()
        except Exception as e:
            return f"Failed to fetch DMs: {e}"

        inbox = data.get("inbox", {})
        threads = inbox.get("threads", [])
        if not threads:
            return "No DM threads found"

        lines = [f"DM Inbox ({len(threads)} threads):", ""]
        for i, thread in enumerate(threads[:limit]):
            thread_title = thread.get("thread_title", "Unknown")
            thread_id = thread.get("thread_id", "?")
            last_msg = ""
            items = thread.get("items", [])
            if items:
                last = items[-1]
                last_msg = last.get("text", "") or last.get("title", "") or last.get("like", "")
                if not isinstance(last_msg, str):
                    last_msg = str(last_msg)
                if len(last_msg) > 80:
                    last_msg = last_msg[:80] + "..."
            lines.append(f"{i+1}. {thread_title} | {thread_id[:12]}...")
            if last_msg:
                lines.append(f"   Last: {last_msg}")
            lines.append("")
        return "\n".join(lines)

    def get_dm_thread(self, thread_id: str) -> str:
        if not self._load_session():
            return "Not logged in"
        try:
            r = self._session.get(
                f"https://www.instagram.com/direct_v2/web/threads/{thread_id}/",
                timeout=15
            )
            data = r.json()
        except Exception as e:
            return f"Failed to fetch thread: {e}"

        thread = data.get("thread", data)
        items = thread.get("items", [])
        if not items:
            return "Thread has no messages"

        user = thread.get("users", [{}])[0].get("username", "Unknown") if thread.get("users") else "Unknown"
        lines = [f"DM with {user} ({len(items)} messages):", ""]
        for item in items:
            msg_text = item.get("text", "") or str(item.get("title", "")) or "[media]"
            sender_id = item.get("user_id", "")
            sender = "Me" if str(sender_id) == str(self._user_id) else user
            if len(msg_text) > 200:
                msg_text = msg_text[:200] + "..."
            lines.append(f"  {sender}: {msg_text}")
        return "\n".join(lines)

    def _save_session(self):
        cookies = dict(self._session.cookies.get_dict())
        data = json.dumps({
            "cookies": cookies,
            "username": self._username,
            "user_id": self._user_id,
            "timestamp": time.time(),
        })
        _SESSION_FILE.write_text(_encrypt_value(data), encoding="utf-8")

    def _load_session(self) -> bool:
        if self._session:
            return True
        if not _SESSION_FILE.exists():
            return False
        try:
            raw = _decrypt_value(_SESSION_FILE.read_text(encoding="utf-8"))
            data = json.loads(raw)
            if time.time() - data["timestamp"] > _MAX_SESSION_AGE:
                _SESSION_FILE.unlink(missing_ok=True)
                return False
            s = self._make_session()
            s.cookies.update(data["cookies"])
            self._session = s
            self._username = data.get("username", "")
            self._user_id = data.get("user_id", "")
            return True
        except Exception:
            _SESSION_FILE.unlink(missing_ok=True)
            return False

    def logout(self):
        self._session = None
        self._username = ""
        self._user_id = ""
        _SESSION_FILE.unlink(missing_ok=True)


_global_client = InstagramClient()


@ToolRegistry.register("instagram_tools")
class InstagramTool(BaseTool):
    tool_id = "instagram_tools"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="instagram_tools",
            description="Instagram login, DM reading, and public profile lookup",
            priority=50,
            timeout_seconds=30,
            requires_confirmation=True,
            metadata={"keywords": ["instagram", "insta", "ig", "dm", "login instagram"]},
        )

    def execute(self, **params) -> ToolResult:
        global _global_client
        text = params.get("text", "")
        t = text.lower().strip()

        if "logout" in t:
            _global_client.logout()
            return ToolResult(success=True, output="Logged out of Instagram")

        if "login" in t or "log in" in t:
            m = re.search(r"(?:login|log in)\s+(\S+)\s+(\S+)", text, re.I)
            if m:
                username = m.group(1).strip()
                password = m.group(2).strip()
                result = _global_client.login(username, password)
                return ToolResult(success=("Logged in" in result), output=result)
            return ToolResult(success=False, output='Say "instagram login username password"')

        if "dm" in t or "message" in t or "inbox" in t:
            if "thread" in t or "read" in t:
                m = re.search(r"(?:thread|read)\s+(\S+)", text)
                if m:
                    out = _global_client.get_dm_thread(m.group(1).strip())
                    return ToolResult(success=("Not logged in" not in out), output=out)
            out = _global_client.get_dms()
            return ToolResult(success=("Not logged in" not in out), output=out)

        if any(w in t for w in ["recon", "profile", "info"]):
            m = re.search(r"(?:recon|profile|info)\s+(\S+)", text, re.I)
            if m:
                return self._public_profile(m.group(1))

        return ToolResult(success=False, output='Say "instagram login", "instagram dms", or "instagram recon username"')

    def _public_profile(self, username: str) -> ToolResult:
        from curl_cffi import requests
        try:
            s = requests.Session()
            s.impersonate = "chrome120"
            r = s.get(f"https://www.instagram.com/{username}/", timeout=15)
            import re as re2
            m = re2.search(r'"user":\s*({.*?}),\s*"viewer"', r.text, re2.DOTALL)
            if not m:
                m = re2.search(r'"biography":\s*"([^"]*)"', r.text)
                bio = m.group(1) if m else "N/A"
                m2 = re2.search(r'"edge_followed_by":\s*{\s*"count":\s*(\d+)', r.text)
                followers = m2.group(1) if m2 else "?"
                m3 = re2.search(r'"edge_follow":\s*{\s*"count":\s*(\d+)', r.text)
                following = m3.group(1) if m3 else "?"
                m4 = re2.search(r'"full_name":\s*"([^"]*)"', r.text)
                full_name = m4.group(1) if m4 else "?"
                return ToolResult(success=True, output=f"Instagram: @{username}\nName: {full_name}\nBio: {bio}\nFollowers: {followers}\nFollowing: {following}")

            import json
            user = json.loads(m.group(1))
            bio = user.get("biography", "N/A")
            full_name = user.get("full_name", "N/A")
            followers = user.get("edge_followed_by", {}).get("count", "?")
            following = user.get("edge_follow", {}).get("count", "?")
            posts = user.get("edge_owner_to_timeline_media", {}).get("count", "?")
            out = f"Instagram: @{username}\nName: {full_name}\nBio: {bio}\nPosts: {posts}\nFollowers: {followers}\nFollowing: {following}"
            return ToolResult(success=True, output=out)
        except Exception as e:
            return ToolResult(success=False, output=f"Profile lookup failed: {e}")
