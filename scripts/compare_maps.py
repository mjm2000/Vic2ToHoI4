#!/usr/bin/env python3
"""Compares who owns the land in a Vic2 save and in the converted HoI4 mod, pixel by pixel.

compare_maps.py SAVE OUTPUT_MOD HOI4_DIR WARP.npz (from fix_province_mappings.py --save-warp) [PICTURE.png]
"""
import collections, re, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ni

save, mod, hoi, warp = map(Path, sys.argv[1:5])
z = np.load(warp); F, g, h, step = z["F"], z["g"], z["h"], int(z["step"])
s = save.read_text("cp1252", "replace").replace("\r\n", "\n")
owner, name = {}, {}
for m in re.finditer(r'(?m)^(\d+)=\n\{\n\tname="([^"]*)"\n(.*?)^\}', s, re.S):
    o = re.search(r'^\towner="(\w+)"', m[3], re.M); name[int(m[1])] = m[2]; owner[int(m[1])] = o[1] if o else None
tag = dict(re.findall(r"Mapping (\w+) -> (\w+)", Path(sys.argv[6] if len(sys.argv) > 6 else mod.parent.parent / "log.txt").read_text("utf-8", "replace")))
puppet = {}
for f in (mod / "history/countries").glob("*.txt"):
    for t in re.findall(r"(?:puppet = |set_autonomy = \{\s*target = )(\w+)", f.read_text("utf-8", "replace")): puppet[t] = f.name[:3]
assert tag, "log.txt has no tag list: convert with debug = yes, or give the log of such a run as 6th argument"
real = set(tag.values()); states, sname = {}, {}
for f in (mod / "history/states").glob("*.txt"):
    t = f.read_text("utf-8", "replace"); o = re.search(r"\bowner = (\w+)", t); o = o[1] if o else None
    if o and o not in real and o in puppet: o = puppet[o]  # dominions made by the converter
    for x in re.search(r"provinces\s*=\s*\{([^}]*)\}", t)[1].split(): states[int(x)] = o; sname[int(x)] = f.stem
yy, xx = np.mgrid[0:h.shape[0]:2, 0:h.shape[1]:2]; c = [yy / step, xx / step]
X = (xx + ni.map_coordinates(F[..., 0], c, order=1, mode="nearest")).round().astype(int) % g.shape[1]
Y = (yy + ni.map_coordinates(F[..., 1], c, order=1, mode="nearest")).round().astype(int).clip(0, g.shape[0] - 1)
tags = {None: 0}; num = lambda t: tags.setdefault(t, len(tags))
a = np.zeros(g.max() + 1, int); b = np.zeros(h.max() + 1, int)
for i, o in owner.items():
    if o and i < len(a): a[i] = num(tag.get(o, "?" + o))
for i, o in states.items():
    if o: b[i] = num(o)
A, B = a[g[Y, X]], b[h[::2, ::2]]; both = (A > 0) & (B > 0); same = A == B
edge = ~(ni.minimum_filter(A, 9) == A) | ~(ni.maximum_filter(A, 9) == A)
print(f"land owned in both: right owner {100 * same[both].mean():.2f}%, away from borders {100 * same[both & ~edge].mean():.2f}%")
H2 = h[::2, ::2]; K = len(tags) + 1; best = np.zeros((h.max() + 1, K), np.int32)
np.add.at(best, (H2[both], A[both]), 1); top = best.argmax(1); ideal = top[H2] == A
print(f"best possible with one owner for each HoI4 province: {100 * ideal[both].mean():.2f}%, away from borders {100 * ideal[both & ~edge].mean():.2f}%")
wrong = [x for x in np.unique(H2[both]) if b[x] and top[x] != b[x]]
print(f"{len(wrong)} of {len(np.unique(H2[both]))} HoI4 provinces belong to somebody else than the owner of most of their land")
inv = {v: k for k, v in tags.items()}; bad = both & ~same & ~edge; H2 = h[::2, ::2]; cnt = collections.Counter(H2[bad].tolist())
groups = collections.Counter()
for x, n in cnt.items(): groups[sname.get(x), inv[b[x]], inv[collections.Counter(A[(H2 == x) & bad].tolist()).most_common(1)[0][0]]] += n
names = {k: v for f in (mod / "localisation/english").glob("*.yml") for k, v in re.findall(r'(?m)^ *STATE_(\d+):\d* "(.*)"', f.read_text("utf-8", "replace"))}
for (st, got, want), n in groups.most_common(45): print(f"  {n:6d} px state {st} {names.get(st)}: is {got}, should be {want}")
if len(sys.argv) > 5 and sys.argv[5] != "-":
    rng = np.random.default_rng(3); col = rng.integers(60, 230, (len(tags) + 1, 3)); col[0] = (25, 35, 60)
    pic = np.concatenate([col[A * (H2 > 0)], col[B]]).astype(np.uint8); pic[: len(A)][bad] = (255, 0, 0); pic[len(A):][bad] = (255, 0, 0)
    Image.fromarray(pic).resize((1408, 1024)).save(sys.argv[5])
