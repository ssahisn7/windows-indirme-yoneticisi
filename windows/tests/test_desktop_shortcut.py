import sys
import unittest
from unittest.mock import patch

from mcdm import APP_NAME, nativehost


class DesktopShortcutTests(unittest.TestCase):
    def test_source_run_makes_no_shortcut(self):
        with patch.object(nativehost.paths, 'is_frozen', return_value=False), patch.object(nativehost.subprocess, 'run') as run:
            nativehost.create_desktop_shortcut()
        run.assert_not_called()

    @unittest.skipUnless(sys.platform == 'win32', 'Windows shortcut')
    def test_exe_passes_name_and_target(self):
        with patch.object(nativehost.paths, 'is_frozen', return_value=True), patch.object(nativehost.subprocess, 'run') as run:
            nativehost.create_desktop_shortcut()
        env = run.call_args.kwargs['env']
        self.assertEqual((env['MCDM_NAME'], env['MCDM_TARGET']), (APP_NAME, sys.executable))


if __name__ == '__main__':
    unittest.main()
