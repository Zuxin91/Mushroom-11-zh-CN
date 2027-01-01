#!/usr/bin/env python3
"""Static regression checks for the committed Mushroom 11 Chinese patch.

Runs fully offline. With --original-dir it additionally proves that only the
intended object IDs changed in each asset file and that original glyphs remain.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import UnityPy
import dnfile
from dncil.cil.body import CilMethodBody
from dncil.cil.body.reader import CilMethodBodyReaderBytes

from build_assets import (
    CREDITS_FONT_SPECS, FONT_PATH_ID, FONT_TEXTURE_PATH_ID, FONT_MATERIAL_PATH_ID,
    LEGACY_Y_OFFSET, NEW_ATLAS_H, NEW_ATLAS_W, load_json, parse_font,
    validate_translations, wanted_chars,
)

ROOT = Path(__file__).resolve().parent.parent


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def changed_ids(original: Path, patched: Path):
    orig = {obj.path_id: obj for obj in UnityPy.load(str(original)).objects}
    new = {obj.path_id: obj for obj in UnityPy.load(str(patched)).objects}
    require(set(orig) == set(new), f"object ID set changed: {original.name}")
    return sorted(pid for pid in orig if orig[pid].get_raw_data() != new[pid].get_raw_data())


def read_method_strings(pe, method):
    body = CilMethodBody(CilMethodBodyReaderBytes(pe.get_data(method.Rva, 0x20000)))
    strings = []
    for instruction in body.instructions:
        if instruction.opcode.name == "ldstr":
            index = instruction.operand.value & 0xFFFFFF
            strings.append(str(pe.net.user_strings.get(index).value))
    return strings, body.max_stack


def verify_assembly(dll: Path, original: Path | None):
    pe = dnfile.dnPE(str(dll))
    manager = next(t for t in pe.net.mdtables.TypeDef if str(t.TypeName) == "CMushroomManager")
    methods = {str(m.row.Name): m.row for m in manager.MethodList}
    awake_strings, awake_stack = read_method_strings(pe, methods["Awake"])
    require("简体中文" in awake_strings and "ENGLISH" in awake_strings, "Awake language labels missing")
    require(awake_strings.count("fr") >= 2, "Awake did not install the Chinese locale code/default")
    require({"en", "LANG"}.issubset(set(awake_strings)), "Awake language selection strings missing")
    require(awake_stack >= 4, "Awake max stack is too small for the injected array code")
    steam_strings, _ = read_method_strings(pe, methods["languageCodeFromSteam"])
    require({"schinese", "tchinese", "fr"}.issubset(set(steam_strings)), "Steam Chinese language mapping missing")

    if original is not None:
        orig = dnfile.dnPE(str(original))
        for table in ("TypeDef", "MethodDef", "Field", "AssemblyRef"):
            require(len(getattr(pe.net.mdtables, table).rows) == len(getattr(orig.net.mdtables, table).rows),
                    f"assembly metadata row count changed: {table}")
        require(bytes(pe.net.metadata.struct.Version).rstrip(b"\0") == b"v2.0.50727", "unexpected CLR metadata version")
    return f"Assembly-CSharp.dll: Awake() maxstack={awake_stack}; Chinese label, default and Steam mappings present"


def verify_resources(path: Path, original: Path | None, en: dict, zh: dict):
    env = UnityPy.load(str(path))
    objs = {obj.path_id: obj for obj in env.objects}
    locale = objs[37].parse_as_object()
    require(locale.m_Name == "Locale-fr", "path ID 37 is not Locale-fr")
    root = ET.fromstring(locale.m_Script)
    got = {node.attrib["key"]: node.text or "" for node in root.findall("Str")}
    require(got == zh, "embedded Chinese Locale-fr differs from translations/zh-CN.json")
    english = objs[38].parse_as_object()
    require(english.m_Name == "Locale", "path ID 38 is not the English Locale")
    en_got = {node.attrib["key"]: node.text or "" for node in ET.fromstring(english.m_Script).findall("Str")}
    require(en_got == en, "English Locale reference changed")
    if original is not None:
        changed = changed_ids(original, path)
        require(changed == [37], f"resources.assets unexpected changed IDs: {changed}")
    return f"resources.assets: {len(got)} embedded Chinese entries ({sum(en[k] != zh[k] for k in en)} translated)"


def verify_shared0(path: Path, original: Path | None, zh: dict):
    env = UnityPy.load(str(path))
    objs = {obj.path_id: obj for obj in env.objects}
    font = parse_font(objs[FONT_PATH_ID].get_raw_data())
    wanted = wanted_chars(zh)
    require(font.char_count == len(font.glyphs) == 314, f"Grizzly glyph count is {font.char_count}/{len(font.glyphs)}")
    require((int(font.atlas_w), int(font.atlas_h)) == (NEW_ATLAS_W, NEW_ATLAS_H), "Grizzly FaceInfo atlas size mismatch")
    require(all(cp in font.glyphs for cp in wanted), "main font lacks a needed Chinese character")
    require(all(ord(c) in font.glyphs for c in "简体中文"), "main font lacks language-label glyphs")
    texture = objs[FONT_TEXTURE_PATH_ID].parse_as_object()
    require((texture.m_Width, texture.m_Height) == (NEW_ATLAS_W, NEW_ATLAS_H), "Grizzly texture size mismatch")
    require(texture.m_TextureFormat == 1, "Grizzly texture is not Alpha8")
    material = objs[FONT_MATERIAL_PATH_ID].parse_as_object()
    props = {name.name: float(value) for name, value in material.m_SavedProperties.m_Floats}
    require((props["_TextureWidth"], props["_TextureHeight"]) == (float(NEW_ATLAS_W), float(NEW_ATLAS_H)),
            "main font material texture size mismatch")
    if original is not None:
        changed = changed_ids(original, path)
        require(changed == [3, 6, 427], f"sharedassets0.assets unexpected changed IDs: {changed}")
        old_font = parse_font(next(o for o in UnityPy.load(str(original)).objects if o.path_id == 427).get_raw_data())
        for gid, (x, y, w, h, xo, yo, xa) in old_font.glyphs.items():
            require(glyph_close(font.glyphs.get(gid), (x, y - LEGACY_Y_OFFSET, w, h, xo, yo, xa)),
                    f"original glyph U+{gid:04X} was not preserved with normalised y")
    return f"sharedassets0.assets: GrizzlyBear5Solid SDF {len(font.glyphs)} glyphs, Alpha8 atlas {NEW_ATLAS_W}x{NEW_ATLAS_H}"


def glyph_close(actual, expected, eps=1e-4):
    return actual is not None and len(actual) == len(expected) and all(abs(a - b) <= eps for a, b in zip(actual, expected))


def verify_shared2(path: Path, original: Path | None, zh: dict):
    env = UnityPy.load(str(path))
    objs = {obj.path_id: obj for obj in env.objects}
    wanted = wanted_chars(zh)
    summaries = []
    for spec in CREDITS_FONT_SPECS:
        font = parse_font(objs[spec["font_id"]].get_raw_data())
        require(font.name == spec["name"], f"unexpected font name at {spec['font_id']}: {font.name}")
        require(font.char_count == len(font.glyphs), f"credits font {spec['font_id']} char count mismatch")
        require(all(cp in font.glyphs for cp in wanted), f"credits font {spec['font_id']} lacks a required glyph")
        texture = objs[spec["texture_id"]].parse_as_object()
        require((texture.m_Width, texture.m_Height) == (spec["atlas_w"], spec["atlas_h"]),
                f"credits texture {spec['texture_id']} size mismatch")
        require(texture.m_TextureFormat == 1, f"credits texture {spec['texture_id']} is not Alpha8")
        material = objs[spec["material_id"]].parse_as_object()
        props = {name.name: float(value) for name, value in material.m_SavedProperties.m_Floats}
        require((props["_TextureWidth"], props["_TextureHeight"]) == (float(spec["atlas_w"]), float(spec["atlas_h"])),
                f"credits material {spec['material_id']} size mismatch")
        summaries.append(f"{font.name}={len(font.glyphs)} glyphs/{spec['atlas_w']}x{spec['atlas_h']}")
    del env, objs
    if original is not None:
        changed = changed_ids(original, path)
        expected = sorted([26, 28, 29, 44, 98, 99])
        require(changed == expected, f"sharedassets2.assets unexpected changed IDs: {changed}")
    return "sharedassets2.assets: " + "; ".join(summaries)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload-dir", type=Path, default=ROOT / "直接复制到游戏目录")
    parser.add_argument("--original-dir", type=Path, default=None,
                        help="optional folder of unmodified Mushroom_11_Data files to enable deep diff checks")
    args = parser.parse_args()
    payload = args.payload_dir.resolve()
    original = args.original_dir.resolve() if args.original_dir else None

    manifest = load_json(ROOT / "manifest.json")
    en = load_json(ROOT / "translations/en-US.json")
    zh = load_json(ROOT / "translations/zh-CN.json")
    validate_translations(en, zh)
    require(len(en) == 102 and len(zh) == 102, "translation table is not 102 entries")
    for item in manifest["files"]:
        file = payload / item["path"]
        require(file.is_file(), f"payload file missing: {item['path']}")
        require(file.stat().st_size == item["size"], f"size mismatch in manifest: {item['path']}")
        require(sha256(file) == item["sha256"], f"SHA-256 mismatch in manifest: {item['path']}")
    print(f"Manifest: {len(manifest['files'])} files, sizes and SHA-256 OK")

    rel = "Mushroom_11_Data"
    orig_dir = original / rel if original else None
    results = [
        verify_resources(payload / rel / "resources.assets", orig_dir / "resources.assets" if orig_dir else None, en, zh),
        verify_shared0(payload / rel / "sharedassets0.assets", orig_dir / "sharedassets0.assets" if orig_dir else None, zh),
        verify_shared2(payload / rel / "sharedassets2.assets", orig_dir / "sharedassets2.assets" if orig_dir else None, zh),
        verify_assembly(payload / rel / "Managed/Assembly-CSharp.dll", orig_dir / "Managed/Assembly-CSharp.dll" if orig_dir else None),
    ]
    for line in results:
        print("PASS", line)
    if original:
        print("PASS deep diff: only intended object IDs changed; original glyphs preserved")
    print("All static checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
