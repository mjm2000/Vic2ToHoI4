"""Peoples without a state: countries that were gone when the Victoria 2 game ended, but left cores behind.

The converter only makes the countries that exist. For the national awakenings a few of the others get a country here: its files, name,
colour and flag. It appears on the map when an event releases it.
"""
import collections, re, struct
from pathlib import Path

from hoi4mod import TEXTS
from shared import plain, read, tree, values

SIZES = (("", 82, 52), ("medium/", 41, 26), ("small/", 10, 7))


def lost_countries(mod, save):
    """{old tag: its states} by the cores in the save. A state counts if most of it is core land."""
    provinces, cores = collections.Counter(), collections.defaultdict(collections.Counter)
    for province, state in mod.digest["states"].items():
        provinces[int(state)] += 1
        for old in save.cores.get(province, ()):
            if old not in mod.new and old in mod.digest["names"]:
                cores[old][int(state)] += 1
    return {old: {s for s, count in states.items() if count > 0.5 * provinces[s] and s in mod.owner} for old, states in cores.items()}


def within(mod, save, tag):
    """[(old tag, its states)] of peoples that could break away from a country, the largest first"""
    if not hasattr(mod, "lost"):
        mod.lost = lost_countries(mod, save)
    whole, found = sum(mod.manpower[s] for s in mod.lands[tag]) or 1, []
    living = {plain(mod.name(t)).lower() for t in mod.lands}
    for old, everywhere in mod.lost.items():
        states = [s for s in everywhere if mod.owner[s] == tag]
        name = plain(mod.digest["names"][old])
        # Old empires and unions of many peoples have cores far and wide. A people of this country has most of them here.
        if not states or len(states) < 0.6 * len(everywhere) or len(states) > 20 or mod.capital(tag) in states or name.lower() in living or len(name) < 3:
            continue
        if 0.005 < sum(mod.manpower[s] for s in states) / whole < 0.4:
            found.append((old, sorted(states)))
    return sorted(found, key=lambda f: (-sum(mod.manpower[s] for s in f[1]), f[0]))


def create(mod, tag, old, states):
    """Makes the files of a country that may break away from another one. Returns its tag."""
    numbers = (f"{letter}{n:02}" for letter in "YZQ" for n in range(1, 100))
    new = next(t for t in numbers if t not in mod.tags)
    name, adjective = plain(mod.digest["names"][old]), plain(mod.digest["adjectives"].get(old) or mod.digest["names"][old])
    mod.tags[new], mod.made[new] = f"countries/{TEXTS}_{new}.txt", old
    for key in [new] + [f"{new}_{i}" for i in mod.ideologies]:
        mod.text.update({key: name, key + "_DEF": name, key + "_ADJ": adjective})
        mod.made_texts += [(key, name), (key + "_DEF", name), (key + "_ADJ", adjective)]
    shade = sum(ord(c) * (7 + 11 * i) for i, c in enumerate(old + name))
    color = tuple(60 + (shade // d) % 150 for d in (1, 7, 31))
    common = mod.folder / "common"
    parent = common / mod.tags[tag]
    looks = [line for line in read(parent).splitlines() if line.startswith("graphical_culture")] if parent.exists() else []
    (common / mod.tags[new]).write_text("\n".join(looks + [f"color = {{ {' '.join(map(str, color))} }}", ""]), "utf-8")
    mod.made_colors.append(f"{new} = {{\n\tcolor = rgb {{ {' '.join(map(str, color))} }}\n\tcolor_ui = rgb {{ {' '.join(map(str, color))} }}\n}}")
    history = next((read(p) for p in (mod.folder / "history/countries").glob(f"{tag}*.txt")), "")
    learned = re.search(r"# Starting tech\n(.*?)# Research Bonuses", history, re.S)
    party = "democratic" if "democratic" in mod.ideologies else mod.ideologies[0]
    popular = {i: 0 for i in mod.ideologies}
    popular[party], popular["neutrality" if "neutrality" in popular and party != "neutrality" else mod.ideologies[-1]] = 60, 40
    capital = max(states, key=lambda s: mod.manpower[s])
    (mod.folder / f"history/countries/{new} - {TEXTS}.txt").write_text(
        f"capital = {capital}\nset_research_slots = 2\n{learned[1] if learned else ''}set_convoys = 5\n"
        f"set_politics = {{\n\truling_party = {party}\n\tlast_election = \"{mod.start - 1}.6.1\"\n\telection_frequency = 48\n\telections_allowed = yes\n}}\n"
        "set_popularities = {\n" + "".join(f"\t{i} = {p}\n" for i, p in popular.items()) + "}\n", "utf-8")
    for folder, made in (("common/names", mod.made_names), ("portraits", mod.made_portraits)):
        shared = block_of(mod, folder, tag)
        if shared:
            made.append(f"{new} = {shared}")
    source = Path("flags") / f"{old}.tga"
    picture = read_tga(source) if source.exists() else None
    for folder, width, height in SIZES:
        path = mod.folder / "gfx/flags" / folder / f"{new}.tga"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(write_tga(picture or plain_flag(color), width, height))
    return new


def block_of(mod, folder, tag):
    """What the mother country uses, for example its names and faces for generals and ministers"""
    for path in (mod.folder / folder).glob("*.txt"):
        text = read(path)
        found = re.search(rf"^{tag}\s*=\s*\{{", text, re.M)
        if found and path.stem != TEXTS:
            depth = 0
            for brace in re.compile(r"[{}]").finditer(text, found.start()):
                depth += 1 if brace[0] == "{" else -1
                if depth == 0:
                    return text[text.index("{", found.start()):brace.end()]
    return None


def write_countries(mod):
    """The files that hold all new countries together, or nothing is left of an earlier run"""
    common = mod.folder / "common"
    for path, content in ((common / f"country_tags/{TEXTS}.txt", [f'{t} = "{mod.tags[t]}"' for t in mod.made]), (common / f"names/{TEXTS}.txt", mod.made_names),
                          (mod.folder / f"portraits/{TEXTS}.txt", mod.made_portraits)):
        if content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(content) + "\n", "utf-8")
        elif path.exists():
            path.unlink()
    colors, mark = common / "countries/colors.txt", "# written by history.py\n"
    if colors.exists():
        text = read(colors).split(mark)[0]
        colors.write_text(text + (("" if text.endswith("\n") else "\n") + mark + "\n".join(mod.made_colors) + "\n" if mod.made_colors else ""), "utf-8")


# ---------------------------------------------------------------- flags

def read_tga(path):
    """(width, height, [rows from the top of (b, g, r, a)]) or None if the file is of another kind"""
    data = path.read_bytes()
    if len(data) < 18:
        return None
    skip, _, kind = data[:3]
    width, height, bits, flags = struct.unpack("<HHBB", data[12:18])
    size, place, pixels = bits // 8, 18 + skip, []
    if kind not in (2, 10) or size not in (3, 4):
        return None
    while len(pixels) < width * height and place < len(data):
        count, repeated = width * height, False
        if kind == 10:
            count, repeated = (data[place] & 127) + 1, data[place] > 127
            place += 1
        for _ in range(1 if repeated else count):
            pixel = tuple(data[place:place + size])
            place += size
            pixels += [(pixel + (255,))[:4]] * (count if repeated else 1)
    if len(pixels) < width * height or not all(len(p) == 4 for p in pixels[-2:]):
        return None
    rows = [pixels[i * width:(i + 1) * width] for i in range(height)]
    return width, height, rows if flags & 0x20 else rows[::-1]


def plain_flag(color):
    """Three stripes, for a country without a picture"""
    red, green, blue = color
    return 3, 3, [[(blue, green, red, 255)] * 3, [(235, 235, 235, 255)] * 3, [(blue // 2, green // 2, red // 2, 255)] * 3]


def write_tga(picture, width, height):
    """The picture in another size. Each new point is the mean of the old ones it covers."""
    wide, high, rows = picture
    out = bytearray(struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, width, height, 32, 8))
    for y in reversed(range(height)):  # from the bottom, as the game's own flags are
        lines = rows[y * high // height:max((y + 1) * high // height, y * high // height + 1)]
        for x in range(width):
            covered = [p for line in lines for p in line[x * wide // width:max((x + 1) * wide // width, x * wide // width + 1)]]
            out += bytes(sum(p[i] for p in covered) // len(covered) for i in range(3)) + b"\xff"
    return bytes(out)
