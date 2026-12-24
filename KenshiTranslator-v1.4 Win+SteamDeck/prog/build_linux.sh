#!/usr/bin/env bash
# Run inside Linux/WSL with a SteamOS-compatible Python environment.
# The old binary is kept until the new build succeeds.
set -euo pipefail
cd -- "$(dirname -- "$0")"
python3 -c 'import tkinter, _tkinter; print("Tk version:", tkinter.TkVersion)'
python3 -m PyInstaller --version
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
python3 -m PyInstaller --onefile --noconsole --name KenshiTranslator \
  --hidden-import=tkinter --hidden-import=_tkinter --collect-submodules=tkinter \
  --add-data "$PWD/icons:icons" --add-data "$PWD/LICENSE.md:." \
  --add-data "$PWD/panel_cfg.py:." --add-data "$PWD/panel_translate.py:." \
  --add-data "$PWD/run_kenshi.py:." --add-data "$PWD/scan_mods.py:." \
  --add-data "$PWD/sort_mods.py:." --add-data "$PWD/clear_mods.py:." \
  --add-data "$PWD/panel_info.py:." --add-data "$PWD/lang.py:." \
  --distpath "$work/dist" --workpath "$work/build" --specpath "$work" \
  "$PWD/GUI_translator.py"
install -m 755 "$work/dist/KenshiTranslator" KenshiTranslator.bin.new
mv -f -- KenshiTranslator.bin.new KenshiTranslator.bin
sha256sum KenshiTranslator.bin > v1.4.0-linux.hash.txt
printf '\nLinux build complete; test in Steam Deck desktop mode before publishing.\n'
