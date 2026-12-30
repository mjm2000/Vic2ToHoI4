"""What a country of the converted mod remembers of its Victoria 2 game: wars, battles, commanders, lost land."""
import collections

from shared import as_date, year


def the(war):
    """A war in the middle of a sentence"""
    name = war["name"]
    return "the " + name.removeprefix("The ").removeprefix("the ") if not name.startswith(("A ", "a ")) else name


class Facts:
    """The history of one country. The lines are what the prompt says about it, their ids are what events may refer to."""

    def __init__(self, mod, save, tag):
        self.mod, self.save, self.tag, self.old = mod, save, tag, mod.old.get(tag, "")
        self.lines, self.ids, self.countries = [], set(), {tag}
        self.wars, self.claims = [], {}  # claims: state: country that holds it
        self.commanders = []  # [(name, battles, victories, at sea, still in service, a named battle)]
        self.enemies, self.friends = collections.Counter(), collections.Counter()  # living countries, by how much we fought them or with them
        self.describe()
        self.find_wars()
        self.find_commanders()
        self.find_borders()

    def add(self, kind, text):
        number = 1 + sum(i.startswith(kind) for i in self.ids)
        self.ids.add(f"{kind}{number}")
        self.lines.append(f"{kind}{number}: {text}")

    def there(self, old):
        """The country in the mod that was old, if it is a country of the map and not our own"""
        tag = self.mod.new.get(old)
        return tag if tag in self.mod.lands and tag != self.tag else None

    def old_name(self, old):
        tag = self.there(old)
        if tag:
            self.countries.add(tag)
            return f"{self.mod.name(tag)} [{tag}]"
        return f"{self.mod.digest['names'].get(old, 'a lost country')} (gone)"

    def describe(self):
        mod, tag = self.mod, self.tag
        capital = mod.capital(tag)
        self.lines.append(f"{mod.name(tag)} [{tag}], adjective {mod.adjective(tag)}, ruled by the {mod.party.get(tag, 'neutrality')} camp, "
                          f"capital in {mod.state(capital)}, {sum(mod.manpower[s] for s in mod.lands[tag]) / 1e6:.1f} million people, "
                          f"{sum(mod.factories[s] for s in mod.lands[tag])} factories.")
        subjects = sorted((t for t, lord in mod.overlord.items() if lord == tag and t in mod.lands), key=mod.weight, reverse=True)[:8]
        if subjects:
            self.countries |= set(subjects)
            self.lines.append("Subjects: " + ", ".join(f"{mod.name(t)} [{t}]" for t in subjects))

    def find_wars(self):
        """The dozen wars that mattered most to this country"""
        found = []
        for war in self.save.wars:
            side = next((s for s in ("attackers", "defenders") if self.old in war[s]), None)
            if not side:
                continue
            other = "defenders" if side == "attackers" else "attackers"
            ours = [(b, side[:-1]) for b in war["battles"] if b[side[:-1]]["country"] == self.old]
            chief = war.get("original_attacker" if side == "attackers" else "original_defender") == self.old
            dead = sum(b[us]["losses"] for b, us in ours)
            loser = self.save.loser(war)
            age = self.mod.start - year(war["end"])
            memory = {"war": war, "side": side, "other": other, "ours": ours, "chief": chief, "dead": dead,
                      "won": None if loser is None else loser == other,
                      "score": (dead / 20000 + len(ours) / 4 + (5 if chief else 0) + 0.1) / (1 + age / 40)}
            if ours or chief:
                found.append(memory)
            enemy = war.get("original_defender" if side == "attackers" else "original_attacker") or war[other][0]
            memory["enemy"] = enemy
            if (ours or chief) and self.there(enemy):
                self.enemies[self.there(enemy)] += memory["score"]
            fought = {b[us]["country"] for b in war["battles"] for us in (side[:-1],)} - {self.old}
            for friend in fought if ours else ():
                if self.there(friend):
                    self.friends[self.there(friend)] += memory["score"]
        self.wars = sorted(found, key=lambda m: -m["score"])[:12]
        for memory in sorted(self.wars, key=lambda m: as_date(m["war"]["end"])):
            self.add("W", self.tell(memory))

    def tell(self, memory):
        war, other = memory["war"], memory["other"]
        enemies = sorted(war[other], key=lambda t: (t != memory["enemy"], self.there(t) is None))[:4]
        friends = [t for t in war[memory["side"]] if t != self.old and self.there(t)][:3]
        text = f"{war['name']}, {year(war['start'])}-{year(war['end'])}, "
        text += "" if memory["chief"] else "as an ally, not a leader of the war, "
        text += {True: "won", False: "lost", None: "outcome not recorded"}[memory["won"]] + f". Against {', '.join(map(self.old_name, enemies))}"
        text += f", with {', '.join(map(self.old_name, friends))}" if friends else ""
        battles = memory["ours"]
        if battles:
            won = sum(b["won_by_attacker"] == (us == "attacker") for b, us in battles)
            text += f". {len(battles)} own battles, {won} of them won, {memory['dead']:,} own soldiers and sailors lost"
            great = self.greatest(memory)
            if great:
                text += (f". Greatest battle: {great['name']}, {'won' if great['won'] else 'lost'}"
                         f"{' under ' + great['leader'] if great['leader'] else ''} against {self.old_name(great['enemy'])}"
                         f"{' under ' + great['enemy_leader'] if great['enemy_leader'] else ''}, {great['dead']:,} own and {great['enemy_dead']:,} enemy losses")
        return text + "."

    def greatest(self, memory, at_sea=None):
        """The bloodiest battle of a war, seen from our side"""
        fights = [(b, us) for b, us in memory["ours"] if b["name"] and at_sea in (None, b["at_sea"])]
        if not fights:
            return None
        battle, us = max(fights, key=lambda f: (bool(at_sea) or not f[0]["at_sea"], f[0]["attacker"]["losses"] + f[0]["defender"]["losses"]))
        them = "defender" if us == "attacker" else "attacker"
        return {"name": battle["name"], "won": battle["won_by_attacker"] == (us == "attacker"), "leader": battle[us]["leader"], "enemy": battle[them]["country"],
                "enemy_leader": battle[them]["leader"], "dead": battle[us]["losses"], "enemy_dead": battle[them]["losses"], "war": memory["war"]}

    def find_commanders(self):
        """Who led us in battle, the most successful first. Someone who fought before 1880 is history, not a colleague."""
        careers = {}
        for war in self.save.wars:
            for battle in war["battles"]:
                for us in ("attacker", "defender"):
                    name = battle[us]["leader"]
                    if battle[us]["country"] != self.old or not name:
                        continue
                    career = careers.setdefault((name, battle["at_sea"]), {"battles": 0, "won": 0, "best": None, "years": []})
                    won = battle["won_by_attacker"] == (us == "attacker")
                    career["battles"] += 1
                    career["won"] += won
                    career["years"].append(year(war["end"]))
                    size = battle["attacker"]["losses"] + battle["defender"]["losses"]
                    if won and battle["name"] and (not career["best"] or size > career["best"][0]):
                        career["best"] = (size, battle["name"])
        ranked = sorted(careers.items(), key=lambda c: (-c[1]["won"] / (1 + max(0, self.mod.start - max(c[1]["years"])) / 60), c[0][0]))
        for (name, at_sea), career in ranked:
            if career["won"] < 1:
                continue
            self.commanders.append({"name": name, "battles": career["battles"], "won": career["won"], "at_sea": at_sea, "last": max(career["years"]),
                                    "serving": name in self.save.leaders[self.old], "best": career["best"] and career["best"][1]})
        self.commanders = [c for c in self.commanders if not c["at_sea"]][:6] + [c for c in self.commanders if c["at_sea"]][:2]
        for c in self.commanders:
            self.add("R", f"{'Admiral' if c['at_sea'] else 'General'} {c['name']}, won {c['won']} of {c['battles']} battles"
                          f"{', the greatest at ' + c['best'] if c['best'] else ''}, last fought in a war that ended {c['last']}"
                          f"{', still in service' if c['serving'] else ''}")

    def find_borders(self):
        """States that others hold and that are our core, or that we lost a war over"""
        mod, fought = self.mod, {}
        for memory in self.wars:
            state = mod.digest["states"].get(memory["war"]["goal"].get("state_province_id", ""))
            if state and memory["won"] is False:
                fought[int(state)] = memory["war"]
        groups = collections.defaultdict(list)
        for state, owner in mod.owner.items():
            if owner == self.tag or mod.overlord.get(owner) == self.tag or mod.overlord.get(self.tag) == owner:
                continue
            if self.tag in mod.cores[state] or state in fought:
                groups[owner].append(state)
        for owner, states in sorted(groups.items(), key=lambda g: -sum(mod.manpower[s] for s in g[1]))[:6]:
            states = sorted(states, key=lambda s: -mod.manpower[s])[:6]
            self.countries.add(owner)
            self.claims.update({s: owner for s in states})
            self.add("L", f"Land now held by {mod.name(owner)} [{owner}]: " + "; ".join(
                f"{mod.state(s)} [{s}], " + ("our core" if self.tag in mod.cores[s] else f"lost in {the(fought[s])}") for s in states))

    # ---- what the focuses and decisions are built from

    @property
    def rival(self):
        """The living country we have the most to settle with"""
        score = collections.Counter(self.enemies)
        for owner in self.claims.values():
            score[owner] += 1
        lords = {self.mod.overlord.get(self.tag), *(t for t, lord in self.mod.overlord.items() if lord == self.tag)}
        return next((t for t, _ in score.most_common() if t not in lords), None)

    @property
    def friend(self):
        return next((t for t, _ in self.friends.most_common() if t != self.rival), None)

    def war_with(self, tag):
        """Our greatest war against a country"""
        return next((m for m in self.wars if self.there(m["enemy"]) == tag), None)

    def battle(self, at_sea=None):
        """(battle, war) that people remember first"""
        for memory in self.wars:
            great = self.greatest(memory, at_sea)
            if great:
                return great
        return None
