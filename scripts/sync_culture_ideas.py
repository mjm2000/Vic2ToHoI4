#!/usr/bin/env python3
"""Append culture_* idea stubs for cultures listed in Configurables/names.txt."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ROOT / "data/configurables/names.txt"
CULTURES_IDEAS = ROOT / "data/blank_mod/common/ideas/_cultures.txt"

STUB = """\t\tculture_{name} = {{
\t\t\tremoval_cost = -1
\t\t\tallowed = {{ always = no }} allowed_civil_war = {{ always = yes }}
\t\t\tpicture = culture_{name}
\t\t\tmodifier = {{ }}
\t\t}}"""


def culture_names_from_names_txt(text: str) -> list[str]:
    return re.findall(r"^([a-zA-Z0-9_]+)\s*=\s*\{", text, re.MULTILINE)


def existing_culture_ideas(text: str) -> set[str]:
    return set(re.findall(r"culture_([a-zA-Z0-9_]+)\s*=", text))


def main() -> None:
    names_text = NAMES.read_text(encoding="utf-8", errors="replace")
    ideas_text = CULTURES_IDEAS.read_text(encoding="utf-8", errors="replace")

    names = culture_names_from_names_txt(names_text)
    have = existing_culture_ideas(ideas_text)
    missing = sorted(set(names) - have)
    if not missing:
        print("All names.txt cultures already have idea stubs.")
        return

    insert = "\n".join(STUB.format(name=c) for c in missing) + "\n"
    marker = "\t}\n}"
    if marker not in ideas_text:
        raise SystemExit(f"Unexpected format in {CULTURES_IDEAS}")
    out = ideas_text.replace(marker, insert + marker, 1)
    CULTURES_IDEAS.write_text(out, encoding="utf-8", newline="\n")
    print(f"Added {len(missing)} culture idea stubs to {CULTURES_IDEAS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
