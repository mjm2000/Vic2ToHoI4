# Vic2ToHoI4

Converts Victoria 2 games to Hearts of Iron 4 mods.  

This converter is documented on the [Hearts of Iron 4 wiki](https://hoi4.paradoxwikis.com/Victoria_2_to_Hearts_of_Iron_IV_converter). For troubleshooting, bugreporting, or other help, please visit the official [release thread](https://forum.paradoxplaza.com/forum/index.php?threads/vic2-to-hoi4-converter-release-thread.948992) on the Paradox Interactive forums. To help with development, please visit the official [development thread](https://forum.paradoxplaza.com/forum/index.php?threads/the-vic2-to-hoi4-converter-project-development-thread.915440) on the Paradox forums.

The latest development release of the Windows version is available [here](https://github.com/ParadoxGameConverters/Vic2ToHoI4/releases/tag/windows_development_build).

## This fork

Branch `gfm-divided-colonies` converts games played with the Greater Flavor Mod (GFM), and games that EU4ToVic2 made for GFM from the EU4 mod Divided Colonies.

- `data/configurables/<mod name>_country_mappings.txt` holds tag rules for one Victoria 2 mod. They come before the general ones, and `hoi = ""` means "make a new tag". There is one for GFM.
- Flags come from the converted mod first, then from the mod the game was played with, then from the converter. The ruling ideology's flag is the one the government had in Victoria 2.
- GFM's and Divided Colonies' governments, the radicals, and all culture groups have rules. Cultures without names or an idea of their own borrow from their culture group.
- Nations get focus branches for what they did before (`data/configurables/historyFocuses.txt`, made by `scripts/gen_history_focuses.py`): Victoria 2 decisions through their country flags, and EU4 missions, reforms and events through the `eu4h_...` flags the fork of EU4ToVic2 sets. A nation gets at most seven.
- Select **GFM and the converted mod** in the converter when the game came from EU4. The converted mod is always loaded last, as in the game.
- `scripts/check_gfm_coverage.py GFM_DIR [CONVERTED_MOD_DIR]` lists what the rules don't cover; `scripts/check_output.py OUTPUT_MOD HOI4_DIR` checks a finished mod.
- The GFM province mapping is made by position: `scripts/fix_province_mappings.py` lays the two maps over each other by towns with the same name and then by the coastlines. `scripts/compare_maps.py` compares the owners in a save with a converted mod, pixel by pixel, and lists what is in the wrong place. `scripts/check_focus_trees.py OUTPUT_MOD` looks for overlapping, unknown and repeated focuses. Don't run the older `sync_gfm_province_mappings.py` over the new mapping.
- A province can be in more than one `link` of a mapping file; all of them count. (The original keeps only the first, which left holes in the map.)

Changes here were written with an AI's help. The upstream project does not accept those, so don't send them there as pull requests.

## Build checks

[![Codacy Badge](https://api.codacy.com/project/badge/Grade/cc9cfcdce73b47f69ba3223838ee263f)](https://www.codacy.com/gh/ParadoxGameConverters/Vic2ToHoI4?utm_source=github.com&amp;utm_medium=referral&amp;utm_content=ParadoxGameConverters/Vic2ToHoI4&amp;utm_campaign=Badge_Grade)
[![CodeFactor](https://www.codefactor.io/repository/github/paradoxgameconverters/vic2tohoi4/badge)](https://www.codefactor.io/repository/github/paradoxgameconverters/vic2tohoi4)
[![Coverage Status](https://coveralls.io/repos/github/ParadoxGameConverters/Vic2ToHoI4/badge.svg?branch=master)](https://coveralls.io/github/ParadoxGameConverters/Vic2ToHoI4?branch=master)
