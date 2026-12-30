"""The storylines of history.py: peoples who want a state of their own, and a great game between the two strongest powers.

Who takes part, what follows on what and every effect are decided here. Claude only writes the words, and each page has built-in ones.
"""
import collections

from peoples import create, within
from script import STYLE, both, event_script, fill, later, loc, opinion, spirit
from shared import Choice, Page, Story, inside, listing, opening, year


# ---------------------------------------------------------------- national awakenings

def peoples_of(mod, save, tag):
    """[(country that is not on the map, its states)] that could break away from this one, the largest first"""
    found = collections.defaultdict(list)
    for state in mod.lands[tag]:
        for other in mod.cores[state]:
            if other != tag and other not in mod.lands and other in mod.tags and mod.name(other) != other:
                found[other].append(state)
    whole = sum(mod.manpower[s] for s in mod.lands[tag]) or 1
    capital, taken, peoples = mod.capital(tag), set(), []
    for other, states in sorted(found.items(), key=lambda f: -sum(mod.manpower[s] for s in f[1])):
        share = sum(mod.manpower[s] for s in states) / whole
        if capital in states or not 0.01 < share < 0.4 or taken & set(states):
            continue
        # The country itself has cores on all its land. A people that shares every state of a region with others is no people of its own.
        taken |= set(states)
        peoples.append((other, states))
    for old, states in within(mod, save, tag):
        if len(peoples) < 2 and not taken & set(states):
            taken |= set(states)
            peoples.append((create(mod, tag, old, states), states))
    return peoples[:2]


def awakenings(mod, save, facts_of):
    stories = []
    for place, tag in enumerate(mod.largest(20)):
        if len(stories) == 6:
            break
        peoples = peoples_of(mod, save, tag)
        if not peoples:
            continue
        pages = [page for i, (other, states) in enumerate(peoples) for page in awakening(mod, tag, other, states, mod.start + 1 + place % 3 + 2 * i)]
        names = listing(inside(mod.name(o)) for o, _ in peoples)
        stories.append(Story(f"awakening_{tag}", f"the national awakenings in {inside(mod.name(tag))}",
                             f"A storyline of linked events: the peoples of {names}, who have no state now, ask for one.", pages,
                             [f"{mod.name(o)} would hold: {', '.join(mod.state(s) for s in states[:6])}." for o, states in peoples] + facts_of(tag).lines,
                             mod.start, STYLE, mod.name))
    return stories


def awakening(mod, tag, other, states, begins):
    us, home, them = inside(mod.name(tag)), inside(mod.name(other)), mod.adjective(other)
    town = mod.state(max(states, key=lambda s: mod.manpower[s]))
    call, rising, council = f"CALL_{other}", f"RISING_{other}", f"COUNCIL_{other}"
    # Its states become its cores only now, so that nobody can release it before the story does. Some versions release it as a subject.
    free = [f"{s} = {{ add_core_of = {other} }}" for s in states] + [
        f"release = {other}", f"if = {{ limit = {{ {other} = {{ is_subject_of = ROOT }} }} end_puppet = {other} }}", f"{other} = {{ {opinion('ROOT', 40)} }}"]
    return [
        Page(call, tag, f"A congress in {town} demands a parliament for {home}, which is not a state now. No blood has been shed yet.",
             f"The {town} Congress"[:45],
             f"For years the {them} movement was a matter for professors and choirs. This week its congress in {town} drew delegates from every district, and "
             f"thousands stood outside in the rain to hear the resolutions through loudspeakers. They demand a parliament for {home}, schools in their own "
             f"language, and an answer within the month. The police asked for orders. None were given.",
             [Choice("Arrest the ringleaders.", "arrest the leaders: strong for now, but it will come to a rising", 45,
                     ["add_political_power = 40", "add_stability = -0.03", later(rising, 150)]),
              Choice("Let them have a council.", "grant a council with limited powers: costs authority, calms the streets", 40,
                     ["add_political_power = -60", "add_stability = 0.02", later(council, 240)]),
              Choice("We will study the matter.", "play for time: nothing is solved and they grow angrier", 15, ["add_political_power = 15", later(rising, 330)])],
             "rally", [f"NOT = {{ country_exists = {other} }}", "has_war = no", f"owns_state = {max(states, key=lambda s: mod.manpower[s])}"], 200,
             f"{begins}-{begins + 3}"),
        Page(rising, tag, f"Months later armed bands hold the hills around {town} and call themselves the army of {home}. It can be put down, at a price.",
             f"Shots in {town}"[:45],
             f"The garrison of {town} was fired on last night from the roofs of the railway yard. By morning the telegraph lines were cut, and a proclamation hung on the "
             f"church doors: a provisional government of {home} thanks us for our stewardship and declares it ended. The general in command promises order "
             f"within weeks, but wants a free hand, and more men than he likes to write down.",
             [Choice("He shall have both.", "crush the rising: costs men and leaves open unrest for half a year", 75,
                     ["add_manpower = -5000", "add_war_support = 0.03", "army_experience = 10", spirit("history_spirit_unrest", 6)]),
              Choice(f"Then let {home} go."[:50], f"accept the independence of {home}: lose the land, keep the peace and gain a friendly neighbour", 25,
                     free + ["add_stability = -0.05", "add_political_power = -50"])], "ruins"),
        Page(council, tag, f"The council we granted has met in {town} and votes for full independence of {home}, politely and by a large majority.",
             f"The Vote in {town}"[:45],
             f"The council for {home} was meant to discuss roads, schools and the price of grain. It has done so, thoroughly. Then, by a majority that surprised "
             f"even its chairman, it voted to ask {us} for full independence, in friendship and with thanks. The resolution is on the desk of the prime "
             f"minister, beside a letter from the chief of staff about the bridges and barracks in {town}.",
             [Choice("The answer is no.", "refuse: the government looks firm, the council goes into the hills", 55, ["add_war_support = 0.03", later(rising, 120)]),
              Choice("In friendship, then.", f"let {home} go in friendship: lose the land, gain stability and a friend", 45, free + ["add_stability = 0.03"])],
             "parliament"),
    ]


# ---------------------------------------------------------------- the great game

def powers(mod):
    """The two strongest independent countries"""
    return mod.largest(2)


def contested(mod, a, b):
    """A weaker country between them that belongs to neither"""
    near = mod.neighbours()
    tied = {t for t, lord in mod.overlord.items()} | {a, b} | set(mod.largest(6))
    free = [t for t in mod.lands if t not in tied and t in mod.tags]
    middle = [t for t in free if t in near[a] and t in near[b]] or [t for t in free if t in near[a] or t in near[b]] or free
    return max(middle, key=lambda t: min(mod.weight(t), mod.weight(b) / 4), default=None)


def great_game(mod, facts_of):
    if len(powers(mod)) < 2:
        return []
    a, b = powers(mod)
    x = contested(mod, a, b)
    if not x:
        return []
    us, them, land = (inside(mod.name(t)) for t in (a, b, x))
    town = mod.state(mod.capital(x)) if mod.capital(x) else land
    begins = mod.start + 1
    there = [f"country_exists = {x}", f"country_exists = {b}", f"NOT = {{ has_war_with = {b} }}", f"NOT = {{ has_war_with = {x} }}",
             "NOT = { is_in_faction_with = %s }" % b]
    war = facts_of(a).war_with(b)
    past = f" The {war['war']['name'].removeprefix('The ')} of {year(war['war']['start'])} is not forgotten in either capital." if war else ""
    ask = lambda tag, key, days: f"{tag} = {{ {later(key, days)} }}"
    pages = [
        Page("OPEN", a, f"The government of {land}, a weaker country between us and {them}, asks us for military advisers. {opening(them)} will not like it.",
             f"The {town} Mission"[:45],
             f"A minister of {land} has come to our capital without announcement, by the night train. His army has modern rifles for one division in four, and his neighbours "
             f"know it. He asks for instructors, credits, and above all to be seen with us.{past} In the capital of {them} they have their own "
             f"plans for {town}, and our ambassador there advises us to think of the reply before we think of the offer.",
             [Choice("Send the mission.", f"send officers and credits: wins {land}, alarms {them}", 70,
                     ["add_political_power = -40", *both(x, 40), f"{b} = {{ {opinion('ROOT', -30)} }}", ask(b, "ANSWER", 15)]),
              Choice("Send a few men, quietly.", f"send a few men in civilian clothes: cheaper, but {them} will find out", 30,
                     ["add_political_power = -15", *both(x, 20), ask(b, "ANSWER", 60)])],
             "handshake", there, 150, f"{begins}-{begins + 3}"),
        Page("ANSWER", b, f"Officers of {us} have been seen in {town}, the capital region of {land}, a country we count to our own sphere.",
             f"Foreign Officers in {town}"[:45],
             f"Our attaché in {town} counted them himself: eleven officers of {us} at the manoeuvres of the army of {land}, in borrowed coats and with excellent "
             f"field glasses. Until last year the same army bought its guns from us. The press demands an answer, the general staff demands credits, and the ambassador "
             f"of {us} regrets that he knows nothing about it.",
             [Choice("Send our own instructors.", f"compete: courts {land} ourselves and answers {us} in kind", 50,
                     ["add_political_power = -40", *both(x, 30), f"{a} = {{ {opinion('ROOT', -30)} }}", ask(a, "CRISIS", 150)]),
              Choice("We protest most sharply.", "protest in public: the people rally, relations are ruined", 35,
                     ["add_war_support = 0.04", *both(a, -40), ask(a, "CRISIS", 90)]),
              Choice("Propose a conference.", "propose a conference: looks weak at home, may keep the peace", 15,
                     ["add_war_support = -0.03", *both(a, 20), ask(a, "TREATY", 60)])], "read_write"),
        Page("CRISIS", a, f"A bomb in {town} has killed officers of ours. The trail seems to lead to {them}. Nothing is proved.",
             f"The {town} Bomb"[:45],
             f"The bomb lay under the stage of the officers' club in {town}. Four of our instructors are dead, among them a colonel whose picture is in every evening paper. "
             f"The police of {land} have arrested a waiter, a student and a man with a passport of {them}, who says that he deals in typewriters. "
             f"The cabinet has sat since midnight. Some want proof, some want troops at the border, and nobody wants to be the one who hesitated.",
             [Choice("Mobilise the border districts.", f"mobilise and send {them} an ultimatum", 55,
                     ["add_war_support = 0.05", "add_command_power = 20", f"add_named_threat = {{ threat = 2 name = {'history_great_game'} }}", ask(b, "ULTIMATUM", 14)]),
              Choice("Proof first, then the guns.", "wait for an investigation: disappoints the army, opens the way to a conference", 45,
                     ["add_war_support = -0.03", "add_stability = 0.02", ask(b, "TREATY_B", 45)])], "ruins"),
        Page("ULTIMATUM", b, f"{opening(us)} gives us 48 hours to hand over the men behind the bomb in {town} and to leave {land} for good.",
             "Forty-Eight Hours",
             f"The ambassador of {us} did not sit down. He read the note standing, laid it on the table and gave the hour. We are to hand over three officers of our "
             f"intelligence service, close our legation in {town}, and declare that we have no interests in {land}. Reservists of {us} have been "
             f"seen at the railway stations since yesterday. The chief of staff asks for an answer in one word.",
             [Choice("No.", f"refuse: {us} gets a reason for war against us, and we arm", 50,
                     ["add_war_support = 0.08", "add_command_power = 20", f"{a} = {{ create_wargoal = {{ type = puppet_wargoal_focus target = ROOT expire = 365 }} }}",
                      f"create_wargoal = {{ type = puppet_wargoal_focus target = {a} expire = 365 }}", *both(a, -60)]),
              Choice("We bow to necessity.", "give in: peace, and a humiliation the country will feel for a year", 50,
                     ["add_political_power = -80", spirit("history_spirit_unrest", 12), f"{x} = {{ {opinion('ROOT', -40)} }}", ask(a, "TRIUMPH", 5)])], "conference"),
        Page("TRIUMPH", a, f"{opening(them)} has given in. {opening(land)} looks to us alone now.",
             "The Other Side Blinked",
             f"The answer of {them} came eleven minutes before the hour. They accept every point. In {town} the crowds carry our flag through the streets, some of them "
             f"because they mean it. The foreign minister warns that a power that has been humbled once in public will not let it happen twice, but tonight "
             f"nobody wants to hear him.",
             [Choice("Let them celebrate.", "enjoy the triumph: the people are proud", 60, ["add_political_power = 60", spirit("history_spirit_pride", 12), *both(x, 30)]),
              Choice("Build them a golden bridge.", f"offer {them} a face-saving gesture: less glory, better relations", 40, ["add_stability = 0.03", *both(b, 40)])], "military_parade"),
        Page("TREATY", a, f"{opening(them)} proposes a conference about {land}, to keep both powers out of it.",
             f"The {town} Conference"[:45],
             f"The delegations sit in a spa hotel with too many mirrors. On the table lies a draft of nine articles: no foreign officers in {land}, no credits without notice, "
             f"no secret clauses, which makes everyone smile. {opening(them)} would sign tomorrow. Our own soldiers call it a retreat in good "
             f"handwriting. The minister of finance has asked, for the third time, what the alternative costs.",
             [Choice("Sign it.", f"sign: both leave {land} alone, relations improve, the army grumbles", 65,
                     ["add_stability = 0.05", "add_war_support = -0.04", *both(b, 50), f"{x} = {{ {opinion('ROOT', 20)} }}"]),
              Choice("Leave the table.", "leave: the game goes on, colder than before", 35, ["add_war_support = 0.04", *both(b, -40), "army_experience = 15"])], "sign_treaty1"),
    ]
    # The same conference, proposed by the other side
    talks = pages[-1]
    pages.append(Page("TREATY_B", b, f"The investigation of the bomb in {town} proves nothing, and {us} proposes a conference about {land}.",
                      "Nine Articles",
                      f"The investigation of the bomb in {town} filled three boxes and proves nothing. Both governments are quietly relieved. {opening(us)} now proposes a "
                      f"conference: no foreign officers in {land}, no credits without notice, and an end to the shouting in the press. Our ambassador writes that they "
                      f"mean it, this time. The general staff writes that this is what worries it.",
                      [Choice("Sign it.", talks.choices[0].meaning, 65, [e.replace(f"{b} ", f"{a} ").replace(f"target = {b}", f"target = {a}") for e in talks.choices[0].effects]),
                       Choice("Leave the table.", talks.choices[1].meaning, 35, [e.replace(f"{b} ", f"{a} ").replace(f"target = {b}", f"target = {a}") for e in talks.choices[1].effects])],
                      "sign_treaty2"))
    history = [f"The two powers are {mod.name(a)} and {mod.name(b)}. The country between them is {mod.name(x)}."]
    return [Story("great_game", f"the great game of {us} and {them}", f"A storyline of linked events: the two strongest powers compete for {land}, up to a treaty or a war.",
                  pages, history + facts_of(a).lines + [""] + facts_of(b).lines, mod.start, STYLE, mod.name)]


def event_pages(story, mod, first):
    """(script, texts, [line for the list]) with event numbers from first on"""
    ids = {p.key: first + i for i, p in enumerate(story.pages)}
    scripts, texts, listed = [f"# {story.title}\n"], [], []
    for page in story.pages:
        title, text, labels = story.of(page)
        window = tuple(map(int, page.when.split("-"))) if page.when else None
        options = [(name, c.weight, [fill(e, ids) for e in c.effects]) for name, c in zip(labels, page.choices)]
        script, more = event_script(page.tag, ids[page.key], page.picture, options, page.trigger, window, page.months)
        scripts.append(script)
        texts += loc(ids[page.key], title, text) + more
        listed.append(f"{ids[page.key]}  {page.tag}  {page.when or 'follows'}  {title}")
    return "\n".join(scripts), texts, listed
