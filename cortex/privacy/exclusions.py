import re
from dataclasses import dataclass
from urllib.parse import urlsplit

DEFAULT_BLOCKED_APPS = (
    "keepass",
    "keepassxc",
    "keeper",
    "keeperpasswordmanager",
    "1password",
    "bitwarden",
    "dashlane",
    "lastpass",
)

DEFAULT_BLOCKED_DOMAINS = (
    "chase.com",
    "hdfcbank.com",
    "icicibank.com",
    "sbi.co.in",
    "axisbank.com",
    "kotak.com",
    "bankofamerica.com",
    "wellsfargo.com",
    "onlinesbi.sbi",
    "pnbindia.in",
    "bankofbaroda.in",
    "idfcfirstbank.com",
    "yesbank.in",
    "paytm.com",
    "phonepe.com",
    "zerodha.com",
    "groww.in",
    "upstox.com",
    "practo.com",
    "1mg.com",
    "gmail.com",
    "mail.google.com",
    "outlook.live.com",
    "hotmail.com",
    "yahoo.com",
    "proton.me",
    "icloud.com",
    "web.whatsapp.com",
    "web.telegram.org",
    "bitwarden.com",
    "1password.com",
    "lastpass.com",
    "dashlane.com",
)

DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS = (
    "mychart",
    "patientportal",
    "patientgateway",
)

DEFAULT_BLOCKED_TITLE_KEYWORDS = (
    "chase",
    "hdfc",
    "icici",
    "sbi",
    "axis bank",
    "kotak",
    "paytm",
    "phonepe",
    "zerodha",
    "groww",
    "upstox",
    "gmail",
    "whatsapp",
    "telegram",
    "bitwarden",
    "1password",
    "lastpass",
    "dashlane",
    "mychart",
    "practo",
)

PRIVATE_MODE_TITLE_PATTERNS = (
    re.compile(r"(?<!\w)inprivate(?!\w)", re.IGNORECASE),
    re.compile(r"(?<!\w)incognito(?!\w)", re.IGNORECASE),
)


@dataclass(frozen=True)
class ExclusionResult:
    blocked: bool
    reason: str | None = None


def _whole_word_pattern(value: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?<!\w){re.escape(value.strip())}(?!\w)",
        re.IGNORECASE,
    )


class ExclusionEngine:
    def __init__(
        self,
        blocked_apps: tuple[str, ...] | list[str] | set[str] | None = None,
        blocked_domains: tuple[str, ...] | list[str] | set[str] | None = None,
        blocked_domain_substrings: (
            tuple[str, ...] | list[str] | set[str] | None
        ) = None,
        blocked_title_keywords: tuple[str, ...] | list[str] | set[str] | None = None,
    ) -> None:
        apps = DEFAULT_BLOCKED_APPS if blocked_apps is None else blocked_apps
        domains = (
            DEFAULT_BLOCKED_DOMAINS if blocked_domains is None else blocked_domains
        )
        domain_substrings = (
            DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS
            if blocked_domain_substrings is None
            else blocked_domain_substrings
        )
        title_keywords = (
            DEFAULT_BLOCKED_TITLE_KEYWORDS
            if blocked_title_keywords is None
            else blocked_title_keywords
        )
        self.blocked_apps = frozenset(value.strip().casefold() for value in apps)
        self.blocked_domains = frozenset(
            value.strip().rstrip(".").casefold() for value in domains
        )
        self.blocked_domain_substrings = frozenset(
            value.strip().casefold() for value in domain_substrings
        )
        self._title_patterns = tuple(
            _whole_word_pattern(value) for value in title_keywords if value.strip()
        )

    def check(
        self,
        process_name: str,
        url: str | None,
        title: str = "",
        blocklist_patterns: tuple[re.Pattern[str], ...] = (),
    ) -> ExclusionResult:
        process_stem = process_name.strip().rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
        if process_stem.casefold().endswith(".exe"):
            process_stem = process_stem[:-4]
        if process_stem.casefold() in self.blocked_apps:
            return ExclusionResult(blocked=True, reason="app")

        if any(pattern.search(title) for pattern in PRIVATE_MODE_TITLE_PATTERNS):
            return ExclusionResult(blocked=True, reason="private_mode")

        host = None
        if url:
            try:
                host = (urlsplit(url).hostname or "").rstrip(".").casefold() or None
            except ValueError:
                host = None

        if host:
            if any(
                host == domain or host.endswith(f".{domain}")
                for domain in self.blocked_domains
            ):
                return ExclusionResult(blocked=True, reason="domain")
            if any(pattern in host for pattern in self.blocked_domain_substrings):
                return ExclusionResult(blocked=True, reason="domain")
        else:
            if any(pattern.search(title) for pattern in self._title_patterns):
                return ExclusionResult(blocked=True, reason="title_keyword")
            if any(pattern.search(title) for pattern in blocklist_patterns):
                return ExclusionResult(blocked=True, reason="blocklist")

        return ExclusionResult(blocked=False)
