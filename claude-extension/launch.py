import os
import sys
from pathlib import Path


def main() -> int:
    if sys.version_info < (3, 11) or sys.version_info >= (4, 0):
        print("CortexMCP requires Python >=3.11,<4.0.", file=sys.stderr)
        return 2

    project_root_value = os.environ.get("CORTEX_PROJECT_ROOT", "").strip()
    if not project_root_value:
        print("Configure the CortexMCP project folder in the extension settings.", file=sys.stderr)
        return 2

    project_root = Path(project_root_value).expanduser().resolve()
    if not (project_root / "cortex" / "cli.py").is_file():
        print("The configured folder is not a CortexMCP project.", file=sys.stderr)
        return 2
    if not (project_root / ".env").is_file():
        print("The CortexMCP project folder must contain its local .env file.", file=sys.stderr)
        return 2

    os.chdir(project_root)
    sys.path.insert(0, str(project_root))

    from cortex.cli import main as cortex_main

    return cortex_main(["mcp"])


if __name__ == "__main__":
    raise SystemExit(main())
