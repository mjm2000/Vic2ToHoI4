"""Finished wars, their battles and the commanders of a Victoria 2 save."""
import collections, re

from shared import as_date, tree, values

LAND = set("""infantry irregular regular guard artillery engineer cavalry cuirassier dragoon hussar tank plane""".split())


def block_at(text, start):
    """The text between the braces that open after start."""
    begin = text.index("{", start)
    depth = 0
    for brace in re.compile(r"[{}]").finditer(text, begin):
        depth += 1 if brace[0] == "{" else -1
        if depth == 0:
            return text[begin + 1:brace.start()]
    return ""


def read_battle(items):
    battle = {"name": "", "won_by_attacker": False, "at_sea": True}
    for key, value in items:
        if key == "name":
            battle["name"] = value
        elif key == "location" and value.isdigit():
            battle["province"] = int(value)
        elif key == "result":
            battle["won_by_attacker"] = value == "yes"
        elif key in ("attacker", "defender") and isinstance(value, list):
            side = values(value)
            battle[key] = {"country": side.get("country", ""), "leader": side.get("leader", ""), "losses": int(float(side.get("losses", 0)))}
            if any(k in LAND for k in side):
                battle["at_sea"] = False
    return battle if battle.get("attacker") and battle.get("defender") else None


def read_war(text):
    war = {"attackers": [], "defenders": [], "battles": [], "goal": {}, "name": "", "start": "", "end": ""}
    for key, value in tree(text):
        if key == "name":
            war["name"] = re.sub(r"\s+", " ", value).strip()
        elif key in ("original_attacker", "original_defender"):
            war[key] = value
        elif key == "original_wargoal":
            war["goal"] = values(value)
        elif key == "history":
            for when, what in value:
                if when == "battle":
                    war["battles"].append(read_battle(what))
                if not re.fullmatch(r"\d+\.\d+\.\d+", when or "") or not isinstance(what, list):
                    continue
                war["start"], war["end"] = war["start"] or when, when
                for k, v in what:
                    if k in ("add_attacker", "add_defender") and v not in war[k[4:] + "s"]:
                        war[k[4:] + "s"].append(v)
                    elif k == "battle":
                        war["battles"].append(read_battle(v))
    war["battles"] = [b for b in war["battles"] if b]
    return war


class Save:
    def __init__(self, text):
        self.wars, self.lost, self.leaders = [], {}, collections.defaultdict(set)
        for found in re.finditer(r"\nprevious_war=", text):
            war = read_war(block_at(text, found.end()))
            if war["name"] and war["start"] and war["attackers"] and war["defenders"]:
                self.wars.append(war)
        self.wars.sort(key=lambda w: as_date(w["end"]))
        self.cores = {number: set(re.findall(r'\n\tcore="?(\w{3})', province))
                      for number, province in re.findall(r"\n(\d+)=\s*\{\n(\tname=.*?)\n\}", text, re.S)}
        for found in re.finditer(r"\n([A-Z][A-Z0-9]{2})=\s*\{(.*?)\n\}", text, re.S):
            tag, country = found[1], found[2]
            lost = re.search(r'\n\tlast_lost_war="?([\d.]+)', country)
            if lost:
                self.lost[tag] = lost[1]
            self.leaders[tag] |= set(re.findall(r'\n\tleader=\s*\{\s*name="([^"]*)"', country))

    def loser(self, war):
        """The side that lost, where the save tells: each country knows the day of the last war it lost."""
        for side, chief in (("attackers", "original_attacker"), ("defenders", "original_defender")):
            if self.lost.get(war.get(chief)) == war["end"]:
                return side
        lost = {side: sum(self.lost.get(t) == war["end"] for t in war[side]) for side in ("attackers", "defenders")}
        return max(lost, key=lambda s: lost[s]) if any(lost.values()) and lost["attackers"] != lost["defenders"] else None
