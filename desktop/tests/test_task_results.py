import queue
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from ubundroid import App

class TaskResultsTests(unittest.TestCase):
    def test_structured_wifi_results_reach_callbacks_and_poll_continues(self):
        for result in [('ready',('192.0.2.119:42599','List of devices attached')), [{'address':'192.0.2.119:41931'}], {'guid':'adb-phone'}, []]:
            with self.subTest(result=result):
                events=queue.Queue();callback=Mock();events.put((True,result,callback))
                app=SimpleNamespace(events=events,busy=True,progress=Mock(),cancel_button=Mock(),info_button=Mock(),status=Mock(),log=Mock(),update_connection_ui=Mock(),after=Mock(),poll=Mock(),report_callback_exception=Mock())
                App.poll(app)
                callback.assert_called_once_with(result)
                self.assertIs(callback.call_args.args[0],result)
                app.log.insert.assert_called_once_with('end','Completato.\n\n')
                app.after.assert_called_once_with(100,app.poll)
                app.report_callback_exception.assert_not_called()
                self.assertFalse(app.busy)

    def test_text_output_is_preserved(self):
        events=queue.Queue();events.put((True,'connected to 192.0.2.119:42599',None))
        app=SimpleNamespace(events=events,busy=True,progress=Mock(),cancel_button=Mock(),info_button=Mock(),status=Mock(),log=Mock(),update_connection_ui=Mock(),after=Mock(),poll=Mock())
        App.poll(app)
        app.log.insert.assert_called_once_with('end','connected to 192.0.2.119:42599\n\n')
