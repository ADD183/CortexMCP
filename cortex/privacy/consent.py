import json
from pathlib import Path


class ConsentStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def is_granted(self) -> bool:
        if not self.path.exists():
            return False
        document = json.loads(self.path.read_text(encoding="utf-8"))
        return document.get("capture_consent") is True

    def grant(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({"capture_consent": True}, sort_keys=True),
            encoding="utf-8",
        )
