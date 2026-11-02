import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image
import ubundroid
from ubundroid import show_image_popup, image_gallery_paths, ImageGallery, read_phone_image
from test_file_workspace import Variable

class ImagePopupTests(unittest.TestCase):
    def widgets(self, stack):
        top=stack.enter_context(patch('ubundroid.tk.Toplevel'))
        popup=top.return_value
        popup.winfo_screenwidth.return_value=1920
        popup.winfo_screenheight.return_value=1080
        popup.winfo_width.return_value=1000
        popup.after.side_effect=(f'after-{n}' for n in range(100))
        canvas=stack.enter_context(patch('ubundroid.tk.Canvas')).return_value
        canvas.winfo_width.return_value=600
        canvas.winfo_height.return_value=400
        def widget(parent,*args,**kwargs):
            value=Mock();value.master=parent;value.options=kwargs;return value
        for name in ('Frame','Label','Button'):
            stack.enter_context(patch('ubundroid.tk.'+name,side_effect=widget))
        for name in ('Scrollbar','Scale'):
            stack.enter_context(patch('ubundroid.ttk.'+name))
        stack.enter_context(patch('ubundroid.tk.DoubleVar',Variable))
        stack.enter_context(patch('ubundroid.tk.StringVar',Variable))
        photo=stack.enter_context(patch('ubundroid.ImageTk.PhotoImage'))
        return popup,canvas,photo

    def test_popup_uses_independent_image_centers_it_and_retains_reference(self):
        original=Image.new('RGB',(200,100),'white')
        with ExitStack() as stack:
            popup,canvas,photo=self.widgets(stack)
            result=show_image_popup(Mock(),original,'photo.jpg')
            original.paste('black',(0,0,200,100))
            viewer=result.viewer
            viewer.draw()
            rendered=photo.call_args.args[0]
            self.assertEqual(rendered.getpixel((0,0)),(255,255,255))
            self.assertIs(result.image_photo,photo.return_value)
            canvas.create_image.assert_called_with(300,200,image=photo.return_value,anchor='center')
            popup.grab_set.assert_not_called()
            self.assertEqual(viewer.zoom.get(),100)
            viewer.set_zoom(200); viewer.draw()
            self.assertEqual(photo.call_args.args[0].size,(400,200))
            viewer.fit(); viewer.draw()
            self.assertEqual(photo.call_args.args[0].size,(200,100))

    def test_popup_button_passes_filtered_order_and_pins_phone(self):
        from test_preview_flow import PreviewFlowTests
        image=Mock(); open_popup=Mock(); loader=Mock()
        tree=Mock(); tree.get_children.return_value=('4','1','2','3')
        env={'preview_state':{'image':image,'path':'/sdcard/DCIM/photo.jpg'},'self':Mock(),
             'state':{'entries':{'1':('f','photo.jpg'),'2':('d','folder'),'3':('f','song.mp3'),'4':('f','second.PNG')}},
             'tree':tree,'current':Mock(get=Mock(return_value='/sdcard/DCIM')), 'serial':'PHONE',
             'selected_path':lambda: '/sdcard/DCIM/photo.jpg', 'selected':lambda: ('f','photo.jpg'),
             'viewer_deleted':Mock(), 'read_phone_file_preview':loader, 'open_phone_file':Mock(),
             'delete_phone_file':Mock(), 'file_gallery_paths':ubundroid.file_gallery_paths,
             'show_image_popup':open_popup,'posixpath':__import__('posixpath')}
        open_image=PreviewFlowTests().function('open_image_popup',env)
        open_image()
        self.assertEqual(open_popup.call_args.kwargs['paths'],['/sdcard/DCIM/second.PNG','/sdcard/DCIM/photo.jpg','/sdcard/DCIM/song.mp3'])
        self.assertEqual(open_popup.call_args.kwargs['current_path'],'/sdcard/DCIM/photo.jpg')
        open_popup.call_args.kwargs['loader']('/sdcard/DCIM/second.PNG')
        loader.assert_called_once_with('PHONE','/sdcard/DCIM/second.PNG')
        env['preview_state']['image']=None
        open_image()
        self.assertEqual(open_popup.call_count,2)
        self.assertIsNone(open_popup.call_args.args[1])

    def test_async_navigation_failure_skip_cache_and_close(self):
        def immediate(*args,target=None,**kwargs):
            return SimpleNamespace(start=target)
        a,b,c=(f'/sdcard/{x}.jpg' for x in 'abc')
        original=Image.new('RGB',(100,200),'white')
        loaded=Image.new('RGB',(200,100),'blue')
        loader=Mock(side_effect=[OSError('disconnesso'),loaded])
        with ExitStack() as stack:
            popup,canvas,photo=self.widgets(stack)
            stack.enter_context(patch('ubundroid.threading.Thread',side_effect=immediate))
            viewer=show_image_popup(Mock(),original,'a.jpg',paths=[a,b,c],current_path=a,loader=loader).viewer
            viewer.navigate(-1)
            loader.assert_not_called()
            viewer.navigate(1)
            self.assertTrue(viewer.gallery.loading)
            self.assertIsNone(viewer.source)
            viewer.navigate(1) # no duplicate in-flight requests
            self.assertEqual(loader.call_count,1)
            viewer.poll_results()
            self.assertIsNone(viewer.source)
            self.assertIn('disconnesso',viewer.message.get())
            self.assertTrue(viewer.gallery.available(1))
            viewer.navigate(1);viewer.poll_results();viewer.draw()
            self.assertEqual(viewer.counter.get(),'3 / 3')
            self.assertIs(viewer.source,loaded)
            self.assertFalse(viewer.gallery.available(1))
            viewer.navigate(-2);viewer.poll_results()
            self.assertEqual(viewer.counter.get(),'1 / 3')
            self.assertEqual(loader.call_count,2) # original image was cached
            viewer.close()
            self.assertFalse(viewer.gallery.active)
            self.assertIsNone(viewer.source)
            popup.destroy.assert_called_once()
            calls=popup.after.call_count
            viewer.results.put((a,loaded,None))
            viewer.poll_results()
            self.assertEqual(popup.after.call_count,calls)

    def test_wheel_zoom_pan_and_fullscreen_escape(self):
        with ExitStack() as stack:
            popup,canvas,photo=self.widgets(stack)
            viewer=show_image_popup(Mock(),Image.new('RGB',(1200,800)),'large.jpg').viewer
            viewer.draw()
            self.assertAlmostEqual(viewer.zoom.get(),47,delta=2)
            old=viewer.zoom.get()
            viewer.wheel(SimpleNamespace(state=4,num=4,delta=0))
            self.assertGreater(viewer.zoom.get(),old)
            viewer.wheel(SimpleNamespace(state=0,num=5,delta=0))
            canvas.yview_scroll.assert_called_with(3,'units')
            viewer.drag_start(SimpleNamespace(x=4,y=5));viewer.drag_move(SimpleNamespace(x=10,y=20))
            canvas.scan_dragto.assert_called_once_with(10,20,gain=1)
            viewer.toggle_fullscreen();viewer.escape()
            popup.attributes.assert_called_with('-fullscreen',False)
            popup.destroy.assert_not_called()
            viewer.escape();popup.destroy.assert_called_once()

    def test_gallery_snapshot_and_edges(self):
        paths=image_gallery_paths([('d','album.jpg'),('f','z.JPG'),('f','a.png'),('f','x.mp3'),('f','raw.heic')],'/sdcard/Fotografie')
        self.assertEqual(paths,['/sdcard/Fotografie/z.JPG','/sdcard/Fotografie/a.png'])
        gallery=ImageGallery(paths,paths[1])
        paths.clear()
        self.assertEqual(len(gallery.paths),2)
        self.assertIsNone(gallery.move(1))
        self.assertEqual(gallery.move(-1),gallery.paths[0])
        self.assertIsNone(gallery.move(1))
        singleton=ImageGallery([], '/sdcard/solo.jpg')
        self.assertFalse(singleton.available(-1));self.assertFalse(singleton.available(1))

    def test_fetch_limits_and_disconnection_do_not_pull(self):
        for size in ('bad',str(40*1024*1024+1)):
            with patch('ubundroid.run',return_value=size) as run:
                with self.assertRaises(RuntimeError):read_phone_image('PHONE','/sdcard/photo.jpg')
                self.assertEqual(run.call_count,1)
        with patch('ubundroid.run',side_effect=RuntimeError('device not found')):
            with self.assertRaisesRegex(RuntimeError,'device not found'):
                read_phone_image('PHONE','/sdcard/photo.jpg')
        with patch('ubundroid.run') as run:
            with self.assertRaises(ValueError):read_phone_image('PHONE','/etc/passwd')
            run.assert_not_called()

    def test_fetch_quoted_path_and_preview(self):
        with patch('ubundroid.run',side_effect=['1024','pulled']) as run, patch('ubundroid.load_preview') as load:
            result=read_phone_image('PHONE',"/sdcard/foto d'estate.jpg")
            self.assertIs(result,load.return_value)
            self.assertEqual(run.call_args_list[1].args[0][4],"/sdcard/foto d'estate.jpg")
            self.assertIn("'",run.call_args_list[0].args[0][4])

if __name__=='__main__':unittest.main()
