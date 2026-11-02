import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from ubundroid import App

class ScreenDependencyTests(unittest.TestCase):
    def test_missing_scrcpy_opens_help_before_phone_validation(self):
        app = SimpleNamespace(screen_hint=Mock(), scrcpy_install_help=Mock(), serial=Mock(), launch=Mock(), guarded=lambda f: f())
        with patch('ubundroid.shutil.which', return_value=None):
            App.screen(app)
        app.scrcpy_install_help.assert_called_once()
        app.serial.assert_not_called()
        app.launch.assert_not_called()

    def test_installation_detected_on_next_click_without_restart(self):
        app = SimpleNamespace(screen_hint=Mock(), scrcpy_install_help=Mock(), serial=Mock(return_value='TESTDEVICE001'), launch=Mock(), guarded=lambda f: f())
        with patch('ubundroid.shutil.which', side_effect=[None, '/usr/bin/scrcpy']):
            App.screen(app)
            App.screen(app)
        app.scrcpy_install_help.assert_called_once()
        app.launch.assert_called_once_with(['scrcpy', '-s', 'TESTDEVICE001'])
        app.screen_hint.set.assert_called_with('')
