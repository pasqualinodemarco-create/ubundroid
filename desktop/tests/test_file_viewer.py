import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image
import ubundroid
import test_image_popup

class FileViewerTests(unittest.TestCase):
    def environment(self, stack, paths, *, delete=None, opener=None, task=None, changed=None):
        popup,canvas,photo=test_image_popup.ImagePopupTests().widgets(stack)
        def immediate(*args,target=None,**kwargs):return SimpleNamespace(start=target)
        stack.enter_context(patch('ubundroid.threading.Thread',side_effect=immediate))
        viewer=ubundroid.show_image_popup(Mock(),None,Path(paths[0]).name, paths=paths,current_path=paths[0],
                 loader=lambda path: None,deleter=delete,opener=opener,task_runner=task,on_deleted=changed).viewer
        return viewer,canvas

    def test_all_types_and_generic_file_card_no_eager_download(self):
        paths=ubundroid.file_gallery_paths([('d','folder'),('f','video.mp4'),('f','raw.heic'),('f','document.pdf'),('f','unknown.xyz')],'/sdcard')
        self.assertEqual(len(paths),4)
        with patch('ubundroid.read_phone_image') as read:
            self.assertIsNone(ubundroid.read_phone_file_preview('PHONE',paths[0]))
            read.assert_not_called()
        with ExitStack() as stack:
            viewer,canvas=self.environment(stack,paths,opener=Mock())
            viewer.draw()
            self.assertIn('video.mp4',canvas.create_text.call_args.kwargs['text'])
            self.assertEqual(viewer.counter.get(),'1 / 4')
            self.assertIn('Video',viewer.details.get())
            viewer.navigate(1);viewer.poll_results();viewer.draw()
            self.assertEqual(viewer.caption.get(),'raw.heic')
            viewer.open_button.configure.assert_called_with(state='normal')
            viewer.scale.configure.assert_called_with(state='disabled')

    def test_cancel_delete_never_calls_deleter(self):
        with ExitStack() as stack:
            deleter=Mock();changed=Mock()
            confirm=stack.enter_context(patch('ubundroid.messagebox.askyesno',return_value=False))
            viewer,_=self.environment(stack,['/sdcard/file.pdf'],delete=deleter,changed=changed)
            viewer.delete_current()
            deleter.assert_not_called();changed.assert_not_called()
            self.assertEqual(viewer.gallery.current,'/sdcard/file.pdf')
            self.assertEqual(confirm.call_args.kwargs['default'],'no')

    def test_delete_last_file_clears_view_and_updates_list(self):
        with ExitStack() as stack:
            stack.enter_context(patch('ubundroid.messagebox.askyesno',return_value=True))
            deleter=Mock();changed=Mock()
            viewer,canvas=self.environment(stack,['/sdcard/file.pdf'],delete=deleter,changed=changed)
            viewer.delete_current()
            self.assertTrue(viewer.gallery.loading)
            viewer.delete_current() # blocked while the first operation completes
            deleter.assert_called_once_with('/sdcard/file.pdf')
            viewer.poll_results();viewer.draw()
            changed.assert_called_once_with('/sdcard/file.pdf')
            self.assertEqual(viewer.counter.get(),'0 / 0')
            self.assertEqual(viewer.gallery.current,'')
            viewer.delete_button.configure.assert_called_with(state='disabled')
            self.assertIn('Nessun file',canvas.create_text.call_args.kwargs['text'])

    def test_delete_moves_to_next_then_previous_at_end(self):
        with ExitStack() as stack:
            stack.enter_context(patch('ubundroid.messagebox.askyesno',return_value=True))
            paths=['/sdcard/a.pdf','/sdcard/b.mp3','/sdcard/c.txt']
            viewer,_=self.environment(stack,paths,delete=Mock())
            viewer.delete_current();viewer.poll_results()
            self.assertEqual(viewer.gallery.current,paths[1])
            viewer.navigate(1);viewer.poll_results()
            viewer.delete_current();viewer.poll_results()
            self.assertEqual(viewer.gallery.current,paths[1])
            self.assertEqual(viewer.counter.get(),'1 / 1')

    def test_delete_error_keeps_current_file_and_retry_possible(self):
        with ExitStack() as stack:
            stack.enter_context(patch('ubundroid.messagebox.askyesno',return_value=True))
            changed=Mock()
            viewer,_=self.environment(stack,['/sdcard/a.pdf'],delete=Mock(side_effect=RuntimeError('Permission denied')),changed=changed)
            viewer.delete_current();viewer.poll_results()
            self.assertEqual(viewer.gallery.current,'/sdcard/a.pdf')
            self.assertIn('Permission denied',viewer.message.get())
            self.assertFalse(viewer.gallery.loading)
            changed.assert_not_called()
            viewer.delete_button.configure.assert_called_with(state='normal')

    def test_pending_delete_after_closing_still_updates_file_list(self):
        with ExitStack() as stack:
            stack.enter_context(patch('ubundroid.messagebox.askyesno',return_value=True))
            task=Mock();changed=Mock()
            viewer,_=self.environment(stack,['/sdcard/a.pdf'],delete=Mock(),task=task,changed=changed)
            viewer.delete_current()
            complete=task.call_args.args[2]
            viewer.close()
            complete('/sdcard/a.pdf')
            changed.assert_called_once_with('/sdcard/a.pdf')
            self.assertTrue(viewer.operations.empty())

    def test_busy_app_blocks_operations_without_confirmation(self):
        with ExitStack() as stack:
            confirm=stack.enter_context(patch('ubundroid.messagebox.askyesno'))
            opener=Mock();deleter=Mock()
            viewer,_=self.environment(stack,['/sdcard/a.pdf'],delete=deleter,opener=opener)
            viewer.can_operate=lambda:False
            viewer.open_external();viewer.delete_current()
            opener.assert_not_called();deleter.assert_not_called();confirm.assert_not_called()
            self.assertIn('Attendi',viewer.message.get())

    def test_open_uses_selected_file_and_keeps_gallery(self):
        with ExitStack() as stack:
            opener=Mock(return_value='/tmp/copy/a.pdf')
            viewer,_=self.environment(stack,['/sdcard/a.pdf'],opener=opener)
            viewer.open_external();viewer.poll_results()
            opener.assert_called_once_with('/sdcard/a.pdf')
            self.assertIn('Copia aperta sul PC',viewer.message.get())
            self.assertEqual(viewer.gallery.current,'/sdcard/a.pdf')

    def test_delete_command_does_not_recurse_and_quotes_paths(self):
        path="/sdcard/foto d'estate;$(echo test).jpg"
        with patch('ubundroid.run') as run:
            self.assertEqual(ubundroid.delete_phone_file('PHONE',path),path)
            command=run.call_args.args[0]
            self.assertEqual(command[:4],['adb','-s','PHONE','shell'])
            self.assertIn('rm '+shlex.quote(path),command[4])
            self.assertNotIn('rm -r',command[4])
        for path in ('/sdcard','/etc/passwd','/sdcard/../../etc/file'):
            with patch('ubundroid.run') as run:
                with self.assertRaises(ValueError):ubundroid.delete_phone_file('PHONE',path)
                run.assert_not_called()

    def test_open_preserves_name_uses_private_copy_and_no_shell(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{'XDG_CACHE_HOME':directory}))
            stack.enter_context(patch('ubundroid.shutil.which',return_value='/usr/bin/xdg-open'))
            stack.enter_context(patch('ubundroid.shutil.disk_usage',return_value=SimpleNamespace(free=10**9)))
            def run(args,**kwargs):
                if args[3]=='shell':return '4'
                Path(args[5]).write_bytes(b'data');return 'copied'
            stack.enter_context(patch('ubundroid.run',side_effect=run))
            process=stack.enter_context(patch('ubundroid.subprocess.Popen'))
            process.return_value.wait.return_value=0
            local=ubundroid.open_phone_file('PHONE',"/sdcard/test ; $x.pdf")
            self.assertEqual(Path(local).name,'test ; $x.pdf')
            self.assertEqual(Path(local).read_bytes(),b'data')
            self.assertEqual(Path(local).stat().st_mode & 0o777,0o600)
            self.assertEqual(process.call_args.args[0],['xdg-open',local])
            self.assertNotIn('shell',process.call_args.kwargs)

    def test_open_rejects_insufficient_disk_before_transfer(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,{'XDG_CACHE_HOME':directory}), \
                patch('ubundroid.shutil.which',return_value='xdg-open'), \
                patch('ubundroid.run',return_value='1000000000') as run, \
                patch('ubundroid.shutil.disk_usage',return_value=SimpleNamespace(free=100)):
            with self.assertRaisesRegex(RuntimeError,'Spazio insufficiente'):
                ubundroid.open_phone_file('PHONE','/sdcard/video.mp4')
            self.assertEqual(run.call_count,1)

    def test_viewer_deletion_updates_only_same_directory(self):
        from test_preview_flow import PreviewFlowTests
        dialog=Mock();dialog.winfo_exists.return_value=True
        render=Mock()
        state={'raw':[('f','a.pdf'),('f','b.mp3')],'mtimes':{'a.pdf':1,'b.mp3':2}}
        env={'dialog':dialog,'posixpath':ubundroid.posixpath,'current':Mock(get=Mock(return_value='/sdcard/Download')),
             'state':state,'render_entries':render}
        deleted=PreviewFlowTests().function('viewer_deleted',env)
        deleted('/sdcard/Elsewhere/a.pdf');render.assert_not_called()
        deleted('/sdcard/Download/a.pdf')
        self.assertEqual(state['raw'],[('f','b.mp3')]);self.assertNotIn('a.pdf',state['mtimes'])
        render.assert_called_once()

if __name__=='__main__':unittest.main()
