#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        expected = Path(directory) / "catalog.yaml"
        subprocess.run(
            [sys.executable, "scripts/build_catalog.py", "--output", str(expected)],
            check=True,
        )
        current = Path("catalog.yaml")
        if not current.is_file() or current.read_bytes() != expected.read_bytes():
            print("ERROR: catalog.yaml 已漂移，请运行 make catalog", file=sys.stderr)
            return 1
    print("PASS catalog.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
