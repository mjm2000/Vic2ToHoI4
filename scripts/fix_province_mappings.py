#!/usr/bin/env python3
"""Rebuilds a Vic2 mod's province mappings from the maps themselves.

fix_province_mappings.py MAPPINGS HOI4_DIR VIC2_DIR MOD_DIR [--write]

GFM and HoI4 both give old province numbers to new places, so numbers cannot be trusted. The maps are laid over each
other with the towns that have the same name in both games and then with the coastlines. A HoI4 province goes to its
namesake, else to the Vic2 province it covers most, where the link in the existing file gets a bonus (borders of
provinces are never quite the same). A Vic2 province nobody chose gets the HoI4 province it covers most.
Needs numpy, scipy and pillow; about a minute.
"""
import collections, re, sys, unicodedata
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ni
from scipy.spatial import cKDTree

Image.MAX_IMAGE_PIXELS = None
OLD, H, V, M = map(Path, sys.argv[1:5])
first = lambda f: next(p for p in (M / f, V / f) if p.exists())


def load(bmp, dfn, flip):
    a = np.asarray(Image.open(bmp).convert("RGB")).astype(np.uint32)
    if flip: a = a[::-1]
    a = (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
    ids, kind = {}, {}
    for l in dfn.read_text("latin-1").splitlines():
        p = [x.strip(". ") for x in l.split(";")]
        if len(p) > 4 and all(x.isdigit() for x in p[:4]):
            ids[int(p[1]) << 16 | int(p[2]) << 8 | int(p[3])] = int(p[0]); kind[int(p[0])] = p[4]
    u, inv = np.unique(a, return_inverse=True)
    m = np.array([ids.get(int(x), 0) for x in u], np.int32)[inv.reshape(a.shape)]
    n = np.bincount(m.ravel()); hh, w = m.shape
    c = np.c_[np.bincount(m.ravel(), np.tile(np.arange(w), hh)), np.bincount(m.ravel(), np.repeat(np.arange(hh), w))]
    return m, n, c / np.maximum(n, 1)[:, None], kind


g, gs, gc, _ = load(first("map/provinces.bmp"), first("map/definition.csv"), True)  # Vic2 stores its map upside down
h, hs, hc, hkind = load(H / "map/provinces.bmp", H / "map/definition.csv", False)
W = g.shape[1]
wrap = lambda d: (d + W / 2) % W - W / 2
sea = {int(x) for x in re.findall(r"\d+", re.search(r"sea_starts\s*=\s*\{([^}]*)\}", first("map/default.map").read_text("latin-1"))[1])}
gland = {i for i in range(1, len(gs)) if gs[i] and i not in sea}
gsea = {i for i in sea if i < len(gs) and gs[i]}
hland = {i for i, k in hkind.items() if k == "land" and i < len(hs) and hs[i]}
hsea = {i for i, k in hkind.items() if k == "sea" and i < len(hs) and hs[i]}
rest = sorted(set(hkind) - hland - hsea - {0})

norm = lambda s: re.sub("[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
gname, hname = {}, {}
for f in [*sorted((M / "localisation").glob("*.csv")), *sorted((V / "localisation").glob("*.csv"))]:
    for i, n in re.findall(r"(?m)^PROV(\d+);([^;]*);", f.read_text("cp1252", "replace")): gname.setdefault(int(i), n)
for f in (H / "localisation/english").glob("*victory*"):
    for i, n in re.findall(r'VICTORY_POINTS_(\d+):\d* "([^"]*)"', f.read_text("utf-8", "replace")): hname[int(i)] = n

old = collections.defaultdict(set)
for l in OLD.read_text("latin-1").splitlines():
    q = l.split("#")[0]
    if "link" in q:
        for x in re.findall(r"hoi4 = (\d+)", q): old[int(x)] |= {int(y) for y in re.findall(r"vic2 = (\d+)", q)}

# towns with the same name
gn, hn = collections.defaultdict(list), collections.defaultdict(list)
for i in gland: gn[norm(gname.get(i, ""))].append(i)
for i, n in hname.items():
    if i in hland: hn[norm(n)].append(i)
a = np.array([(hn[n][0], gn[n][0]) for n in gn if n and len(gn[n]) == 1 == len(hn.get(n, []))])
off = gc[a[:, 1]] - hc[a[:, 0]]; off[:, 0] = wrap(off[:, 0]); ok = np.ones(len(a), bool)
for _ in range(4):
    d, k = cKDTree(hc[a[ok, 0]]).query(hc[a[:, 0]], k=8)  # islands are allowed to differ more from far-away neighbours
    ok = np.hypot(*(off - np.median(off[ok][k], axis=1)).T) < 60 + 0.25 * d.mean(1)
towns = a[ok]; print(len(a), "towns of the same name,", len(towns), "where they should be; not used:", [gname[y] for y in a[~ok][:, 1]])

# lay the maps over each other: offsets on a grid, from the towns, then from the coastlines
step=64; gy,gx=np.mgrid[0:h.shape[0]:step,0:h.shape[1]:step]; q=np.c_[gx.ravel(),gy.ravel()]; o=gc[towns[:,1]]-hc[towns[:,0]]; o[:,0]=wrap(o[:,0])
d,k=cKDTree(hc[towns[:,0]]).query(q,k=10); w=1/(d+40)**2; F=(o[k]*w[...,None]).sum(1)/w.sum(1)[:,None]; F=F.reshape(*gy.shape,2)
F=np.dstack([ni.gaussian_filter(F[...,i],1.2) for i in (0,1)])
lut=np.zeros(len(gs),np.float32); lut[list(gland)]=1; gm=lut[g]; lh=np.zeros(len(hs),np.float32); lh[[i for i in hland if i<len(hs)]]=1; hm=lh[h]
def dense(F):
    yy,xx=np.mgrid[0:h.shape[0]:4,0:h.shape[1]:4]; c=[yy/step,xx/step]; D=[ni.map_coordinates(F[...,i],c,order=1,mode='nearest') for i in (0,1)]; return yy,xx,D
def score(F):
    yy,xx,D=dense(F); X=(xx+D[0]).round().astype(int)%W; Y=(yy+D[1]).round().astype(int).clip(0,g.shape[0]-1); m=hm[::4,::4]>0; v=gm[Y,X]>0; return (m&v).sum()/(m|v).sum()
print('land on land (IoU) from names: %.3f'%score(F))
for rng,win,sp in ((40,192,8),(16,144,4)):
    N=F.copy(); C=np.zeros(gy.shape)
    gi=np.pad(gm,((300,300),(300,300)),mode='wrap')
    for i in range(gy.shape[0]):
        for j in range(gy.shape[1]):
            y0,x0=gy[i,j],gx[i,j]; y=np.arange(max(0,y0-win),min(h.shape[0],y0+win),4); x=(np.arange(x0-win,x0+win,4))%h.shape[1]
            A=hm[np.ix_(y,x)]; mu=A.mean()
            if mu<.03 or mu>.97: continue
            A=A-mu; best=(-9,0,0)
            bx=int(round(x0-win+F[i,j,0])); by=int(round(y[0]+F[i,j,1]))
            for dy in range(-rng,rng+1,sp):
                Y=np.clip(by+dy+np.arange(len(y))*4+300,0,gi.shape[0]-1)
                for dx in range(-rng,rng+1,sp):
                    X=(bx+dx+np.arange(len(x))*4)%W+300; B=gi[np.ix_(Y,X)]; s=(A*B).sum()/(np.sqrt((A*A).sum()*((B-B.mean())**2).sum())+1e-6)-.0008*np.hypot(dx,dy)
                    if s>best[0]: best=(s,dx,dy)
            N[i,j]+=best[1:]; C[i,j]=max(best[0],0)**4
    E=N-F; w=ni.gaussian_filter(C,1)+1e-3; F=F+np.dstack([ni.gaussian_filter(E[...,i]*C,1)/w for i in (0,1)]); print('refined',rng,'IoU %.3f'%score(F),flush=True)
if "--save-warp" in sys.argv: np.savez_compressed(sys.argv[sys.argv.index("--save-warp") + 1], F=F, g=g, h=h, step=step)


# every HoI4 pixel on the Vic2 map
def cover(hids, gids):
    lut = np.zeros(max(len(hs), max(hkind) + 1), bool); lut[list(hids)] = True
    ys, xs = np.nonzero(lut[h]); hid = h[ys, xs]; o = np.argsort(hid, kind="stable"); ys, xs, hid = ys[o], xs[o], hid[o]
    c = [ys / step, xs / step]
    X = (xs + ni.map_coordinates(F[..., 0], c, order=1, mode="nearest")).round().astype(int) % W
    Y = (ys + ni.map_coordinates(F[..., 1], c, order=1, mode="nearest")).round().astype(int).clip(0, g.shape[0] - 1)
    gl = np.zeros(len(gs), bool); gl[list(gids)] = True; m = np.where(gl[g], g, 0)
    d, (iy, ix) = ni.distance_transform_edt(m == 0, return_indices=True)
    v, d = m[iy[Y, X], ix[Y, X]], d[Y, X]
    u, s = np.unique(hid, return_index=True)
    return {int(i): (collections.Counter(v[p:q].tolist()), float(d[p:q].min())) for i, p, q in zip(u, s, np.r_[s[1:], len(hid)])}


def choose(over, twin, bonus):
    pick = {}
    for x, (c, _) in over.items():
        n = sum(c.values())
        pick[x] = twin[x] if x in twin else max((y for y in c if c[y] >= 0.85 * max(c.values())), key=lambda y: (c[y] / n + bonus * (y in old[x]), y))
    return pick


def partition(over, pick, gids, twin):
    links = collections.defaultdict(lambda: ([], []))
    for x, y in pick.items(): links[y][1].append(x)
    for y in links: links[y][0].append(y)
    under = collections.defaultdict(collections.Counter)
    for x, (c, _) in over.items():
        for y, k in c.items(): under[y][x] = k
    shared = {}
    at = cKDTree(hc[sorted(over)]); order = sorted(over)
    for y in sorted(set(gids) - set(links), key=lambda y: -gs[y]):
        near = under[y] or {order[at.query(gc[y])[1]]: 0}
        own = [x for x in sorted(near, key=lambda x: (-near[x], x)) if x not in twin and x in links[pick[x]][1] and len(links[pick[x]][1]) > 1 and near[x] >= 0.6 * max(over[x][0].values()) and near[x] >= 0.3 * max(near.values())]
        if own: links[pick[own[0]]][1].remove(own[0]); links[y] = ([y], [own[0]]); pick[own[0]] = y; continue
        x = max(near, key=lambda x: (near[x], x)); home = pick[x]
        if home in links and x in links[home][1] and len(links[home][1]) == 1: links[home][0].append(y); continue
        # only this HoI4 province gets a second source, not its whole group; the converter reads the group first
        if x in links[home][1]: links[home][1].remove(x); shared[x] = ([home], [x])
        shared[x][0].append(y)
    links.update({("shared", x): v for x, v in shared.items()})
    return links


over = cover(hland, gland); twin = dict(towns.tolist())
twin.update({13204: 2634, 13254: 2634})  # the tip of Siberia is at the left edge of HoI4's map, next to Alaska
right = lambda pick, some: 100 * np.mean([pick[x] == y for x, y in some])
print("same towns linked in the old file: %.1f%%" % (100 * np.mean([y in old[x] for x, y in twin.items()])))
for b in (0, 0.2, 0.4, 0.6, 1): print(f"without using the names, bonus {b} for old links: {right(choose(over, {}, b), twin.items()):.1f}%")
pick = choose(over, twin, 0.6); links = partition(over, pick, gland, twin)
sover = cover(hsea, gsea); spick = choose(sover, {}, 0.2); slinks = partition(sover, spick, gsea, {})
far = [(x, hname.get(x), round(d), gname.get(pick[x])) for x, (c, d) in over.items() if d > 40]
print(len(links), "land and", len(slinks), "sea links;", sum(not (old[x] & {pick[x]}) for x in pick), "of", len(pick), "land and", sum(spick[x] not in old[x] for x in spick), "of", len(spick), "sea provinces go somewhere else than before")
print(len(far), "HoI4 provinces more than 40 pixels from Vic2 land (islands):", far[:60])
if "--write" in sys.argv:
    out = ["0.0.0 = {", "\t# made by scripts/fix_province_mappings.py from the maps of both games"]
    for part in (links, slinks):
        for a, b in [part[k] for k in sorted(part, key=lambda k: (isinstance(k, tuple), k))]:
            out.append("\tlink = { " + " ".join([f"vic2 = {y}" for y in a] + [f"hoi4 = {x}" for x in sorted(b)]) + " } # " + ", ".join(gname.get(y, "?") for y in a).replace("\n", " "))
    out += ["\t# lakes and unused provinces"] + ["\tlink = { " + " ".join(f"hoi4 = {x}" for x in rest[i:i + 20]) + " }" for i in range(0, len(rest), 20)] + ["}"]
    OLD.write_text("\n".join(out) + "\n", "latin-1", "replace"); print("written")
