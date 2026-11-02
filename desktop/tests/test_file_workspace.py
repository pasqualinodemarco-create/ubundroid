import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch
from ubundroid import App, navigation_target, read_window_settings, workspace_sashes

class Variable:
    def __init__(self,*args,value=None,**kwargs):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value
    def trace_add(self,*args):pass

class WorkspaceTests(unittest.TestCase):
    def app(self):
        return SimpleNamespace(busy=False,serial=lambda:'TESTDEVICE001',fonts={'bold':'font','heading':'font'},file_browser=None,file_workspace=Mock(),file_placeholder=Mock(),notebook=Mock(),file_tab=Mock(),window_settings={},task=Mock(),after=Mock(),after_cancel=Mock(),maximize_window=Mock(),guarded=lambda f:f())

    def widgets(self,stack):
        constructors={}
        for name in ('Frame','Label','Button','Panedwindow','Treeview','Scrollbar','Scale','Combobox','Entry','Checkbutton'):
            factory=MagicMock()
            factory.return_value.winfo_exists.return_value=True
            factory.return_value.get_children.return_value=()
            constructors[name]=stack.enter_context(patch('ubundroid.ttk.'+name,factory))
        top=stack.enter_context(patch('ubundroid.tk.Toplevel'))
        stack.enter_context(patch('ubundroid.tk.Canvas'))
        stack.enter_context(patch('ubundroid.tk.StringVar',Variable))
        stack.enter_context(patch('ubundroid.tk.DoubleVar',Variable))
        stack.enter_context(patch('ubundroid.tk.BooleanVar',Variable))
        return constructors,top

    def test_manager_is_embedded_and_has_no_modal_grab(self):
        app=self.app()
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            App.browse_phone(app)
        top.assert_not_called()
        self.assertIsNotNone(app.file_browser)
        app.file_browser.grab_set.assert_not_called()
        self.assertEqual(app.file_browser_serial,'TESTDEVICE001')
        labels=[call.kwargs.get('text') for call in widgets['Button'].call_args_list]
        self.assertIn('Download',labels)
        self.assertIn('Nascondi anteprima',labels)
        self.assertIn('Ingrandisci finestra',labels)
        self.assertNotIn('Annulla',labels)
        self.assertNotIn('Scegli elemento',labels)
        self.assertEqual(app.task.call_args.args[0],'Lettura cartella del telefono')

    def test_filter_redraw_uses_cache_and_only_inserts_matching_files(self):
        app=self.app()
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            run=stack.enter_context(patch('ubundroid.run',return_value='d\x00Camera\x001700000000\x00f\x00photo.JPG\x001700000000\x00f\x00song.mp3\x001700000000\x00'))
            App.browse_phone(app)
            fetch,filled=app.task.call_args.args[1:3]
            filled(fetch())
            category=widgets['Combobox'].call_args_list[0].kwargs['textvariable']
            category.set('Musica')
            tree=widgets['Treeview'].return_value
            tree.insert.reset_mock()
            callback=widgets['Combobox'].return_value.bind.call_args_list[0].args[1]
            callback()
            app.after.call_args.args[1]()
            names=[call.kwargs['text'].strip() for call in tree.insert.call_args_list]
            self.assertEqual(names,['▸ Camera','song.mp3'])
            run.assert_called_once()
            buttons=widgets['Button'].call_args_list
            self.assertIn('Azzera filtri',[call.kwargs.get('text') for call in buttons])

    def test_filter_fields_share_one_row_with_calendar_and_order(self):
        app=self.app()
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            App.browse_phone(app)
        row=widgets['Combobox'].call_args_list[0].args[0]
        for widget in ('Combobox','Entry','Checkbutton'):
            for call in widgets[widget].call_args_list:
                self.assertIs(call.args[0],row)
        labels=[call.kwargs.get('text') for call in widgets['Button'].call_args_list]
        self.assertEqual(labels.count('Calendario'),2)
        self.assertEqual(widgets['Combobox'].call_args_list[1].kwargs['values'],['Più recente','Meno recente','Nome A–Z','Nome Z–A'])

    def test_bad_saved_layout_cannot_hide_file_list_at_startup(self):
        app=self.app()
        app.window_settings={'preview_visible':True,'sashes':[0,0],'file_list_ratio':-999}
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            widgets['Panedwindow'].return_value.winfo_width.return_value=1100
            App.browse_phone(app)
            callback=next(call.args[1] for call in app.after.call_args_list if call.args[0]==100)
            callback()
        panes=widgets['Panedwindow'].return_value
        # Initial view has all three panes, with safe sash positions.
        self.assertEqual(panes.add.call_count,3)
        panes.sashpos.assert_any_call(0,176)

    def test_layout_bounds_protect_navigation_list_and_preview(self):
        for width in (700,820,1100,1900):
            for ratio in (-99,0,0.65,1,99,float('nan'),'broken'):
                with self.subTest(width=width,ratio=ratio):
                    left,split=workspace_sashes(width,True,ratio)
                    self.assertGreaterEqual(left,150)
                    self.assertGreaterEqual(split-left,min(360,(width-left)*0.6)-1)
                    self.assertGreaterEqual(width-split,min(240,(width-left)*0.4)-1)
        self.assertEqual(workspace_sashes(1,True),[])

    def test_action_bar_never_packs_before_an_unmanaged_frame(self):
        app=self.app()
        def make_frame(*args,**kwargs):
            frame=MagicMock()
            frame._packed=False
            frame.winfo_exists.return_value=True
            def pack(**options):
                before=options.get('before')
                if before is not None and not before._packed:
                    raise RuntimeError("window isn't packed")
                frame._packed=True
            frame.pack.side_effect=pack
            return frame
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            widgets['Frame'].side_effect=make_frame
            App.browse_phone(app)
        app.task.assert_called_once()
        self.assertEqual(app.task.call_args.args[0],'Lettura cartella del telefono')

    def test_destination_picker_remains_separate(self):
        app=self.app()
        with ExitStack() as stack:
            widgets,top=self.widgets(stack)
            App.browse_phone(app,on_pick=Mock(),picker_folders_only=True)
        top.assert_called_once_with(app)
        top.return_value.grab_set.assert_called_once()
        self.assertIsNone(app.file_browser)
        labels=[call.kwargs.get('text') for call in widgets['Button'].call_args_list]
        self.assertIn('Usa questa cartella',labels)
        self.assertIn('Annulla',labels)

    def test_open_tab_does_not_recreate_existing_browser(self):
        app=self.app();app.file_browser=Mock()
        with patch('ubundroid.tk.Toplevel') as top:App.browse_phone(app)
        top.assert_not_called();app.task.assert_not_called()
        app.notebook.select.assert_called_once_with(app.file_tab)

    def test_back_then_forward_returns_to_same_directory(self):
        back=['/sdcard'];forward=[]
        target=navigation_target('/sdcard/DCIM','back',back,forward)
        self.assertEqual(target,'/sdcard')
        self.assertEqual(navigation_target(target,'forward',back,forward),'/sdcard/DCIM')
        self.assertEqual(back,['/sdcard']);self.assertEqual(forward,[])

    def test_empty_history_does_not_change_location(self):
        self.assertIsNone(navigation_target('/sdcard','back',[],[]))

    def test_invalid_settings_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'window.json'
            self.assertEqual(read_window_settings(path),{})
            path.write_text('{broken');self.assertEqual(read_window_settings(path),{})
            path.write_text('[]');self.assertEqual(read_window_settings(path),{})
            path.write_text('{"width":1100,"height":820}')
            self.assertEqual(read_window_settings(path),{'width':1100,'height':820})

    def test_disconnection_removes_old_browser(self):
        from test_connections import ConnectionTests
        app=ConnectionTests().app()
        old=Mock();app.file_browser=old;app.file_browser_serial='TESTDEVICE001';app.file_placeholder=Mock()
        with patch('ubundroid.shutil.which',return_value='/usr/bin/scrcpy'):App.update_connection_ui(app)
        old.destroy.assert_called_once()
        self.assertIsNone(app.file_browser)
        app.file_placeholder.pack.assert_called_once()
