from dataclasses import dataclass
from urllib.parse import urlsplit

DEFAULT_BLOCKED_APPS = {
    "keepass",
    "keeper",
    "1password",
    "bitwarden",
}

DEFAULT_BLOCKED_DOMAINS = {
    "bank",
    "chase",
    "hdfc",
    "icici",
}


@dataclass(frozen=True)
class ExclusionResult:
    blocked: bool
    reason: str | None = None


class ExclusionEngine:
    def __init__(
        self,
        blocked_apps: set[str] | None = None,
        blocked_domains: set[str] | None = None,
    ) -> None:
        self.blocked_apps = {
            value.lower() for value in (blocked_apps or DEFAULT_BLOCKED_APPS)
        }
        self.blocked_domains = {
            value.lower() for value in (blocked_domains or DEFAULT_BLOCKED_DOMAINS)
        }

    def check(self, app_name: str, url: str | None) -> ExclusionResult:
        normalized_app = app_name.lower()
        if any(blocked in normalized_app for blocked in self.blocked_apps):
            return ExclusionResult(blocked=True, reason="app")

        if url:
            host = (urlsplit(url).hostname or "").lower()
            if any(blocked in host for blocked in self.blocked_domains):
                return ExclusionResult(blocked=True, reason="domain")
        return ExclusionResult(blocked=False)
