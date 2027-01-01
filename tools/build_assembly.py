#!/usr/bin/env python3
"""Apply the language-option IL patch to an unmodified Assembly-CSharp.dll."""
from __future__ import annotations

import argparse
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORIGINALS = ROOT / ".build/original"
DEFAULT_OUTPUT = ROOT / "直接复制到游戏目录"
PATCHER = ROOT / "tools/bin/PatchMushroom11.exe"
RELATIVE = "Mushroom_11_Data/Managed/Assembly-CSharp.dll"
EXPECTED_ORIGINAL_SHA256 = "8976bdea22cb5e2cdb9f44b8c606e7d64aad44fd04deb906668e8a09abfe031d"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-dir", type=Path, default=DEFAULT_ORIGINALS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    source = args.original_dir.resolve() / RELATIVE
    output = args.out_dir.resolve() / RELATIVE
    if not source.is_file():
        raise SystemExit(f"missing original assembly: {source}")
    actual = sha256_file(source)
    if actual != EXPECTED_ORIGINAL_SHA256:
        raise SystemExit(f"unsupported game version or already-patched assembly: {source}\nsha256={actual}")
    if not PATCHER.is_file():
        raise SystemExit(f"patcher missing: {PATCHER}")
    if output.exists():
        # The patcher refuses identical input/output paths; distinct path is fine.
        output.unlink()
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(PATCHER), str(source), str(output)], check=True)
    print(f"Built assembly patch: {output}  sha256={sha256_file(output)}  size={output.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
