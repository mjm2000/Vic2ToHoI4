#!/usr/bin/env bash
# Run Vic2ToHoI4, install the converted mod, enable it in the Paradox launcher, and start HoI4.
#
# Usage (from repo root):
#   ./scripts/convert_and_launch_hoi4.sh
#   ./scripts/convert_and_launch_hoi4.sh --config data/configuration.txt
#   ./scripts/convert_and_launch_hoi4.sh --no-launch
#
# Options:
#   --config PATH           configuration.txt (default: build dir copy)
#   --converter-dir PATH    directory containing Vic2ToHoI4 binary (default: build/Release-Linux/Vic2ToHoI4)
#   --sync-config           copy repo data/configuration.txt into the converter dir before running
#   --sync-configurables    refresh build Configurables from data/configurables
#   --no-convert            skip conversion (only copy + enable + launch)
#   --no-copy               skip copying mod into HoI4 mod folder
#   --no-launch             do not start Steam / HoI4
#   --keep-other-mods       add converted mod without replacing other enabled mods
#   --steam-app-id ID       default 394360 (Hearts of Iron IV)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONVERTER_DIR="${CONVERTER_DIR:-$ROOT/build/Release-Linux/Vic2ToHoI4}"
CONFIG="$CONVERTER_DIR/configuration.txt"
SYNC_CONFIG=0
SYNC_CONFIGURABLES=0
DO_CONVERT=1
DO_COPY=1
DO_LAUNCH=1
KEEP_OTHER_MODS=0
STEAM_APP_ID="${STEAM_APP_ID:-394360}"

while [[ $# -gt 0 ]]; do
	case "$1" in
		--config)
			CONFIG="$2"
			shift 2
			;;
		--converter-dir)
			CONVERTER_DIR="$2"
			shift 2
			;;
		--sync-config)
			SYNC_CONFIG=1
			shift
			;;
		--sync-configurables)
			SYNC_CONFIGURABLES=1
			shift
			;;
		--no-convert)
			DO_CONVERT=0
			shift
			;;
		--no-copy)
			DO_COPY=0
			shift
			;;
		--no-launch)
			DO_LAUNCH=0
			shift
			;;
		--keep-other-mods)
			KEEP_OTHER_MODS=1
			shift
			;;
		--steam-app-id)
			STEAM_APP_ID="$2"
			shift 2
			;;
		-h | --help)
			sed -n '2,20p' "$0"
			exit 0
			;;
		*)
			echo "Unknown option: $1" >&2
			exit 1
			;;
	esac
done

if [[ "$SYNC_CONFIG" -eq 1 ]]; then
	cp "$ROOT/data/configuration.txt" "$CONVERTER_DIR/configuration.txt"
	CONFIG="$CONVERTER_DIR/configuration.txt"
	echo "Synced configuration.txt -> $CONFIG"
fi

if [[ "$SYNC_CONFIGURABLES" -eq 1 ]]; then
	rsync -a --delete "$ROOT/data/configurables/" "$CONVERTER_DIR/Configurables/"
	echo "Synced Configurables -> $CONVERTER_DIR/Configurables"
fi

if [[ ! -f "$CONFIG" ]]; then
	echo "error: configuration not found: $CONFIG" >&2
	exit 1
fi

readarray -t CONFIG_VARS < <(
	python3 - "$CONFIG" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")

def grab(key: str) -> str:
    m = re.search(rf'^{re.escape(key)}\s*=\s*"([^"]*)"', text, re.M)
    return m.group(1) if m else ""

save = grab("SaveGame")
hoi4 = grab("HoI4directory")
mod_path = grab("targetGameModPath")
custom = grab("output_name")
print(save)
print(hoi4)
print(mod_path)
print(custom)
PY
)

SAVE_GAME="${CONFIG_VARS[0]}"
HOI4_INSTALL="${CONFIG_VARS[1]}"
HOI4_MOD_DIR="${CONFIG_VARS[2]}"
CUSTOM_OUTPUT="${CONFIG_VARS[3]}"

if [[ -z "$SAVE_GAME" || -z "$HOI4_MOD_DIR" ]]; then
	echo "error: configuration.txt must set SaveGame and targetGameModPath" >&2
	exit 1
fi

MOD_FOLDER_NAME="$(
	python3 - "$SAVE_GAME" "$CUSTOM_OUTPUT" <<'PY'
import sys
from pathlib import Path

save = sys.argv[1]
custom = sys.argv[2]
if custom:
    name = custom
else:
    name = Path(save).stem
print(name.replace("-", "_").replace(" ", "_"))
PY
)"

CONVERTER_BIN="$CONVERTER_DIR/Vic2ToHoI4"
OUTPUT_DIR="$CONVERTER_DIR/output"
MOD_SRC_DIR="$OUTPUT_DIR/$MOD_FOLDER_NAME"
MOD_SRC_FILE="$OUTPUT_DIR/${MOD_FOLDER_NAME}.mod"

if [[ "$DO_CONVERT" -eq 1 ]]; then
	if [[ ! -x "$CONVERTER_BIN" ]]; then
		echo "error: converter not found or not executable: $CONVERTER_BIN" >&2
		echo "  Build with: ./build-with-nix.sh" >&2
		exit 1
	fi
	if [[ ! -f "$SAVE_GAME" ]]; then
		echo "error: save game not found: $SAVE_GAME" >&2
		exit 1
	fi
	echo "Running Vic2ToHoI4 (output: $MOD_FOLDER_NAME) ..."
	(
		cd "$CONVERTER_DIR"
		./Vic2ToHoI4
	)
fi

if [[ ! -d "$MOD_SRC_DIR" || ! -f "$MOD_SRC_FILE" ]]; then
	echo "error: expected converter output missing:" >&2
	echo "  $MOD_SRC_DIR" >&2
	echo "  $MOD_SRC_FILE" >&2
	exit 1
fi

HOI4_DOCS="$(dirname "$HOI4_MOD_DIR")"
MOD_DEST_DIR="$HOI4_MOD_DIR/$MOD_FOLDER_NAME"
MOD_DEST_FILE="$HOI4_MOD_DIR/${MOD_FOLDER_NAME}.mod"

if [[ "$DO_COPY" -eq 1 ]]; then
	mkdir -p "$HOI4_MOD_DIR"
	rm -rf "$MOD_DEST_DIR"
	rm -f "$MOD_DEST_FILE"
	cp "$MOD_SRC_FILE" "$MOD_DEST_FILE"
	cp -a "$MOD_SRC_DIR" "$MOD_DEST_DIR"
	echo "Installed mod -> $MOD_DEST_DIR"
fi

ENABLE_ARGS=(--hoi4-docs "$HOI4_DOCS" --mod-dir "$MOD_DEST_DIR" --mod-folder-name "$MOD_FOLDER_NAME")
if [[ "$KEEP_OTHER_MODS" -eq 1 ]]; then
	ENABLE_ARGS+=(--keep-other-mods)
fi
python3 "$ROOT/scripts/enable_hoi4_converted_mod.py" "${ENABLE_ARGS[@]}"

if [[ "$DO_LAUNCH" -eq 1 ]]; then
	if command -v steam >/dev/null 2>&1; then
		echo "Launching Hearts of Iron IV (Steam app $STEAM_APP_ID) ..."
		exec steam -applaunch "$STEAM_APP_ID"
	else
		HOI4_BIN="$HOI4_INSTALL/hoi4"
		if [[ -x "$HOI4_BIN" ]]; then
			echo "Launching $HOI4_BIN (mod via dlc_load.json) ..."
			exec "$HOI4_BIN"
		fi
		echo "error: neither steam nor $HOI4_BIN found; use --no-launch or install Steam" >&2
		exit 1
	fi
fi

echo "Done. Mod: $MOD_FOLDER_NAME"
