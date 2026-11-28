import queue
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from ubundroid import App

class ExternalTests(unittest.TestCase):
    def test_open_window_does_not_hold_app_busy(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=False, status=Mock(), events=queue.Queue(), guarded=lambda f: f())
        App.launch(app, [sys.executable, '-c', 'import time; time.sleep(0.3)'])
        self.assertFalse(app.busy)
        self.assertTrue(app.events.empty())
        event = app.events.get(timeout=3)
        self.assertEqual(event[:2], ('external', True))

    def test_external_exit_does_not_finish_adb_task(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock())
        app.events.put(('external', True, 'Blueman chiuso'))
        App.poll(app)
        self.assertTrue(app.busy)
        app.progress.stop.assert_not_called()
        app.info_button.configure.assert_not_called()
        app.status.set.assert_not_called()
        app.after.assert_called_once_with(100, app.poll)

    def test_external_failure_visible_without_releasing_adb(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock())
        app.events.put(('external', False, 'Errore Blueman'))
        with patch('ubundroid.messagebox.showerror') as error:
            App.poll(app)
        error.assert_called_once_with('Programma esterno', 'Errore Blueman')
        self.assertTrue(app.busy)

    def test_missing_program_reported_before_launch(self):
        app = SimpleNamespace(guarded=lambda f: f())
        with patch('ubundroid.shutil.which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'non installato'):
                App.launch(app, ['missing-tool'])
