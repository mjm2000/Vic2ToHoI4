#!/usr/bin/env python3
"""List what GFM (and a mod converted from EU4 on top of it) defines that the configurables don't know.

usage: check_gfm_coverage.py GFM_DIR [CONVERTED_MOD_DIR] [-v]
"""
import re
import sys
from pathlib import Path

C = Path(__file__).resolve().parents[1] / "data/configurables"


def read(path):
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    return re.sub(r"#[^\n]*", "", text)


def parse(text):
    """Paradox script -> list of (key, value); value is a string or a list; bare values have key None"""
    tok = re.findall(r'"[^"]*"|[{}=]|[^\s{}="]+', text)
    pos = 0

    def block():
        nonlocal pos
        out = []
        while pos < len(tok):
            t = tok[pos]
            pos += 1
            if t == "}":
                return out
            if t == "{":
                out.append((None, block()))
            elif pos < len(tok) and tok[pos] == "=":
                pos += 1
                if pos >= len(tok):
                    break
                v = tok[pos]
                pos += 1
                out.append((t, block() if v == "{" else v.strip('"')))
            else:
                out.append((None, t.strip('"')))
        return out

    return block()


def flat(tree, key):
    for k, v in tree:
        if k == key and isinstance(v, str):
            yield v
        if isinstance(v, list):
            yield from flat(v, key)


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    verbose = "-v" in sys.argv
    layers = [Path(a) for a in args]
    base = Path(args[0]).parent.parent  # the game itself

    def last(rel):
        """the file of the last mod that has it"""
        for d in [*reversed(layers), base]:
            if (d / rel).is_file():
                return parse(read(d / rel))
        return []

    def show(name, missing, total):
        missing = sorted(missing)
        print(f"{name}: {total - len(missing)} of {total} known" + (f", missing {len(missing)}" if missing else ""))
        if missing:
            print("   " + " ".join(missing if verbose else missing[:60]) + (" ..." if len(missing) > 60 and not verbose else ""))

    tags = {k for k, v in last("common/countries.txt") if k and isinstance(v, str) and len(k) == 3}
    show("tags with their own HoI4 tag (the others get a generated one)", tags - set(flat(parse(read(C / "Greater Flavor Mod_country_mappings.txt") + "\n" + read(C / "country_mappings.txt")), "vic")), len(tags))

    gov = parse(read(C / "GovernmentMappings.txt"))
    governments = {k: {a for a, b in v if b == "yes"} for k, v in last("common/governments.txt") if isinstance(v, list)}
    ideologies = {k2 for _, v in last("common/ideologies.txt") if isinstance(v, list) for k2, v2 in v if isinstance(v2, list)}
    combos, known = 0, set()
    missing = set()
    for g, allowed in governments.items():
        for i in ideologies & allowed:
            combos += 1
            hit = any(dict(m).get("vic_government", g) == g and dict(m).get("ruling_party", i) == i and "vic_tag" not in dict(m) for _, m in gov)
            if not hit:
                missing.add(f"{g}/{i}")
    show("government and ruling ideology", missing, combos)
    ideo = parse(read(C / "IdeologyMappings.txt"))
    show("ideologies", ideologies - set(flat(ideo, "vic2_ideology")), len(ideologies))

    cultures, groups = {}, set()
    for g, v in last("common/cultures.txt"):
        if isinstance(v, list):
            groups.add(g)
            for c, body in v:
                if isinstance(body, list) and any(k in ("color", "first_names") for k, _ in body):
                    cultures[c] = g
    names = {k for k, v in parse(read(C / "names.txt")) if isinstance(v, list)}
    show("cultures with names", set(cultures) - names, len(cultures))
    gfx = {x for _, v in parse(read(C / "cultureGroupToGraphics.txt")) if isinstance(v, list) for k, l in v if k == "cultures_and_groups" for _, x in l}
    show("cultures with portraits", {f"{c}({g})" for c, g in cultures.items() if c not in gfx and g not in gfx}, len(cultures))

    units = {f.stem for d in [base, *layers] if (d / "units").is_dir() for f in (d / "units").glob("*.txt")}
    unit_text = read(C / "unit_mappings.txt")
    show("units", {u for u in units if not re.search(rf"\b{re.escape(u)}\b", unit_text)}, len(units))

    provinces = set()
    for d in reversed([base, *layers]):
        f = d / "map/definition.csv"
        if f.is_file():
            provinces = {int(l.split(";")[0]) for l in f.read_text("cp1252", "replace").splitlines() if l.split(";")[0].isdigit()}
            break
    land = set()
    for d in [base, *layers]:
        for f in (d / "history/provinces").rglob("*.txt"):
            m = re.match(r"(\d+)", f.name)
            if m:
                land.add(int(m[1]))
    mapped = {int(x) for x in flat(parse(read(C / "Greater Flavor Mod_province_mappings.txt")), "vic2") if x.isdigit()}
    show("land provinces", {str(p) for p in (land & provinces) - mapped}, len(land & provinces))

    techs = set()
    for d in [base, *layers]:
        for f in [*(d / "technologies").glob("*.txt"), *(d / "inventions").glob("*.txt")]:
            techs |= {k for k, v in parse(read(f)) if isinstance(v, list)}
    wanted = {t for key in ("tech_mappings.txt", "research_bonus_mappings.txt") for t in flat(parse(read(C / key)), "vic2")}
    show("techs the mappings ask for", {t for t in wanted if t not in techs}, len(wanted))


main()
