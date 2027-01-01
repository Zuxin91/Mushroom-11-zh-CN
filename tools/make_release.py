#!/usr/bin/env python3
"""Generate manifest.json and a clean player-facing release ZIP.

The release contains this project's scripts, documentation and the modified
localization files only. It never contains the original game executable,
unmodified game assets, backups, or build inputs.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.0.0"
RELEASE_NAME = f"Mushroom-11-zh-CN-v{VERSION}"
PAYLOAD_FILES = [
    "Mushroom_11_Data/Managed/Assembly-CSharp.dll",
    "Mushroom_11_Data/resources.assets",
    "Mushroom_11_Data/sharedassets0.assets",
    "Mushroom_11_Data/sharedassets2.assets",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    payload = ROOT / "直接复制到游戏目录"
    files = []
    for rel in PAYLOAD_FILES:
        path = payload / rel
        if not path.is_file():
            raise SystemExit("patch file missing: " + rel)
        files.append({"path": rel, "size": path.stat().st_size, "sha256": sha256(path)})

    manifest = {
        "name": "Mushroom 11 Simplified Chinese Localization",
        "version": VERSION,
        "base_game": "Mushroom 11 v1.07 B4 (Steam, Unity 4.6.9f1)",
        "project": "非官方社区汉化",
        "default_language": "zh-CN",
        "files": files,
    }
    (ROOT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    release = dist / RELEASE_NAME
    if release.exists():
        shutil.rmtree(release)
    (release / "tools").mkdir(parents=True)
    (release / "直接复制到游戏目录").mkdir()
    (release / "assets/fonts").mkdir(parents=True)
    (release / "licenses").mkdir()
    (release / "docs").mkdir()

    for name in ("CHANGELOG.md", "NOTICE.md", "LICENSE", "manifest.json"):
        shutil.copyfile(ROOT / name, release / name)
    for name in ("一键安装汉化.bat", "一键还原英文.bat"):
        shutil.copyfile(ROOT / name, release / name)
    for name in ("install.ps1", "uninstall.ps1"):
        shutil.copyfile(ROOT / "tools" / name, release / "tools" / name)
    for name in ("OFL.txt", "OFL-NotoSansSC.txt"):
        shutil.copyfile(ROOT / "assets/fonts" / name, release / "assets/fonts" / name)
    for name in ("dnlib.LICENSE.txt",):
        shutil.copyfile(ROOT / "licenses" / name, release / "licenses" / name)
    shutil.copyfile(ROOT / "docs/使用说明.md", release / "README.md")
    shutil.copyfile(ROOT / "docs/使用说明.md", release / "docs/使用说明.md")

    for rel in PAYLOAD_FILES:
        source = payload / rel
        destination = release / "直接复制到游戏目录" / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    zip_path = dist / f"{RELEASE_NAME}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(release.rglob("*")):
            if file.is_file():
                archive.write(file, (Path(RELEASE_NAME) / file.relative_to(release)).as_posix())
    digest = sha256(zip_path)
    (dist / "SHA256SUMS.txt").write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
    print("manifest.json generated")
    for item in files:
        print(f"  {item['path']}: {item['size']} bytes  sha256={item['sha256']}")
    print(f"Release folder: {release}")
    print(f"Release ZIP:    {zip_path} ({zip_path.stat().st_size} bytes)")
    print(f"SHA-256:        {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
