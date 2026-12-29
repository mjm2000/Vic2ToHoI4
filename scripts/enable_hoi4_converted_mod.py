#!/usr/bin/env python3
"""Register a converted Vic2ToHoI4 mod in the Paradox launcher DB and enable it."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
import uuid
from pathlib import Path


def normalize_output_name(save_game: Path | None, custom_output_name: str | None) -> str:
    if custom_output_name:
        name = custom_output_name
    elif save_game is not None:
        name = save_game.stem
    else:
        raise ValueError("Need SaveGame or output_name")
    return name.replace("-", "_").replace(" ", "_")


def launcher_db_path(hoi4_docs: Path) -> Path | None:
    candidates = ["launcher-v2.sqlite", "launcher-v2_openbeta.sqlite"]
    best: Path | None = None
    best_mtime = 0.0
    for name in candidates:
        path = hoi4_docs / name
        if path.is_file():
            mtime = path.stat().st_mtime
            if mtime >= best_mtime:
                best_mtime = mtime
                best = path
    return best


def update_dlc_load(hoi4_docs: Path, game_registry_id: str, exclusive: bool) -> None:
    path = hoi4_docs / "dlc_load.json"
    data: dict = {"enabled_mods": [], "disabled_dlcs": []}
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    enabled = list(data.get("enabled_mods") or [])
    if exclusive:
        enabled = [game_registry_id]
    elif game_registry_id not in enabled:
        enabled.append(game_registry_id)
    data["enabled_mods"] = enabled
    data.setdefault("disabled_dlcs", [])
    path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")


def enable_in_launcher(
    hoi4_docs: Path,
    mod_folder_name: str,
    mod_dir: Path,
    playset_prefix: str,
    exclusive_playset: bool,
) -> None:
    db_path = launcher_db_path(hoi4_docs)
    game_registry_id = f"mod/{mod_folder_name}.mod"
    update_dlc_load(hoi4_docs, game_registry_id, exclusive=exclusive_playset)

    if db_path is None:
        print("No launcher-v2.sqlite found; updated dlc_load.json only.")
        return

    playset_name = f"{playset_prefix}: {mod_folder_name}"
    now_ms = int(time.time_ns() // 1_000_000)

    with sqlite3.connect(db_path) as db:
        row = db.execute(
            "SELECT id FROM mods WHERE gameRegistryId = ?",
            (game_registry_id,),
        ).fetchone()
        if row is None:
            mod_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO mods(id, status, source, version, gameRegistryId, name, dirPath) "
                "VALUES(?, 'ready_to_play', 'local', 1, ?, ?, ?)",
                (mod_id, game_registry_id, mod_folder_name, str(mod_dir)),
            )
        else:
            mod_id = row[0]
            db.execute(
                "UPDATE mods SET dirPath = ?, status = 'ready_to_play' WHERE id = ?",
                (str(mod_dir), mod_id),
            )

        db.execute("UPDATE playsets SET isActive = 0")

        existing = db.execute(
            "SELECT id FROM playsets WHERE name = ?",
            (playset_name,),
        ).fetchone()
        if existing is None:
            playset_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO playsets(id, name, isActive, isRemoved, hasNotApprovedChanges, createdOn) "
                "VALUES(?, ?, 1, 0, 0, ?)",
                (playset_id, playset_name, now_ms),
            )
        else:
            playset_id = existing[0]
            db.execute(
                "UPDATE playsets SET isActive = 1, isRemoved = 0, updatedOn = ? WHERE id = ?",
                (now_ms, playset_id),
            )
            db.execute("DELETE FROM playsets_mods WHERE playsetId = ?", (playset_id,))

        db.execute(
            "INSERT INTO playsets_mods(playsetId, modId, enabled, position) VALUES(?, ?, 1, 0)",
            (playset_id, mod_id),
        )
        db.commit()

    print(f"Launcher playset active: {playset_name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hoi4-docs", type=Path, required=True)
    parser.add_argument("--mod-dir", type=Path, required=True, help="Installed mod folder")
    parser.add_argument("--mod-folder-name", required=True)
    parser.add_argument("--playset-prefix", default="Vic2ToHoI4")
    parser.add_argument(
        "--keep-other-mods",
        action="store_true",
        help="Append mod in dlc_load.json; playset still contains only the converted mod",
    )
    args = parser.parse_args()
    enable_in_launcher(
        args.hoi4_docs,
        args.mod_folder_name,
        args.mod_dir,
        args.playset_prefix,
        exclusive_playset=not args.keep_other_mods,
    )


if __name__ == "__main__":
    main()
