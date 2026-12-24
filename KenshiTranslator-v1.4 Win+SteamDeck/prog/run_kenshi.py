import subprocess
from pathlib import Path
import sys
import json
import os
import platform
import tkinter as tk

# === безопасная загрузка языка ===
LANG_FILE = "lang.json"
SETTINGS_FILE = "settings.json"

if os.path.exists(SETTINGS_FILE):
    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
        settings = json.load(f)
    lang_name = settings.get("language", "English")
else:
    lang_name = "English"

if os.path.exists(LANG_FILE):
    with open(LANG_FILE, "r", encoding="utf-8") as f:
        lang_data = json.load(f)
else:
    lang_data = {"English": {"messages": {}, "buttons": {}}}

LANG = lang_data.get(lang_name, lang_data.get("English", {}))

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"


# === Всплывающее сообщение ===
def show_message(message, border_color="#FF0000"):
    root = tk.Tk()
    root.overrideredirect(True)
    win_w, win_h = 500, 90
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    pos_x = (screen_w // 2) - (win_w // 2)
    pos_y = (screen_h // 2) - (win_h // 2)
    root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")

    canvas = tk.Canvas(root, width=win_w, height=win_h, highlightthickness=0, bg="#222222")
    canvas.pack(fill="both", expand=True)

    border_width = 6
    canvas.create_line(0, 0, win_w, 0, fill=border_color, width=border_width)
    canvas.create_line(0, win_h, win_w, win_h, fill=border_color, width=border_width)
    canvas.create_text(win_w // 2, win_h // 2, text=message,
                       fill="white", font=("Arial", 20, "bold"))
    root.after(3000, root.destroy)
    root.mainloop()


def get_base_dir():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).absolute().parent  # рядом с KenshiTranslator.exe / -linux
    else:
        return Path(__file__).resolve().parent


GAME_EXES = ("kenshi_x64.exe", "kenshi_GOG_x64.exe")
_launch_in_progress = False


def write_launch_log(message):
    """Diagnostics must never prevent starting the game."""
    try:
        from datetime import datetime
        with (get_base_dir() / "kenshi_launch.log").open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat(timespec='seconds')}] {message}\n")
    except (OSError, ValueError):
        pass


def find_game_root(prog_dir):
    # Local mods and Steam Workshop: search ancestors without hardcoding depth.
    candidates = []
    for parent in (prog_dir, *prog_dir.parents):
        if parent.name.casefold() == "mods":
            candidates.append(parent.parent)
        elif parent.name == "233860" and parent.parent.name.casefold() == "content":
            if parent.parent.parent.name.casefold() == "workshop":
                candidates.append(parent.parent.parent.parent / "common" / "Kenshi")
        elif parent.name.casefold() == "kenshi":
            candidates.append(parent)
    for root in candidates:
        if any((root / name).is_file() for name in GAME_EXES):
            return root
    return None


def re_kenshi_enabled(game_root):
    # The installer puts Plugin=RE_Kenshi in the Ogre plugin config.
    # Do not choose an old compatibility EXE if RE_Kenshi was disabled.
    try:
        config = (game_root / "Plugins_x64.cfg").read_text(encoding="utf-8-sig", errors="replace")
        for line in config.splitlines():
            line = line.strip()
            if line.startswith(("#", ";")):
                continue
            key, sep, value = line.partition("=")
            if sep and key.strip().casefold() == "plugin" and value.strip().casefold() == "re_kenshi":
                return True
    except OSError:
        pass
    return False


def choose_game_exe(game_root):
    # Match the Steam/GOG executable family. For the 1.0.68 compatibility
    # executable use exactly the same working directory as the RE_Kenshi shortcut.
    for name in GAME_EXES:
        normal = game_root / name
        if not normal.is_file():
            continue
        compatible = game_root / "RE_Kenshi" / name
        if re_kenshi_enabled(game_root) and compatible.is_file():
            return compatible
        return normal
    return None


def launch_windows_game(exe, game_root):
    # PyInstaller modifies the DLL lookup path in the parent and child.
    # Restore the normal Windows search path for Kenshi only.
    env = os.environ.copy()
    bundled = getattr(sys, "_MEIPASS", None) if getattr(sys, "frozen", False) else None
    if bundled:
        import ctypes
        set_dll_dir = ctypes.windll.kernel32.SetDllDirectoryW
        set_dll_dir.argtypes = [ctypes.c_wchar_p]
        set_dll_dir.restype = ctypes.c_int
        # Runtime hooks can also add bundled directories to PATH.
        bundle_path = os.path.normcase(os.path.abspath(bundled))
        if "PATH" in env:
            clean = []
            for entry in env["PATH"].split(os.pathsep):
                entry_path = os.path.normcase(os.path.abspath(entry.strip('"')))
                if entry_path != bundle_path and not entry_path.startswith(bundle_path + os.sep):
                    clean.append(entry)
            env["PATH"] = os.pathsep.join(clean)
        for key in list(env):
            if key.startswith("_PYI_") or key == "PYINSTALLER_RESET_ENVIRONMENT":
                env.pop(key, None)
        if not set_dll_dir(None):
            raise OSError("Unable to reset PyInstaller DLL search directory")
        try:
            return subprocess.Popen([str(exe)], cwd=str(game_root), env=env)
        finally:
            set_dll_dir(str(bundled))
    return subprocess.Popen([str(exe)], cwd=str(game_root), env=env)


def launch_error(error):
    template = LANG.get("messages", {}).get("36") or "ERROR STARTING KENSHI: {error}"
    show_message(template.format(error=error), border_color="#FF0000")


def monitor_game(proc, root):
    """Tk operations run on the GUI thread; an immediate failure leaves GUI open."""
    global _launch_in_progress
    hidden = False

    def poll_game():
        nonlocal hidden
        global _launch_in_progress
        code = proc.poll()
        if code is None:
            if not hidden:
                root.withdraw()
                hidden = True
            root.after(1000, poll_game)
            return
        _launch_in_progress = False
        write_launch_log(f"Game process exited: {code} (0x{code & 0xFFFFFFFF:08X})")
        # A nonzero exit code can also occur during a user-requested game
        # shutdown (e.g. RE_Kenshi returns 0xC000041D). Never label process
        # termination as failure to start. Log the actual exit code instead.
        if hidden:
            root.destroy()
        # If a process quits before the first poll, leave the translator
        # accessible. It might be a launcher that was closed or spawned a game.

    root.after(2000, poll_game)


def main():
    global _launch_in_progress
    if IS_WINDOWS:
        if _launch_in_progress:
            return
        prog_dir = get_base_dir()
        game_root = find_game_root(prog_dir)
        exe = choose_game_exe(game_root) if game_root else None
        if not exe:
            write_launch_log(f"Kenshi executable not found; translator={prog_dir}")
            show_message(LANG.get("messages", {}).get("6") or "KENSHI NOT FOUND", border_color="#FF0000")
            return
        try:
            write_launch_log(f"Launch: {exe}; cwd={game_root}; RE_Kenshi={re_kenshi_enabled(game_root)}")
            proc = launch_windows_game(exe, game_root)
            write_launch_log(f"Started process PID={proc.pid}")
        except Exception as e:
            write_launch_log(f"Launch failed: {e!r}")
            launch_error(e)
            return
        import __main__
        root = getattr(__main__, "root", None)
        if root is not None:
            _launch_in_progress = True
            monitor_game(proc, root)

    elif IS_LINUX:
        # === Steam Deck / Linux ===
        try:
            # 1. Попробовать запустить через steam -applaunch
            result = subprocess.Popen(["steam", "-applaunch", "233860"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            show_message("Launching Kenshi via Steam...", border_color="#00FF00")
            return

        except Exception:
            try:
                # 2. Альтернатива — открыть URI протокол Steam
                subprocess.Popen(["xdg-open", "steam://rungameid/233860"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                show_message("Launching Kenshi (xdg-open)...", border_color="#00FF00")
                return
            except Exception as e:
                msg = LANG.get("messages", {}).get("36", "").format(error=e)
                show_message(msg, border_color="#FF0000")
                return


if __name__ == "__main__":
    main()
