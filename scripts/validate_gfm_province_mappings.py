#!/usr/bin/env python3
"""Flag Vic2->HoI4 province links that disagree with GFM + HoI4 history cores.

Compares GFM history/provinces (add_core / owner) with HoI4 history/states
(add_core_of / owner) for each mapped HoI4 province.

Usage:
  GFM_MOD=... HOI4_DIR=... python3 scripts/validate_gfm_province_mappings.py \\
    [path/to/Greater Flavor Mod_province_mappings.txt]
"""
from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Vic2 tags that should match HoI4 state cores (plus imperial overlap).
TAG_ALIASES: dict[str, set[str]] = {
    "RUS": {"RUS", "SOV", "UKR"},
    "UKR": {"UKR", "SOV", "RUS"},
    "SOV": {"SOV", "RUS", "UKR"},
    "ALD": {"TUN", "FRA", "ALD"},
    "RGA": {"TUN", "FRA", "ALD", "RGA"},
    "TUN": {"TUN", "FRA"},
    "MOR": {"MOR", "FRA", "SPA"},
    "EGY": {"EGY", "ENG", "GBR"},
    "TUR": {"TUR", "OTT"},
    "OTT": {"TUR", "OTT"},
    "AUS": {"AUS", "CZE", "HUN"},
    "KUK": {"AUS", "HUN", "CZE", "YUG", "POL"},
    # Vic2 colonial / native tags vs HoI4 1936 tags
    "LSK": {"USA", "RUS", "SOV"},
    "COL": {"CAN", "GBR", "ENG"},
    "RPL": {"CAN", "GBR", "ENG"},
    "MTC": {"CAN"},
    "ABU": {"CAN"},
    "NEJ": {"CAN"},
    "HBC": {"CAN", "GBR", "ENG"},
    "QUE": {"CAN", "QUE"},
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def expand_tags(tags: set[str]) -> set[str]:
    out = set(tags)
    for t in list(tags):
        out.update(TAG_ALIASES.get(t, {t}))
    return out


def load_gfm_definition(def_csv: Path) -> dict[int, str]:
    names: dict[int, str] = {}
    for line in read_text(def_csv).splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        p = line.split(";")
        if p[0].isdigit() and len(p) > 4:
            names[int(p[0])] = p[4].strip()
    return names


def load_gfm_province_history(gfm: Path) -> dict[int, set[str]]:
    cores: dict[int, set[str]] = defaultdict(set)
    hist = gfm / "history/provinces"
    if not hist.is_dir():
        return cores
    pat = re.compile(r"^(\d+)\s*-\s*.+\.txt$", re.IGNORECASE)
    for path in hist.rglob("*.txt"):
        m = pat.match(path.name)
        if not m:
            continue
        pid = int(m.group(1))
        text = read_text(path)
        for tag in re.findall(r"add_core\s*=\s*([A-Z0-9_]{3,})", text):
            cores[pid].add(tag)
        for tag in re.findall(r"add_core_of\s*=\s*([A-Z0-9_]{3,})", text):
            cores[pid].add(tag)
    return cores


def load_hoi4_province_tags(hoi4: Path) -> dict[int, set[str]]:
    states_dir = hoi4 / "history/states"
    prov_tags: dict[int, set[str]] = {}
    block_re = re.compile(r"state\s*=\s*\{(.*)\n\}", re.DOTALL)
    prov_re = re.compile(r"provinces\s*=\s*\{([^}]*)\}", re.DOTALL)
    for path in states_dir.glob("*.txt"):
        text = read_text(path)
        m = block_re.search(text)
        if not m:
            continue
        block = m.group(1)
        pm = prov_re.search(block)
        if not pm:
            continue
        pids = [int(x) for x in re.findall(r"\d+", pm.group(1))]
        tags: set[str] = set()
        for tag in re.findall(r"add_core_of\s*=\s*([A-Z0-9_]{3,})", block):
            tags.add(tag)
        owner = re.search(r"^\s*owner\s*=\s*([A-Z0-9_]{3,})", block, re.MULTILINE)
        if owner:
            tags.add(owner.group(1))
        for pid in pids:
            prov_tags[pid] = set(tags)
    return prov_tags


def parse_links(path: Path) -> list[tuple[int, tuple[int, ...], str, str]]:
    line_re = re.compile(r"^\s*link\s*=\s*\{([^}]*)\}\s*#\s*(.*)$")
    out: list[tuple[int, tuple[int, ...], str, str]] = []
    for i, line in enumerate(read_text(path).splitlines(), 1):
        m = line_re.match(line)
        if not m:
            continue
        inside, comment = m.group(1), m.group(2)
        hois = tuple(int(x) for x in re.findall(r"hoi4\s*=\s*(\d+)", inside))
        if not hois:
            continue
        for v in re.findall(r"vic2\s*=\s*(\d+)", inside):
            out.append((int(v), hois, comment, f"{path}:{i}"))
    return out


def core_overlap(vic: set[str], hoi: set[str]) -> bool:
    if not vic or not hoi:
        return True
    return bool(expand_tags(vic) & expand_tags(hoi))


def main() -> None:
    gfm = Path(os.environ.get("GFM_MOD", str(Path.home() / "Victoria 2/mod/GFM")))
    hoi4 = Path(
        os.environ.get(
            "HOI4_DIR",
            str(Path.home() / "steamapps/common/Hearts of Iron IV"),
        )
    )
    gf_path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else ROOT / "data/configurables/Greater Flavor Mod_province_mappings.txt"
    )

    names = load_gfm_definition(gfm / "map/definition.csv")
    vic_cores = load_gfm_province_history(gfm)
    hoi_cores = load_hoi4_province_tags(hoi4)

    mismatches: list[str] = []
    name_warnings: list[str] = []

    for vic, hois, comment, loc in parse_links(gf_path):
        vtags = vic_cores.get(vic, set())
        vname = names.get(vic, "?")
        if not vtags:
            continue
        matching = [
            h
            for h in hois
            if core_overlap(vtags, hoi_cores.get(h, set()))
        ]
        if matching:
            continue
        mismatches.append(
            f"{loc} vic2={vic} ({vname}) cores={sorted(vtags)} "
            f"hoi4={list(hois)} hoi_cores={[sorted(hoi_cores.get(h, set())) for h in hois]}"
        )
        if comment.split("->", 1)[0].strip().split(",")[0].strip().lower() not in vname.lower():
            if vname.lower() not in comment.lower() and "MANY-TO-MANY" not in comment:
                name_warnings.append(
                    f"{loc} vic2={vic} def={vname!r} comment={comment!r}"
                )

    print(f"Checked {gf_path.name}: {len(mismatches)} core mismatches, {len(name_warnings)} name warnings")
    for line in mismatches[:80]:
        print("MISMATCH:", line)
    if len(mismatches) > 80:
        print(f"... and {len(mismatches) - 80} more mismatches")
    for line in name_warnings[:30]:
        print("NAME:", line)
    if mismatches:
        sys.exit(1)


if __name__ == "__main__":
    main()
