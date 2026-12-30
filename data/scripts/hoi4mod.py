"""Reading a converted Hearts of Iron IV mod."""
import collections, re
from pathlib import Path

from shared import Problem, read, read_digest, settings, tree, values, walk, year

TEXTS = "history_scripts"  # the name of all files that history.py adds
PICTURES = """army battle calm_farmers conference construction_site defensive_preparations factory funeral handshake military_parade naval_treaty
parliament rally rally2 rally_3 read_write research_lab riot ruins sign_treaty1 sign_treaty2 sign_treaty3 soldiers_surrendering
stock_traders strike train""".split()
LANGUAGES = "braz_por english french german japanese korean polish russian simp_chinese spanish".split()


def find_hoi4():
    folder = settings().get("HoI4directory")
    choices = [Path(folder)] if folder else []
    choices += [Path.home() / ".local/share/Steam/steamapps/common/Hearts of Iron IV",
                Path("C:/Program Files (x86)/Steam/steamapps/common/Hearts of Iron IV")]
    found = next((p for p in choices if (p / "common/national_focus").is_dir()), None)
    if not found:
        raise Problem("Cannot find Hearts of Iron IV. Run this next to the converter's configuration.txt.")
    return found


def read_texts(folder, language="english"):
    """{key: text} of all localisation files in a folder"""
    texts = {}
    for path in sorted(Path(folder).glob(f"**/*{language}.yml")):
        texts.update(re.findall(r'^\s*([^\s:#]+):\d*\s*"(.*)"', read(path), re.M))
    return texts


class Mod:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.digest = read_digest(self.folder)
        self.hoi4 = find_hoi4()
        self.start = year(self.digest["start_date"])
        self.text = read_texts(self.folder / "localisation/english")
        self.tags = {tag: file for path in (self.folder / "common/country_tags").glob("*.txt") if path.stem != TEXTS
                     for tag, file in re.findall(r'^\s*([A-Z][A-Z0-9]{2})\s*=\s*"([^"]+)"', read(path), re.M)}
        self.owner, self.cores, self.lands = {}, collections.defaultdict(set), collections.defaultdict(list)
        self.manpower, self.factories, self.provinces = collections.Counter(), collections.Counter(), {}
        for path in (self.folder / "history/states").glob("*.txt"):
            for _, state in tree(read(path)):
                if not isinstance(state, list):
                    continue
                facts = values(state)
                number = int(facts.get("id", 0))
                self.manpower[number] = int(float(facts.get("manpower", 0)))
                for key, value in walk(state):
                    if key == "owner":
                        self.owner[number] = value
                    elif key == "add_core_of":
                        self.cores[number].add(value)
                    elif key in ("industrial_complex", "arms_factory", "dockyard") and isinstance(value, str):
                        self.factories[number] += int(float(value))
                    elif key == "provinces":
                        self.provinces[number] = {int(v) for _, v in value if isinstance(v, str) and v.isdigit()}
        for state, tag in self.owner.items():
            self.lands[tag].append(state)
        self.old = self.digest["countries"]  # new tag: old tag
        self.new = {}  # old tag: new tag. Dominions carry the old tag of their mother country, so the largest gets it.
        for tag, old in sorted(self.old.items(), key=lambda t: self.weight(t[0])):
            self.new[old] = tag
        self.capitals, self.overlord, self.party = {}, {}, {}
        for path in (self.folder / "history/countries").glob("*.txt"):
            if path.stem.endswith(TEXTS):  # a country that an earlier run made
                continue
            tag, items = path.name[:3], list(walk(tree(read(path))))
            for i, (key, value) in enumerate(items):
                if key == "capital" and isinstance(value, str) and value.isdigit():
                    self.capitals.setdefault(tag, int(value))
                elif key == "puppet" and isinstance(value, str):
                    self.overlord[value] = tag
                elif key == "set_autonomy" and isinstance(value, list) and "target" in values(value):
                    self.overlord[values(value)["target"]] = tag
                elif key == "ruling_party" and isinstance(value, str):
                    self.party.setdefault(tag, value)
        self.pictures = PICTURES
        self.made, self.made_texts, self.made_colors, self.made_names, self.made_portraits = {}, [], [], [], []  # countries that peoples.py adds: tag: old tag
        ideologies = [i for path in (self.folder / "common/ideologies").glob("*.txt") for k, v in tree(read(path)) if k == "ideologies" for i, _ in v]
        self.ideologies = ideologies or ["democratic", "communism", "fascism", "neutrality"]

    def exists(self, tag):
        return f"country_exists = {tag}"

    def weight(self, tag):
        return sum(self.manpower[s] / 1e6 + self.factories[s] for s in self.lands[tag])

    def name(self, tag):
        party = self.party.get(tag, "neutrality")
        return self.text.get(f"{tag}_{party}") or self.text.get(tag) or self.digest["names"].get(self.old.get(tag, ""), tag)

    def adjective(self, tag):
        return self.text.get(f"{tag}_ADJ") or self.text.get(f"{tag}_{self.party.get(tag, 'neutrality')}_ADJ") or self.name(tag)

    def state(self, number):
        return self.text.get(f"STATE_{number}", f"state {number}")

    def capital(self, tag):
        return self.capitals.get(tag)

    def largest(self, count):
        """The independent countries worth writing about"""
        living = [t for t in self.lands if t not in self.overlord and t in self.tags]
        return sorted(living, key=self.weight, reverse=True)[:count]

    def neighbours(self):
        """{country: {other countries}} that share a strategic region"""
        borders, where = collections.defaultdict(set), {p: s for s, provinces in self.provinces.items() for p in provinces}
        # Neighbouring provinces are only in the picture of the map. Strategic regions are close enough for "nearby".
        for region in (self.folder / "map/strategicregions").glob("*.txt"):
            inside = {self.owner.get(where.get(int(v))) for k, value in walk(tree(read(region))) if k == "provinces" for _, v in value
                      if isinstance(v, str) and v.isdigit()} - {None}
            for tag in inside:
                borders[tag] |= inside - {tag}
        return borders


def write_texts(mod, texts):
    """The same text for every language that the game has: it shows nothing for a missing one."""
    for language in LANGUAGES:
        path = mod.folder / "localisation" / language / f"{TEXTS}_l_{language}.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"l_{language}:\n" + "".join(f' {key}:0 "{text}"\n' for key, text in texts), "utf-8-sig")
