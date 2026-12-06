from urllib.parse import urlparse

APP_NAMES = {
    "chrome.exe": "Google Chrome",
    "msedge.exe": "Microsoft Edge",
    "code.exe": "Visual Studio Code",
    "teams.exe": "Microsoft Teams",
    "outlook.exe": "Microsoft Outlook",
}

TITLE_SUFFIXES = (
    " - Google Chrome",
    " - Microsoft Edge",
    " - Visual Studio Code",
)


def normalize_app_name(app_name: str) -> str:
    lowered = app_name.strip().lower()
    return APP_NAMES.get(lowered, app_name.strip())


def strip_title_suffix(window_title: str) -> str:
    result = window_title.strip()
    for suffix in TITLE_SUFFIXES:
        if result.lower().endswith(suffix.lower()):
            return result[: -len(suffix)].strip()
    return result


def parse_domain(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    return parsed.hostname.lower() if parsed.hostname else None
