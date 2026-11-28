import os
import queue
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import ubundroid
from ubundroid import App, Cancelled

class RunCancellableTests(unittest.TestCase):
    def python(self, code):
        return [sys.executable, '-c', code]

    def test_returns_output_and_reports_ticks(self):
        ticks = []
        with patch('ubundroid.shutil.which', return_value=sys.executable):
            output = ubundroid.run_cancellable(self.python('import time;time.sleep(0.5);print("fatto")'), threading.Event(), on_tick=lambda: ticks.append(1), interval=0.1)
        self.assertEqual(output, 'fatto')
        self.assertTrue(ticks)

    def test_cancel_stops_process_quickly(self):
        cancel = threading.Event()
        threading.Timer(0.3, cancel.set).start()
        started = time.monotonic()
        with patch('ubundroid.shutil.which', return_value=sys.executable), self.assertRaises(Cancelled):
            ubundroid.run_cancellable(self.python('import time;time.sleep(30)'), cancel, interval=0.1)
        self.assertLess(time.monotonic() - started, 5)

    def test_failure_and_timeout_are_reported(self):
        with patch('ubundroid.shutil.which', return_value=sys.executable):
            with self.assertRaisesRegex(RuntimeError, 'errore adb'):
                ubundroid.run_cancellable(self.python('import sys;print("errore adb");sys.exit(3)'), threading.Event(), interval=0.1)
            with self.assertRaisesRegex(RuntimeError, 'non ha risposto'):
                ubundroid.run_cancellable(self.python('import time;time.sleep(30)'), threading.Event(), timeout=0.3, interval=0.1)

    def test_missing_program(self):
        with patch('ubundroid.shutil.which', return_value=None), self.assertRaisesRegex(RuntimeError, 'non installato'):
            ubundroid.run_cancellable(['adb', 'devices'], threading.Event())

class HelpersTests(unittest.TestCase):
    def test_format_and_progress_text(self):
        self.assertEqual(ubundroid.format_bytes(512), '512 B')
        self.assertEqual(ubundroid.format_bytes(1536 * 1024), '1,5 MB')
        text = ubundroid.progress_text('Download', 2, 5, 'film.mp4', 50 * 1024 * 1024, 100 * 1024 * 1024)
        self.assertIn('Download 2/5: film.mp4', text)
        self.assertIn('(50%)', text)
        self.assertNotIn('%', ubundroid.progress_text('Invio', 1, 1, 'a.txt', 10))

    def test_local_size_and_remove(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = os.path.join(directory, 'cartella')
            os.mkdir(folder)
            for name, size in (('a', 10), ('b', 5)):
                with open(os.path.join(folder, name), 'wb') as stream:
                    stream.write(b'x' * size)
            self.assertEqual(ubundroid.local_size(folder), 15)
            self.assertEqual(ubundroid.local_size(os.path.join(folder, 'a')), 10)
            self.assertEqual(ubundroid.local_size(os.path.join(directory, 'assente')), 0)
            ubundroid.remove_local(folder)
            self.assertFalse(os.path.exists(folder))

    def test_remote_file_size(self):
        with patch('ubundroid.run', return_value='1234') as runner:
            self.assertEqual(ubundroid.remote_file_size('S', '/sdcard/a.bin'), 1234)
        self.assertIn('test -f', runner.call_args.args[0][-1])
        with patch('ubundroid.run', return_value=''):
            self.assertIsNone(ubundroid.remote_file_size('S', '/sdcard/cartella'))
        with patch('ubundroid.run', side_effect=RuntimeError('x')):
            self.assertIsNone(ubundroid.remote_file_size('S', '/sdcard/a'))

    def test_batch_cancel_reports_completed_items(self):
        calls = []
        def operation(path):
            calls.append(path)
            if path == 'b':
                raise Cancelled('stop')
        with self.assertRaisesRegex(Cancelled, 'annullato: 1 elementi completati su 3'):
            ubundroid.batch_operation(['a', 'b', 'c'], operation, 'Download')
        self.assertEqual(calls, ['a', 'b'])

class AppTransferTests(unittest.TestCase):
    def app(self):
        return SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(), cancel_button=Mock(), info_button=Mock(),
                               events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock(), show_info=Mock(), cancel_event=threading.Event())

    def test_progress_event_updates_status_only_while_busy(self):
        app = self.app()
        app.events.put(('progress', 'Download 1/1: a — 1 MB'))
        App.poll(app)
        app.status.set.assert_called_with('Download 1/1: a — 1 MB')
        self.assertTrue(app.busy)
        app.busy = False
        app.status.reset_mock()
        app.events.put(('progress', 'in ritardo'))
        App.poll(app)
        app.status.set.assert_not_called()

    def test_cancelled_task_is_reported_without_error_dialog(self):
        app = self.app()
        failed = Mock()
        app.events.put((False, 'Download annullato: 0 elementi completati su 1.', None, failed, 'cancelled'))
        with patch('ubundroid.messagebox.showerror') as error:
            App.poll(app)
        error.assert_not_called()
        failed.assert_called_once()
        app.status.set.assert_called_with('Download annullato: 0 elementi completati su 1.')
        app.cancel_button.pack_forget.assert_called_once()
        self.assertFalse(app.busy)

    def test_cancel_button_sets_event(self):
        app = self.app()
        App.cancel_task(app)
        self.assertTrue(app.cancel_event.is_set())
        app.cancel_button.configure.assert_called_with(state='disabled')

    def test_task_shows_cancel_only_when_cancellable(self):
        for cancellable in (True, False):
            app = self.app()
            app.busy = False
            with patch('ubundroid.threading.Thread'):
                App.task(app, 'Prova', lambda: 'x', cancellable=cancellable)
            self.assertEqual(app.cancel_button.pack.called, cancellable)
            self.assertFalse(app.cancel_event.is_set())

if __name__ == '__main__':
    unittest.main()
