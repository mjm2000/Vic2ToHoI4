"""What the history scripts share, whatever the game: script files, text checks, asking Claude, and fixed pages with free words.

This file is the same in the converters from Crusader Kings II to Europa Universalis IV and from Victoria 2 to Hearts of Iron IV.
"""
import collections, concurrent.futures, hashlib, json, os, re, shutil, subprocess, tempfile, threading, time, unicodedata, zipfile
from dataclasses import dataclass, field
from pathlib import Path

TIMEOUT = 900  # seconds, for one question
WISHES_LENGTH = 1000

log_lock = threading.Lock()


def log(message, level="INFO"):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {'[' + level + ']':>10} {message}"
    with log_lock:
        print(line, flush=True)
        if Path("configuration.txt").exists() and Path("log.txt").exists():  # started by the converter, its window shows log.txt
            with open("log.txt", "a", encoding="utf-8") as f:
                f.write(line + "\n")


class Problem(Exception):
    """Something that stops the whole run, with a message for the user."""


class Bad(Exception):
    """Why something that Claude wrote cannot be used."""


def need(condition, reason):
    if not condition:
        raise Bad(reason)


# ---------------------------------------------------------------- script files and saves

def read(path):
    """A file of the game or a mod: UTF-8 with or without its mark, or else Windows-1252."""
    data = Path(path).read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def tree(text):
    """[(key or None, value or list)] of a script text. Comparisons like a > 1 count as a = 1."""
    tokens = re.findall(r'"[^"]*"|[{}]|[=<>]=?|[^\s{}="<>]+', re.sub(r'#[^\n]*', "", text))
    signs = {"=", "<", ">", "<=", ">=", "=="}
    i, root, stack = 0, [], []
    current = root
    while i < len(tokens):
        if tokens[i] == "}":
            if stack:
                current = stack.pop()
            i += 1
        elif tokens[i] == "{" or (i + 2 < len(tokens) and tokens[i + 1] in signs and tokens[i + 2] == "{"):
            named = tokens[i] != "{"
            new = []
            current.append((tokens[i].strip('"') if named else None, new))
            stack.append(current)
            current = new
            i += 3 if named else 1
        elif i + 2 < len(tokens) and tokens[i + 1] in signs:
            current.append((tokens[i].strip('"'), tokens[i + 2].strip('"')))
            i += 3
        else:
            current.append((None, tokens[i].strip('"')))
            i += 1
    return root


def walk(items):
    for key, value in items:
        yield key, value
        if isinstance(value, list):
            yield from walk(value)


def values(items):
    return {k: v for k, v in items if isinstance(v, str)}


def read_save(path):
    """The text of a save, zipped or not. Saves of both games are Windows-1252."""
    path = Path(path)
    if not path.exists():
        raise Problem(f"The save {path} is gone. Its rulers and wars are read from there.")
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as packed:
            data = b"\n".join(packed.read(n) for n in packed.namelist() if n != "meta")
    return data.decode("cp1252", errors="replace").replace("\r\n", "\n")


def settings():
    """The options of the converter, when a script runs beside its configuration.txt."""
    path = Path("configuration.txt")
    if not path.exists():
        return {}
    # To the last quote of the line: the converter's window does not escape quotes that someone types.
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"(.*)"\s*$', path.read_text("utf-8", errors="replace"), re.M))


def read_digest(folder):
    """What the converter wrote about the save. Names from saves can be in the old encoding, line by line."""
    path = Path(folder) / "history_digest.json"
    if not path.exists():
        raise Problem(f"{path} is missing. Convert the save again with this version of the converter.")
    lines = []
    for line in path.read_bytes().split(b"\n"):
        try:
            lines.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(line.decode("cp1252", errors="replace"))
    return json.loads("\n".join(lines))


def year(when):
    return int(when.split(".")[0])


def as_date(when):
    return tuple(int(x) for x in when.split(".")[:3])


# ---------------------------------------------------------------- text

def plain(text):
    """Text that both games can show in their western fonts, without the characters that mean something in their text files."""
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", "'"), ("\u201d", "'"), ('"', "'"), ("\u2013", "-"), ("\u2014", " - "),
                 ("\u2026", "..."), ("$", ""), ("\u00a7", ""), ("\u00a3", ""), ("\u0142", "l"), ("\u0141", "L"), ("\u0111", "d"), ("\u0131", "i")):
        text = text.replace(a, b)
    out = ""
    for c in text:
        try:
            c.encode("cp1252")
            out += c
        except UnicodeEncodeError:
            out += "".join(x for x in unicodedata.normalize("NFKD", c) if x.isascii())
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f-\x9f\\\[\]\ufffd]", " ", out)).strip()


# Signs that the text is about the game and not about the world, or that something of the prompt slipped into it.
LEAKS = re.compile(r"[\[\]{}<>_|*#=^~`]|https?:|\b[RMWL]\d{1,2}\b|\bAI\b|[+-]\d+ (?:prestige|opinion|stability)")
META = re.compile(r"\b(EU ?4|EU IV|CK ?2|HOI ?4|Vic(toria)? ?2|Europa Universalis|Crusader Kings|Hearts of Iron|save ?games?|the player"
                  r"|language model|gameplay|casus belli|political power|national focus|mission tree|okay)\b", re.I)
YEAR = re.compile(r"\b(?:in|of|since|by|until|from|after|before|year) (\d{3,4})\b(?! \w+(?:s|men)\b)")


def readable(raw, low, high, what, tags=(), last_year=None):
    """The text as the game can show it, or Bad if a player would stumble over it."""
    text = (r"\n\n" if what == "text" else " ").join(filter(None, map(plain, re.split(r"\n+|(?:\\n)+", raw))))
    need(low <= len(text) <= high, f"{what} has {len(text)} characters, {low} to {high} fit")
    letters = lambda t: sum(c.isalpha() for c in t)
    need(letters(text) > 0.97 * letters(raw) - 4, f"{what} has letters that the game cannot show")
    for pattern in (LEAKS, META):
        found = pattern.search(text)
        need(not found, f"{what} says '{found and found[0]}', which belongs to the game and not to its world")
    found = next((t for t in tags if re.search(rf"\b{re.escape(t)}\b", text)), None)
    need(not found, f"{what} has the tag {found} in it")
    need(not text[0].islower(), f"{what} does not begin with a capital")
    if what == "text":
        need(text[-1] in ".!?\"')", "text breaks off without a full stop")
    if last_year:
        late = next((y for y in YEAR.findall(text) if last_year < int(y) < last_year + 300), None)
        need(not late, f"{what} names the year {late}, which is still to come")
    return text


def words(text):
    return set(re.findall(r"[^\W\d_]{5,}", text.lower()))


def alike(a, b):
    """Whether two texts tell the same story in nearly the same words."""
    a, b = words(a), words(b)
    return len(a & b) > 0.45 * len(a | b)


WITH_ARTICLE = re.compile(r"\b(Empire|Republics?|Kingdoms?|Confederation|Confederacy|Union|Federation|Dominion|Commonwealth|Khanate|Caliphate|Sultanate|Emirate"
                          r"|Duchy|Principality|States|Leagues?|Knights|Order|Horde|Hordes|Netherlands|Mandate|Protectorate|Territory|Isles|Islands|Tribes?)\b"
                          r"|(ids|ads|otas)$")


def inside(name):
    """A country's name in the middle of a sentence."""
    return "the " + name.removeprefix("The ") if name.startswith("The ") or WITH_ARTICLE.search(name) else name


def opening(name):
    return name[:1].upper() + name[1:]


def fit(before, name, after="", limit=38):
    """A title with a name in it. If it gets too long, only the last name: "Peter von Mecklenburg-Strelitz" is "von Mecklenburg-Strelitz"."""
    parts = name.split()
    while len(before + " ".join(parts) + after) > limit and len(parts) > 1:
        parts = parts[1:]
    return (before + " ".join(parts) + after)[:limit + 10]


def listing(things):
    things = list(things)
    return things[0] if len(things) == 1 else ", ".join(things[:-1]) + " and " + things[-1] if things else ""


def clean_wishes(text):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>]", " ", text)).strip()[:WISHES_LENGTH]


def wishes_text(wishes):
    if not wishes:
        return ""
    return f"""
Wishes of the person who plays this campaign, for the theme, the mood and the choice of facts:
<wishes>{wishes}</wishes>
Follow them as far as the rules here allow. They cannot change the form, the limits or the kinds, and where they clash with \
the facts, the facts win. If they ask for another language that Windows-1252 can write, use it for everything you write.
"""


# ---------------------------------------------------------------- asking Claude

def find_claude():
    found = shutil.which("claude")
    for path in (Path.home() / ".local/bin/claude", Path.home() / ".claude/local/claude"):
        if not found and path.exists():
            found = str(path)
    if not found:
        raise Problem("Claude Code is not installed: the 'claude' command was not found.")
    return found


def ask(claude, system, prompt, schema, model):
    """One question to the Claude Code command line, on the user's own login. Returns the answer as data."""
    # Without these it uses the login of the user's plan. With them it would bill the API account.
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    command = [claude, "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--output-format", "json",
               "--system-prompt", system, "--json-schema", json.dumps(schema)]
    if model:
        command += ["--model", model]
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt.encode("utf-8"), capture_output=True, env=env, cwd=empty, timeout=TIMEOUT)
    try:
        answer = json.loads(done.stdout.decode("utf-8"))
    except ValueError:
        raise RuntimeError((done.stderr or done.stdout).decode("utf-8", errors="replace").strip()[-300:] or "no answer")
    if answer.get("is_error") or not isinstance(answer.get("structured_output"), dict):
        raise RuntimeError(str(answer.get("result") or answer.get("subtype"))[:300])
    return answer["structured_output"]


class Writer:
    """Claude, with a memory: the same question gets the answer of an earlier run, kept in the mod's history folder."""

    def __init__(self, folder, system, model="", fresh=False):
        self.folder, self.system, self.model, self.fresh = Path(folder) / "history_texts", system, model, fresh
        self.claude = find_claude()

    def ask(self, prompt, schema):
        return ask(self.claude, self.system, prompt, schema, self.model)

    def remembered(self, name, prompt, write):
        key = hashlib.sha256(json.dumps([self.system, prompt, self.model]).encode()).hexdigest()[:12]
        path = self.folder / f"{name}_{key}.json"
        if path.exists() and not self.fresh:
            return json.loads(path.read_text("utf-8")), True
        answer = write()
        if answer:
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(answer, indent=1, ensure_ascii=False), "utf-8")
        return answer, False


# ---------------------------------------------------------------- pages: what happens is fixed, the words are free

@dataclass
class Choice:
    label: str  # built-in words
    meaning: str  # for Claude
    weight: int  # how likely a computer player takes it
    effects: list  # script. @KEY@ is the id of another page


@dataclass
class Page:
    """An event, a mission, a focus or a decision."""
    key: str
    tag: str  # the country that reads it
    situation: str  # for Claude
    title: str
    text: str
    choices: list = field(default_factory=list)  # only events have them
    picture: str = ""
    trigger: list = field(default_factory=list)  # an event without one is only reached from other pages
    months: int = 0
    when: str = ""  # for the list of events
    more: dict = field(default_factory=dict)  # what else the game's writer needs


PAGES = """Write the words for {title}. {about}

What happens is fixed. For each page below write a title, a text{choices}, in the order given.
- A page is read by the government of one country, addressed as "we". It knows only what it can know then.
- The words must fit what the page is about and what it does, and promise nothing more.
- Use the history below: name its people, wars and places. Never use real history that is not in it, and do not contradict it.
- The game starts in {start}. Do not name later years, nobody knows when exactly a page comes up. Do the sums: whoever fought 40 years \
ago is old, whoever lived a century ago is long dead.
- title: 3 to {title_length} characters. text: {low} to {high} characters, whole sentences.{choice_rule}
- Plain English in Latin letters. No modern phrases.
- Never write page names, tags, numbers in brackets or effects into what you write. The game shows the effects itself. \
Every page has a different title.

{style}
{wishes}
PAGES
{pages}

HISTORY
{history}
"""


class Story:
    """Pages that belong together, and Claude's words for them. Pages it does not get right keep their built-in words."""

    def __init__(self, name, title, about, pages, history, start, style, names, title_length=45, low=250, high=700):
        self.name, self.title, self.about, self.pages, self.history = name, title, about, pages, history
        self.start, self.style, self.names = start, style, names  # names: tag -> name of the country
        self.title_length, self.low, self.high = title_length, low, high
        self.words = {}  # page key: checked answer
        self.with_choices = any(p.choices for p in pages)

    def prompt(self, wishes):
        pages = [f"{p.key} (read by {self.names(p.tag)}): {p.situation}" + "".join(
            f"\n  choice {i}: {c.meaning}" for i, c in enumerate(p.choices, 1)) for p in self.pages]
        return PAGES.format(
            title=self.title, about=self.about, start=self.start, style=self.style, wishes=wishes_text(wishes), pages="\n".join(pages),
            history="\n".join(self.history), title_length=self.title_length, low=self.low, high=self.high,
            choices=" and one line for each choice" if self.with_choices else "",
            choice_rule=" A choice: at most 50 characters, a short spoken answer." if self.with_choices else "")

    def schema(self):
        text = {"type": "string"}
        fields = {"page": {"enum": [p.key for p in self.pages]}, "title": text, "text": text}
        if self.with_choices:
            fields["choices"] = {"type": "array", "items": text}
        page = {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}
        return {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "items": page}}}

    def check(self, answers):
        """({page key: usable answer}, reasons why others are not)"""
        good, reasons, pages = {}, [], {p.key: p for p in self.pages}
        tags = {p.tag for p in self.pages}
        for answer in answers:
            try:
                page = pages.get(answer["page"])
                need(page, "there is no such page")
                choices = answer.get("choices") or []
                need(len(choices) == len(page.choices), f"it needs {len(page.choices)} choices")
                title = readable(answer["title"], 3, self.title_length + 8, "title", tags, self.start)
                readable(answer["text"], int(self.low * 0.7), int(self.high * 1.3), "text", tags, self.start)
                labels = {readable(c, 2, 65, "choice", tags, self.start).lower() for c in choices}
                need(len(labels) == len(choices), "two choices say the same")
                need(all(title.lower() != plain(o["title"]).lower() for k, o in good.items() if k != page.key), "its title is used twice")
                good[page.key] = answer
            except Bad as why:
                reasons.append(f"{answer.get('page')}: {why}")
            except (KeyError, TypeError, AttributeError) as why:
                reasons.append(f"malformed page, {why!r}")
        return good, reasons

    def written_by(self, writer, wishes):
        """Lets Claude write the pages, with a second try for those that fail the checks."""
        prompt = self.prompt(wishes)

        def write():
            good, reasons = self.check(writer.ask(prompt, self.schema()).get("pages", []))
            missing = [p.key for p in self.pages if p.key not in good]
            if missing:
                again = (f"{prompt}\nYou answered this before, and these pages are still missing: {', '.join(missing)}. What was wrong:\n- "
                         + "\n- ".join(reasons) + "\nWrite only the missing pages.")
                try:
                    good.update(self.check(writer.ask(again, self.schema()).get("pages", []))[0])
                except (RuntimeError, subprocess.TimeoutExpired):
                    pass
            return list(good.values())

        pages, old = writer.remembered(self.name, prompt, write)
        self.words, _ = self.check(pages)
        log(f"\t{self.title}: {len(self.words)} of {len(self.pages)} texts{' from the last run' if old else ''}"
            + ("" if len(self.words) == len(self.pages) else ", the rest has built-in words"))

    def of(self, page):
        """(title, text, [choice]) as the game shows them"""
        own = self.words.get(page.key)
        title, text, labels = (own["title"], own["text"], own.get("choices") or []) if own else (page.title, page.text, [c.label for c in page.choices])
        return plain(title), readable(text, 1, 5000, "text") if own else plain(text), [plain(x) for x in labels]


# ---------------------------------------------------------------- free events: Claude chooses from lists

EVENTS = """Write {count} events for {name} [{tag}]. The game starts in {start}.

What makes a good event here:
- It grows out of particular facts below: a named war, battle, ruler, commander or lost land, and what it left behind. \
List the ids of those facts in "basis". Never contradict the facts, and never use real history that is not in them.
- It is set after {start}. The people in the facts are remembered, aged or dead by then, so do the sums: whoever fought \
40 years ago is old, whoever lived a century ago is a tale.
- Each has another one of the kinds listed below, and they are spread over the years. Something happens in it that the \
government has to answer now. At most one of them is about a monument, an anniversary or a petition.
- The choices are a real dilemma. Each has a price as well as a gain, no choice is simply better, and the effects follow from \
the text: whoever is named in a choice is touched by its effects. The first choice is the more likely one.
- In the kinds marked (!) much is at stake. At least one choice there has a heavy effect: {heavy}.
- Address the government as "we". No modern phrases.

{style}

Kinds, one event for each:
{kinds}
If the facts cannot carry a kind, stay as close to it as they allow.
{wishes}
Form:
- title: at most 45 characters. text: 300 to 750 characters. A choice: at most 50 characters. Whole sentences of plain English in Latin letters.
- from_year: {start} to {last}. to_year: {span} years later. The event happens once at a random time between them.
- 2 or 3 choices with 1 to 4 effects each. weight is how likely a computer player takes it, 1 to 100.
- "conditions" may be empty. The land and the countries in effects are checked automatically.
- Text must stay true if the borders of other countries have moved a little since {start}.
- Never write ids, tags, numbers in brackets or effects into title, text or choices. The game shows the effects itself.

Effects, all on {name} unless stated:
{effects}
Tags you may use: {tags}
Conditions: {conditions}
Pictures: {pictures}

FACTS
{facts}

The largest countries of the world, for context: {world}
"""

MONUMENTS = re.compile(r"petition|monument|statue|anniversar|memorial|centenar|jubilee|commemorat", re.I)


class Events:
    """Events for one country. A game brings its own effects, conditions and script as a subclass."""
    KINDS = ()  # three dicts {kind: what it is about}: past, problem, stakes
    NUMBERS = {}  # effect: (lowest, highest)
    OTHER_EFFECTS, CONDITIONS, RARE = [], [], ()  # RARE: effects that only one choice of a country's events may have
    GAINS = {}  # effect: 1 if more of it is good, -1 if bad
    HEAVY = {}  # effect: the least that is much, or 0 if any is
    WINDOW, SPAN = 70, (5, 15)

    def __init__(self, facts, kinds):
        self.facts, self.mod, self.kinds = facts, facts.mod, kinds
        self.triggers = []

    @classmethod
    def kinds_for(cls, place, count):
        """What the events of the country at this place of the list are about: past, problem, stakes, past, ..."""
        everything, kinds = [k for group in cls.KINDS for k in group], []
        for number in range(count):
            group = list(cls.KINDS[number % 3])
            kind = group[(place + number // 3) % len(group)]
            kinds.append(kind if kind not in kinds else next((k for k in everything if k not in kinds), kind))
        return kinds

    # ---- what a game has to say

    def explain(self):  # the list of effects for the prompt
        raise NotImplementedError

    def fields(self):  # {name: JSON schema} of what effects have besides type, value and tag
        return {}

    def effect(self, item):  # script of an effect, or Bad
        raise NotImplementedError

    def condition(self, item):
        raise NotImplementedError

    def script(self, event, key, title, text, options):
        raise NotImplementedError

    # ---- the rest is the same everywhere

    def tag(self, item):
        tag = item.get("tag")
        need(tag in self.facts.countries and tag != self.facts.tag, f"{item['type']}: tag {tag} is not one of the allowed ones")
        self.trigger(self.mod.exists(tag))
        return tag

    def trigger(self, line):
        if line not in self.triggers:
            self.triggers.append(line)

    def number(self, item):
        low, high = self.NUMBERS[item["type"]]
        value = item.get("value")
        need(isinstance(value, (int, float)) and value != 0 and low <= value <= high, f"{item['type']}: value {value} is not in {low}..{high}")
        return value

    def months(self, item):
        months = item.get("months")
        need(isinstance(months, int) and 6 <= months <= 240, f"{item['type']}: months must be 6 to 240")
        return months

    def prompt(self, world, wishes, style):
        facts, mod = self.facts, self.mod
        about = {k: v for group in self.KINDS for k, v in group.items()}
        return EVENTS.format(
            count=len(self.kinds), kinds="\n".join(f"- {k}{' (!)' if k in self.KINDS[2] else ''}: {about[k]}" for k in self.kinds),
            wishes=wishes_text(wishes), style=style, name=mod.name(facts.tag), tag=facts.tag, start=mod.start, last=mod.start + self.WINDOW,
            span=f"{self.SPAN[0]} to {self.SPAN[1]}", effects=self.explain(), pictures=", ".join(mod.pictures), conditions=", ".join(self.CONDITIONS),
            heavy=", ".join(f"{k} of {v} or more either way" if v else k for k, v in self.HEAVY.items()),
            tags=", ".join(f"{t} {mod.name(t)}" for t in sorted(facts.countries - {facts.tag})), facts="\n".join(facts.lines), world=world)

    def schema(self, kinds):
        text, whole = {"type": "string"}, {"type": "integer"}
        extra = self.fields()
        effect = {"type": "object", "additionalProperties": False, "required": ["type"], "properties": {
            "type": {"enum": sorted(self.NUMBERS) + self.OTHER_EFFECTS}, "value": {"type": "number"}, "tag": text, **extra}}
        condition = {"type": "object", "additionalProperties": False, "required": ["type"], "properties": {
            "type": {"enum": [re.match(r"\w+", c)[0] for c in self.CONDITIONS]}, "tag": text}}
        option = {"type": "object", "additionalProperties": False, "required": ["text", "weight", "effects"], "properties": {
            "text": text, "weight": whole, "effects": {"type": "array", "items": effect}}}
        fields = {"kind": {"enum": sorted(kinds)}, "title": text, "text": text, "basis": {"type": "array", "items": text},
                  "picture": {"enum": self.mod.pictures}, "from_year": whole, "to_year": whole,
                  "conditions": {"type": "array", "items": condition}, "options": {"type": "array", "items": option}}
        event = {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}
        return {"type": "object", "additionalProperties": False, "required": ["events"],
                "properties": {"events": {"type": "array", "items": event}}}

    def write(self, event, key):
        """(script, [(key, text)]) of an event"""
        self.triggers = []
        start = self.mod.start
        first, last = event["from_year"], event["to_year"]
        tags = self.facts.countries
        title = readable(event["title"], 3, 55, "title", tags, last)
        text = readable(event["text"], 200, 950, "text", tags, last)
        need(event["basis"] and set(event["basis"]) <= self.facts.ids, f"basis {event['basis']} names facts that do not exist")
        need(event["picture"] in self.mod.pictures, f"unknown picture {event['picture']}")
        need(start <= first <= start + self.WINDOW and 1 <= last - first <= 2 * self.SPAN[1], f"years {first} to {last} are out of range")
        need(2 <= len(event["options"]) <= 3, "needs 2 or 3 choices")
        for condition in event["conditions"]:
            self.condition(condition)
        options = []
        for option in event["options"]:
            label = readable(option["text"], 2, 65, "choice", tags, last)
            need(1 <= len(option["effects"]) <= 5, "a choice needs 1 to 5 effects")
            effects = [self.effect(e) for e in option["effects"]]
            need(len({re.sub(r"= -?[0-9.]+", "", e) for e in effects}) == len(effects), f"choice '{label}' has the same effect twice")
            options.append((label, min(max(option["weight"], 1), 100), effects))
        need(not any(f"NOT = {{ {t} }}" in self.triggers for t in self.triggers), "two of its conditions exclude each other")
        return self.script(event, key, title, text, options)

    def weigh(self, event):
        """Bad if the choices are no dilemma, or if nothing is at stake where something should be."""
        def tilt(option):
            """1 if a choice only gives, -1 if it only costs, 0 if it does both or neither"""
            signs = {self.GAINS.get(e["type"], 0) * (1 if e.get("value", 0) > 0 else -1) for e in option["effects"]}
            return signs.pop() if len(signs) == 1 else 0

        tilts = [tilt(o) for o in event["options"]]
        need(not (1 in tilts and -1 in tilts), "one choice only gives and another only costs, that is no dilemma")
        labels = [plain(o["text"]).lower() for o in event["options"]]
        need(len(set(labels)) == len(labels), "two choices say the same")
        if event["kind"] in self.KINDS[2]:
            heavy = lambda e: e["type"] in self.HEAVY and abs(e.get("value") or 0) >= self.HEAVY[e["type"]]
            need(any(heavy(e) for o in event["options"] for e in o["effects"]), "too little is at stake for its kind")

    def fits(self, event, others, kinds):
        """Bad if an event does not fit in with the others of the country."""
        need(event["kind"] in kinds, f"kind {event['kind']} was not asked for")
        need(all(event["kind"] != o["kind"] for o in others), f"there is another event of the kind {event['kind']}")
        for other in others:
            need(plain(event["title"]).lower() != plain(other["title"]).lower() and not alike(event["text"], other["text"]),
                 f"it is much the same as \"{other['title']}\"")
        need(not (MONUMENTS.search(event["title"]) and any(MONUMENTS.search(o["title"]) for o in others)),
             "one monument, anniversary or petition is enough")
        for effect in self.RARE:
            count = lambda events: sum(e["type"] == effect for o in events for option in o["options"] for e in option["effects"])
            need(not count([event]) or count(others + [event]) <= 1, f"{effect} may be in one choice of all events")

    def check(self, events, kinds, kept=()):
        """(usable events, reasons why the others are not). kept are events of the country that passed before."""
        good, reasons = [], []
        for event in events:
            try:
                self.write(event, "x")
                self.weigh(event)
                self.fits(event, list(kept) + good, kinds)
                good.append(event)
            except Bad as why:
                reasons.append(f"\"{event.get('title')}\": {why}")
            except (KeyError, TypeError, AttributeError, IndexError) as why:
                reasons.append(f"\"{event.get('title') if isinstance(event, dict) else event}\": malformed, {why!r}")
        return good, reasons

    def written_by(self, writer, world, wishes, style):
        """The country's events, from an earlier run or from Claude, with one more try for those that fail the checks."""
        prompt, name = self.prompt(world, wishes, style), self.mod.name(self.facts.tag)

        def write():
            good, reasons = self.check(writer.ask(prompt, self.schema(self.kinds)).get("events", []), self.kinds)
            missing = [k for k in self.kinds if k not in {e["kind"] for e in good}]
            if missing:
                again = (f"{prompt}\nYou answered this before. These events are fine and stay, do not repeat them: "
                         f"{json.dumps([e['title'] for e in good])}. These broke the rules and were dropped:\n- " + "\n- ".join(reasons)
                         + f"\nWrite only {len(missing)} new, of the kinds {', '.join(missing)}.")
                try:
                    more, reasons = self.check(writer.ask(again, self.schema(missing)).get("events", []), missing, good)
                    good += more
                except (RuntimeError, subprocess.TimeoutExpired):
                    pass  # keep what we have
                for reason in reasons:
                    log(f"\t{name}: dropped {reason}", "WARNING")
            return good

        events, old = writer.remembered(f"events_{self.facts.tag}", prompt, write)
        if old:
            events, _ = self.check(events, self.kinds)
        log(f"\t{name}: {len(events)} events{' from the last run' if old else ''}")
        return events


def together(jobs):
    """Runs {thing: function} four at a time. {thing: result} of those that worked, the others are logged by their name."""
    results = {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        running = {pool.submit(job): thing for thing, job in jobs.items()}
        for done in concurrent.futures.as_completed(running):
            name = running[done]
            try:
                results[name] = done.result()
            except subprocess.TimeoutExpired:
                log(f"\t{name}: no answer in {TIMEOUT // 60} minutes", "WARNING")
            except (RuntimeError, OSError) as why:
                log(f"\t{name}: {why}", "WARNING")
    return results


# ---------------------------------------------------------------- the report of test_mod.py

class Report:
    def __init__(self):
        self.sections, self.found = [], {}

    def section(self, title):
        self.sections.append((title, []))

    def add(self, level, what, thing):
        if (level, what) not in self.found:
            self.found[level, what] = collections.Counter()
            self.sections[-1][1].append((level, what))
        self.found[level, what][str(thing)] += 1

    def error(self, what, thing):
        self.add("ERROR", what, thing)

    def warn(self, what, thing):
        self.add("WARNING", what, thing)

    def finish(self, mod, summary):
        """Writes test_report.txt and the short version in the log. Returns the exit code: 1 if there are errors."""
        lines = [f"Test of {mod.name}", summary, "", "ERROR breaks the game or a part of the mod, WARNING is a blemish.", ""]
        for title, found in self.sections:
            lines.append(f"== {title}: {'nothing wrong' if not found else ''}")
            for level, what in found:
                things = self.found[level, what]
                lines.append(f"{level} {what} ({len(things)})")
                lines += [f"\t{thing}" + (f" ({count} times)" if count > 1 else "") for thing, count in things.items()]
        (mod / "test_report.txt").write_text("\n".join(lines) + "\n", "utf-8")
        errors = [k for k in self.found if k[0] == "ERROR"]
        log(f"\t{summary}")
        for level, what in sorted(self.found, key=lambda k: k[0]):
            things = list(self.found[level, what])
            log(f"\t{what}: {', '.join(things[:4])}{f' and {len(things) - 4} more' if len(things) > 4 else ''}", level)
        log(f"The test found {len(errors) or 'no'} kinds of errors and {len(self.found) - len(errors) or 'no'} kinds of blemishes. "
            "Details are in test_report.txt in the mod.", "WARNING" if errors else "INFO")
        return 1 if errors else 0
