import http.client
import http.server
import io
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import zipfile
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

from mcdm import VERSION, updater

TOP = "ssahisn7-windows-indirme-yoneticisi-abc1234/"


def release_json(tag="v9.9.9", body="Notlar"):
    return {"tag_name": tag, "body": body, "zipball_url": "https://api.example/zipball/" + tag}


def _zip_body():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("a.bin", b"x" * 100_000)
    return data.getvalue()


BODY = _zip_body()


class _Resp:
    def __init__(self, body, headers=None):
        self.body, self.headers = io.BytesIO(body), headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return self.body.read(n)


def opener_json(data, seen=None):
    def op(req, timeout=0):
        if seen is not None:
            seen.append(req)
        return _Resp(json.dumps(data).encode())
    return op


def http_error(code):
    def op(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
    return op


def make_zip(path, version, extra=None, requirements="PySide6>=6.7\n"):
    files = {"windows/main.py": "print('new')\n", "windows/mcdm/__init__.py": f'VERSION = "{version}"\n',
             "windows/requirements.txt": requirements, "windows/run.bat": "@echo new\n",
             "Extension/manifest.json": json.dumps({"version": version}), "README.md": "yeni\n"}
    files.update(extra or {})
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(TOP + name)
            info.external_attr = (0o755 if name.endswith(".sh") else 0o644) << 16
            z.writestr(info, data)
    return path


def make_root(base, requirements="PySide6>=6.7\n"):
    root = Path(base, "win-download-manager")
    (root / "windows" / "mcdm").mkdir(parents=True)
    (root / "windows" / "main.py").write_text("print('old')\n")
    (root / "windows" / "mcdm" / "__init__.py").write_text(f'VERSION = "{VERSION}"\n')
    (root / "windows" / "requirements.txt").write_text(requirements)
    (root / "windows" / "run.bat").write_text("@echo old\n")
    (root / ".git").mkdir()
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (root / "linux-yedek-20261030").mkdir()   # the user's own folder inside the install: never touched
    return root


REL = updater.Release(version="9.9.9", tag="v9.9.9", notes="", url="https://api.example/zipball/v9.9.9")


class CheckTests(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(updater.parse_version("v1.7.13"), (1, 7, 13))
        self.assertGreater(updater.parse_version("1.7.10"), updater.parse_version("1.7.9"))
        self.assertIsNone(updater.parse_version("main"))

    def test_newer_release_is_found_with_the_token(self):
        seen = []
        rel = updater.check(" tok ", opener_json(release_json("v1.7.99", "- yeni"), seen), current="1.7.13",
                            exe_build=False)
        self.assertEqual((rel.version, rel.tag, rel.notes), ("1.7.99", "v1.7.99", "- yeni"))
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer tok")
        self.assertTrue(seen[0].full_url.endswith("/repos/ssahisn7/windows-indirme-yoneticisi/releases/latest"))

    def test_same_or_older_is_no_update(self):
        for tag in ("v1.7.13", "v1.7.2", "nightly"):
            self.assertIsNone(updater.check("t", opener_json(release_json(tag)), current="1.7.13", exe_build=False))

    def test_errors_are_told_in_turkish(self):
        with self.assertRaisesRegex(updater.UpdateError, "geçersiz"):
            updater.check("t", http_error(401))
        with self.assertRaisesRegex(updater.UpdateError, "okunamıyor"):
            updater.check("t", http_error(404))
        with self.assertRaisesRegex(updater.UpdateError, "istek sınırı"):
            updater.check("", http_error(403))

    def test_public_repo_needs_no_token(self):
        seen = []
        rel = updater.check("", opener_json(release_json("v1.7.99"), seen), current="1.7.13", exe_build=False)
        self.assertEqual(rel.version, "1.7.99")
        self.assertIsNone(seen[0].get_header("Authorization"))

    def test_an_expired_token_falls_back_to_no_token(self):
        seen, ok = [], opener_json(release_json("v1.7.99"))

        def opener(req, timeout=None):
            seen.append(req.get_header("Authorization"))
            if seen[-1]:
                raise urllib.error.HTTPError(req.full_url, 401, "x", {}, None)
            return ok(req, timeout=timeout)
        self.assertEqual(updater.check("old", opener, current="1.7.13", exe_build=False).version, "1.7.99")
        self.assertEqual(seen, ["Bearer old", None])

    def test_cut_download_is_tried_again(self):
        class Broken(_Resp):
            def read(self, n=-1):
                raise http.client.IncompleteRead(b"")
        answers = [Broken(b""), _Resp(BODY[:-50], {"Content-Length": str(len(BODY))}), _Resp(BODY[:-50]), _Resp(BODY)]
        with tempfile.TemporaryDirectory() as tmp:
            path = updater.download(REL, "", opener=lambda req, timeout=0: answers.pop(0), dest=tmp, sleep=lambda s: None)
            self.assertEqual(path.read_bytes(), BODY)

    def test_always_cut_download_leaves_no_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(updater.UpdateError, "eksik indi"):
                updater.download(REL, "", opener=lambda req, timeout=0: _Resp(BODY[:-50]), dest=tmp, sleep=lambda s: None)
            self.assertFalse(any(Path(tmp).glob("*.zip")))

    def test_default_download_keeps_the_connection_open(self):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get("Connection"))
                self.send_response(200)
                self.send_header("Content-Length", str(len(BODY)))
                self.end_headers()
                self.wfile.write(BODY)

            def log_message(self, *a):
                pass
        with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as tmp:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            rel = updater.Release("9.9.9", "v9.9.9", "", f"http://127.0.0.1:{server.server_port}/z")
            self.assertEqual(updater.download(rel, "", dest=tmp).read_bytes(), BODY)
            server.shutdown()
        self.assertEqual(seen, ["keep-alive"])

    def test_download_writes_part_then_zip(self):
        seen = []
        with tempfile.TemporaryDirectory() as tmp:
            def op(req, timeout=0):
                seen.append(req)
                return _Resp(BODY, {"Content-Length": str(len(BODY))})
            got = []
            path = updater.download(REL, "tok", lambda d, t: got.append((d, t)), op, dest=tmp)
            self.assertEqual(path.read_bytes(), BODY)
            self.assertEqual(got[-1], (len(BODY), len(BODY)))
            self.assertFalse(any(Path(tmp).glob("*.part")))
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer tok")
        self.assertEqual(seen[0].get_header("Accept"), "application/vnd.github+json")   # source zip: 415 otherwise
        asset = updater.Release("9.9.9", "v9.9.9", "", "https://api.example/repos/x/releases/assets/7")
        with tempfile.TemporaryDirectory() as tmp:
            updater.download(asset, "tok", opener=op, dest=tmp)
        self.assertEqual(seen[-1].get_header("Accept"), "application/octet-stream")


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_swap_keeps_git_and_own_folders_and_backs_up_the_old_version(self):
        root = make_root(self.base)
        zip_path = make_zip(self.base / "u.zip", "9.9.9")
        run = mock.Mock()
        backup = updater.apply(zip_path, REL, root=root, python="py", run=run)
        self.assertEqual((root / "windows" / "main.py").read_text(), "print('new')\n")
        self.assertEqual(updater.staged_version(root), "9.9.9")
        self.assertEqual((root / ".git" / "HEAD").read_text(), "ref: refs/heads/main\n")
        self.assertTrue((root / "linux-yedek-20261030").is_dir())
        self.assertEqual((backup / "windows" / "main.py").read_text(), "print('old')\n")
        self.assertEqual(backup.name, f"win-download-manager-yedek-{VERSION}")
        run.assert_not_called()   # same requirements: no pip
        self.assertFalse(any(self.base.glob(".win-download-manager-update-*")))
        self.assertFalse(zip_path.exists())

    def test_changed_requirements_are_installed_first_and_a_pip_failure_changes_nothing(self):
        root = make_root(self.base)
        zip_path = make_zip(self.base / "u.zip", "9.9.9", requirements="PySide6>=6.7\nnewlib\n")
        run = mock.Mock(return_value=N(returncode=1, stdout="", stderr="ERROR: No matching distribution for newlib"))
        with self.assertRaisesRegex(updater.UpdateError, "newlib"):
            updater.apply(zip_path, REL, root=root, python="py", run=run)
        self.assertEqual(run.call_args[0][0][:4], ["py", "-m", "pip", "install"])
        self.assertEqual((root / "windows" / "main.py").read_text(), "print('old')\n")
        run.return_value = N(returncode=0, stdout="", stderr="")
        updater.apply(zip_path, REL, root=root, python="py", run=run)
        self.assertEqual((root / "windows" / "main.py").read_text(), "print('new')\n")

    def test_wrong_version_or_escaping_path_is_refused(self):
        root = make_root(self.base)
        for zip_path, msg in ((make_zip(self.base / "a.zip", "1.0.0"), "sürümü değil"),
                              (make_zip(self.base / "b.zip", "9.9.9", {"../../evil.txt": "x"}), "dışına")):
            with self.assertRaisesRegex(updater.UpdateError, msg):
                updater.apply(zip_path, REL, root=root, python="py", run=mock.Mock())
            self.assertEqual((root / "windows" / "main.py").read_text(), "print('old')\n")
        self.assertFalse(any(self.base.rglob("evil.txt")))

    def test_a_failed_swap_puts_the_old_files_back(self):
        root = make_root(self.base)
        zip_path = make_zip(self.base / "u.zip", "9.9.9")
        real = updater._move
        calls = []

        def flaky(src, dst):
            calls.append(src)
            if Path(dst) == root / "Extension":   # windows/ is in place already, the new Extension fails
                raise OSError("disk dolu")
            return real(src, dst)
        with mock.patch.object(updater, "_move", flaky):
            with self.assertRaisesRegex(updater.UpdateError, "geri kondu"):
                updater.apply(zip_path, REL, root=root, python="py", run=mock.Mock())
        self.assertEqual((root / "windows" / "main.py").read_text(), "print('old')\n")
        self.assertEqual((root / "windows" / "run.bat").read_text(), "@echo old\n")
        self.assertGreater(len(calls), 4)
        self.assertFalse((root / "Extension").exists() and not (root / "Extension" / "manifest.json").exists())

    def test_run_bat_keeps_its_python_and_a_file_in_use_loses_nothing(self):
        root = make_root(self.base)
        python = root / "windows" / ".venv" / "Scripts" / "pythonw.exe"
        tool = root / "windows" / "tools" / "yt-dlp.exe"
        for f in (python, tool):
            f.parent.mkdir(parents=True)
            f.write_text("x")
        files = lambda: {str(p.relative_to(root)): p.read_text() for p in root.rglob("*") if p.is_file()}
        before = files()
        real = updater.os.rename

        def in_use(src, dst):   # Windows: a folder holding the running python cannot be renamed; here also main.py
            if Path(src).name in ("windows", "main.py"):
                raise PermissionError(13, "kullanımda")
            return real(src, dst)
        with mock.patch.object(updater.os, "rename", in_use):
            with self.assertRaisesRegex(updater.UpdateError, "geri kondu"):
                updater.apply(make_zip(self.base / "u.zip", "9.9.9"), REL, root=root, python="py", run=mock.Mock())
        self.assertEqual(files(), before)
        updater.apply(make_zip(self.base / "u.zip", "9.9.9"), REL, root=root, python="py", run=mock.Mock())
        self.assertEqual(updater.staged_version(root), "9.9.9")
        self.assertTrue(python.exists() and tool.exists())

    def test_only_the_latest_backup_is_kept(self):
        old = self.base / "win-download-manager-yedek-1.0.0"
        (old / "windows").mkdir(parents=True)
        mine = self.base / "win-download-manager-yedek-elle"   # the user's own copy (no app/): kept
        mine.mkdir()
        root = make_root(self.base)
        updater.apply(make_zip(self.base / "u.zip", "9.9.9"), REL, root=root, python="py", run=mock.Mock())
        self.assertFalse(old.exists())
        self.assertTrue(mine.exists())


class ExeBuildTests(unittest.TestCase):
    def test_the_exe_build_takes_the_zip_asset_and_waits_while_actions_builds_it(self):
        data = release_json("v1.7.99")
        self.assertIsNone(updater.release_from(data, exe_build=True))   # release out, asset not yet
        data["assets"] = [{"name": "kaynak.zip", "url": "a/1"},
                          {"name": "WIN Download Manager 1.7.99 Windows.zip", "url": "https://api.example/assets/7"}]
        rel = updater.release_from(data, exe_build=True)
        self.assertEqual(rel.url, "https://api.example/assets/7")
        data["assets"] = [{"name": "WIN.Download.Manager.1.7.99.Windows.zip", "url": "https://api.example/assets/8"}]
        self.assertEqual(updater.release_from(data, exe_build=True).url, "https://api.example/assets/8")   # as GitHub names it
        data["assets"] = [{"name": "WIN.Download.Manager.1.7.9.Windows.zip", "url": "x"}]
        self.assertIsNone(updater.release_from(data, exe_build=True))   # another version's zip
        self.assertEqual(updater.release_from(data, exe_build=False).url, data["zipball_url"])

    def test_exe_update_unpacks_and_writes_the_swap_script(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(updater, "work_dir", lambda: Path(tmp, "update")):
            Path(tmp, "update").mkdir()
            install = Path(tmp, "Şahin %TEMP%", "WIN Download Manager")
            install.mkdir(parents=True)
            z = Path(tmp, "a.zip")
            with zipfile.ZipFile(z, "w") as f:   # Compress-Archive of PowerShell 5 writes backslashes
                f.writestr("WIN Download Manager\\WIN Download Manager.exe", "exe")
                f.writestr("WIN Download Manager\\_internal\\x.dll", "dll")
            script = updater.apply(z, REL, install=install, pid=4242, background=True)
            staging = Path(tmp, "update", "yeni-9.9.9")
            self.assertTrue((staging / "WIN Download Manager.exe").is_file())
            self.assertTrue((staging / "_internal" / "x.dll").is_file())
            text = script.read_bytes().decode("ascii")   # no path in it: cmd's code page cannot break one
            self.assertNotIn(tmp, text)
            self.assertNotIn("\r\r", text)
            popen = mock.Mock()
            with mock.patch.object(updater, "frozen", lambda: True):
                updater.relaunch(script, popen=popen)
            env = popen.call_args.kwargs["env"]
            self.assertEqual((env["MCDM_NEW"], env["MCDM_INSTALL"], env["MCDM_BACKUP"]),
                             (str(staging), str(install), str(Path(tmp, "update", "yedek"))))
            self.assertEqual(env["PATH"], os.environ["PATH"])
            self.assertEqual(popen.call_args.kwargs["cwd"], str(script.parent))
            self.assertIn('tasklist /FI "PID eq 4242"', text)
            self.assertIn('robocopy "%MCDM_NEW%" "%MCDM_INSTALL%" /E', text)
            self.assertIn("/XD", text)   # the backup leaves tools\ out
            self.assertNotIn("/PURGE", text)
            self.assertIn('start "" "%MCDM_INSTALL%\\WIN Download Manager.exe" --background', text)
            bad = Path(tmp, "b.zip")
            with zipfile.ZipFile(bad, "w") as f:
                f.writestr("x/readme.txt", "no exe")
            with self.assertRaisesRegex(updater.UpdateError, "exe"):
                updater.apply(bad, REL, install=install, pid=1)


    @unittest.skipUnless(os.name == "nt", "runs the real .cmd")
    def test_the_swap_script_works_in_any_folder(self):
        import subprocess
        import time
        program = Path(os.environ["SystemRoot"], "System32", "hostname.exe").read_bytes()   # starts and ends by itself
        for folder in ("Salih Sahin", "Şahin ğıİ", "a %TEMP% & (b)"):
            with self.subTest(folder), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                base = Path(tmp, folder)
                work, install = base / "update", base / "WIN Download Manager"
                work.mkdir(parents=True)
                (install / "tools").mkdir(parents=True)
                (install / updater.EXE).write_bytes(b"old")
                (install / "tools" / "x.exe").write_bytes(b"tool")
                z = base / "a.zip"
                with zipfile.ZipFile(z, "w") as f:
                    f.writestr("WIN Download Manager/" + updater.EXE, program)
                    f.writestr("WIN Download Manager/_internal/yeni.dll", "dll")
                ended = subprocess.Popen(["cmd.exe", "/c", "exit"])
                ended.wait()
                with mock.patch.object(updater, "work_dir", lambda: work), \
                        mock.patch.object(updater, "frozen", lambda: True):
                    script = updater.apply(z, REL, install=install, pid=ended.pid)
                    updater.relaunch(script)
                end = time.time() + 30
                while script.exists() and time.time() < end:   # the script deletes itself last
                    time.sleep(0.2)
                left = sorted(str(p.relative_to(base)) for p in base.rglob("*"))
                self.assertFalse(script.exists(), left)
                self.assertEqual((install / updater.EXE).read_bytes(), program)
                self.assertTrue((install / "_internal" / "yeni.dll").exists())
                self.assertEqual((install / "tools" / "x.exe").read_bytes(), b"tool")
                self.assertEqual((work / "yedek" / updater.EXE).read_bytes(), b"old")
                self.assertFalse((work / "yeni-9.9.9").exists(), left)


class RestartTests(unittest.TestCase):
    def test_resume_list_is_read_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            updater.save_resume(["a", "b"], tmp)
            self.assertEqual(updater.take_resume(tmp), ["a", "b"])
            self.assertEqual(updater.take_resume(tmp), [])

    def test_relaunch_command_and_waiting_for_the_old_process(self):
        cmd = updater.relaunch_command(None, 42, background=True, root=Path("/x"), exe_build=False)
        self.assertEqual(cmd[1:], [str(Path("/x/windows/main.py")), "--after-update", "42", "--background"])
        self.assertEqual(updater.relaunch_command(Path("C:/d/guncelle.cmd"), 42, exe_build=True),
                         ["cmd.exe", "/d", "/c", ".\\guncelle.cmd"])
        states = iter([True, True, False])
        slept = []
        updater.wait_for_previous(["main.py", "--after-update", "42"], sleep=slept.append, alive=lambda p: next(states))
        self.assertEqual(len(slept), 2)
        updater.wait_for_previous(["main.py"], alive=lambda p: self.fail("no flag, no wait"))
        slept.clear()
        updater.wait_for_previous(["m", "--after-update", "1"], timeout=1, sleep=slept.append, alive=lambda p: True)
        self.assertLessEqual(len(slept), 6)   # gives up: never blocks the start for long


class SettingsTokenTests(unittest.TestCase):
    def test_the_archive_token_of_1_7_12_becomes_the_github_token(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp}):
            from mcdm import paths, settings
            Path(paths.data_dir(), "settings.json").write_text(json.dumps({"turkanimeToken": "github_pat_x"}))
            s = settings.Settings()
            self.assertEqual(s.githubToken, "github_pat_x")
            with self.assertRaises(AttributeError):
                s.turkanimeToken


if __name__ == "__main__":
    unittest.main()
