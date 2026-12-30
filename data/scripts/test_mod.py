#!/usr/bin/env python3
"""Tests a converted mod without starting the game: looks for things that Hearts of Iron IV would crash on, ignore or show broken.

    test_mod.py MOD_FOLDER

MOD_FOLDER is the converter's output. Nothing in the mod is changed, apart from test_report.txt with everything that was found.
"""
import argparse, collections, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out
from hoi4mod import TEXTS, find_hoi4
from shared import Problem, Report, log, read, tree, values, walk

DYNAMIC = re.compile(r"D\d\d$")  # countries that the game makes up in civil wars
WRITTEN = re.compile(r"history_[A-Z][A-Z0-9]{2}_")  # what history.py names its focuses


class ModTest:
    def __init__(self, folder):
        self.mod = Path(folder).resolve()
        if not (self.mod / "history/states").is_dir():
            raise Problem(f"{self.mod} is not a converted mod.")
        self.hoi4, self.report = find_hoi4(), Report()
        self.error, self.warn = self.report.error, self.report.warn
        self.replaced = set(re.findall(r'replace_path\s*=\s*"([^"]+)"', read(self.mod / "descriptor.mod"))) if (self.mod / "descriptor.mod").exists() else set()

    def files(self, folder, pattern="*.txt"):
        """The game's files with the mod's over them, unless the mod replaces the folder"""
        found = {} if folder in self.replaced else {p.name: p for p in (self.hoi4 / folder).glob(pattern)}
        found.update({p.name: p for p in (self.mod / folder).glob(pattern)})
        return [found[name] for name in sorted(found)]

    def ours(self, folder):
        return sorted((self.mod / folder).glob("**/*.txt"))

    def run(self):
        for title, test in (("Files", self.braces), ("Countries", self.countries), ("States", self.states), ("National focuses", self.focuses),
                            ("Events and decisions", self.scripts), ("Texts", self.texts)):
            self.report.section(title)
            test()
        return self.report.finish(self.mod, self.summary)

    def braces(self):
        for folder in ("common", "events", "history"):
            for path in self.ours(folder):
                text = re.sub(r'"[^"\n]*"', '""', re.sub(r"#[^\n]*", "", read(path)))
                if text.count("{") != text.count("}"):
                    (self.error if path.stem == TEXTS else self.warn)("file with unequal braces", path.relative_to(self.mod))

    def countries(self):
        self.tags, seen = {}, collections.Counter()
        for path in self.files("common/country_tags"):
            for tag, file in re.findall(r'^\s*([A-Z][A-Z0-9]{2})\s*=\s*"([^"]+)"', read(path), re.M):
                self.tags[tag] = file
                seen[tag] += path.is_relative_to(self.mod)
        for tag, count in seen.items():
            if count > 1:
                self.error("country is listed twice", tag)
        self.histories = {p.name[:3]: tree(read(p)) for p in self.files("history/countries")}
        self.text = {}
        for base in (self.hoi4, self.mod):
            for path in sorted((base / "localisation/english").glob("**/*.yml")):
                self.text.update(re.findall(r'^\s*([^\s:#]+):\d*\s*"(.*)"', read(path), re.M))
        self.ideologies = {i for path in self.files("common/ideologies") for k, v in tree(read(path)) if k == "ideologies" for i, _ in v}
        for tag in sorted(t for t in self.tags if seen[t]):
            if not any((base / "common" / self.tags[tag]).exists() for base in (self.mod, self.hoi4)):
                self.error("country without its file in common/countries", f"{tag} {self.tags[tag]}")
            if tag not in self.histories:
                self.error("country without a history file", tag)
            if not any((base / "gfx/flags" / f"{tag}.tga").exists() for base in (self.mod, self.hoi4)):
                self.error("country without a flag", tag)
            if not any(key in self.text for key in [tag] + [f"{tag}_{i}" for i in self.ideologies]):
                self.error("country without a name", tag)
        for tag, facts in self.histories.items():
            for key, value in facts:
                if key == "set_politics" and values(value).get("ruling_party") not in self.ideologies:
                    self.error("country ruled by an unknown ideology", f"{tag} {values(value).get('ruling_party')}")
                elif key == "set_popularities" and sum(float(v) for v in values(value).values()) != 100:
                    self.warn("popularities that do not add up to 100", tag)
        for path in self.ours("history/countries"):
            for key, value in walk(tree(read(path))):
                if key in ("target", "country", "puppet", "give_guarantee", "add_to_faction") and isinstance(value, str) and re.fullmatch("[A-Z][A-Z0-9]{2}", value) \
                        and value not in self.tags:
                    self.error("treaty with an unknown country", f"{path.name[:3]} {value}")

    def states(self):
        self.owner, province_of, people = {}, {}, 0
        for path in self.files("history/states"):
            for _, state in tree(read(path)):
                if not isinstance(state, list):
                    continue
                facts = values(state)
                number = facts.get("id")
                people += int(float(facts.get("manpower", 0)))
                for key, value in walk(state):
                    if key == "owner":
                        self.owner[number] = value
                    if key in ("owner", "add_core_of") and value not in self.tags:
                        self.error("state of an unknown country", f"{number} {value}")
                    if key == "provinces":
                        for _, province in value:
                            if province in province_of:
                                self.error("province in two states", f"{province}: {province_of[province]} and {number}")
                            province_of[province] = number
                if number not in self.owner:
                    self.warn("state without an owner", number)
        for tag in sorted(set(self.owner.values())):
            capital = next((v for k, v in self.histories.get(tag, []) if k == "capital"), None)
            if capital not in self.owner:
                self.error("country with an impossible capital", f"{tag} {capital}")
            elif self.owner[capital] != tag:
                self.warn("country whose capital belongs to another", f"{tag} {capital}")
        self.summary = f"{len(set(self.owner.values()))} countries own {len(self.owner)} states with {people / 1e6:.0f} million people"
        if len(self.owner) < 200 or people < 5e8:
            self.error("the world is nearly empty", self.summary)

    def focuses(self):
        pictures = self.pictures()
        shared, trees = {}, []
        for path in self.files("common/national_focus"):
            for key, block in tree(read(path)):
                if key == "shared_focus" and isinstance(block, list):
                    shared[values(block).get("id")] = block
                elif key == "focus_tree":
                    trees.append((path, block))
        owners = {}
        for path, block in trees:
            if not path.is_relative_to(self.mod):
                continue
            own = {values(f).get("id"): f for k, f in block if k == "focus" and isinstance(f, list)}
            count = collections.Counter(values(f).get("id") for k, f in block if k == "focus" and isinstance(f, list))
            wanted = {f for k, f in block if k == "shared_focus" and isinstance(f, str)}
            for name in wanted - set(shared):
                self.warn("tree with an unknown shared focus", f"{path.name} {name}")
            for name, times in count.items():
                if times > 1 or name in shared or owners.get(name, path) != path:
                    self.error("focus that exists twice", f"{path.name} {name}")
                owners[name] = path
            known = {**shared, **own}
            places = {}

            def place(name, depth=0):
                facts = values(known.get(name, []))
                x, y = float(facts.get("x", 0)), float(facts.get("y", 0))
                above = facts.get("relative_position_id")
                if above in known and depth < 60:
                    dx, dy = place(above, depth + 1)
                    return x + dx, y + dy
                return x, y
            for name, focus in own.items():
                spot, facts = place(name), values(focus)
                if spot in places and WRITTEN.match(name):
                    self.error("focuses on top of each other", f"{path.name} {name} {places[spot]}")
                places.setdefault(spot, name)
                for key, value in focus:
                    if key in ("prerequisite", "mutually_exclusive"):
                        for other in values(value).values():
                            if other not in known:
                                self.error("focus that needs an unknown one", f"{path.name} {name} {other}")
                if WRITTEN.match(name) and name not in self.text:
                    self.error("focus without a text", name)
                if WRITTEN.match(name) and facts.get("icon") not in pictures:
                    self.warn("focus with an unknown picture", f"{name} {facts.get('icon')}")

    def pictures(self):
        if not hasattr(self, "known_pictures"):
            self.known_pictures = {name for base in (self.hoi4, self.mod) for path in (base / "interface").glob("*.gfx") for name in re.findall(r'name\s*=\s*"?(GFX_\w+)', read(path))}
        return self.known_pictures

    def scripts(self):
        events, called = {}, []
        for path in self.files("events"):
            for kind, event in tree(read(path)):
                if kind in ("country_event", "news_event", "state_event", "unit_leader_event", "operative_leader_event") and isinstance(event, list):
                    name = values(event).get("id")
                    if name in events and path.is_relative_to(self.mod):
                        self.error("two events with the same number", f"{name} in {path.name} and {events[name].name}")
                    events[name] = path
        ideas = {k for path in self.files("common/ideas") for key, groups in tree(read(path)) if key == "ideas" for _, group in groups if isinstance(group, list) for k, _ in group}
        opinions = {k for path in self.files("common/opinion_modifiers") for key, group in tree(read(path)) if isinstance(group, list) for k, _ in group}
        for folder in ("events", "common/decisions", "common/national_focus", "common/on_actions"):
            for path in self.ours(folder):
                theirs = path.stem == TEXTS
                for key, value in walk(tree(read(path))):
                    facts = values(value) if isinstance(value, list) else {}
                    if key in ("country_event", "news_event"):
                        called.append((path, facts.get("id") if isinstance(value, list) else value))
                    elif key == "add_opinion_modifier" and facts.get("modifier") not in opinions:
                        self.warn("opinion that is not defined", f"{path.name} {facts.get('modifier')}")
                    elif key == "add_timed_idea" and facts.get("idea") not in ideas or key == "add_ideas" and isinstance(value, str) and value not in ideas:
                        self.warn("national spirit that is not defined", f"{path.name} {facts.get('idea') or value}")
                    elif key in ("country_exists", "release", "has_war_with", "original_tag", "tag") and isinstance(value, str) \
                            and re.fullmatch("[A-Z][A-Z0-9]{2}", value) and value not in self.tags and not DYNAMIC.match(value):
                        (self.error if theirs else self.warn)("script about an unknown country", f"{path.name} {value}")
                    elif key in ("add_state_claim", "owns_state") and isinstance(value, str) and value.isdigit() and value not in self.owner:
                        self.warn("script about an unknown state", f"{path.name} {value}")
        for path, name in called:
            if name and name not in events:
                self.warn("script that calls an event which does not exist", f"{path.name} {name}")
        written = self.mod / f"events/{TEXTS}.txt"
        for kind, event in tree(read(written)) if written.exists() else []:
            facts = values(event) if isinstance(event, list) else {}
            for key in [facts[k] for k in ("title", "desc") if k in facts] + [values(o).get("name") for k, o in event if k == "option"] if facts else []:
                if key not in self.text:
                    self.error("event without a text", key)
            if facts and facts.get("picture") not in self.pictures():
                self.warn("event with an unknown picture", f"{facts.get('id')} {facts.get('picture')}")

    def texts(self):
        for path in sorted((self.mod / "localisation").glob("**/*.yml")):
            if not path.read_bytes().startswith(b"\xef\xbb\xbf"):
                self.warn("text file without the mark of its encoding, the game skips it", path.relative_to(self.mod))
        for key, text in self.text.items():
            if key.startswith("history_") and (not text or "$" in text or "\u00a7" in text):
                self.error("text that is empty or has a stray sign", key)


def main():
    parser = argparse.ArgumentParser(description="Tests a converted mod without starting Hearts of Iron IV.")
    parser.add_argument("mod", help="folder of the converted mod")
    try:
        log("Testing the mod.")
        return ModTest(parser.parse_args().mod).run()
    except Problem as why:
        log(str(why), "WARNING")
        return 2


if __name__ == "__main__":
    sys.exit(main())
