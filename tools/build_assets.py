#!/usr/bin/env python3
"""Rebuild the asset half of the Mushroom 11 Simplified Chinese patch.

Inputs are *unmodified* game files from a supported Steam installation:
  Mushroom_11_Data/resources.assets
  Mushroom_11_Data/sharedassets0.assets
  Mushroom_11_Data/sharedassets2.assets

Outputs (by default under 直接复制到游戏目录/):
  Mushroom_11_Data/resources.assets   - Chinese Locale-fr text table
  Mushroom_11_Data/sharedassets0.assets - GrizzlyBear5Solid SDF with CJK glyphs
  Mushroom_11_Data/sharedassets2.assets - credits fonts with CJK glyphs

The scene files are not touched. The game's TextMeshPro font renderer uses an
SDF (signed distance field) alpha atlas; this script rasterises the required
Chinese characters with ZCOOL KuaiLe, converts them to SDF values matching the
original atlas gradient, adds them to the real runtime fonts (sharedassets0 path
ID 427 and the two credits fonts in sharedassets2) and repacks the atlases.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
from fontTools.ttLib import TTFont
import UnityPy

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORIGINALS = ROOT / ".build/original"
DEFAULT_OUTPUT = ROOT / "直接复制到游戏目录"
DEFAULT_FONT = ROOT / "assets/fonts/ZCOOLKuaiLe-Regular.ttf"
DEFAULT_FALLBACK_FONT = ROOT / "assets/fonts/NotoSansSC-Bold-fallback.ttf"

# Tested Steam build (Mushroom 11 v1.07 B4, Unity 4.6.9f1).
EXPECTED_ORIGINAL_SHA256 = {
    "Mushroom_11_Data/resources.assets": "1e14d18eb0c042e1ebd103abe3a81b58aab7e038cdb474b41580a756806e36f0",
    "Mushroom_11_Data/sharedassets0.assets": "e884acd484f3284611434b62e5e9c40b74a9f1cc312b1bcea0d9a38f5b9cf78e",
    "Mushroom_11_Data/sharedassets2.assets": "35445fa150921656f3179ce33b0048841d41cd361f48abee91ab07b70c4becce",
}

LOCALE_TEXT_ASSET_ID = 37
FONT_PATH_ID = 427
FONT_TEXTURE_PATH_ID = 6
FONT_MATERIAL_PATH_ID = 3

FONT_NAME = "GrizzlyBear5Solid SDF"
FONT_POINT_SIZE = 93.0
OLD_ATLAS_W, OLD_ATLAS_H = 1024, 512
NEW_ATLAS_W, NEW_ATLAS_H = 2048, 1024
# Legacy TMP coordinates in this build range from 518..1018 on a Repeat-wrapped
# 1024x512 texture. Normalising y into the enlarged atlas removes the wrap.
LEGACY_Y_OFFSET = 512
CHINESE_RENDER_PX = 80
SDF_ALPHA_SLOPE = 21.0
SDF_RENDER_MARGIN = 14
PACK_GAP = 2

# Strings injected by PatchMushroom11.exe that are not part of Locale-fr.
UI_LABEL_TEXT = "简体中文"

# Additional runtime fonts used only by the scrolling credits in sharedassets2.
CREDITS_FONT_SPECS = [
    {"font_id": 98, "texture_id": 44, "material_id": 28, "name": "GrizzlyBear5Solid All Accents Sub SDF",
     "render_px": 46, "slope": 21.0, "atlas_w": 1024, "atlas_h": 1024},
    {"font_id": 99, "texture_id": 29, "material_id": 26, "name": "ARIAL SDF",
     "render_px": 60, "slope": 19.0, "atlas_w": 1024, "atlas_h": 1024},
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text("utf-8"))


PLACEHOLDER_RE = re.compile(r"\{[^{}]*\}|&lt;/?size(?:=\d+)?&gt;")


def validate_translations(en: dict[str, str], zh: dict[str, str]) -> None:
    if list(en.keys()) != list(zh.keys()):
        missing = sorted(set(en) - set(zh))
        extra = sorted(set(zh) - set(en))
        raise SystemExit(f"translation key mismatch: missing={missing}, extra={extra}")
    for key, english in en.items():
        chinese = zh[key]
        if PLACEHOLDER_RE.findall(english) != PLACEHOLDER_RE.findall(chinese):
            raise SystemExit(f"placeholder mismatch in {key}: {english!r} -> {chinese!r}")
        for token in ("{", "}"):
            if english.count(token) != chinese.count(token):
                raise SystemExit(f"unbalanced placeholder braces in {key}")
        # Credits rolls rely on explicit line breaks for vertical alignment.
        if key.startswith("CREDITS_ROLL_") and english.count("\n") != chinese.count("\n"):
            if key not in ("CREDITS_ROLL_EPI_SFX_B",):
                raise SystemExit(f"line count changed in {key}: {english.count(chr(10))} -> {chinese.count(chr(10))}")


def wanted_chars(zh: dict[str, str]) -> list[int]:
    """Every non-ASCII glyph needed by the translated Locale and the injected language label."""
    text = "".join(zh.values()) + UI_LABEL_TEXT
    return sorted({ord(c) for c in text if ord(c) > 126 and c not in "\r\n\t"})


def build_locale_xml(zh: dict[str, str]) -> str:
    lines = ["<Locale>", ""]
    for key, value in zh.items():
        lines.append(f'\t<Str key="{html.escape(key, quote=True)}">{html.escape(value, quote=False)}</Str>')
    lines += ["", "</Locale>"]
    xml = "\n".join(lines) + "\n"
    parsed = ET.fromstring(xml)
    got = {node.attrib["key"]: node.text or "" for node in parsed.findall("Str")}
    if got != zh:
        raise SystemExit("generated Locale XML does not round-trip through a standard XML parser")
    return xml


def patch_resources(source: Path, output: Path, xml: str) -> None:
    env = UnityPy.load(str(source))
    found = False
    for obj in env.objects:
        if obj.path_id == LOCALE_TEXT_ASSET_ID:
            text = obj.parse_as_object()
            if text.m_Name != "Locale-fr":
                raise SystemExit(f"unexpected TextAsset at path ID {LOCALE_TEXT_ASSET_ID}: {text.m_Name!r}")
            text.m_Script = xml
            text.save()
            found = True
            break
    if not found:
        raise SystemExit("Locale-fr TextAsset was not found in resources.assets")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(env.file.save(packer="none"))


@dataclass
class FontAsset:
    header: bytes
    name: str
    face_name: str
    point_size: float
    padding: float
    line_height: float
    baseline: float
    ascender: float
    descender: float
    center_line: float
    underline: float
    underline_thickness: float
    tab_width: float
    char_count: int
    atlas_w: float
    atlas_h: float
    atlas_file: int
    atlas_id: int
    material_file: int
    material_id: int
    kernings: list[tuple[int, int, float]]
    glyphs: dict[int, tuple[float, float, float, float, float, float, float]]
    trailing: bytes


def parse_font(raw: bytes) -> FontAsset:
    off = 0x14

    def read_string(offset: int):
        length = struct.unpack_from("<I", raw, offset)[0]
        value = raw[offset + 4 : offset + 4 + length].rstrip(b"\0").decode("utf-8")
        return value, (offset + 4 + length + 3) & ~3

    name, off = read_string(off)
    face_name, off = read_string(off)
    values = struct.unpack_from("<10f", raw, off)
    off += 40
    char_count, = struct.unpack_from("<i", raw, off)
    off += 4
    atlas_w, atlas_h = struct.unpack_from("<2f", raw, off)
    off += 8
    atlas_file, atlas_id = struct.unpack_from("<2i", raw, off)
    off += 8
    material_file, material_id = struct.unpack_from("<2i", raw, off)
    off += 8
    kcount, = struct.unpack_from("<i", raw, off)
    off += 4
    kernings = []
    for _ in range(kcount):
        kernings.append(struct.unpack_from("<iif", raw, off))
        off += 12
    gcount, = struct.unpack_from("<i", raw, off)
    off += 4
    glyphs = {}
    for _ in range(gcount):
        gid, x, y, w, h, xo, yo, xa = struct.unpack_from("<i7f", raw, off)
        off += 32
        glyphs[gid] = (x, y, w, h, xo, yo, xa)
    return FontAsset(
        raw[:0x14], name, face_name, values[0], values[1], values[2], values[3],
        values[4], values[5], values[6], values[7], values[8], values[9],
        char_count, atlas_w, atlas_h, atlas_file, atlas_id, material_file, material_id,
        kernings, glyphs, raw[off:],
    )


def serialize_font(font: FontAsset, glyphs, atlas_w: int, atlas_h: int) -> bytes:
    def wstr(value: str) -> bytes:
        data = value.encode("utf-8")
        return struct.pack("<I", len(data)) + data + b"\0" * ((-len(data)) % 4)

    out = font.header + wstr(font.name) + wstr(font.face_name)
    out += struct.pack(
        "<10fi2f2i2i",
        font.point_size, font.padding, font.line_height, font.baseline, font.ascender,
        font.descender, font.center_line, font.underline, font.underline_thickness,
        font.tab_width, len(glyphs), float(atlas_w), float(atlas_h), font.atlas_file,
        font.atlas_id, font.material_file, font.material_id,
    )
    out += struct.pack("<i", len(font.kernings))
    for left, right, advance in font.kernings:
        out += struct.pack("<iif", left, right, advance)
    out += struct.pack("<i", len(glyphs))
    for gid in sorted(glyphs):
        out += struct.pack("<i7f", gid, *glyphs[gid])
    return out + font.trailing


@dataclass
class ShelfBin:
    x: int
    y: int
    w: int
    h: int
    cursor_x: int = 0
    shelf_y: int = 0
    shelf_h: int = 0
    used: int = 0


def pack_glyphs(rects, old_w, old_h, new_w, new_h, gap=2):
    """Shelf-pack (id,width,height) around the preserved original atlas region."""
    bins = [
        ShelfBin(0, old_h, new_w, new_h - old_h),
        ShelfBin(old_w, 0, new_w - old_w, old_h),
    ]
    placed = {}
    for gid, w, h in sorted(rects, key=lambda r: (-r[2], -r[1], r[0])):
        for shelf in bins:
            if w > shelf.w or h > shelf.h:
                continue
            if shelf.cursor_x + w > shelf.w:
                shelf.shelf_y += shelf.shelf_h + gap
                shelf.shelf_h = 0
                shelf.cursor_x = 0
            if shelf.shelf_y + h > shelf.h:
                continue
            placed[gid] = (shelf.x + shelf.cursor_x, shelf.y + shelf.shelf_y, w, h)
            shelf.cursor_x += w + gap
            shelf.shelf_h = max(shelf.shelf_h, h)
            shelf.used += w * h
            break
        else:
            raise SystemExit(f"atlas is full while placing U+{gid:04X} ({w}x{h})")
    return placed, bins


_font_cache: dict[tuple[str, int], tuple[ImageFont.FreeTypeFont, set[int]]] = {}


def load_font(path: Path, render_px: int):
    key = (str(path), render_px)
    if key not in _font_cache:
        _font_cache[key] = (ImageFont.truetype(str(path), render_px), set(TTFont(path).getBestCmap()))
    return _font_cache[key]


def render_sdf_glyph(ch: str, font_path: Path, fallback_font: Path, render_px: int, slope: float):
    selected = None
    for candidate in (font_path, fallback_font):
        font, cmap = load_font(candidate, render_px)
        if ord(ch) in cmap:
            selected = (candidate, font)
            break
    if selected is None:
        raise SystemExit(f"U+{ord(ch):04X} {ch!r} is missing from {font_path.name} and the fallback font")
    _, font = selected
    bbox = font.getbbox(ch, anchor="ls")
    if not bbox or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
        raise SystemExit(f"cannot rasterise U+{ord(ch):04X} {ch!r}")
    left, top, right, bottom = bbox
    w, h = right - left, bottom - top
    margin = SDF_RENDER_MARGIN
    mask_img = Image.new("L", (w + 2 * margin, h + 2 * margin), 0)
    ImageDraw.Draw(mask_img).text(
        (margin - left, margin - top), ch, font=font, fill=255, anchor="ls",
    )
    mask = np.array(mask_img)
    inside = mask >= 128
    signed_distance = distance_transform_edt(inside) - distance_transform_edt(~inside)
    alpha = np.clip(127.5 + signed_distance * slope, 0, 255).astype(np.uint8)
    return alpha[margin : margin + h, margin : margin + w], (left, -top, float(font.getlength(ch)))


def patch_shared_assets(source: Path, output: Path, zh: dict[str, str], font_path: Path, fallback_font: Path) -> dict:
    # Read-only extraction pass.
    extract_env = UnityPy.load(str(source))
    objects = {obj.path_id: obj for obj in extract_env.objects}
    font_raw = objects[FONT_PATH_ID].get_raw_data()
    font = parse_font(font_raw)
    if (font.name, int(font.atlas_w), int(font.atlas_h)) != (FONT_NAME, OLD_ATLAS_W, OLD_ATLAS_H):
        raise SystemExit("unexpected TMP font asset; only GrizzlyBear5Solid SDF 1024x512 is supported")
    legacy_atlas = np.array(objects[FONT_TEXTURE_PATH_ID].parse_as_object().image.getchannel("A"))
    if legacy_atlas.shape != (OLD_ATLAS_H, OLD_ATLAS_W):
        raise SystemExit(f"unexpected font atlas image shape {legacy_atlas.shape}")

    # Convert the legacy Repeat-wrapped y coordinates to normal atlas coordinates.
    glyphs = {}
    for gid, (x, y, w, h, xo, yo, xa) in font.glyphs.items():
        ny = y - LEGACY_Y_OFFSET
        if not (0 <= x and x + w <= OLD_ATLAS_W and 0 <= ny and ny + h <= OLD_ATLAS_H):
            raise SystemExit(f"legacy glyph U+{gid:04X} does not fit the preserved atlas region")
        glyphs[gid] = (x, ny, w, h, xo, yo, xa)

    wanted = wanted_chars(zh)
    rendered = {}
    for cp in wanted:
        if cp in glyphs:
            continue
        alpha, (xo, yo, advance) = render_sdf_glyph(chr(cp), font_path, fallback_font, CHINESE_RENDER_PX, SDF_ALPHA_SLOPE)
        rendered[cp] = (alpha, xo, yo, advance)

    placed, bins = pack_glyphs(
        [(cp, image.shape[1], image.shape[0]) for cp, (image, xo, yo, advance) in rendered.items()],
        OLD_ATLAS_W, OLD_ATLAS_H, NEW_ATLAS_W, NEW_ATLAS_H, PACK_GAP,
    )
    atlas = np.zeros((NEW_ATLAS_H, NEW_ATLAS_W), dtype=np.uint8)
    atlas[:OLD_ATLAS_H, :OLD_ATLAS_W] = legacy_atlas
    for cp, (image, xo, yo, advance) in rendered.items():
        x, y, w, h = placed[cp]
        atlas[y : y + h, x : x + w] = image
        glyphs[cp] = (float(x), float(y), float(w), float(h), float(xo), float(yo), float(advance))

    new_font_raw = serialize_font(font, glyphs, NEW_ATLAS_W, NEW_ATLAS_H)
    rgba = np.zeros((NEW_ATLAS_H, NEW_ATLAS_W, 4), dtype=np.uint8)
    rgba[..., 3] = atlas
    atlas_image = Image.fromarray(rgba, "RGBA")

    # Modification pass on a fresh environment.
    env = UnityPy.load(str(source))
    touched = []
    for obj in env.objects:
        if obj.path_id == FONT_PATH_ID:
            obj.set_raw_data(new_font_raw)
            touched.append("font")
        elif obj.path_id == FONT_TEXTURE_PATH_ID:
            texture = obj.parse_as_object()
            texture.image = atlas_image
            texture.save()
            touched.append("texture")
        elif obj.path_id == FONT_MATERIAL_PATH_ID:
            material = obj.parse_as_object()
            properties = []
            found = set()
            for name, value in material.m_SavedProperties.m_Floats:
                if name.name == "_TextureWidth":
                    value = float(NEW_ATLAS_W)
                    found.add("_TextureWidth")
                elif name.name == "_TextureHeight":
                    value = float(NEW_ATLAS_H)
                    found.add("_TextureHeight")
                properties.append((name, value))
            if found != {"_TextureWidth", "_TextureHeight"}:
                raise SystemExit("TMP material is missing _TextureWidth/_TextureHeight")
            material.m_SavedProperties.m_Floats = properties
            material.save()
            touched.append("material")
    if touched != ["material", "texture", "font"]:
        raise SystemExit(f"unexpected modified objects in sharedassets0.assets: {touched}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(env.file.save(packer="none"))
    return {
        "font": font.name,
        "original_glyphs": len(font.glyphs),
        "added_glyphs": len(rendered),
        "total_glyphs": len(glyphs),
        "atlas": [NEW_ATLAS_W, NEW_ATLAS_H],
        "legacy_y_offset": LEGACY_Y_OFFSET,
        "render_px": CHINESE_RENDER_PX,
        "sdf_alpha_slope": SDF_ALPHA_SLOPE,
        "packing_bins": [{"w": bin_.w, "h": bin_.h, "used": bin_.used} for bin_ in bins],
        "glyph_artifacts": {"min_w": min(v[0].shape[1] for v in rendered.values()), "max_w": max(v[0].shape[1] for v in rendered.values()),
                            "min_h": min(v[0].shape[0] for v in rendered.values()), "max_h": max(v[0].shape[0] for v in rendered.values())},
    }


def patch_credits_assets(source: Path, output: Path, zh: dict[str, str], font_path: Path, fallback_font: Path) -> list[dict]:
    """Add CJK glyphs to both TMP fonts used by the scrolling credits."""
    wanted = wanted_chars(zh)
    by_font = {spec["font_id"]: spec for spec in CREDITS_FONT_SPECS}
    by_texture = {spec["texture_id"]: spec for spec in CREDITS_FONT_SPECS}
    by_material = {spec["material_id"]: spec for spec in CREDITS_FONT_SPECS}

    extract_env = UnityPy.load(str(source))
    objs = {obj.path_id: obj for obj in extract_env.objects}
    replacements = {}
    summaries = []
    for spec in CREDITS_FONT_SPECS:
        font_obj = objs[spec["font_id"]]
        font = parse_font(font_obj.get_raw_data())
        if (font.name, int(font.atlas_w), int(font.atlas_h)) != (spec["name"], 512, 512):
            raise SystemExit(f"unexpected credits font at path ID {spec['font_id']}: {font.name!r} {font.atlas_w}x{font.atlas_h}")
        old_atlas = np.array(objs[spec["texture_id"]].parse_as_object().image.getchannel("A"))
        if old_atlas.shape != (512, 512):
            raise SystemExit(f"unexpected credits font atlas shape at path ID {spec['texture_id']}: {old_atlas.shape}")

        glyphs = dict(font.glyphs)
        for gid, (x, y, w, h, xo, yo, xa) in glyphs.items():
            if h > 0 and not (0 <= x and x + w <= 512 and 0 <= y and y + h <= 512):
                raise SystemExit(f"credits font glyph U+{gid:04X} does not fit its original 512x512 atlas")

        rendered = {}
        for cp in wanted:
            if cp in glyphs:
                continue
            alpha, (xo, yo, advance) = render_sdf_glyph(chr(cp), font_path, fallback_font, spec["render_px"], spec["slope"])
            rendered[cp] = (alpha, xo, yo, advance)
        placed, bins = pack_glyphs(
            [(cp, image.shape[1], image.shape[0]) for cp, (image, xo, yo, advance) in rendered.items()],
            512, 512, spec["atlas_w"], spec["atlas_h"], PACK_GAP,
        )
        atlas = np.zeros((spec["atlas_h"], spec["atlas_w"]), dtype=np.uint8)
        atlas[:512, :512] = old_atlas
        for cp, (image, xo, yo, advance) in rendered.items():
            x, y, w, h = placed[cp]
            atlas[y : y + h, x : x + w] = image
            glyphs[cp] = (float(x), float(y), float(w), float(h), float(xo), float(yo), float(advance))
        new_raw = serialize_font(font, glyphs, spec["atlas_w"], spec["atlas_h"])
        rgba = np.zeros((spec["atlas_h"], spec["atlas_w"], 4), dtype=np.uint8)
        rgba[..., 3] = atlas
        replacements[spec["font_id"]] = new_raw
        replacements[spec["texture_id"]] = Image.fromarray(rgba, "RGBA")
        summaries.append({
            "font_id": spec["font_id"], "name": font.name, "point_size": font.point_size,
            "original_glyphs": len(font.glyphs), "added_glyphs": len(rendered), "total_glyphs": len(glyphs),
            "atlas": [spec["atlas_w"], spec["atlas_h"]], "render_px": spec["render_px"], "sdf_alpha_slope": spec["slope"],
            "packing_bins": [{"w": bin_.w, "h": bin_.h, "used": bin_.used} for bin_ in bins],
            "glyph_artifacts": {"min_w": min(v[0].shape[1] for v in rendered.values()), "max_w": max(v[0].shape[1] for v in rendered.values()),
                                "min_h": min(v[0].shape[0] for v in rendered.values()), "max_h": max(v[0].shape[0] for v in rendered.values())},
        })
    del extract_env, objs

    env = UnityPy.load(str(source))
    touched = []
    for obj in env.objects:
        if obj.path_id in by_font:
            obj.set_raw_data(replacements[obj.path_id])
            touched.append(("font", obj.path_id))
        elif obj.path_id in by_texture:
            texture = obj.parse_as_object()
            texture.image = replacements[obj.path_id]
            texture.save()
            touched.append(("texture", obj.path_id))
        elif obj.path_id in by_material:
            spec = by_material[obj.path_id]
            material = obj.parse_as_object()
            properties = []
            found = set()
            for name, value in material.m_SavedProperties.m_Floats:
                if name.name == "_TextureWidth":
                    value = float(spec["atlas_w"])
                    found.add("_TextureWidth")
                elif name.name == "_TextureHeight":
                    value = float(spec["atlas_h"])
                    found.add("_TextureHeight")
                properties.append((name, value))
            if found != {"_TextureWidth", "_TextureHeight"}:
                raise SystemExit(f"credits material {obj.path_id} lacks texture size properties")
            material.m_SavedProperties.m_Floats = properties
            material.save()
            touched.append(("material", obj.path_id))
    expected_touched = {
        ("font", spec["font_id"]) for spec in CREDITS_FONT_SPECS
    } | {
        ("texture", spec["texture_id"]) for spec in CREDITS_FONT_SPECS
    } | {
        ("material", spec["material_id"]) for spec in CREDITS_FONT_SPECS
    }
    if set(touched) != expected_touched:
        raise SystemExit(f"unexpected modified objects in sharedassets2.assets: {touched}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(env.file.save(packer="none"))
    return summaries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--original-dir", type=Path, default=DEFAULT_ORIGINALS,
                        help="folder containing unmodified Mushroom_11_Data/{resources,sharedassets0}.assets")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT,
                        help="payload root to write Mushroom_11_Data/ into")
    parser.add_argument("--font", type=Path, default=DEFAULT_FONT, help="Chinese TTF used to rasterise glyphs")
    parser.add_argument("--fallback-font", type=Path, default=DEFAULT_FALLBACK_FONT,
                        help="small Latin fallback TTF for glyphs absent from the Chinese font (currently only É)")
    args = parser.parse_args()

    originals = args.original_dir.resolve()
    out_dir = args.out_dir.resolve()
    font_path = args.font.resolve()
    fallback_font = args.fallback_font.resolve()
    if not font_path.is_file():
        raise SystemExit(f"font not found: {font_path}")
    if not fallback_font.is_file():
        raise SystemExit(f"fallback font not found: {fallback_font}")

    resource_src = originals / "Mushroom_11_Data/resources.assets"
    shared_src = originals / "Mushroom_11_Data/sharedassets0.assets"
    credits_src = originals / "Mushroom_11_Data/sharedassets2.assets"
    for path in (resource_src, shared_src, credits_src):
        if not path.is_file():
            raise SystemExit(f"missing original asset: {path}")
        expected = EXPECTED_ORIGINAL_SHA256[path.relative_to(originals).as_posix()]
        actual = sha256_file(path)
        if actual != expected:
            raise SystemExit(f"unsupported game version or already-patched file: {path}\nsha256={actual}\nexpected={expected}")

    en = load_json(ROOT / "translations/en-US.json")
    zh = load_json(ROOT / "translations/zh-CN.json")
    validate_translations(en, zh)
    xml = build_locale_xml(zh)

    resource_out = out_dir / "Mushroom_11_Data/resources.assets"
    shared_out = out_dir / "Mushroom_11_Data/sharedassets0.assets"
    credits_out = out_dir / "Mushroom_11_Data/sharedassets2.assets"
    patch_resources(resource_src, resource_out, xml)
    summary = patch_shared_assets(shared_src, shared_out, zh, font_path, fallback_font)
    credits_summary = patch_credits_assets(credits_src, credits_out, zh, font_path, fallback_font)

    print("Built asset localization:")
    print(f"  locale entries: {len(zh)} (translated: {sum(en[k] != zh[k] for k in en)})")
    print(f"  {resource_out}  sha256={sha256_file(resource_out)}  size={resource_out.stat().st_size}")
    print(f"  {shared_out}  sha256={sha256_file(shared_out)}  size={shared_out.stat().st_size}")
    print(f"  {credits_out}  sha256={sha256_file(credits_out)}  size={credits_out.stat().st_size}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Credits fonts:")
    print(json.dumps(credits_summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
