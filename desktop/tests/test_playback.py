from contextlib import ExitStack
from types import SimpleNamespace, ModuleType
from unittest.mock import Mock, patch
import tempfile
from pathlib import Path
import unittest
from PIL import Image
import ubundroid
import test_image_popup

class PlaybackTests(unittest.TestCase):
    def viewer(self, stack, paths=None, image=None, media_loader=None, task=None):
        popup,canvas,photo=test_image_popup.ImagePopupTests().widgets(stack)
        def immediate(*args,target=None,**kwargs):return SimpleNamespace(start=target)
        stack.enter_context(patch('ubundroid.threading.Thread',side_effect=immediate))
        paths=paths or ['/sdcard/video.mp4','/sdcard/photo.jpg']
        viewer=ubundroid.show_image_popup(Mock(),image,Path(paths[0]).name,paths=paths,current_path=paths[0],
                   loader=lambda path:Image.new('RGB',(100,100)) if path.endswith('.jpg') else None,
                   media_loader=media_loader,task_runner=task).viewer
        return viewer,canvas

    def player(self, stack):
        factory=stack.enter_context(patch('ubundroid.GStreamerPlayer'))
        player=factory.return_value
        player.paused=False
        player.status.return_value=(12,120,False,False)
        return factory,player

    def test_controls_are_all_descendants_of_bottom_footer(self):
        with ExitStack() as stack:
            viewer,canvas=self.viewer(stack)
            for button in (viewer.previous,viewer.next,viewer.play_button,viewer.open_button,viewer.delete_button,
                           viewer.full_button,viewer.fit_button,viewer.actual_button,viewer.minus,viewer.plus,viewer.stop_button):
                parent=button.master
                for _ in range(4):
                    if parent is viewer.controls:break
                    parent=parent.master
                self.assertIs(parent,viewer.controls)
            viewer.controls.pack.assert_called_once_with(side='bottom',fill='x')
            self.assertIsNot(viewer.content,viewer.controls)

    def test_video_download_then_embedded_play_pause_seek_volume_and_stop(self):
        with tempfile.TemporaryDirectory() as directory,ExitStack() as stack:
            local=Path(directory,'film.mp4');local.write_bytes(b'video')
            loader=Mock(return_value=str(local))
            viewer,canvas=self.viewer(stack,media_loader=loader)
            factory,player=self.player(stack)
            viewer.play_current();viewer.poll_results()
            loader.assert_called_once_with('/sdcard/video.mp4')
            player.play.assert_called_once_with(str(local))
            canvas.grid_remove.assert_called_once()
            viewer.media_surface.grid.assert_called_with(row=0,column=0,sticky='nsew')
            viewer.tick_playback()
            self.assertEqual(viewer.media_clock.get(),'00:12 / 02:00')
            viewer.play_current();player.toggle.assert_called_once()
            viewer.media_position.set(45);viewer.seek_media();player.seek.assert_called_once_with(45)
            viewer.media_volume.set(35);viewer.change_volume();player.volume.assert_called_with(.35)
            viewer.stop_media();player.close.assert_called_once()
            self.assertIsNone(viewer.player)
            canvas.grid.assert_called_with(row=0,column=0,sticky='nsew')
            viewer.play_current()
            self.assertEqual(loader.call_count,1) # replay reuses the complete private copy
            self.assertEqual(factory.call_count,2)

    def test_navigate_and_destroy_release_player(self):
        with ExitStack() as stack:
            viewer,_=self.viewer(stack)
            _,player=self.player(stack)
            viewer.begin_playback('/tmp/movie.mp4')
            viewer.navigate(1);viewer.poll_results()
            player.close.assert_called_once()
            self.assertIsNone(viewer.player)
            viewer.close()
            self.assertFalse(viewer.gallery.active)
            self.assertIsNone(viewer.slide_timer)
            self.assertIsNone(viewer.play_timer)

    def test_decoder_error_restores_canvas_and_keeps_external_open_possible(self):
        with ExitStack() as stack:
            viewer,canvas=self.viewer(stack)
            _,player=self.player(stack)
            player.play.side_effect=RuntimeError('codec assente')
            viewer.begin_playback('/tmp/video.mp4')
            self.assertIsNone(viewer.player)
            self.assertIn('codec assente',viewer.message.get())
            self.assertIn('Apri con Ubuntu',viewer.message.get())
            canvas.grid.assert_called_with(row=0,column=0,sticky='nsew')

    def test_closed_viewer_does_not_start_late_playback(self):
        with ExitStack() as stack:
            task=Mock()
            viewer,_=self.viewer(stack,media_loader=Mock(),task=task)
            factory,_=self.player(stack)
            viewer.play_current();complete=task.call_args.args[2]
            viewer.close();complete('/tmp/video.mp4')
            viewer.poll_results()
            factory.assert_not_called()

    def test_slideshow_skips_documents_and_video_loops_and_pauses_on_manual_navigation(self):
        paths=['/sdcard/a.jpg','/sdcard/doc.pdf','/sdcard/clip.mp4','/sdcard/b.jpg']
        with ExitStack() as stack:
            viewer,_=self.viewer(stack,paths,Image.new('RGB',(100,100)))
            viewer.play_current()
            self.assertTrue(viewer.slideshow)
            self.assertIn(5000,[call.args[0] for call in viewer.popup.after.call_args_list])
            viewer.advance_slide();viewer.poll_results()
            self.assertEqual(viewer.gallery.current,paths[3])
            self.assertTrue(viewer.slideshow)
            viewer.advance_slide();viewer.poll_results()
            self.assertEqual(viewer.gallery.current,paths[0])
            viewer.navigate(1);viewer.poll_results()
            self.assertFalse(viewer.slideshow)
            self.assertIsNone(viewer.slide_timer)
            self.assertEqual(viewer.gallery.current,paths[1])

    def test_slideshow_close_cancels_timer_without_widget_updates(self):
        with ExitStack() as stack:
            viewer,_=self.viewer(stack,['/sdcard/a.jpg'],Image.new('RGB',(100,100)))
            viewer.play_current();timer=viewer.slide_timer
            before=viewer.play_button.configure.call_count
            viewer.stop()
            self.assertEqual(viewer.play_button.configure.call_count,before)
            self.assertIn(timer,[call.args[0] for call in viewer.popup.after_cancel.call_args_list])
            viewer.advance_slide()
            self.assertFalse(viewer.slideshow)

class GStreamerTests(unittest.TestCase):
    def environment(self,stack):
        Gst=SimpleNamespace(SECOND=10**9,Format=SimpleNamespace(TIME=3),SeekFlags=SimpleNamespace(FLUSH=1,KEY_UNIT=2),
             State=SimpleNamespace(PLAYING=1,PAUSED=2,NULL=0),StateChangeReturn=SimpleNamespace(FAILURE=-1),
             MessageType=SimpleNamespace(ERROR=1,EOS=2),init=Mock())
        pipeline=Mock();sink=Mock()
        Gst.ElementFactory=SimpleNamespace(make=Mock(side_effect=[pipeline,sink]))
        pipeline.set_state.return_value=1
        pipeline.query_position.return_value=(True,12*10**9)
        pipeline.query_duration.return_value=(True,120*10**9)
        pipeline.get_bus.return_value.timed_pop_filtered.return_value=None
        overlay=Mock()
        gi=ModuleType('gi');gi.require_version=Mock()
        repository=ModuleType('gi.repository');repository.Gst=Gst;repository.GstVideo=SimpleNamespace(VideoOverlay=overlay)
        stack.enter_context(patch.dict('sys.modules',{'gi':gi,'gi.repository':repository}))
        return Gst,pipeline,sink,overlay

    def test_native_window_local_uri_volume_seek_and_teardown(self):
        with ExitStack() as stack:
            Gst,pipeline,sink,overlay=self.environment(stack)
            player=ubundroid.GStreamerPlayer(12345)
            overlay.set_window_handle.assert_called_once_with(sink,12345)
            player.play('/tmp/a file.mp4')
            self.assertIn(unittest.mock.call('uri','file:///tmp/a%20file.mp4'),pipeline.set_property.call_args_list)
            player.toggle();pipeline.set_state.assert_called_with(Gst.State.PAUSED)
            player.toggle();pipeline.set_state.assert_called_with(Gst.State.PLAYING)
            player.seek(30);pipeline.seek_simple.assert_called_with(Gst.Format.TIME,3,30*10**9)
            player.volume(3);pipeline.set_property.assert_called_with('volume',1)
            self.assertEqual(player.status(),(12,120,False,False))
            player.close();pipeline.set_state.assert_called_with(Gst.State.NULL)

    def test_eos_replay_and_error_shutdown(self):
        with ExitStack() as stack:
            Gst,pipeline,sink,overlay=self.environment(stack)
            player=ubundroid.GStreamerPlayer(111)
            message=SimpleNamespace(type=Gst.MessageType.EOS)
            pipeline.get_bus.return_value.timed_pop_filtered.return_value=message
            self.assertEqual(player.status()[2:],(True,True))
            player.toggle();self.assertFalse(player.paused)
            pipeline.seek_simple.assert_called_with(Gst.Format.TIME,3,0)
            message=Mock();message.type=Gst.MessageType.ERROR
            message.parse_error.return_value=(SimpleNamespace(message='decode failed'),None)
            pipeline.get_bus.return_value.timed_pop_filtered.return_value=message
            with self.assertRaisesRegex(RuntimeError,'decode failed'):player.status()
            pipeline.set_state.assert_called_with(Gst.State.NULL)

    def test_failed_start_releases_pipeline(self):
        with ExitStack() as stack:
            Gst,pipeline,sink,overlay=self.environment(stack)
            player=ubundroid.GStreamerPlayer(111)
            pipeline.set_state.side_effect=[-1,0]
            with self.assertRaisesRegex(RuntimeError,'Impossibile avviare'):player.play('/tmp/unsupported.mp4')
            pipeline.set_state.assert_called_with(Gst.State.NULL)

    def test_clock(self):
        self.assertEqual(ubundroid.clock_text(65),'01:05')
        self.assertEqual(ubundroid.clock_text(3661),'1:01:01')
        self.assertEqual(ubundroid.clock_text(-4),'00:00')

if __name__=='__main__':unittest.main()
