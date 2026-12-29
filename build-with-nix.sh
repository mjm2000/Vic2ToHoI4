#!/usr/bin/env bash
# Configure and build Vic2ToHoI4 + ConverterFrontend + tests using dependencies from shell.nix.
# Run from the repository root: ./build-with-nix.sh (use bash; avoid `sh` if /bin/sh is not bash)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -f external/common_items/CMakeLists.txt ]]; then
	echo "error: git submodules are not initialized." >&2
	echo "  git submodule update --init --recursive" >&2
	exit 1
fi

if [[ ! -f shell.nix ]]; then
	echo "error: shell.nix not found in ${ROOT}" >&2
	exit 1
fi

JOBS="$(nproc 2>/dev/null || echo 4)"

# PLATFORM must stay set for the real configure pass. CMake sometimes wipes the cache when
# compilers change and re-runs without preset cache vars, which leaves PLATFORM empty and skips
# ConverterFrontend. Forcing it on the command line avoids "unknown target 'ConverterFrontend'".
exec nix-shell "$ROOT/shell.nix" --run "set -euo pipefail; cmake --preset x64-release-linux -DPLATFORM=Linux; cmake --build --preset build-x64-release-linux --target Vic2ToHoI4 ConverterFrontend Vic2ToHoI4Tests -- -j${JOBS}"
