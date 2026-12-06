"""Deterministic regex pseudonymization with a local reversible mapping.

Names and addresses are detected only following explicit field labels.
This heuristic is not a guarantee that all PII has been removed.
"""

import re
from collections import defaultdict


PATTERNS = [
    ("EMAIL", r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("ID", r"(?:CCCD|CMND|Citizen ID|Passport|Hộ chiếu)\s*[:：]\s*(?P<value>[A-Z0-9][A-Z0-9 -]{5,24})(?=\s*$|[,;])"),
    ("BANK_ACCOUNT", r"(?:Bank account|Account number|Số tài khoản|STK)\s*[:：]\s*(?P<value>\d[\d -]{5,30})(?=\s*$|[,;])"),
    ("PERSON", r"(?:Full name|Name|Representative|Họ tên|Họ và tên|Đại diện)\s*[:：]\s*(?P<value>[^\n;]+)"),
    ("ADDRESS", r"(?:Address|Địa chỉ)\s*[:：]\s*(?P<value>[^\n;]+)"),
    ("PHONE", r"(?<![\w\d])(?:\+84[ .-]?|0)(?:\d[ .-]?){8,9}\d(?!\w)"),
    ("ID", r"(?<!\w)\d{12}(?!\w)"),
]


def anonymize(text: str, manual_values: list[str] | None = None) -> tuple[str, dict[str, str]]:
    candidates = []
    # Explicit user selections take precedence over automatic partial matches.
    for value in sorted(set(manual_values or []), key=len, reverse=True):
        if value and not value.isspace():
            for match in re.finditer(re.escape(value), text):
                candidates.append((-1, match.start(), match.end(), "MANUAL"))
    for priority, (kind, pattern) in enumerate(PATTERNS):
        for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
            start, end = match.span("value") if "value" in match.re.groupindex else match.span()
            while end > start and text[end - 1].isspace():
                end -= 1
            candidates.append((priority, start, end, kind))
    selected = []
    for _, start, end, kind in sorted(candidates, key=lambda item: (item[0], -(item[2] - item[1]), item[1])):
        if end > start and not any(start < b and end > a for a, b, _ in selected):
            selected.append((start, end, kind))

    # Replace every exact occurrence of recognized values, including unlabeled repeats.
    values = {}
    for start, end, kind in sorted(selected):
        values.setdefault(text[start:end], kind)
    if not values:
        return text, {}
    counts = defaultdict(int)
    mapping = {}
    replacements = {}
    for value, kind in values.items():
        while True:
            counts[kind] += 1
            token = f"[{kind}_{counts[kind]:03d}]"
            if token not in text:
                break
        replacements[value] = token
        mapping[token] = value
    pattern = re.compile("|".join(re.escape(value) for value in sorted(values, key=len, reverse=True)))
    return pattern.sub(lambda match: replacements[match.group()], text), mapping


def restore(text: str, mapping: dict[str, str]) -> str:
    """Restore in one pass so original text resembling tokens stays unchanged."""
    if not mapping:
        return text
    pattern = re.compile("|".join(re.escape(token) for token in mapping))
    return pattern.sub(lambda match: mapping[match.group()], text)
