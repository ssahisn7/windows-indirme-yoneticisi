"""One-time move from the old "MC Download Manager" name to APP_NAME: app data folder, default download
folder (with the paths stored in downloads.json) and the autostart registry value. Runs before Settings loads."""
import json
import os

from . import APP_NAME, paths
from .system import is_windows

if is_windows():
    import winreg

OLD_NAME = "MC Download Manager"


def _norm(p):
    return os.path.normcase(os.path.normpath(p)) if p else ""


def run():
    if not is_windows():   # the old name only ever existed on Windows
        return
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    old_data, new_data = os.path.join(base, OLD_NAME), os.path.join(base, APP_NAME)
    if os.path.isdir(old_data) and not os.path.exists(new_data):
        try:
            os.rename(old_data, new_data)
        except OSError:
            return

    settings_file = os.path.join(new_data, "settings.json")
    try:
        settings = json.load(open(settings_file, encoding="utf-8"))
    except Exception:
        settings = None
    old_dl = str(paths.downloads_dir() / OLD_NAME)
    new_dl = str(paths.downloads_dir() / APP_NAME)
    if settings and _norm(settings.get("downloadDirectory")) == _norm(old_dl):
        if os.path.isdir(old_dl) and not os.path.exists(new_dl):
            try:
                os.rename(old_dl, new_dl)
            except OSError:
                new_dl = None
        if new_dl:
            settings["downloadDirectory"] = new_dl
            with open(settings_file, "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=2, ensure_ascii=False)
            _rewrite_download_paths(os.path.join(new_data, "downloads.json"), old_dl, new_dl)

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                            winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, OLD_NAME)
    except OSError:
        pass


def _rewrite_download_paths(file, old, new):
    try:
        items = json.load(open(file, encoding="utf-8"))
    except Exception:
        return
    old_n = _norm(old)

    def fix(p):
        if p and _norm(p).startswith(old_n):
            return new + p[len(old):]
        return p
    for it in items:
        for key in ("directory", "finalPath"):
            it[key] = fix(it.get(key))
    with open(file, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
