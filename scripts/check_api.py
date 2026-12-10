"""Compare the endpoints the integration uses with a Dawarich OpenAPI (swagger) file.

Usage: python scripts/check_api.py swagger.yaml [report.md]
Exit code 1 if an endpoint or method is missing.
"""

from __future__ import annotations

import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main() -> int:
    spec = yaml.safe_load(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    paths = spec.get("paths") or {}
    used = [
        line.split(maxsplit=1)
        for line in (ROOT / "scripts/api_endpoints.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    missing = [f"`{m.upper()} {p}`" for m, p in used if m not in (paths.get(p) or {})]
    report = (
        f"All {len(used)} endpoints used by Companion for Dawarich are documented."
        if not missing
        else "These endpoints used by Companion for Dawarich are no longer documented:\n\n" + "\n".join(f"- {x}" for x in missing)
    )
    print(report)
    if len(sys.argv) > 2:
        pathlib.Path(sys.argv[2]).write_text(report + "\n")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
