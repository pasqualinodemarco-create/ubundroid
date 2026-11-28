import threading
import queue
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from ubundroid import App

class FeedbackTests(unittest.TestCase):
    def test_wait_and_completion_feedback(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=False, status=Mock(), progress=Mock(),cancel_button=Mock(), cancel_event=threading.Event(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock())
        callback = Mock()
        with patch('ubundroid.threading.Thread') as thread:
            thread.return_value.start.side_effect = lambda: thread.call_args.kwargs['target']()
            App.task(app, 'Lettura informazioni', lambda: 'Modello: Moto G84', callback)
        self.assertTrue(app.busy)
        app.status.set.assert_called_with('Lettura informazioni… Attendi.')
        app.progress.start.assert_called_once()
        app.info_button.configure.assert_called_with(state='disabled')
        App.poll(app)
        self.assertFalse(app.busy)
        app.progress.stop.assert_called_once()
        app.info_button.configure.assert_called_with(state='normal')
        callback.assert_called_once_with('Modello: Moto G84')

    def test_error_releases_busy_state(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock(), show_info=Mock())
        app.events.put((False, 'Timeout ADB', None))
        with patch('ubundroid.messagebox.showerror') as error:
            App.poll(app)
        self.assertFalse(app.busy)
        app.progress.stop.assert_called_once()
        app.show_info.assert_not_called()  # un errore non cancella le informazioni del telefono
        error.assert_called_once()

    def test_quiet_error_uses_status_line_without_dialog(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock(), show_info=Mock())
        failed = Mock()
        app.events.put((False, 'Anteprima\nnon disponibile', None, failed, True))
        with patch('ubundroid.messagebox.showerror') as error:
            App.poll(app)
        error.assert_not_called()
        failed.assert_called_once_with('Anteprima\nnon disponibile')
        app.status.set.assert_called_with('Operazione non riuscita: Anteprima non disponibile')
        self.assertFalse(app.busy)

    def test_browser_error_callback(self):
        failed = Mock()
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock(), show_info=Mock())
        app.events.put((False, 'Timeout', None, failed))
        with patch('ubundroid.messagebox.showerror'):
            App.poll(app)
        failed.assert_called_once_with('Timeout')
        self.assertFalse(app.busy)

    def test_render_exception_does_not_stop_event_polling(self):
        app = SimpleNamespace(update_connection_ui=Mock(), busy=True, status=Mock(), progress=Mock(),cancel_button=Mock(), info_button=Mock(), events=queue.Queue(), log=Mock(), after=Mock(), poll=Mock(), report_callback_exception=Mock())
        callback = Mock(side_effect=RuntimeError('ImageTk error'))
        app.events.put((True, 'Anteprima pronta', callback))
        App.poll(app)
        app.report_callback_exception.assert_called_once()
        app.after.assert_called_once_with(100, app.poll)
