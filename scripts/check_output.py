#!/usr/bin/env python3
"""Checks a finished HoI4 mod for things that would show up as gaps in the game.

check_output.py OUTPUT_MOD_DIR HOI4_DIR
"""
import collections, re, sys
from pathlib import Path

mod, game = Path(sys.argv[1]), Path(sys.argv[2])
read = lambda p: p.read_text("utf-8-sig", "replace")
found = collections.OrderedDict()


def report(what, items):
    items = sorted(set(items))
    found[what] = items
    print(f"{what}: {len(items)}" + (" - " + ", ".join(map(str, items[:15])) + (" ..." if len(items) > 15 else "") if items else ""))


tags = dict(re.findall(r'(?m)^([A-Z0-9]{3})\s*=\s*"([^"]+)"', read(mod / "common/country_tags/00_countries.txt")))
print(len(tags), "countries")
report("country files missing", (t for t, f in tags.items() if not (mod / "common" / f).exists() and not (game / "common" / f).exists()))

flags = {f.stem for f in (mod / "gfx/flags").glob("*.tga")}
report("no flag in the mod", (t for t in tags if t not in flags and not any(f.startswith(t + "_") for f in flags)))
sizes = {f.stat().st_size for f in (mod / "gfx/flags").glob("*.tga")}
print("flag file sizes:", sorted(sizes)[:6])

loc = {}
for f in (mod / "localisation/english").rglob("*.yml"):
    loc.update(re.findall(r'(?m)^\s*([\w.\-]+):\d*\s*"(.*)"', read(f)))
ideology_groups = re.findall(r"(?m)^\t(\w+) = \{", read(next((mod / "common/ideologies").glob("*.txt"))))
print("ideologies:", *ideology_groups)
histories = {f.name[:3]: read(f) for f in (mod / "history/countries").glob("*.txt")}
report("no history file", set(tags) - set(histories))
ideas = set()
for d in (mod / "common/ideas", game / "common/ideas"):
    for f in d.glob("*.txt"):
        ideas |= set(re.findall(r"(?m)^\s+(\w+)\s*=\s*\{", read(f)))
report("nations without a name", (t for t in tags if t not in loc and not any(t + "_" + i in loc for i in ideology_groups)))
used, ruling = collections.Counter(), collections.Counter()
for t, h in histories.items():
    for block in re.findall(r"(?s)add_ideas = \{(.*?)\}", h):
        used.update(re.findall(r"^\s*(\w+)\s*$", block, re.M))
    ruling.update(re.findall(r"ruling_party\s*=\s*(\w+)", h))
report("ideas used but not defined", (i for i in used if i not in ideas))
report("culture ideas without a text", (i for i in used if i.startswith("culture_") and i not in loc))
print("ruling:", dict(ruling))
report("ruling ideologies not in the game", set(ruling) - set(ideology_groups))

owned, unowned, provinces = collections.Counter(), [], collections.Counter()
for f in (mod / "history/states").glob("*.txt"):
    s = read(f)
    o = re.search(r"owner\s*=\s*(\w+)", s)
    if o: owned[o[1]] += 1
    elif "impassable = yes" not in s: unowned.append(f.stem)
    provinces.update(int(p) for p in re.search(r"provinces\s*=\s*\{([^}]*)\}", s)[1].split())
report("states of unknown owners", set(owned) - set(tags))
report("states without an owner", unowned)
land = {int(l.split(";")[0]) for l in read(game / "map/definition.csv").splitlines() if l.split(";")[4:5] == ["land"]} - {0}
report("land provinces in no state", land - set(provinces))
report("provinces in two states", (p for p, n in provinces.items() if n > 1))
print("largest:", ", ".join(f"{t} {loc.get(t + '_' + (re.search(r'ruling_party = (\w+)', histories.get(t, '')) or [0, ''])[1], loc.get(t))} {n}" for t, n in owned.most_common(12)))
