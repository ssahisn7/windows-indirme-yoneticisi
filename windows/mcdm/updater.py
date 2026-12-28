"""In-app update (user, 2026-11-17: "each time I carry the new version from one machine to the other").
A newer GitHub Release of this repo -> "Güncelleme var" in the main window -> on the user's OK the new
version is put in place and the app starts again. Releases only (a tag the user tried, never a half-done push).
No token is needed for a public repo; the optional Ayarlar GitHub token is for a private copy (Contents: Read-only).
- exe build (PyInstaller): the release's "WIN Download Manager <v> Windows.zip" asset, made by GitHub Actions
  (.github/workflows/release.yml). Running files are locked on Windows, so a small .cmd copies the new files over the
  install folder after this process has exited (old copy kept in update\\yedek until it worked), then starts it.
- from source (run.bat): the tag's source zip replaces windows/, Extension/, … like the Linux version."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from . import VERSION, paths
from .store import DEFAULT_USER_AGENT

REPO = "ssahisn7/windows-indirme-yoneticisi"
EXE = "WIN Download Manager.exe"
ROOT = Path(__file__).resolve().parents[2]   # source: windows/mcdm/updater.py -> the folder holding windows/
KEEP = (".venv", "tools")   # inside windows/, made on this PC: the running Python (run.bat) and the bundled tools
PARTS = ("windows", "Extension", "firefox", "tests", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md", ".gitignore", ".gitattributes", ".github")
RESUME_FILE = "resume-after-update.json"
DETACHED = 0x00000008 | 0x00000200            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
NO_WINDOW = 0x08000000 | 0x00000200           # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP


class UpdateError(Exception):
    """Shown to the user as it is (Turkish)."""


@dataclass
class Release:
    version: str        # "1.7.25"
    tag: str            # "v1.7.25"
    notes: str
    url: str            # what download() fetches: the exe build's zip asset, or the tag's source zip


def frozen():
    return bool(getattr(sys, "frozen", False))


def api():
    return os.environ.get("MCDM_UPDATE_API", "https://api.github.com").rstrip("/")   # tests: a local fake GitHub


def parse_version(text):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(text or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def _request(url, token, accept="application/vnd.github+json"):
    headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def _open(url, token, opener, timeout, accept="application/vnd.github+json"):
    token = str(token or "").strip()
    try:
        return opener(_request(url, token, accept), timeout=timeout)
    except urllib.error.HTTPError as e:
        if not token or e.code not in (401, 403, 404):
            raise
        try:
            return opener(_request(url, "", accept), timeout=timeout)
        except OSError:
            raise e from None


def check(token, opener=urllib.request.urlopen, current=VERSION, exe_build=None):
    """-> the latest Release when it is newer than current (and, for the exe, already built), else None."""
    try:
        with _open(f"{api()}/repos/{REPO}/releases/latest", token, opener, 20) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise UpdateError("GitHub token geçersiz ya da süresi dolmuş.") from e
        if e.code in (403, 429):
            raise UpdateError("GitHub istek sınırı doldu ya da erişim reddedildi; daha sonra yeniden denenecek.") from e
        if e.code == 404:
            raise UpdateError(f"Sürüm bilgisi okunamadı: {REPO} deposu okunamıyor "
                              "ya da henüz yayınlanmış sürüm yok.") from e
        raise UpdateError(f"GitHub yanıt vermedi (HTTP {e.code}).") from e
    except OSError as e:
        raise UpdateError(f"GitHub'a ulaşılamadı: {e}") from e
    found, have = parse_version(data.get("tag_name")), parse_version(current)
    if not found or not have or found <= have:
        return None
    return release_from(data, frozen() if exe_build is None else exe_build)


def release_from(data, exe_build=False):
    version = ".".join(map(str, parse_version(data["tag_name"])))
    url = data["zipball_url"]
    if exe_build:
        # GitHub stores "WIN Download Manager 1.7.25 Windows.zip" as "WIN.Download.Manager.1.7.25.Windows.zip"
        asset = next((a for a in data.get("assets") or []
                      if re.search(rf"[ .]{re.escape(version)}[ .]Windows\.zip$", a.get("name", ""))), None)
        if asset is None:
            return None   # the release is out but GitHub Actions is still building the exe: next check
        url = asset["url"]
    return Release(version=version, tag=data["tag_name"], notes=str(data.get("body") or "").strip(), url=url)


def work_dir():
    d = paths.data_dir() / "update"
    d.mkdir(parents=True, exist_ok=True)
    return d


class _KeepAlive:
    def putheader(self, header, *values):
        super().putheader(header, *(("keep-alive",) if header.lower() == "connection" else values))


class _KeepAliveHTTP(_KeepAlive, http.client.HTTPConnection):
    pass


class _KeepAliveHTTPS(_KeepAlive, http.client.HTTPSConnection):
    pass


class _KeepAliveHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_KeepAliveHTTP, req)


class _KeepAliveHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_KeepAliveHTTPS, req)


def _download_open(request, timeout):
    return urllib.request.build_opener(_KeepAliveHTTPHandler, _KeepAliveHTTPSHandler).open(request, timeout=timeout)


DOWNLOAD_TRIES = 4


def download(release, token, progress=lambda done, total: None, opener=_download_open, dest=None, sleep=time.sleep):
    """-> the downloaded zip (dest/<version>.zip); written as .part first."""
    dest = Path(dest or work_dir())
    part, final = dest / f"{release.version}.zip.part", dest / f"{release.version}.zip"
    # a release asset wants octet-stream; the tag's source zip answers 415 to it (seen 2026-11-17)
    accept = "application/octet-stream" if "/releases/assets/" in release.url else "application/vnd.github+json"
    for attempt in range(1, DOWNLOAD_TRIES + 1):
        try:
            with _open(release.url, token, opener, 60, accept) as r, open(part, "wb") as f:
                total, done = int(r.headers.get("Content-Length") or 0), 0
                while chunk := r.read(1 << 16):
                    f.write(chunk)
                    done += len(chunk)
                    progress(done, total)
            if (not total or done == total) and zipfile.is_zipfile(part):
                break
        except urllib.error.HTTPError as e:
            raise UpdateError(f"Güncelleme indirilemedi (HTTP {e.code}).") from e
        except http.client.HTTPException:
            pass
        except OSError as e:
            if attempt == DOWNLOAD_TRIES:
                raise UpdateError(f"Güncelleme indirilemedi: {e}") from e
        if attempt == DOWNLOAD_TRIES:
            raise UpdateError("Güncelleme eksik indi: bağlantı her denemede yarıda kesildi. "
                              "Başka bir internet bağlantısıyla yeniden deneyin.")
        sleep(attempt)
    part.replace(final)
    return final


def extract(zip_path, dest):
    """Unpacks under dest without the zip's top folder ('WIN Download Manager/' of the build, or
    'ssahisn7-windows-indirme-yoneticisi-<sha>/' of a source zip); a name leaving dest is refused."""
    dest = Path(dest)
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            name = m.filename.replace("\\", "/")   # Compress-Archive of Windows PowerShell 5 writes backslashes
            rel = name.split("/", 1)[1] if "/" in name else ""
            if not rel or name.endswith("/"):
                continue
            target = (dest / rel).resolve()
            if dest.resolve() not in target.parents:
                raise UpdateError("Güncelleme dosyasında klasör dışına çıkan bir yol var.")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def staged_version(folder):
    init = Path(folder) / "windows" / "mcdm" / "__init__.py"
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', init.read_text(encoding="utf-8"), re.M) if init.is_file() else None
    return m.group(1) if m else None


def install_dir():
    return Path(sys.executable).resolve().parent


def apply(zip_path, release, root=ROOT, python=None, run=subprocess.run, install=None, pid=None, background=False):
    """exe build: unpacks next to the data folder and writes the .cmd that swaps it in after exit -> its path.
    source: swaps the files right away like the Linux version -> the backup folder."""
    if install is not None or frozen():
        return _apply_exe(zip_path, release, Path(install or install_dir()), pid or os.getpid(), background)
    return _apply_source(zip_path, release, Path(root), python, run)


def _apply_exe(zip_path, release, install, pid, background):
    staging = work_dir() / f"yeni-{release.version}"
    extract(zip_path, staging)
    if not (staging / EXE).is_file():
        shutil.rmtree(staging, ignore_errors=True)
        raise UpdateError(f"İndirilen dosyada {EXE} yok; kurulmadı.")
    probe = install / ".mcdm-update-probe"
    try:
        probe.write_text("x")
        probe.unlink()
    except OSError as e:
        shutil.rmtree(staging, ignore_errors=True)
        raise UpdateError(f"Kurulum klasörüne yazılamıyor ({install}); uygulamayı yazılabilir bir klasöre "
                          "taşıyın ya da yönetici olarak çalıştırın.") from e
    script = work_dir() / "guncelle.cmd"
    script.write_bytes(swap_script(pid, background).encode("ascii"))
    _swap_env.clear()
    _swap_env.update(swap_env(staging, install, work_dir() / "yedek"))
    Path(zip_path).unlink(missing_ok=True)
    return script


_swap_env = {}   # for relaunch(): the folders the prepared .cmd works on


def swap_env(staging, install, backup):
    """The .cmd gets its folders as environment variables, never as text in the file: cmd reads a file in the console's
    code page (857 on a Turkish Windows), which broke C:\\Users\\Şahin, and a % in a path would be expanded."""
    return {"MCDM_NEW": str(staging), "MCDM_INSTALL": str(install), "MCDM_BACKUP": str(backup)}


def swap_script(pid, background=False):
    """Waits for the old process (2 min at most), keeps a copy of the install folder (without tools\\), copies the
    new files over it (/E, no /PURGE: tools\\ and the user's files stay), puts the copy back if that fails, starts
    the app. ping instead of timeout: a window-less cmd has no console input for timeout. Folders: swap_env()."""
    flag = " --background" if background else ""
    rc = "/R:10 /W:2 /NFL /NDL /NJH /NJS /NP"
    return "\r\n".join([
        "@echo off",
        "set N=0",
        ":wait",
        f'tasklist /FI "PID eq {int(pid)}" /NH 2>nul | find " {int(pid)} " >nul',
        "if errorlevel 1 goto copy",
        "set /a N+=1",
        "if %N% GEQ 120 goto copy",
        "ping -n 2 127.0.0.1 >nul",
        "goto wait",
        ":copy",
        f'robocopy "%MCDM_INSTALL%" "%MCDM_BACKUP%" /MIR /XD "%MCDM_INSTALL%\\tools" {rc} >nul',
        "if errorlevel 8 goto start",
        f'robocopy "%MCDM_NEW%" "%MCDM_INSTALL%" /E {rc} >nul',
        "if errorlevel 8 goto restore",
        "goto start",
        ":restore",
        f'robocopy "%MCDM_BACKUP%" "%MCDM_INSTALL%" /E {rc} >nul',
        ":start",
        'cd /d "%MCDM_INSTALL%"',   # the app must not run in the update folder
        f'start "" "%MCDM_INSTALL%\\{EXE}"{flag}',
        'rmdir /s /q "%MCDM_NEW%" 2>nul',
        '(goto) 2>nul & del "%~f0"',
        ""])


def _move(src, dst):
    """Whole or not at all: shutil.move copies and then deletes when a rename is refused (Windows: a file in use), which
    left half of the old version behind."""
    os.rename(src, dst)


def _swaps(name, root, staging, backup):
    """(from, to) moves that put one of PARTS in place; windows/ goes item by item, without KEEP."""
    if name == "windows":
        (backup / name).mkdir(exist_ok=True)
        (root / name).mkdir(exist_ok=True)
        pairs = [(p, backup / name / p.name) for p in sorted((root / name).iterdir()) if p.name not in KEEP]
        return pairs + [(p, root / name / p.name) for p in sorted((staging / name).iterdir()) if p.name not in KEEP]
    return [(a, b) for a, b in ((root / name, backup / name), (staging / name, root / name)) if a.exists()]


def _apply_source(zip_path, release, root, python, run):
    staging = root.parent / f".{root.name}-update-{release.version}"
    extract(zip_path, staging)
    if not (staging / "windows" / "main.py").is_file() or staged_version(staging) != release.version:
        shutil.rmtree(staging, ignore_errors=True)
        raise UpdateError(f"İndirilen dosya {release.tag} sürümü değil; kurulmadı.")
    new_req, old_req = staging / "windows" / "requirements.txt", root / "windows" / "requirements.txt"
    # by lines: a Windows checkout (autocrlf) has CRLF, GitHub's zip LF -> pip ran on every update
    if new_req.is_file() and (not old_req.is_file()
                              or new_req.read_bytes().splitlines() != old_req.read_bytes().splitlines()):
        r = run([str(python or sys.executable), "-m", "pip", "install", "--quiet", "-r", str(new_req)],
                capture_output=True, text=True, timeout=900)
        if r.returncode:
            shutil.rmtree(staging, ignore_errors=True)
            last = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
            raise UpdateError("Gerekli Python paketleri kurulamadı; güncelleme yapılmadı. " + last[0][:200])
    for old in root.parent.glob(f"{root.name}-yedek-*"):
        if old.is_dir() and (old / "windows").is_dir():   # our earlier backups only
            shutil.rmtree(old, ignore_errors=True)
    backup = root.parent / f"{root.name}-yedek-{VERSION}"
    backup.mkdir(exist_ok=True)
    moved = []
    try:
        for name in PARTS:
            for src, dst in _swaps(name, root, staging, backup):
                _move(src, dst)
                moved.append((src, dst))
    except OSError as e:
        stuck = []
        for src, dst in reversed(moved):
            try:
                os.rename(dst, src)
            except OSError:
                stuck.append(src.name)
        if stuck:   # keeps both folders: nothing is lost, the user can move them back
            raise UpdateError(f"Dosyalar değiştirilemedi ({e}); geri konamayanlar: {', '.join(stuck)}. "
                              f"Eski sürüm: {backup}") from e
        shutil.rmtree(staging, ignore_errors=True)
        raise UpdateError(f"Dosyalar değiştirilemedi, eski sürüm geri kondu: {e}") from e
    shutil.rmtree(staging, ignore_errors=True)
    Path(zip_path).unlink(missing_ok=True)
    return backup


def save_resume(ids, folder=None):
    """Downloads that were running: started again after the restart (store.shutdown leaves them paused)."""
    (Path(folder or paths.data_dir()) / RESUME_FILE).write_text(json.dumps(list(ids)), encoding="utf-8")


def take_resume(folder=None):
    f = Path(folder or paths.data_dir()) / RESUME_FILE
    try:
        ids = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    f.unlink(missing_ok=True)
    return [str(i) for i in ids] if isinstance(ids, list) else []


def relaunch_command(prepared=None, pid=None, background=False, root=ROOT, exe_build=None):
    if (frozen() if exe_build is None else exe_build):
        # The .cmd waits for us, swaps the files, starts the app. By name, from its own folder (relaunch's cwd):
        # cmd would take a & or % in a full path as its own.
        return ["cmd.exe", "/d", "/c", f".\\{Path(prepared).name}"]
    cmd = [str(Path(sys.executable)), str(Path(root) / "windows" / "main.py"), "--after-update", str(pid or os.getpid())]
    return cmd + (["--background"] if background else [])


def relaunch(prepared=None, background=False, root=ROOT, popen=subprocess.Popen):
    """Started before this process quits; the new version waits for it (the .cmd, or wait_for_previous)."""
    exe = frozen()
    popen(relaunch_command(prepared, os.getpid(), background, root), close_fds=True,
          env={**os.environ, **_swap_env} if exe else None, cwd=str(Path(prepared).parent) if exe else None,
          creationflags=(NO_WINDOW if exe else DETACHED) if os.name == "nt" else 0,
          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _alive(pid):
    if os.name == "nt":   # os.kill(pid, 0) would send CTRL_C_EVENT on Windows
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, pid)   # SYNCHRONIZE
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102   # WAIT_TIMEOUT: still running
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def wait_for_previous(argv, timeout=30.0, sleep=None, alive=None):
    """--after-update <pid> (source runs): the old version still holds the single-instance lock until it exits."""
    import time
    if "--after-update" not in argv:
        return
    try:
        pid = int(argv[argv.index("--after-update") + 1])
    except (IndexError, ValueError):
        return
    sleep, alive = sleep or time.sleep, alive or _alive
    waited = 0.0
    while alive(pid) and waited < timeout:
        sleep(0.2)
        waited += 0.2
