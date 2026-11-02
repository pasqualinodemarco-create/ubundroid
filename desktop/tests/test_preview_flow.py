import ast
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import ubundroid

class PreviewFlowTests(unittest.TestCase):
    def function(self, name, environment):
        module = ast.parse(Path(ubundroid.__file__).read_text())
        node = next(item for item in ast.walk(module) if isinstance(item, ast.FunctionDef) and item.name == name)
        compiled = compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(ubundroid.__file__), 'exec')
        exec(compiled, environment)
        return environment[name]
    def test_preview_request_reaches_render_callback(self):
        path = '/sdcard/DCIM/Camera/foto.jpg'
        loaded = Mock()
        app = SimpleNamespace(busy=False)
        def task(label, work, callback, on_error=None):
            callback(work())
        app.task = task
        tree = Mock(); tree.selection.return_value = ('1',)
        env = {'embedded': False, 'self': app, 'serial': 'TESTDEVICE001', 'dialog': Mock(), 'state': {'generation': 2, 'loaded': True},
               'selected_path': lambda: path, 'selected': lambda: ('f', 'foto.jpg'),
               'tree': tree, 'current': Mock(get=Mock(return_value='/sdcard/DCIM/Camera')), 'posixpath': ubundroid.posixpath, 'shlex': ubundroid.shlex,
               'PREVIEW_EXTENSIONS': ubundroid.PREVIEW_EXTENSIONS, 'os': ubundroid.os, 'tempfile': tempfile, 'run': Mock(side_effect=['1234', 'copied']),
               'load_preview': Mock(return_value=loaded), 'preview_state': {},
               'preview_note': Mock(), 'zoom_slider': Mock(), 'fit_button': Mock(),
               'popup_button': Mock(), 'canvas': Mock(), 'zoom': Mock(), 'draw_preview': Mock()}
        self.function('preview', env)()
        self.assertIs(env['preview_state']['image'], loaded)
        env['zoom_slider'].configure.assert_called_with(state='normal')
        env['fit_button'].configure.assert_called_with(state='normal')
        env['draw_preview'].assert_called_once()
        self.assertEqual(env['run'].call_count, 2)
    def test_busy_click_reports_wait(self):
        env = {'self': SimpleNamespace(busy=True), 'dialog': Mock(), 'state': {'loaded': True}, 'preview_note': Mock()}
        self.function('preview', env)()
        self.assertIn('attende', env['preview_note'].set.call_args.args[0])
