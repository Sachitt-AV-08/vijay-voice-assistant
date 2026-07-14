"""Security — BoundaryGuard, PII/secret scanners."""

import re
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, List, Optional, Set


class BoundaryMode(Enum):
    REDACT = "redact"
    WARN = "warn"
    BLOCK = "block"
    OFF = "off"


class TaintLabel(Enum):
    PII = auto()
    SECRET = auto()
    USER_PRIVATE = auto()
    EXTERNAL = auto()


@dataclass(frozen=True)
class TaintSet:
    labels: Set[TaintLabel] = field(default_factory=set)

    def has(self, label: TaintLabel) -> bool:
        return label in self.labels

    def union(self, other: "TaintSet") -> "TaintSet":
        return TaintSet(labels=self.labels | other.labels)


_PII_PATTERNS: Dict[str, re.Pattern] = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"),
}

_SECRET_PATTERNS: Dict[str, re.Pattern] = {
    "api_key": re.compile(r"(?i)\b(?:api[_-]?key|apikey|secret)[=:]\s*['\"]?[A-Za-z0-9_\-]{16,}"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b"),
    "bearer_token": re.compile(r"(?i)bearer\s+[A-Za-z0-9\-._~+/]{20,}"),
}


class Scanner:
    def __init__(self, patterns: Dict[str, re.Pattern]):
        self._patterns = patterns

    def scan(self, text: str) -> Dict[str, List[str]]:
        results: Dict[str, List[str]] = {}
        for name, pat in self._patterns.items():
            matches = pat.findall(text)
            if matches:
                results[name] = matches
        return results

    def redact(self, text: str, replacement: str = "[REDACTED]") -> str:
        result = text
        for pat in self._patterns.values():
            result = pat.sub(replacement, result)
        return result


class BoundaryGuard:
    def __init__(self, mode: str = "warn"):
        self.mode = BoundaryMode(mode.lower())
        self.pii_scanner = Scanner(_PII_PATTERNS)
        self.secret_scanner = Scanner(_SECRET_PATTERNS)

    def scan_outbound(self, content: str, destination: str) -> str:
        if self.mode == BoundaryMode.OFF:
            return content
        pii_finds = self.pii_scanner.scan(content)
        secret_finds = self.secret_scanner.scan(content)
        all_finds = {**pii_finds, **secret_finds}
        if not all_finds:
            return content
        if self.mode == BoundaryMode.REDACT:
            result = self.pii_scanner.redact(content)
            result = self.secret_scanner.redact(result)
            return result
        if self.mode == BoundaryMode.BLOCK:
            raise PermissionError(f"Blocked outbound content to {destination}")
        return content

    def detect_taint(self, text: str) -> TaintSet:
        labels: Set[TaintLabel] = set()
        if self.pii_scanner.scan(text):
            labels.add(TaintLabel.PII)
        if self.secret_scanner.scan(text):
            labels.add(TaintLabel.SECRET)
        return TaintSet(labels=labels)
