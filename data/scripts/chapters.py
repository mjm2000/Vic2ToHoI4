"""National focuses and decisions about what a country remembers. What they do is fixed here, the words can be Claude's."""
from facts import the
from script import STYLE, both
from shared import Page, Story, fit, inside, listing, read, tree, values, year

ID = "history_{tag}_{key}"


def record(leader):
    """What somebody achieved, as part of a sentence"""
    if leader["battles"] == 1:
        return f"won the battle of {leader['best']}" if leader["best"] else "won the only battle he was given"
    return f"won {leader['won']} of {leader['battles']} battles" + (f", the greatest at {leader['best']}" if leader["best"] else "")


def focuses(facts):
    """The branch of a country, or None if it has nothing to remember. Position and script are in Page.more."""
    if not facts.wars:
        return None
    mod, tag = facts.mod, facts.tag
    name = lambda t: inside(mod.name(t))
    great = facts.wars[0]
    war, rival, friend = great["war"], facts.rival, facts.friend
    soldier = next((c for c in facts.commanders if not c["at_sea"]), None)
    sailor = next((c for c in facts.commanders if c["at_sea"]), None)
    battle = facts.battle()
    ended = year(war["end"])
    pages = []

    def focus(key, x, y, icon, cost, situation, title, text, reward, after=(), instead=(), available=(), ai=5, filters="FOCUS_FILTER_POLITICAL"):
        pages.append(Page(key, tag, situation, title, text, more={
            "x": x, "y": y, "icon": icon, "cost": cost, "reward": reward, "after": after, "instead": instead, "available": available, "ai": ai,
            "filters": filters}))

    outcome = {True: "which we won", False: "which we lost", None: "which nobody has forgotten"}[great["won"]]
    fallen = f"{great['dead']:,} of our soldiers and sailors were lost in it. " if great["dead"] > 1000 else ""
    focus("root", 0, 0, "GFX_focus_generic_military_academy", 5,
          f"The general staff opens the archives of {the(war)} ({year(war['start'])}-{ended}), {outcome}, to learn from it. Gives army experience.",
          "Lessons of the Last War" if year(war["end"]) > mod.start - 25 else "The Archives Are Opened",
          f"In {ended} the guns fell silent in {the(war)}, {outcome}. {fallen}The files of that war have lain sealed in the ministry ever since. "
          "The general staff wants them opened, so that the next generation of officers does not have to learn the same things again, at the same price.",
          ["army_experience = 15"], filters="FOCUS_FILTER_ARMY_XP")
    if soldier:
        won = record(soldier)
        living = "still in service" if soldier["serving"] else "no longer in service"
        focus("general", -3, 1, "GFX_goal_generic_army_doctrines", 10,
              f"The staff college teaches the methods of General {soldier['name']}, who {won} ({living}). Gives army experience and command power.",
              fit("The School of ", soldier["name"]),
              f"General {soldier['name']} {won}. Young officers still draw those campaigns on tablecloths. The staff college will now teach them "
              "properly, with maps, orders and the mistakes that were kept out of the official history.",
              ["army_experience = 20", "add_command_power = 20"], ["root"], filters="FOCUS_FILTER_ARMY_XP")
    if sailor:
        focus("admiral", -5, 1, "GFX_goal_generic_navy_doctrines_tactics", 10,
              f"The navy follows the example of Admiral {sailor['name']}, who won {sailor['won']} of {sailor['battles']} sea battles. Gives navy experience.",
              fit("In the Wake of ", sailor["name"]),
              f"Admiral {sailor['name']} won {sailor['won']} of {sailor['battles']} battles at sea"
              f"{', the greatest off ' + sailor['best'] if sailor['best'] else ''}. The navy has kept the name in honour, but not the habits. The admiralty "
              "proposes exercises on the old pattern: at night, in bad weather, and without warning.",
              ["navy_experience = 25"], ["root"], filters="FOCUS_FILTER_NAVY_XP")
    place = battle["name"] if battle else ""
    since_then = mod.start - (year(battle["war"]["end"]) if battle else ended)
    those = "Those who came back from " + (place or the(war))
    old = (f"{those} are still in their best years, and many of them are poor." if since_then < 15 else f"{those} have grown grey, and many of them poor."
           if since_then < 50 else f"Few are left of those who came back from {place or the(war)}, and their sons tell the stories now.")
    focus("veterans", -1, 1, "GFX_goal_generic_national_unity", 10,
          f"The veterans of {the(war)} get pensions, a league of their own and a place in public life"
          f"{', and the dead of ' + place + ' a day of remembrance' if place else ''}. Raises war support and stability a little.",
          fit("The Veterans of ", place) if place else "The Veterans' League",
          f"{old} The state owes them more than "
          "a medal. With a league of their own, a pension and a day in the calendar, they will tell the young what a country can bear.",
          ["add_war_support = 0.05", "add_stability = 0.02"], ["root"])
    if friend:
        focus("friend", 3, 1, "GFX_goal_generic_alliance", 10,
              f"We renew the comradeship with {name(friend)}, who fought beside us. Improves relations both ways.",
              "Old Comrades in Arms",
              f"There was a time when our soldiers and those of {name(friend)} shared trenches, rations and graves. The treaties of those years have "
              "lapsed, but the men who signed them have not forgotten. A delegation of old officers is to travel there, and to be received here in turn.",
              both(friend, 40) + ["add_political_power = 50"], ["root"], (), [f"country_exists = {friend}", f"NOT = {{ has_war_with = {friend} }}"])
    last = ["general"] if soldier else ["veterans"]
    if rival:
        them, claims = name(rival), [s for s, owner in facts.claims.items() if owner == rival][:3]
        quarrel = facts.war_with(rival)
        since = f"since {the(quarrel['war'])} ended in {year(quarrel['war']['end'])}" if quarrel else "for a generation"
        lands = listing(mod.state(s) for s in claims)
        peace = [f"country_exists = {rival}", f"NOT = {{ has_war_with = {rival} }}"]
        focus("settle", -1, 2, "GFX_goal_generic_territory_or_war", 10,
              f"We take the hard line against {them}, with whom there is an open account {since}. "
              + (f"Gives claims on {lands}, which they hold" if lands else "Raises war support") + ". Ruins relations. Excludes the reconciliation.",
              f"The {lands.split(',')[0].split(' and ')[0]} Question"[:45] if lands else "An Open Account",
              f"There has been an open account between us and {them} {since}. " + (f"{lands} {'is' if len(claims) == 1 else 'are'} still under their flag. " if lands else "")
              + "For years every government has avoided the subject. This one will not. The maps in the schools are to be printed anew, and the "
              "foreign ministry is to say aloud what it has only written in its files.",
              [f"add_state_claim = {s}" for s in claims] + ["add_war_support = 0.05", *both(rival, -50)], ["veterans"], ["reconcile"], peace,
              6 if lands else 3)
        focus("reconcile", 1, 2, "GFX_goal_generic_improve_relations", 10,
              f"We offer {them} our hand, and leave the old account {since} to the historians. Improves relations both ways and stability, costs war "
              "support. Excludes the hard line.",
              "To Bury the Hatchet",
              f"There has been an open account between us and {them} {since}. Two nations can go on presenting it to each other until both are ruined. "
              "Someone has to begin: with a wreath, laid by our minister at their graves, and a table at which former enemies sit down as neighbours.",
              ["add_stability = 0.05", "add_war_support = -0.03", *both(rival, 50)], ["veterans"], ["settle"], peace, 4 if lands else 7)
        goal = (f"create_wargoal = {{ type = take_claimed_state target = {rival} generator = {{ {' '.join(map(str, claims))} }} expire = 730 }}" if claims
                else "army_experience = 25")
        focus("plan", -1, 3, "GFX_goal_generic_occupy_states_ongoing_war", 10,
              f"The staff finishes a war plan against {them}. " + (f"Gives a reason for war over {lands} for two years" if claims else "Gives army experience")
              + ". Can only be taken once our army can compare with theirs.",
              "The Plan in the Safe",
              f"In the safe of the general staff lies a plan with a single word on its cover. It has been drawn up anew by every chief of staff {since}, and "
              f"every time the last page said that we were not ready. This time the last page is a timetable. {mod.adjective(tag)} trains will run by it, if the order is given.",
              [goal, "add_political_power = -50"], ["settle"], (), peace + [f"strength_ratio = {{ tag = {rival} ratio > 0.8 }}"], 3, "FOCUS_FILTER_ANNEXATION")
        last = ["plan", "reconcile"]
    focus("legacy", 0 if rival else -1, 4 if rival else 2, "GFX_goal_generic_propaganda", 10,
          "The end of this branch: the country has made its peace with its history, whichever way it went. Gives a lasting national spirit with the same "
          "name and text: a little more stability, war support and experience.",
          "What We Owe the Dead",
          f"A country is more than its borders. It is also what it has lived through: {the(war)}, "
          + (f"the day of {place}, " if place else "") + "the names on the stones in every village. That can be a burden, or it can be the ground to stand on.",
          [f"add_ideas = history_legacy_{tag}"], last)
    return Story(f"focuses_{tag}", f"the national focuses of {mod.name(tag)}", "They are read in the tree of national focuses, where a country chooses its path. "
                 "They say what the government sets out to do, and why.", pages, facts.lines, mod.start, STYLE, mod.name, title_length=38, low=200, high=480)


LEGACY = "stability_factor = 0.03 war_support_factor = 0.03 experience_gain_army_factor = 0.05"


def place_right(mod, path):
    """The column right of everything in a tree, with the shared branches it pulls in"""
    known, wanted = {}, []

    def collect(file, only_shared):
        for key, block in tree(read(file)):
            for kind, focus in ([(key, block)] if only_shared else block if key == "focus_tree" else []):
                if kind in ("focus", "shared_focus") and isinstance(focus, list):
                    facts = values(focus)
                    known[facts.get("id")] = facts
                elif kind == "shared_focus":
                    wanted.append(focus)
    for file in path.parent.glob("*.txt"):
        if "shared_focus = {" in read(file) or "shared_focus={" in read(file):
            collect(file, True)
    shared = set(known)
    collect(path, False)

    def column(name, depth=0):
        focus = known.get(name)
        if not focus or depth > 60:
            return 0
        return int(float(focus.get("x", 0))) + (column(focus["relative_position_id"], depth + 1) if "relative_position_id" in focus else 0)

    def root(name, depth=0):
        above = known.get(name, {}).get("relative_position_id")
        return root(above, depth + 1) if above and depth < 60 else name
    here = [f for f in known if f not in shared or root(f) in wanted]
    return max((column(f) for f in here), default=0) + 8


MARK, END = "\t# written by history.py", "\t# end of history.py"


def clear_focuses(mod):
    """Takes the branches of an earlier run out of all trees, also of countries that get none this time."""
    for path in (mod.folder / "common/national_focus").glob("*_NF.txt"):
        text = read(path)
        if MARK in text and END in text:
            path.write_text(text[:text.index(MARK)] + text[text.index(END) + len(END) + 1:], "utf-8")


def add_focuses(story, mod):
    """Appends the branch to the country's tree. Returns ([(key, text)], idea) or None if it has no tree of its own."""
    tag = story.pages[0].tag
    path = mod.folder / f"common/national_focus/{tag}_NF.txt"
    if not path.exists():
        return None
    text = read(path)
    offset, texts, script = place_right(mod, path), [], [MARK]
    names = {p.key: ID.format(tag=tag, key=p.key) for p in story.pages}
    for page in story.pages:
        more, (title, words, _) = page.more, story.of(page)
        name = names[page.key]
        texts += [(name, title), (name + "_desc", words)]
        if page.key == "legacy":
            texts += [(f"history_legacy_{tag}", title), (f"history_legacy_{tag}_desc", words)]
        root = page.key == "root"
        lines = ["\tfocus = {", f"\t\tid = {name}", f"\t\ticon = {more['icon']}"]
        if more["after"]:
            lines.append("\t\tprerequisite = { " + " ".join(f"focus = {names[a]}" for a in more["after"]) + " }")
        if more["instead"]:
            lines.append("\t\tmutually_exclusive = { " + " ".join(f"focus = {names[i]}" for i in more["instead"]) + " }")
        lines += [f"\t\tx = {offset if root else more['x']}", f"\t\ty = {more['y']}"] + ([] if root else [f"\t\trelative_position_id = {names['root']}"])
        lines += [f"\t\tcost = {more['cost']}", f"\t\tsearch_filters = {{ {more['filters']} }}"]
        if more["available"]:
            lines += ["\t\tavailable = {"] + [f"\t\t\t{a}" for a in more["available"]] + ["\t\t}"]
            # A focus about a country that is gone must not block what comes after it.
            lines += ["\t\tbypass = { NOT = { " + more["available"][0] + " } }"]
        lines += ["\t\tcompletion_reward = {"] + [f"\t\t\t{r}" for r in more["reward"]] + ["\t\t}", f"\t\tai_will_do = {{ factor = {more['ai']} }}", "\t}"]
        script += lines
    script.append(END)
    last = text.rstrip().rindex("}")
    path.write_text(text[:last] + "\n".join(script) + "\n" + text[last:], "utf-8")
    return texts, (f"history_legacy_{tag}", "generic_morale_bonus", LEGACY)


# ---------------------------------------------------------------- decisions

def decisions(facts):
    if not facts.wars:
        return None
    mod, tag = facts.mod, facts.tag
    name = lambda t: inside(mod.name(t))
    rival, friend, battle = facts.rival, facts.friend, facts.battle()
    soldier = next((c for c in facts.commanders if not c["at_sea"]), None)
    pages = [Page("category", tag, "The heading in the list of decisions, under which the ones below stand: what our past still asks of us.",
                  "The Weight of the Past", "Wars end, but what they leave behind has to be decided by those who come after. These matters are still open.")]

    def decision(key, icon, cost, situation, title, text, effects, visible=(), available=(), again=0, ai=1):
        pages.append(Page(key, tag, situation, title, text, more={"icon": icon, "cost": cost, "effects": effects, "visible": visible,
                                                                  "available": available, "again": again, "ai": ai}))
    if battle:
        war = battle["war"]
        end = "won" if battle["won"] else "lost"
        under = f" under {battle['leader']}" if battle["leader"] else ""
        decision("battle", "generic_political_address", 25,
                 f"A national day of remembrance for the battle of {battle['name']}, {end}{under} in {the(war)}. Raises war support. Can be repeated after a year.",
                 fit("Remember ", battle["name"]),
                 f"The battle of {battle['name']} was {end}{under} in {the(war)}, at the price of {battle['dead']:,} of our own. On its anniversary the flags are lowered, the "
                 "schools are closed, and the names are read aloud in every town.",
                 ["add_war_support = 0.03"], again=365)
    if soldier:
        decision("staff_ride", "generic_military", 30,
                 f"Officers visit the battlefields of General {soldier['name']} to study them on the spot. Gives army experience. Can be repeated after a year.",
                 fit("The Fields of ", soldier["name"]),
                 f"General {soldier['name']} {record(soldier)}, and the ground has not changed since. A class of officers will walk it with the old "
                 "orders in hand, and explain at every hill what they would have done.",
                 ["army_experience = 10"], again=365)
    if rival:
        them = name(rival)
        claims = [s for s, owner in facts.claims.items() if owner == rival][:3]
        quarrel = facts.war_with(rival)
        since = f"{the(quarrel['war'])}" if quarrel else "the old quarrel"
        peace = [f"NOT = {{ has_war_with = {rival} }}"]
        there = [f"country_exists = {rival}", f"NOT = {{ has_country_flag = history_settled_{rival} }}"]
        lands = listing(mod.state(s) for s in claims)
        decision("grievance", "generic_nationalism", 50,
                 f"We publish our case against {them} before the world, over {since}. " + (f"Gives claims on {lands}. " if claims else "")
                 + "Raises war support, ruins relations. Rules out the reconciliation.",
                 "The White Book",
                 f"The foreign ministry has collected every document about {since}: orders, telegrams, the testimony of refugees. Printed in five languages, it will "
                 f"lie on every desk that matters, and {them} will have to answer it.",
                 [f"set_country_flag = history_settled_{rival}", *(f"add_state_claim = {s}" for s in claims), "add_war_support = 0.04", *both(rival, -40)], there, peace)
        decision("handshake", "generic_political_discourse", 50,
                 f"Former enemies from both sides of {since} meet, we and {them}. Improves relations both ways and stability. Rules out the public case against them.",
                 "Former Enemies Meet",
                 f"Forty of ours and forty of theirs, all of whom were young in the days of {since}. They will meet on the old border, exchange captured "
                 "flags, and be photographed shaking hands. It costs little, and it cannot be undone.",
                 [f"set_country_flag = history_settled_{rival}", "add_stability = 0.03", *both(rival, 40)], there, peace)
    if friend:
        decision("comrades", "generic_operation", 25,
                 f"We invite the officers of {name(friend)}, who once fought beside us, to our manoeuvres. Improves relations both ways. Can be repeated after two years.",
                 "Guests at the Manoeuvres",
                 f"The army of {name(friend)} once stood beside ours. Its officers are to watch our autumn manoeuvres from the front row, and to say freely over dinner "
                 "what they think of them.",
                 both(friend, 20), [f"country_exists = {friend}"], [f"NOT = {{ has_war_with = {friend} }}"], 730)
    if len(pages) < 3:
        return None
    return Story(f"decisions_{tag}", f"the decisions of {mod.name(tag)} about its past", "They are read in the list of decisions. The text says what would be done, "
                 "and why some want it.", pages, facts.lines, mod.start, STYLE, mod.name, title_length=38, low=150, high=380)


def decision_scripts(stories):
    """(script of the categories, script of the decisions, texts)"""
    categories, scripts, texts = [], [], []
    for story in stories:
        tag = story.pages[0].tag
        group = f"history_{tag}"
        categories += [f"{group} = {{", "\ticon = generic_political_actions", "\tpriority = 5", f"\tallowed = {{ original_tag = {tag} }}", "}", ""]
        scripts += [f"{group} = {{"]
        for page in story.pages:
            more, (title, words, _) = page.more, story.of(page)
            name = group if page.key == "category" else f"{group}_{page.key}"
            texts += [(name, title), (name + "_desc", words)]
            if page.key == "category":
                continue
            scripts += [f"\t{name} = {{", f"\t\ticon = {more['icon']}", f"\t\tallowed = {{ original_tag = {tag} }}"]
            if more["visible"]:
                scripts += ["\t\tvisible = {"] + [f"\t\t\t{v}" for v in more["visible"]] + ["\t\t}"]
            if more["available"]:
                scripts += ["\t\tavailable = {"] + [f"\t\t\t{a}" for a in more["available"]] + ["\t\t}"]
            scripts += [f"\t\tcost = {more['cost']}", f"\t\tdays_re_enable = {more['again']}" if more["again"] else "\t\tfire_only_once = yes"]
            scripts += ["\t\tcomplete_effect = {"] + [f"\t\t\t{e}" for e in more["effects"]] + ["\t\t}", f"\t\tai_will_do = {{ factor = {more['ai']} }}", "\t}"]
        scripts += ["}", ""]
    return "\n".join(categories), "\n".join(scripts), texts
