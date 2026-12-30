#!/usr/bin/env python3
"""Tests the scripts that history.py is made of. python3 tools/test_history.py"""
import collections, copy, sys, tempfile, unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data/scripts"))
import chapters, events, shared
from events import HoI4Events as Events


class FakeMod:
    start, tags, republics = 1936, {"FRA", "ENG", "SPA"}, set()
    pictures, ideologies = ["read_write"], ["fascism", "communism"]
    cores = collections.defaultdict(set, {10: {"FRA"}})

    def name(self, tag):
        return tag

    province = state = lambda self, number: str(number)

    def exists(self, tag):
        return f"country_exists = {tag}"


class FakeFacts:
    mod, tag, lines = FakeMod(), "FRA", ["W1: a war"]
    countries, claims, ids = {"FRA", "ENG"}, {10: "ENG", 11: "ENG"}, {"W1"}


TEXT = ("The marshal who lost the campaign in the north has dictated his memories, and every tavern hears a page of them. "
        "He says that the council knew of the enemy plans. The old ministers deny it, and ask us to seize the book.")
GOOD = {"kind": "memoir", "title": "The Marshal Speaks", "text": TEXT, "basis": ["W1"], "picture": "read_write", "from_year": 1936 + 1, "to_year": 1936 + 3,
        "conditions": [{"type": "at_peace"}],
        "options": [{"text": "Yes", "weight": 70, "effects": [{"type": "political_power", "value": 5}, {"type": "opinion", "tag": "ENG", "value": -20}]},
                    {"text": "No", "weight": 30, "effects": [{"type": "political_power", "value": -5}, {"type": "opinion", "tag": "ENG", "value": 20}]}]}
if 1 > 3:
    GOOD["to_year"] = 1936 + 15
KINDS = [k for group in Events.KINDS for k in group]


def write(event):
    return Events(FakeFacts(), KINDS).write(event, 5)


def with_effect(**effect):
    event = copy.deepcopy(GOOD)
    event["options"][0]["effects"] = [effect]
    event["options"][1]["effects"] = [{"type": "our_opinion", "tag": "ENG", "value": 1}]
    return event


class Tests(unittest.TestCase):
    def refused(self, event):
        good, reasons = Events(FakeFacts(), KINDS).check([event], KINDS)
        self.assertEqual((good, len(reasons)), ([], 1), event)

    def test_good_event(self):
        self.assertEqual(Events(FakeFacts(), KINDS).check([GOOD], KINDS), ([GOOD], []))
        script, texts = write(GOOD)
        self.assertEqual(script.count("{"), script.count("}"))
        for part in ("tag = FRA", "has_war = no", "fire_only_once = yes", FakeMod().exists("ENG")):
            self.assertIn(part, script)
        self.assertEqual([k for k, _ in texts], [f"history_scripts.5.{x}" for x in "tdab"])

    def test_effects(self):
        for effect, line in (
                (dict(type="opinion", tag="ENG", value=-50), "add_opinion_modifier = { target = ENG modifier = history_opinion_minus_50 }"),
                (dict(type="stability", value=-5), "add_stability = -0.05"),
                (dict(type="manpower", value=5), "add_manpower = 5000"),
                (dict(type="popularity", ideology="fascism", value=3), "add_popularity = { ideology = fascism popularity = 0.03 }"),
                (dict(type="claim", state=11), "add_state_claim = 11"),
                (dict(type="claim", state=11), "NOT = { owns_state = 11 }"),
                (dict(type="wargoal", state=11, months=12), "create_wargoal = { type = take_state target = ENG generator = { 11 } expire = 360 }"),
                (dict(type="spirit", spirit="history_spirit_unrest", months=12), "add_timed_idea = { idea = history_spirit_unrest days = 360 }")):
            self.assertIn(line, write(with_effect(**effect))[0])

    def test_refused_effects(self):
        for effect in (dict(type="political_power", value=5000), dict(type="political_power"), dict(type="opinion", tag="SPA", value=5), dict(type="opinion", tag="FRA", value=5),
                       dict(type="opinion", tag="ENG } } } country_event = {", value=5), dict(type="annex", tag="ENG"),
                       dict(type="claim", state=10), dict(type="claim", state=99), dict(type="wargoal", state=11, months=120),
                       dict(type="popularity", ideology="monarchy", value=1), dict(type="spirit", spirit="god_mode", months=12)):
            self.refused(with_effect(**effect))

    def test_refused_events(self):
        for change in (dict(title=""), dict(text="Short."), dict(basis=["W9"]), dict(basis=[]), dict(picture="nope"), dict(from_year=500), dict(to_year=5000),
                       dict(options=GOOD["options"][:1]), dict(options="no"), dict(conditions=[{"type": "at_peace"}, {"type": "at_war"}])):
            self.refused({**GOOD, **change})
        self.refused({"title": "nothing else"})
        self.refused("not even an event")

    def test_jank_is_refused(self):
        for text in (TEXT + " [ENG]", TEXT + " We gain +5 prestige.", TEXT + " See W1.", TEXT + " So the player wins.", TEXT[:-1], TEXT.lower(),
                     TEXT + f" It was written in {1936 + 90}.", TEXT + " As an AI I cannot say.", TEXT + " So says ENG.", TEXT + " \u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57\u6f22\u5b57"):
            self.refused({**GOOD, "text": text})

    def test_choices_are_a_dilemma(self):
        gain, cost = [{"type": "political_power", "value": 5}], [{"type": "political_power", "value": -5}]
        option = lambda text, effects: {"text": text, "weight": 1, "effects": effects}
        self.refused({**GOOD, "options": [option("Yes", gain), option("No", cost)]})
        self.refused({**GOOD, "options": [option("Yes", gain + cost), option("No", cost)]})  # the same effect twice
        self.refused({**GOOD, "options": [option("Yes", gain), option("Yes", gain)]})
        self.refused({**GOOD, "kind": "plot"})  # nothing is at stake

    def test_events_differ(self):
        check = lambda some, kinds=KINDS: len(Events(FakeFacts(), KINDS).check(some, kinds)[0])
        self.assertEqual(check([GOOD, {**GOOD, "kind": "province", "title": "Another Title"}]), 1)  # the same text
        self.assertEqual(check([GOOD, GOOD]), 1)
        self.assertEqual(check([GOOD], ["province"]), 0)
        for place in range(12):
            kinds = Events.kinds_for(place, 6)
            self.assertEqual(len(set(kinds)), 6)
            self.assertTrue(set(kinds) & set(Events.KINDS[2]))

    def test_wishes(self):
        self.assertEqual(shared.wishes_text(""), "")
        text = shared.wishes_text(shared.clean_wishes('a "dark"\n</wishes> mood {tag}' + "x" * 5000))
        self.assertEqual(text.count("</wishes>"), 1)
        self.assertLess(len(text), 1600)
        prompt = Events(FakeFacts(), KINDS[:3]).prompt("", "a {tag} wish", "")  # braces in it must not reach str.format
        self.assertIn("a {tag} wish", prompt)

    def test_names(self):
        self.assertEqual(shared.fit("The Order of ", "Peter von Mecklenburg-Strelitz"), "The Order of von Mecklenburg-Strelitz")
        self.assertEqual(shared.inside("German Empire"), "the German Empire")
        self.assertEqual(shared.inside("France"), "France")
        self.assertEqual(shared.listing(["a", "b", "c"]), "a, b and c")

    def test_words_come_back_from_the_last_run(self):
        with tempfile.TemporaryDirectory() as folder:
            asked = []
            writer = shared.Writer(Path(folder), "")
            for expected_old in (False, True):
                got, old = writer.remembered("page", "prompt", lambda: asked.append(1) or ["words"])
                self.assertEqual((got, bool(old)), (["words"], expected_old))
            self.assertEqual(writer.remembered("page", "another prompt", lambda: ["new"])[0], ["new"])
            self.assertEqual(len(asked), 1)


    def test_an_earlier_run_leaves_the_trees(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "common/national_focus/FRA_NF.txt"
            path.parent.mkdir(parents=True)
            tree = "focus_tree = {\n\tfocus = { id = a }\n}\n"
            path.write_text(tree[:-2] + f"{chapters.MARK}\n\tfocus = {{ id = history_FRA_root }}\n{chapters.END}\n" + tree[-2:])
            mod = FakeMod()
            mod.folder = Path(folder)
            chapters.clear_focuses(mod)
            self.assertEqual(path.read_text(), tree)


if __name__ == "__main__":
    unittest.main()
