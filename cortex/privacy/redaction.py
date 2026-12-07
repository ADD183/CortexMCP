import re
from collections.abc import Sequence
from dataclasses import dataclass
from re import Pattern

REDACTION_MASK = "[REDACTED]"


@dataclass(frozen=True)
class RedactionResult:
    text: str
    rule_counts: dict[str, int]


def _luhn_check(value: str) -> bool:
    digits = [int(char) for char in value if char.isdigit()]
    if len(digits) not in range(13, 20):
        return False
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


RULES = (
    (
        "email",
        re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    ),
    (
        "phone",
        re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"),
    ),
    (
        "pan",
        re.compile(r"(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])", re.IGNORECASE),
    ),
    (
        "ifsc",
        re.compile(r"(?<![A-Z0-9])[A-Z]{4}0[A-Z0-9]{6}(?![A-Z0-9])", re.IGNORECASE),
    ),
    (
        "jwt",
        re.compile(r"\beyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
    ),
    (
        "bank",
        re.compile(r"\b(?:account|acct)[#:\s-]*\d{6,18}\b", re.IGNORECASE),
    ),
    (
        "api_token",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{8,}|AKIA[A-Z0-9]{16}|ghp_[A-Za-z0-9]{20,})\b"
        ),
    ),
    (
        "private_key",
        re.compile(
            r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
            r".*?"
            r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
            re.DOTALL,
        ),
    ),
)


def redact_card_numbers(text: str) -> tuple[str, int]:
    pattern = re.compile(r"(?<!\d)\d(?:[ \d-]*\d){12,18}(?!\d)")
    count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        if _luhn_check(match.group(0)):
            count += 1
            return REDACTION_MASK
        return match.group(0)

    return pattern.sub(replace, text), count


def redact_sensitive_text(
    text: str,
    blocklist_patterns: Sequence[Pattern[str]] = (),
) -> RedactionResult:
    redacted = text
    rule_counts: dict[str, int] = {}

    for rule_name, pattern in RULES:
        redacted, count = pattern.subn(REDACTION_MASK, redacted)
        if count:
            rule_counts[rule_name] = count

    aadhaar_pattern = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")

    def redact_aadhaar(match: re.Match[str]) -> str:
        start, end = match.span()
        before = redacted[max(0, start - 1) : start]
        after = redacted[end : min(len(redacted), end + 1)]
        if before.strip(" \t-").isdigit() or after.strip(" \t-").isdigit():
            return match.group(0)
        if re.search(r"\d[\s-]*$", redacted[max(0, start - 16) : start]):
            return match.group(0)
        if re.match(r"[\s-]*\d", redacted[end : end + 16]):
            return match.group(0)
        aadhaar_count = 1
        rule_counts["aadhaar"] = rule_counts.get("aadhaar", 0) + aadhaar_count
        return REDACTION_MASK

    redacted = aadhaar_pattern.sub(redact_aadhaar, redacted)

    redacted, card_count = redact_card_numbers(redacted)
    if card_count:
        rule_counts["credit_card"] = card_count

    api_key_pattern = re.compile(
        r"\b(?:api[_-]?key|token|password|secret)\b\s*[:=]\s*[^\s]+",
        re.IGNORECASE,
    )
    redacted, api_count = api_key_pattern.subn(REDACTION_MASK, redacted)
    if api_count:
        rule_counts["credential"] = api_count

    blocklist_count = 0
    for pattern in blocklist_patterns:
        redacted, count = pattern.subn(REDACTION_MASK, redacted)
        blocklist_count += count
    if blocklist_count:
        rule_counts["client_company"] = blocklist_count

    return RedactionResult(text=redacted, rule_counts=rule_counts)
