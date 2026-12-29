#!/usr/bin/env python3
"""Regenerate missing GFM province links from Vic2 definition + HoI4 map geometry.

Reads:
  $GFM_MOD/map/definition.csv
  $GFM_MOD/map/positions.txt
  $HOI4_DIR/map/definition.csv + provinces.bmp (province centroids)
  data/configurables/province_mappings.txt (name fallbacks)
  data/configurables/Greater Flavor Mod_province_mappings.txt (existing + output)

Usage:
  GFM_MOD=/path/to/mod/GFM HOI4_DIR=/path/to/Hearts\\ of\\ Iron\\ IV \\
    python3 scripts/sync_gfm_province_mappings.py
"""
from __future__ import annotations

import os
import re
import struct
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from math import inf

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent

AUTO_MARKER = "# --- GFM provinces added by scripts/sync_gfm_province_mappings.py ---"

# Vic2 id -> HoI4 provinces (history-checked; do not infer from numeric id collisions).
GFM_PINNED_VIC2_HOI4: dict[int, tuple[int, ...]] = {
    3683: (3987, 9983, 10082),  # Tozeur (GFM); not HoI4 province 3683 / not Bakhmut
    3907: (502, 11461, 6530, 3479),  # Bakhmut; split from former vic2 974 Kramatorsk
}

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from validate_gfm_province_mappings import (  # noqa: E402
    core_overlap,
    load_gfm_province_history,
    load_hoi4_province_tags,
)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def strip_acc(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str) -> str:
    return strip_acc(s.strip().lower())


def load_definition(def_csv: Path) -> dict[int, str]:
    ids_def: dict[int, str] = {}
    for line in read_text(def_csv).splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        parts = line.split(";")
        if parts[0].isdigit():
            name = parts[4].strip() if len(parts) > 4 else ""
            ids_def[int(parts[0])] = name
    return ids_def


def load_hoi4_types(def_csv: Path) -> dict[int, str]:
    types: dict[int, str] = {}
    for line in read_text(def_csv).splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        parts = line.split(";")
        if parts[0].isdigit() and len(parts) > 4:
            types[int(parts[0])] = parts[4].strip().lower()
    return types


def load_hoi4_centroids(hoi4_map: Path) -> dict[int, tuple[float, float]]:
    def_csv = hoi4_map / "definition.csv"
    bmp_path = hoi4_map / "provinces.bmp"
    colors: dict[tuple[int, int, int], int] = {}
    for line in read_text(def_csv).splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        parts = line.split(";")
        if not parts[0].isdigit():
            continue
        pid = int(parts[0])
        colors[(int(parts[1]), int(parts[2]), int(parts[3]))] = pid

    data = bmp_path.read_bytes()
    width = struct.unpack_from("<i", data, 18)[0]
    height = struct.unpack_from("<i", data, 22)[0]
    offset = struct.unpack_from("<i", data, 10)[0]
    row_size = (width * 3 + 3) & ~3

    sums: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for y in range(height):
        row_off = offset + y * row_size
        for x in range(width):
            i = row_off + x * 3
            b, g, r = data[i], data[i + 1], data[i + 2]
            pid = colors.get((r, g, b))
            if pid is None:
                continue
            sums[pid][0] += x
            sums[pid][1] += height - 1 - y
            sums[pid][2] += 1

    out: dict[int, tuple[float, float]] = {}
    for pid, (sx, sy, n) in sums.items():
        if n:
            out[pid] = (sx / n, sy / n)
    return out


def load_positions(pos_path: Path) -> dict[int, tuple[float, float]]:
    coords: dict[int, tuple[float, float]] = {}
    text = read_text(pos_path)
    for m in re.finditer(r"^(\d+)\s*=\s*\{(.*?)^\}", text, re.MULTILINE | re.DOTALL):
        pid = int(m.group(1))
        block = m.group(2)
        for label in ("city", "unit", "text_position"):
            mm = re.search(
                rf"{label}\s*=\s*\{{[^}}]*x\s*=\s*([\d.+-]+)[^}}]*y\s*=\s*([\d.+-]+)",
                block,
                re.DOTALL,
            )
            if mm:
                coords[pid] = (float(mm.group(1)), float(mm.group(2)))
                break
    return coords


def parse_mapping_file(path: Path) -> dict[int, tuple[int, ...]]:
    line_re = re.compile(r"^\s*link\s*=\s*\{([^}]*)\}\s*#\s*(.*)$")
    vic_to_hois: dict[int, tuple[int, ...]] = {}
    for line in read_text(path).splitlines():
        m = line_re.match(line)
        if not m:
            continue
        inside = m.group(1)
        hois = tuple(int(x) for x in re.findall(r"hoi4\s*=\s*(\d+)", inside))
        if not hois:
            continue
        for v in re.findall(r"vic2\s*=\s*(\d+)", inside):
            vic_to_hois[int(v)] = hois
    return vic_to_hois


def load_name_fallbacks(base_mappings: Path) -> dict[str, tuple[int, ...]]:
    line_re = re.compile(r"^\s*link\s*=\s*\{([^}]*)\}\s*#\s*(.*)$")
    name_to_hois: dict[str, tuple[int, ...]] = {}
    for line in read_text(base_mappings).splitlines():
        m = line_re.match(line)
        if not m:
            continue
        inside, comment = m.group(1), m.group(2)
        hois = tuple(int(x) for x in re.findall(r"hoi4\s*=\s*(\d+)", inside))
        if not hois or "->" not in comment:
            continue
        left, _ = comment.split("->", 1)
        for raw in left.split(","):
            n = norm(raw)
            if n:
                name_to_hois[n] = hois
    return name_to_hois


def hois_for_name(name: str, name_to_hois: dict[str, tuple[int, ...]]) -> tuple[int, ...] | None:
    n = norm(name)
    if n in name_to_hois:
        return name_to_hois[n]
    if name.lower().startswith("lake "):
        n2 = norm(name[5:])
        if n2 in name_to_hois:
            return name_to_hois[n2]
    return None


def lstsq_affine(
    vic: list[tuple[float, float]], hoi: list[tuple[float, float]]
) -> tuple[float, float, float, float, float, float]:
    """Map (vx, vy) -> (hx, hy) with independent affines."""
    if len(vic) < 3:
        raise ValueError("need at least 3 calibration points")

    def fit_1d(target: list[float]) -> tuple[float, float, float]:
        sxx = sxy = sx = sy = s1 = 0.0
        stx = sty = st1 = 0.0
        syy = 0.0
        for (vx, vy), t in zip(vic, target, strict=True):
            sxx += vx * vx
            sxy += vx * vy
            syy += vy * vy
            sx += vx
            sy += vy
            s1 += 1.0
            stx += vx * t
            sty += vy * t
            st1 += t
        m = [
            [sxx, sxy, sx, stx],
            [sxy, syy, sy, sty],
            [sx, sy, s1, st1],
        ]
        return solve_3x3(m)

    ax, bx, cx = fit_1d([p[0] for p in hoi])
    ay, by, cy = fit_1d([p[1] for p in hoi])
    return ax, bx, cx, ay, by, cy


def solve_3x3(m: list[list[float]]) -> tuple[float, float, float]:
    a, b, c, d = m[0][0], m[0][1], m[0][2], m[0][3]
    e, f, g, h = m[1][0], m[1][1], m[1][2], m[1][3]
    i, j, k, l = m[2][0], m[2][1], m[2][2], m[2][3]

    def det3(
        a1: float,
        b1: float,
        c1: float,
        a2: float,
        b2: float,
        c2: float,
        a3: float,
        b3: float,
        c3: float,
    ) -> float:
        return (
            a1 * (b2 * c3 - b3 * c2)
            - b1 * (a2 * c3 - a3 * c2)
            + c1 * (a2 * b3 - a3 * b2)
        )

    det = det3(a, b, c, e, f, g, i, j, k)
    if abs(det) < 1e-12:
        raise ValueError("singular calibration matrix")
    x = det3(d, b, c, h, f, g, l, j, k) / det
    y = det3(a, d, c, e, h, g, i, l, k) / det
    z = det3(a, b, d, e, f, h, i, j, l) / det
    return x, y, z


def apply_affine(
    p: tuple[float, float], coef: tuple[float, float, float, float, float, float]
) -> tuple[float, float]:
    ax, bx, cx, ay, by, cy = coef
    return (ax * p[0] + bx * p[1] + cx, ay * p[0] + by * p[1] + cy)


def vic2_category(name: str) -> str:
    n = norm(name)
    if re.search(r"\blake\b", n):
        return "lake"
    sea_re = re.compile(
        r"\b("
        r"sea|ocean|gulf|bay|coast|strait|channel|trench|basin|deeps|pass|atoll|"
        r"reef|shoal|bank|ridge|fracture|escarpment|seamount|plain|flats|trough|arch|shelf"
        r")\b"
    )
    if sea_re.search(n):
        return "sea"
    return "land"


def calibration_pairs(
    gf_path: Path,
    base_path: Path,
    vic_coords: dict[int, tuple[float, float]],
    hoi_coords: dict[int, tuple[float, float]],
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    line_re = re.compile(r"^\s*link\s*=\s*\{([^}]*)\}\s*#\s*(.*)$")
    pairs: list[tuple[int, int]] = []

    def ingest(path: Path, skip_auto: bool) -> None:
        for line in read_text(path).splitlines():
            if skip_auto and AUTO_MARKER in line:
                break
            m = line_re.match(line)
            if not m:
                continue
            if "GFM; nearest vic2" in m.group(2) or "GFM; geo hoi4" in m.group(2):
                continue
            inside = m.group(1)
            vics = [int(x) for x in re.findall(r"vic2\s*=\s*(\d+)", inside)]
            hois = [int(x) for x in re.findall(r"hoi4\s*=\s*(\d+)", inside)]
            if len(vics) == 1 and hois:
                pairs.append((vics[0], hois[0]))

    ingest(gf_path, skip_auto=True)
    ingest(base_path, skip_auto=False)

    out: list[tuple[tuple[float, float], tuple[float, float]]] = []
    seen: set[tuple[int, int]] = set()
    for v, h in pairs:
        if (v, h) in seen:
            continue
        seen.add((v, h))
        if v in vic_coords and h in hoi_coords:
            out.append((vic_coords[v], hoi_coords[h]))
    return out


def nearest_hoi4_provinces(
    target: tuple[float, float],
    hoi_coords: dict[int, tuple[float, float]],
    hoi_types: dict[int, str],
    want_type: str,
    limit: int = 3,
    max_dist: float = 220.0,
    vic_tags: set[str] | None = None,
    hoi_prov_tags: dict[int, set[str]] | None = None,
) -> tuple[int, ...]:
    scored: list[tuple[float, int]] = []
    for pid, c in hoi_coords.items():
        d = (target[0] - c[0]) ** 2 + (target[1] - c[1]) ** 2
        scored.append((d, pid))
    scored.sort()

    picked: list[int] = []
    for d, pid in scored:
        if d > max_dist * max_dist:
            break
        ptype = hoi_types.get(pid, "land")
        if want_type == "lake" and ptype != "lake":
            continue
        if want_type == "sea" and ptype != "sea":
            continue
        if want_type == "land" and ptype not in ("land", "impassable"):
            continue
        if vic_tags and hoi_prov_tags:
            htags = hoi_prov_tags.get(pid, set())
            if htags and not core_overlap(vic_tags, htags):
                continue
        picked.append(pid)
        if len(picked) >= limit:
            break

    if not picked and scored:
        for _, pid in scored:
            ptype = hoi_types.get(pid, "land")
            if want_type == "lake" and ptype != "lake":
                continue
            if want_type == "sea" and ptype != "sea":
                continue
            if want_type == "land" and ptype not in ("land", "impassable"):
                continue
            if vic_tags and hoi_prov_tags:
                htags = hoi_prov_tags.get(pid, set())
                if htags and not core_overlap(vic_tags, htags):
                    continue
            picked = [pid]
            break
        if not picked and scored:
            picked = [scored[0][1]]
    return tuple(picked)


def hoi_type_label(hoi_types: dict[int, str], hois: tuple[int, ...]) -> str:
    labels = []
    for h in hois:
        t = hoi_types.get(h, "land")
        labels.append({"land": "land", "sea": "sea", "lake": "lake"}.get(t, t))
    return ", ".join(labels)


def strip_auto_gfm_sections(text: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    skipping = False
    for line in lines:
        if AUTO_MARKER in line:
            skipping = True
            continue
        if skipping:
            if line.strip().startswith("link = {"):
                continue
            skipping = False
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def build_new_links(
    ids_def: dict[int, str],
    vic_coords: dict[int, tuple[float, float]],
    vic_to_hois: dict[int, tuple[int, ...]],
    name_to_hois: dict[str, tuple[int, ...]],
    hoi_coords: dict[int, tuple[float, float]],
    hoi_types: dict[int, str],
    affine: tuple[float, float, float, float, float, float],
    vic_cores: dict[int, set[str]],
    hoi_prov_tags: dict[int, set[str]],
) -> list[str]:
    mapped_ids = set(vic_to_hois.keys())
    missing = sorted(set(ids_def.keys()) - mapped_ids)
    out: list[str] = []
    for pid in missing:
        name = ids_def[pid]
        if pid in GFM_PINNED_VIC2_HOI4:
            hois = GFM_PINNED_VIC2_HOI4[pid]
            hstr = " ".join(f"hoi4 = {h}" for h in hois)
            suffix = hoi_type_label(hoi_types, hois)
            cmt = f"# {name} -> {suffix} (GFM; pinned mapping)"
            out.append(f"\tlink = {{ vic2 = {pid} {hstr} }} {cmt}")
            continue
        hois = hois_for_name(name, name_to_hois)
        method = "vanilla name match"
        if hois is None:
            vpos = vic_coords.get(pid)
            if vpos is None:
                raise RuntimeError(f"No Vic2 position for province {pid} {name!r}")
            target = apply_affine(vpos, affine)
            want = vic2_category(name)
            hois = nearest_hoi4_provinces(
                target,
                hoi_coords,
                hoi_types,
                want,
                vic_tags=vic_cores.get(pid, set()),
                hoi_prov_tags=hoi_prov_tags,
            )
            method = f"geo hoi4 ({want})"
        if not hois:
            raise RuntimeError(f"No mapping strategy for Vic2 {pid} {name!r}")
        hstr = " ".join(f"hoi4 = {h}" for h in hois)
        suffix = hoi_type_label(hoi_types, hois)
        cmt = f"# {name} -> {suffix} (GFM; {method})"
        out.append(f"\tlink = {{ vic2 = {pid} {hstr} }} {cmt}")
    return out


def merge_hoi4_subdivision_provinces(
    gf_path: Path,
    base_path: Path,
    orphan_min: int = 13363,
    orphan_max: int = 13413,
) -> int:
    """Add HoI4 map-split provinces from base mappings into existing GFM links."""
    orphan_ids = set(range(orphan_min, orphan_max + 1))
    line_re = re.compile(r"^\s*link\s*=\s*\{([^}]*)\}\s*(#.*)$")

    def vic2_tuple(inside: str) -> tuple[int, ...]:
        return tuple(int(x) for x in re.findall(r"vic2\s*=\s*(\d+)", inside))

    def hoi4_list(inside: str) -> list[int]:
        return [int(x) for x in re.findall(r"hoi4\s*=\s*(\d+)", inside)]

    vic2_extras: dict[int, set[int]] = {}
    for line in read_text(base_path).splitlines():
        m = line_re.match(line)
        if not m:
            continue
        inside = m.group(1)
        extras = [p for p in hoi4_list(inside) if p in orphan_ids]
        if not extras:
            continue
        for v in re.findall(r"vic2\s*=\s*(\d+)", inside):
            vic2_extras.setdefault(int(v), set()).update(extras)

    if not vic2_extras:
        return 0

    changed = 0
    out_lines: list[str] = []
    for line in read_text(gf_path).splitlines():
        m = line_re.match(line)
        if not m:
            out_lines.append(line)
            continue
        inside, suffix = m.group(1), m.group(2)
        hois = hoi4_list(inside)
        if not hois:
            out_lines.append(line)
            continue
        to_add: set[int] = set()
        for v in re.findall(r"vic2\s*=\s*(\d+)", inside):
            to_add.update(vic2_extras.get(int(v), set()))
        to_add.difference_update(hois)
        if not to_add:
            out_lines.append(line)
            continue
        hois.extend(sorted(to_add))
        hstr = " ".join(f"hoi4 = {h}" for h in hois)
        vic2_str = " ".join(f"vic2 = {v}" for v in vic2_tuple(inside))
        out_lines.append(f"\tlink = {{ {vic2_str} {hstr} }} {suffix.strip()}")
        changed += 1

    if changed:
        gf_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
    return changed


def main() -> None:
    gfm = Path(
        os.environ.get("GFM_MOD", str(Path.home() / "Victoria 2/mod/GFM"))
    )
    hoi4 = Path(
        os.environ.get(
            "HOI4_DIR",
            str(Path.home() / "steamapps/common/Hearts of Iron IV"),
        )
    )
    def_csv = gfm / "map/definition.csv"
    pos_path = gfm / "map/positions.txt"
    gf_path = ROOT / "data/configurables/Greater Flavor Mod_province_mappings.txt"
    base_path = ROOT / "data/configurables/province_mappings.txt"

    for p in (def_csv, pos_path, gf_path, base_path, hoi4 / "map/provinces.bmp"):
        if not p.is_file():
            print(f"error: missing {p}", file=sys.stderr)
            sys.exit(1)

    ids_def = load_definition(def_csv)
    vic_coords = load_positions(pos_path)
    hoi_coords = load_hoi4_centroids(hoi4 / "map")
    hoi_types = load_hoi4_types(hoi4 / "map/definition.csv")

    stripped = strip_auto_gfm_sections(read_text(gf_path))
    if stripped != read_text(gf_path):
        gf_path.write_text(stripped, encoding="utf-8", newline="\n")
        print("Removed previous auto-generated GFM province links.")

    cal = calibration_pairs(gf_path, base_path, vic_coords, hoi_coords)
    if len(cal) < 50:
        print(f"error: too few calibration pairs ({len(cal)})", file=sys.stderr)
        sys.exit(1)
    affine = lstsq_affine([p[0] for p in cal], [p[1] for p in cal])
    print(f"Calibrated Vic2->HoI4 transform from {len(cal)} province pairs.")

    vic_to_hois = parse_mapping_file(gf_path)
    name_to_hois = load_name_fallbacks(base_path)
    vic_cores = load_gfm_province_history(gfm)
    hoi_prov_tags = load_hoi4_province_tags(hoi4)

    merged = merge_hoi4_subdivision_provinces(gf_path, base_path)
    if merged:
        print(f"Merged HoI4 subdivision provinces into {merged} existing GFM links.")
        vic_to_hois = parse_mapping_file(gf_path)

    new_links = build_new_links(
        ids_def,
        vic_coords,
        vic_to_hois,
        name_to_hois,
        hoi_coords,
        hoi_types,
        affine,
        vic_cores,
        hoi_prov_tags,
    )
    if not new_links and not merged:
        print("No missing provinces; file unchanged.")
        return
    if not new_links:
        return

    gf_text = read_text(gf_path)
    if not gf_text.rstrip().endswith("}"):
        print("error: unexpected GFM province file format", file=sys.stderr)
        sys.exit(1)

    insert = f"\n\t{AUTO_MARKER}\n" + "\n".join(new_links) + "\n"
    trimmed = gf_text.rstrip()
    out_text = trimmed[:-1] + insert + "}\n"
    gf_path.write_text(out_text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(new_links)} new links to {gf_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
