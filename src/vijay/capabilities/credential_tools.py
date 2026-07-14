"""Credential tools — hash cracker with wordlist, rules, brute-force mask engine."""

import concurrent.futures
import datetime
import hashlib
import itertools
import os
import re
import string
import sys
import time
from typing import Optional

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_MAX_WORKERS = os.cpu_count() or 4

_COMMON_PASSWORDS = [
    "password", "123456", "12345678", "qwerty", "abc123", "monkey", "1234567",
    "letmein", "trustno1", "dragon", "baseball", "iloveyou", "master", "sunshine",
    "shadow", "123123", "654321", "superman", "qazwsx", "michael", "football",
    "password1", "password123", "welcome", "admin", "123456789", "1234567890",
    "passw0rd", "qwerty123", "1q2w3e4r", "111111", "222222", "333333",
    "444444", "555555", "666666", "777777", "888888", "999999", "000000",
    "princess", "rockyou", "nicole", "daniel", "lovely", "maggie", "andrew",
    "jessica", "joshua", "matthew", "william", "joseph", "anthony",
    "steelers", "cowboys", "yankees", "lakers", "broncos",
    "mustang", "camaro", "corvette", "ferrari", "porsche", "honda", "yamaha",
    "jordan", "michigan", "georgia", "florida", "austin", "dallas", "boston",
    "chicago", "seattle", "denver", "phoenix", "atlanta", "houston",
    "birthday", "christmas", "halloween", "summer", "winter", "spring",
    "autumn", "monster", "cookie", "banana", "orange", "pepper",
    "killer", "joker", "batman", "superman", "spider", "ironman",
    "captain", "avenger", "hunter", "knight", "warrior", "soldier",
    "phoenix", "titan", "viper", "cobra", "eagle", "hawk", "tiger", "lion",
    "bear", "wolf", "dragon1", "shadow1", "silver", "golden", "bronze",
    "crystal", "diamond", "ruby", "emerald", "sapphire", "platinum",
    "thunder", "lightning", "storm", "rainbow", "ocean", "forest",
    "mountain", "river", "valley", "desert", "island", "galaxy",
    "eclipse", "cosmos", "aurora", "blizzard", "hurricane", "tornado",
    "legend", "magic", "spirit", "phantom", "ghost", "ninja", "samurai",
    "pirate", "viking", "cyber", "neon", "quantum", "matrix", "binary",
    "digital", "cipher", "hacker", "root", "admin", "system", "access",
    "secure", "private", "login", "passwd", "coda", "vijay", "forge",
    "metal", "steel", "brass", "copper", "iron", "stone", "flame",
    "blaze", "inferno", "frost", "arctic", "sahara", "jungle", "canyon",
    "whale", "dolphin", "shark", "falcon", "raven", "swan",
    "indiana", "jones", "scout", "ranger", "trooper", "guardian",
    "sentinel", "prince", "queen", "king", "emperor", "royal",
    "crown", "throne", "castle", "fortress", "temple", "monk",
    "demon", "angel", "devil", "goblin", "orc", "troll", "giant",
    "dwarf", "elf", "fairy", "gnome", "dragon", "griffin", "unicorn",
    "thor", "odin", "loki", "zeus", "ares", "athena", "poseidon", "hades",
    "neo", "trinity", "morpheus", "oracle", "hello", "world", "love", "life",
]

_HASH_PATTERNS = {
    "MD5": re.compile(r"^[a-f0-9]{32}$"),
    "SHA1": re.compile(r"^[a-f0-9]{40}$"),
    "SHA256": re.compile(r"^[a-f0-9]{64}$"),
    "SHA512": re.compile(r"^[a-f0-9]{128}$"),
}

_TARGET_HASH: str = ""
_CRACK_FOUND: Optional[str] = None
_CRACK_STATS: dict = {}


def _identify_hash_type(h: str) -> str:
    h = h.strip().lower()
    if h.startswith("$2b$") or h.startswith("$2a$") or h.startswith("$2y$"):
        return "bcrypt"
    for name, pat in _HASH_PATTERNS.items():
        if pat.match(h):
            return name
    if re.match(r"^[0-9a-f]{32}$", h):
        return "NTLM"
    return "unknown"


def _hash_password(password: str, algo: str) -> str:
    if algo == "MD5":
        return hashlib.md5(password.encode()).hexdigest()
    elif algo == "SHA1":
        return hashlib.sha1(password.encode()).hexdigest()
    elif algo == "SHA256":
        return hashlib.sha256(password.encode()).hexdigest()
    elif algo == "SHA512":
        return hashlib.sha512(password.encode()).hexdigest()
    elif algo == "NTLM":
        return hashlib.new("md4", password.encode("utf-16le")).hexdigest()
    return ""


def _check_password(password: str, algo: str) -> bool:
    return _hash_password(password, algo) == _TARGET_HASH


def _stage_wordlist(algo: str):
    global _CRACK_FOUND, _CRACK_STATS
    for pwd in _COMMON_PASSWORDS:
        if _CRACK_FOUND:
            return True
        if _check_password(pwd, algo):
            _CRACK_FOUND = pwd
            return True
        _CRACK_STATS["attempts"] += 1
    return False


def _stage_rules(algo: str):
    global _CRACK_FOUND, _CRACK_STATS
    rules = [
        lambda p: p.capitalize(),
        lambda p: p.upper(),
        lambda p: p + "!",
        lambda p: p + "123",
        lambda p: p + "123!",
        lambda p: p + "1",
        lambda p: p + "2024",
        lambda p: p + "2025",
        lambda p: p + "2026",
        lambda p: p[::-1],
        lambda p: p.replace("e", "3").replace("a", "@").replace("o", "0"),
        lambda p: p.replace("s", "$").replace("a", "@"),
        lambda p: p.upper() + "!",
        lambda p: p.upper() + "123",
    ]
    for pwd in _COMMON_PASSWORDS:
        if _CRACK_FOUND:
            return True
        for rule in rules:
            try:
                candidate = rule(pwd)
                if candidate and len(candidate) <= 64:
                    if _check_password(candidate, algo):
                        _CRACK_FOUND = candidate
                        return True
                    _CRACK_STATS["attempts"] += 1
            except Exception:
                continue
    return False


def _stage_mask_worker(chunk: list, algo: str):
    for pwd in chunk:
        if _hash_password(pwd, algo) == _TARGET_HASH:
            return pwd
    return None


def _stage_mask(algo: str, charset: str, min_len: int, max_len: int, max_time: float = 300):
    global _CRACK_FOUND, _CRACK_STATS
    start = time.time()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=_MAX_WORKERS)
    try:
        for length in range(min_len, max_len + 1):
            if _CRACK_FOUND:
                break
            iterator = itertools.product(charset, repeat=length)
            chunk = []
            futures = []
            for combo in iterator:
                if _CRACK_FOUND:
                    break
                if (time.time() - start) > max_time:
                    return
                pwd = "".join(combo)
                chunk.append(pwd)
                if len(chunk) >= 10000:
                    futures.append(pool.submit(_stage_mask_worker, chunk, algo))
                    chunk = []
                    _CRACK_STATS["attempts"] += 10000
            if chunk:
                futures.append(pool.submit(_stage_mask_worker, chunk, algo))
                _CRACK_STATS["attempts"] += len(chunk)
            for f in concurrent.futures.as_completed(futures, timeout=30):
                try:
                    result = f.result(timeout=5)
                    if result:
                        _CRACK_FOUND = result
                        break
                except Exception:
                    pass
    finally:
        pool.shutdown(wait=False)


def _print_progress(stage: str, pct: float, rate: float, remaining: float):
    eta = str(datetime.timedelta(seconds=int(remaining))) if remaining > 0 else "..."
    try:
        bar_len = 20
        filled = int(bar_len * pct / 100)
        bar = "#" * filled + "-" * (bar_len - filled)
        rate_str = f"{rate:,.0f}/s" if rate > 100 else f"{rate:.1f}/s"
        sys.stdout.write(f"\r  [{bar}] {pct:.1f}% | {rate_str} | ETA: {eta}")
        sys.stdout.flush()
    except Exception:
        pass


_CRACK_STAGES = [
    ("Wordlist", _stage_wordlist),
    ("Rules", _stage_rules),
]


@ToolRegistry.register("credential_tools")
class CredentialTools(BaseTool):
    tool_id = "credential_tools"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="credential_tools",
            description="Hash identification, multi-threaded hash cracking, hash generation",
            priority=50,
            timeout_seconds=600,
            requires_confirmation=True,
            metadata={"keywords": ["hash", "crack", "password", "crack hash", "hash identify",
                                    "hash gen", "brute", "bruteforce"]},
        )

    def execute(self, **params) -> ToolResult:
        global _TARGET_HASH, _CRACK_FOUND, _CRACK_STATS
        text = params.get("text", "")
        t = text.lower().strip()

        if "identify" in t or "detect" in t or "type" in t:
            m = re.search(r"[a-f0-9]{32,}", text)
            if m:
                h = m.group(0)
                algo = _identify_hash_type(h)
                return ToolResult(success=True, output=f"Hash type: {algo}\nHash: {h}")
            return ToolResult(success=False, output="No hash found in input")

        if "gen" in t or "generate" in t:
            m = re.search(r"(?:gen|generate)\s+(.+)", text, re.I)
            if m:
                pwd = m.group(1).strip().strip("\"'")
                results = {}
                for algo in ["MD5", "SHA1", "SHA256", "SHA512"]:
                    results[algo] = _hash_password(pwd, algo)
                out = f"Hashes for: {pwd}\n"
                for algo, h in results.items():
                    out += f"  {algo}: {h}\n"
                return ToolResult(success=True, output=out)
            return ToolResult(success=False, output='Hash gen what? Say "hash gen mypassword"')

        if "crack" in t or "brute" in t:
            m = re.search(r"[a-f0-9]{32,}", text)
            if not m:
                return ToolResult(success=False, output="No hash found.")
            _TARGET_HASH = m.group(0).lower()
            algo = _identify_hash_type(_TARGET_HASH)
            if algo == "bcrypt":
                return ToolResult(success=False, output="bcrypt cracking not supported")

            _CRACK_FOUND = None
            _CRACK_STATS = {"attempts": 0, "start": time.time()}
            out_lines = [f"Target hash: {_TARGET_HASH}", f"Algorithm: {algo}", f"CPU cores: {_MAX_WORKERS}", ""]
            sys.stdout.write("\n")
            start_time = time.time()

            for stage_name, stage_fn in _CRACK_STAGES:
                if _CRACK_FOUND:
                    break
                _print_progress(stage_name, 0, 0, 0)
                sys.stdout.write("\n")
                stage_fn(algo)

            if not _CRACK_FOUND:
                _stage_mask(algo, string.ascii_lowercase + string.digits, 1, 4, max_time=30)
            if not _CRACK_FOUND:
                _stage_mask(algo, string.ascii_letters + string.digits, 5, 5, max_time=120)
            if not _CRACK_FOUND:
                _stage_mask(algo, string.ascii_letters + string.digits, 6, 6, max_time=300)

            elapsed = time.time() - start_time
            sys.stdout.write("\n\n")
            if _CRACK_FOUND:
                output = f"PASSWORD FOUND: {_CRACK_FOUND}\nAttempts: {_CRACK_STATS['attempts']:,}\nTime: {elapsed:.1f}s"
            else:
                output = f"Not found in {elapsed:.1f}s ({_CRACK_STATS['attempts']:,} attempts)"
            return ToolResult(success=bool(_CRACK_FOUND), output=output)

        return ToolResult(success=False, output='Say "hash identify <hash>", "hash crack <hash>", or "hash gen <password>"')
