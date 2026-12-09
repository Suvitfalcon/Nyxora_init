"""Local pattern-based detector. Raw matches are transient, never serialized."""
from __future__ import annotations
from dataclasses import dataclass, field
import hashlib
import hmac
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
RULES = json.loads((ROOT / "shared/rules.json").read_text(encoding="utf-8"))
RULE_MAP = {r["id"]: r for r in RULES}
COMPILED = [(r, re.compile(r["pattern"], re.I if "i" in r.get("flags", "") else 0)) for r in RULES]
MAX_TEXT = 256_000
MAX_FINDINGS = 200
PLACEHOLDER = re.compile(r"^(?:\$|%|<|\{|YOUR[_-]|EXAMPLE[_-]|PLACEHOLDER|REPLACE[_-]?ME|CHANGE[_-]?ME|os\.environ|os\.getenv|process\.env|import\.meta\.env|getenv\(|env\(|config\.|settings\.|None$|null$|undefined$)", re.I)

@dataclass(frozen=True)
class Match:
    rule: str
    line: int
    column: int
    start: int
    end: int
    value: str = field(repr=False)

def scan_text(text: str) -> list[Match]:
    if not isinstance(text, str) or len(text) > MAX_TEXT:
        raise ValueError("Text exceeds the 256,000 character scan limit.")
    matches = []
    for rule, pattern in COMPILED:
        for m in pattern.finditer(text):
            group = rule.get("group", 0)
            value = m.group(group)
            if rule["id"] == "assignment" and PLACEHOLDER.search(value):
                continue
            # A provider-specific match takes precedence over the generic assignment.
            start, end = m.span(group)
            if rule["id"] == "openai" and value.startswith("sk-ant-"):
                continue
            if any(start < x.end and end > x.start for x in matches):
                continue
            matches.append(Match(rule["id"], text.count("\n", 0, start)+1,
                                 start-text.rfind("\n", 0, start), start, end, value))
            if len(matches) >= MAX_FINDINGS:
                return sorted(matches, key=lambda x: x.start)
    return sorted(matches, key=lambda x: x.start)

def sanitize(text: str) -> str:
    text = str(text)[:MAX_TEXT]
    for m in reversed(scan_text(text)):
        text = text[:m.start] + "[REDACTED]" + text[m.end:]
    return text

def public_matches(text: str, key: bytes) -> list[dict]:
    return [{"rule": m.rule, "line": m.line, "column": m.column,
             "fingerprint": hmac.new(key, m.value.encode(), hashlib.sha256).hexdigest()}
            for m in scan_text(text)]

def validate_matches(items) -> list[dict]:
    if not isinstance(items, list) or len(items) > MAX_FINDINGS:
        raise ValueError("Invalid findings list.")
    result = []
    for m in items:
        if not isinstance(m, dict) or m.get("rule") not in RULE_MAP:
            raise ValueError("Unknown detection rule.")
        if not re.fullmatch(r"[a-f0-9]{64}", str(m.get("fingerprint", ""))):
            raise ValueError("Invalid secret fingerprint.")
        if any(type(m.get(k)) is not int or not 1 <= m[k] <= MAX_TEXT+1 for k in ("line", "column")):
            raise ValueError("Invalid finding location.")
        result.append({k: m[k] for k in ("rule", "line", "column", "fingerprint")})
    return result
