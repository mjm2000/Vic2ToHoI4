#!/usr/bin/env python3
"""Checks the focus trees of a finished HoI4 mod: focuses on top of each other, unknown and repeated ids.

check_focus_trees.py OUTPUT_MOD_DIR
"""
import re, sys, collections
from pathlib import Path

d = Path(sys.argv[1]) / "common/national_focus"


def focuses(f):
    out, block = [], None
    for l in f.read_text("utf-8", "replace").splitlines():
        l = l.split("#")[0]
        if block is None:
            if re.match(r"\s*(shared_)?focus\s*=\s*\{\s*$", l): block, depth = [], 1
            continue
        depth += l.count("{") - l.count("}")
        if depth <= 0: out.append("\n".join(block)); block = None
        else: block.append((l, depth + l.count("}") - l.count("{"))) if False else block.append(l)
    return out


value = lambda b, k, e: (re.search(rf"(?m)^\s*{k}\s*=\s*(\S+)", b) or [0, e])[1]
shared = {value(b, "id", ""): b for n in ("generic.txt", "generic_focuses.txt", "shared_focuses.txt") if (d / n).exists() for b in focuses(d / n)}
found = collections.Counter()
examples = collections.defaultdict(list)
for f in sorted(d.glob("*_NF.txt")):
    own = {}
    for b in focuses(f):
        i = value(b, "id", "?")
        if i in own: found["repeated"] += 1; examples["repeated"].append((f.name, i))
        own[i] = b
    every = {**{k: v for k, v in shared.items() if own}, **own}

    def pos(i, seen=()):
        x, y, r = int(value(every[i], "x", 0)), int(value(every[i], "y", 0)), value(every[i], "relative_position_id", None)
        if r in every and r not in seen:
            a = pos(r, (*seen, i)); return x + a[0], y + a[1]
        return x, y

    at = collections.defaultdict(list)
    for i in own: at[pos(i)].append(i)
    for p, l in at.items():
        if len(l) > 1: found["overlapping"] += 1; examples["overlapping"].append((f.name, p, *l))
    for i, b in own.items():
        for p in re.findall(r"\bfocus\s*=\s*(\w+)", b) + [r for r in [value(b, "relative_position_id", None)] if r]:
            if p not in every: found["unknown"] += 1; examples["unknown"].append((f.name, i, p))
print(len(list(d.glob("*_NF.txt"))), "trees;", dict(found) or "no problems")
for k, l in examples.items(): print(k, *l[:12], sep="\n  ")
