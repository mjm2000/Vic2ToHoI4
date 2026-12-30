"""The effects, conditions and script of the free events in Hearts of Iron IV."""
from script import SPIRITS, both, event_script, loc, opinion, spirit
from shared import Events, need

PAST = {
    "memoir": "an old general, minister or widow publishes or confesses something about a named war",
    "exiles": "families from lost land, or from a country that is gone, want something from the government",
    "document": "a found order, treaty or ledger changes how a named war or commander is seen",
    "veterans": "the veterans of a named battle march, for bread, for revenge or for peace"}
PROBLEM = {
    "army": "a quarrel in the army over tanks, aircraft or fortresses, that a named defeat or victory speaks for or against",
    "press": "a film, a novel or a professor touches a sore spot of the history",
    "factory": "strikes, cartels or a bank, with roots in the facts",
    "province": "language, schools or offices in a part of the country that was once another's",
    "party": "a party of the extremes uses a named defeat for its own ends"}
STAKES = {
    "border": "an incident at the border with a country that holds land of the L facts or was an enemy in the W facts",
    "treaty": "a treaty or friendship with a named country is put to the test",
    "plot": "a foreign service is caught paying officers or politicians of ours",
    "coup": "officers who swear by a named commander threaten the government"}


class HoI4Events(Events):
    KINDS = (PAST, PROBLEM, STAKES)
    NUMBERS = {"political_power": (-100, 100), "stability": (-10, 10), "war_support": (-10, 10), "army_experience": (-20, 25), "navy_experience": (-20, 25),
               "command_power": (-30, 30), "manpower": (-50, 50), "opinion": (-80, 80), "our_opinion": (-80, 80), "popularity": (-10, 10)}
    OTHER_EFFECTS = ["claim", "wargoal", "spirit"]
    CONDITIONS = ["at_peace", "at_war", "at_war_with (tag)", "not_at_war_with (tag)", "in_faction", "not_in_faction"]
    RARE = ("claim", "wargoal")
    GAINS = {"political_power": 1, "stability": 1, "war_support": 1, "army_experience": 1, "navy_experience": 1, "command_power": 1, "manpower": 1, "opinion": 1}
    HEAVY = {"opinion": 40, "stability": 5, "war_support": 5, "claim": 0, "wargoal": 0, "spirit": 0}
    WINDOW, SPAN = 6, (1, 3)

    def explain(self):
        return ("- political_power -100..100, stability and war_support in percent -10..10, army_experience and navy_experience -20..25, command_power -30..30, "
                "manpower in thousands -50..50 (use small numbers for small countries). Ordinary events use a third of the range.\n"
                "- opinion: value -80..80 with \"tag\", both countries think better or worse of each other. our_opinion: the same, but only we think so.\n"
                f"- popularity: value in percent -10..10 with \"ideology\", one of: {', '.join(self.mod.ideologies)}\n"
                "- claim: a claim on \"state\", a number from the L facts. At most one choice in all your events.\n"
                "- wargoal: a reason for war over \"state\", a number from the L facts, for \"months\" 6..24. At most one choice in all your events. Dangerous.\n"
                "- spirit: a mood of the country for \"months\" 6..36, \"spirit\" is one of: " + "; ".join(f"{k} ({v[0]})" for k, v in SPIRITS.items()))

    def fields(self):
        return {"state": {"type": "integer"}, "ideology": {"enum": self.mod.ideologies}, "spirit": {"enum": sorted(SPIRITS)}, "months": {"type": "integer"}}

    def land(self, item):
        state = item.get("state")
        need(state in self.facts.claims, f"{item['type']}: state {state} is not in the L facts")
        self.trigger(f"NOT = {{ owns_state = {state} }}")
        return state

    def effect(self, item):
        kind = item["type"]
        if kind in self.NUMBERS:
            value = self.number(item)
            if kind in ("stability", "war_support"):
                return f"add_{kind} = {value / 100:g}"
            value = round(value) or (1 if value > 0 else -1)
            if kind in ("political_power", "command_power"):
                return f"add_{kind} = {value}"
            if kind == "manpower":
                return f"add_manpower = {1000 * value}"
            if kind == "opinion":
                return " ".join(both(self.tag(item), value))
            if kind == "our_opinion":
                return opinion(self.tag(item), value)
            if kind == "popularity":
                need(item.get("ideology") in self.mod.ideologies, f"popularity: unknown ideology {item.get('ideology')}")
                return f"add_popularity = {{ ideology = {item['ideology']} popularity = {value / 100:g} }}"
            return f"{kind} = {value}"
        if kind == "claim":
            state = self.land(item)
            need(self.facts.tag not in self.mod.cores[state], f"claim: {self.mod.state(state)} is already our core")
            return f"add_state_claim = {state}"
        if kind == "wargoal":
            state, months = self.land(item), self.months(item)
            holder = self.facts.claims[state]
            need(months <= 24, "wargoal: months must be 6 to 24")
            for line in (f"{holder} = {{ owns_state = {state} }}", f"NOT = {{ has_war_with = {holder} }}"):
                self.trigger(line)
            return f"create_wargoal = {{ type = take_state target = {holder} generator = {{ {state} }} expire = {30 * months} }}"
        need(kind == "spirit" and item.get("spirit") in SPIRITS, f"unknown effect {kind} {item.get('spirit', '')}")
        return spirit(item["spirit"], min(self.months(item), 36))

    def condition(self, item):
        kind = item["type"]
        if kind in ("at_peace", "at_war"):
            self.trigger(f"has_war = {'yes' if kind == 'at_war' else 'no'}")
        elif kind in ("in_faction", "not_in_faction"):
            self.trigger(f"is_in_faction = {'yes' if kind == 'in_faction' else 'no'}")
        elif kind == "at_war_with":
            self.trigger(f"has_war_with = {self.tag(item)}")
        else:
            need(kind == "not_at_war_with", f"unknown condition {kind}")
            self.trigger(f"NOT = {{ has_war_with = {self.tag(item)} }}")
        for thing in ("has_war", "is_in_faction"):
            need(not {f"{thing} = yes", f"{thing} = no"} <= set(self.triggers), "two of its conditions exclude each other")

    def script(self, event, key, title, text, options):
        first, last = event["from_year"], event["to_year"]
        # Four half-lives fit in the window, so nineteen out of twenty events happen.
        script, more = event_script(self.facts.tag, key, event["picture"], options, self.triggers, (first, last), (last - first) * 365 // 4)
        return script, loc(key, title, text) + more
