import queue
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from ubundroid import App

class Choice(dict):
    def __init__(self, value=''):
        super().__init__();self.value=value
    def get(self): return self.value
    def set(self, value): self.value=value

class AuthorizationTests(unittest.TestCase):
    def app(self):
        return SimpleNamespace(selected=Choice(), devices={}, transports={}, authorization_notified=set(), show_info=Mock(), update_connection_ui=Mock(), status=Mock(), show_authorization_help=Mock())

    def test_authorization_transition_enables_ui_without_manual_refresh(self):
        app=self.app()
        App.fill_devices(app,'List of devices attached\nTESTDEVICE001 unauthorized usb:3-5')
        app.show_authorization_help.assert_called_once()
        self.assertEqual(app.devices[app.selected.get()][1],'unauthorized')
        App.fill_devices(app,'List of devices attached\nTESTDEVICE001 device usb:3-5 model:moto_g84_5G',automatic=True)
        self.assertEqual(app.devices[app.selected.get()],('TESTDEVICE001','device'))
        self.assertIn('pronto',app.status.set.call_args.args[0])
        self.assertEqual(app.update_connection_ui.call_count,2)
        self.assertFalse(app.authorization_notified)

    def test_repeated_unauthorized_scan_does_not_repeat_popup(self):
        app=self.app();output='TESTDEVICE001 unauthorized usb:3-5'
        App.fill_devices(app,output)
        App.fill_devices(app,output,automatic=True)
        App.fill_devices(app,output)
        app.show_authorization_help.assert_called_once()

    def test_existing_authorized_pc_gets_no_consent_popup(self):
        app=self.app()
        App.fill_devices(app,'TESTDEVICE001 device usb:3-5 model:moto_g84_5G')
        app.show_authorization_help.assert_not_called()

    def test_selection_preserves_serial_when_label_changes(self):
        app=self.app()
        App.fill_devices(app,'FIRST device usb:1-1 model:other\nTESTDEVICE001 unauthorized usb:3-5')
        app.selected.set('Android • TESTDEVICE001 • unauthorized')
        App.fill_devices(app,'FIRST device usb:1-1 model:other\nTESTDEVICE001 device usb:3-5 model:moto_g84_5G')
        self.assertEqual(app.devices[app.selected.get()][0],'TESTDEVICE001')

    def test_background_probe_does_not_take_busy_state(self):
        app=SimpleNamespace(busy=False,device_probe_pending=False,discovery_generation=3,after=Mock(),monitor_devices=Mock(),events=queue.Queue())
        with patch('ubundroid.run',return_value='TESTDEVICE001 device'),patch('ubundroid.threading.Thread') as thread:
            thread.return_value.start.side_effect=lambda:thread.call_args.kwargs['target']()
            App.monitor_devices(app)
        self.assertFalse(app.busy)
        self.assertEqual(app.events.get_nowait(),('devices',3,True,'TESTDEVICE001 device'))

    def test_background_scan_skips_active_operation(self):
        app=SimpleNamespace(busy=True,device_probe_pending=False,after=Mock(),monitor_devices=Mock())
        with patch('ubundroid.threading.Thread') as thread: App.monitor_devices(app)
        thread.assert_not_called()
        app.after.assert_called_once_with(2000,app.monitor_devices)

    def test_stale_probe_cannot_replace_new_manual_result(self):
        app=SimpleNamespace(events=queue.Queue(),device_probe_pending=True,discovery_generation=4,busy=False,fill_devices=Mock(),after=Mock(),poll=Mock())
        app.events.put(('devices',3,True,'TESTDEVICE001 unauthorized'))
        App.poll(app)
        app.fill_devices.assert_not_called()
        self.assertFalse(app.device_probe_pending)

    def test_startup_starts_adb_then_scans(self):
        app=SimpleNamespace(discovery_generation=0,task=Mock(),fill_devices=Mock())
        App.initialize_adb(app)
        with patch('ubundroid.run',side_effect=['','TESTDEVICE001 unauthorized']) as run:
            output=app.task.call_args.args[1]()
        self.assertEqual(output,'TESTDEVICE001 unauthorized')
        self.assertEqual(run.call_args_list[0].args[0],['adb','start-server'])
        self.assertEqual(run.call_args_list[1].args[0],['adb','devices','-l'])

    def test_retry_targets_only_selected_unauthorized_usb_phone(self):
        app=SimpleNamespace(devices={'phone':('TESTDEVICE001','unauthorized')},selected=Choice('phone'),transports={'TESTDEVICE001':'USB'},discovery_generation=0,task=Mock(),fill_devices=Mock(),guarded=lambda f:f())
        App.retry_usb_authorization(app)
        with patch('ubundroid.run',side_effect=['','TESTDEVICE001 device']) as run:
            app.task.call_args.args[1]()
        self.assertEqual(run.call_args_list[0].args[0],['adb','-s','TESTDEVICE001','reconnect'])
