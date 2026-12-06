import json
from pathlib import Path


class Blocklist:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> set[str]:
        if not self.path.exists():
            return set()
        document = json.loads(self.path.read_text(encoding="utf-8"))
        values = document.get("blocked_names", []) if isinstance(document, dict) else []
        return {str(value).strip().lower() for value in values if str(value).strip()}

    def save(self, names: set[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(
                {"blocked_names": sorted(name.strip().lower() for name in names)},
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )

    def matches(self, app_name: str, window_title: str) -> bool:
        haystack = f"{app_name} {window_title}".lower()
        return any(name in haystack for name in self.load())
