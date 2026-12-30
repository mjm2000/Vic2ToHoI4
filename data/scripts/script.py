"""How history.py writes for Hearts of Iron IV: the style of the words, and what is written in more than one place."""
import re

NAMESPACE = "history_scripts"
SPIRITS = {  # name: (what it does, for Claude; picture; script)
    "history_spirit_pride": ("proud veterans: war support +5%, organisation +2%", "generic_morale_bonus", "war_support_factor = 0.05 army_org_factor = 0.02"),
    "history_spirit_austerity": ("austerity: consumer goods -2%, stability -3%", "generic_production_bonus", "consumer_goods_factor = -0.02 stability_factor = -0.03"),
    "history_spirit_unrest": ("open unrest: stability -8%, political power -10%", "generic_disjointed_gov", "stability_factor = -0.08 political_power_factor = -0.1"),
    "history_spirit_reform": ("an army in reform: experience gain +5%, training takes 5% longer", "generic_military_training",
                              "experience_gain_army_factor = 0.05 training_time_army_factor = 0.05"),
    "history_spirit_reconciliation": ("a nation at peace with itself: stability +5%, war support -3%", "generic_goods_red_bonus",
                                      "stability_factor = 0.05 war_support_factor = -0.03")}

STYLE = """Style: like the national focuses and events of Hearts of Iron IV, a dispatch from the capital in an uneasy decade.
- A title is what a newspaper or a ministry would call it: "The Baden Question", "Lessons of the Somme", "The Weber Affair". \
Not a riddle, a joke or a mood.
- The text first gives the background in a sentence: what lies behind this, and since when. Then what is happening now, where and by \
whose hand, and why it matters to the state.
- It is concrete: officers, ministers and agitators have names and offices, places are named, numbers are given. Invented people \
get names that fit their people and their time.
- The tone is sober and informed, with weight. No jokes, no morals, no purple prose.
- A choice in an event is a short spoken answer of the government: "We will not tolerate this.", "Let them come!" """

opinions = set()  # the values of opinion that were used, each needs a modifier of its own


def opinion(target, value):
    """What we think of a country from now on. It fades away over the years."""
    value = int(value)
    opinions.add(value)
    return f"add_opinion_modifier = {{ target = {target} modifier = {opinion_name(value)} }}"


def opinion_name(value):
    return f"history_opinion_{'minus_' if value < 0 else ''}{abs(value)}"


def remember_opinions(effect):
    """Notes the opinions that a finished effect uses, so that they get their modifiers"""
    opinions.update(int(v) * (-1 if minus else 1) for minus, v in re.findall(r"history_opinion_(minus_)?(\d+)", effect))


def both(tag, value):
    """Two countries think better or worse of each other"""
    return [opinion(tag, value), f"{tag} = {{ {opinion('ROOT', value)} }}"]


def spirit(name, months):
    return f"add_timed_idea = {{ idea = {name} days = {30 * months} }}"


def opinion_file():
    return "opinion_modifiers = {\n" + "".join(
        f"\t{opinion_name(v)} = {{\n\t\tvalue = {v}\n\t\tdecay = 1\n\t}}\n" for v in sorted(opinions)) + "}\n"


def idea_file(more):
    """The spirits above, and those that focus trees end in. more: [(name, picture, modifiers)]"""
    ideas = [(name, picture, script) for name, (_, picture, script) in SPIRITS.items()] + more
    return "ideas = {\n\tcountry = {\n" + "".join(
        f"\t\t{name} = {{\n\t\t\tpicture = {picture}\n\t\t\tallowed = {{ always = no }}\n\t\t\tremoval_cost = -1\n"
        f"\t\t\tmodifier = {{ {script} }}\n\t\t}}\n" for name, picture, script in ideas) + "\t}\n}\n"


SPIRIT_TEXTS = [
    ("history_spirit_pride", "Pride of the Veterans"), ("history_spirit_pride_desc", "The men who fought the last war are heard again."),
    ("history_spirit_austerity", "Years of Austerity"), ("history_spirit_austerity_desc", "The state saves, and the people feel it."),
    ("history_spirit_unrest", "Open Unrest"), ("history_spirit_unrest_desc", "Old wounds have opened, and the streets are not quiet."),
    ("history_spirit_reform", "An Army in Reform"), ("history_spirit_reform_desc", "The lessons of old campaigns are drilled into new recruits."),
    ("history_spirit_reconciliation", "At Peace with the Past"), ("history_spirit_reconciliation_desc", "The country has buried an old quarrel.")]


def event_script(tag, key, picture, options, trigger=(), window=None, days=0):
    """An event that happens by itself within a window of years, or one that other events lead to."""
    lines = ["country_event = {", f"\tid = {NAMESPACE}.{key}", f"\ttitle = {NAMESPACE}.{key}.t", f"\tdesc = {NAMESPACE}.{key}.d",
             f"\tpicture = GFX_report_event_generic_{picture}"]
    if window:
        first, last = window
        lines += ["\tfire_only_once = yes", "", "\ttrigger = {", f"\t\ttag = {tag}", f"\t\tdate > {first}.1.1", f"\t\tdate < {last}.1.1"]
        lines += [f"\t\t{t}" for t in trigger] + ["\t}", "", f"\tmean_time_to_happen = {{ days = {days} }}"]
    else:
        lines += ["\tis_triggered_only = yes"]
    texts = []
    for letter, (label, weight, effects) in zip("abcd", options):
        texts.append((f"{NAMESPACE}.{key}.{letter}", label))
        lines += ["", "\toption = {", f"\t\tname = {NAMESPACE}.{key}.{letter}", f"\t\tai_chance = {{ factor = {weight} }}"]
        lines += [f"\t\t{e}" for e in effects] + ["\t}"]
    return "\n".join(lines + ["}", ""]), texts


def loc(key, title, text):
    return [(f"{NAMESPACE}.{key}.t", title), (f"{NAMESPACE}.{key}.d", text)]


def later(key, days):
    """Another page of the same storyline, for the country that chooses or in a scope of its own"""
    return f"country_event = {{ id = @{key}@ days = {days} }}"


def fill(effect, ids):
    return re.sub(r"@(\w+)@", lambda m: f"{NAMESPACE}.{ids[m[1]]}", effect)
