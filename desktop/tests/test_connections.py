import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from ubundroid import App, connection_state, device_transports

class ConnectionTests(unittest.TestCase):
    def app(self, item=None, transport='USB', busy=False):
        selected=Mock(); selected.get.return_value='phone'
        return SimpleNamespace(file_browser=None, after_idle=Mock(), ensure_file_browser=Mock(), devices={'phone':item} if item else {}, selected=selected,
            transports={item[0]:transport} if item else {}, busy=busy, device_badge=Mock(),
            authorization_panel=Mock(), info_button=Mock(), phone_buttons=[Mock() for _ in range(5)], disconnect_button=Mock(),
            install_scrcpy_button=Mock(), screen_hint=Mock())

    def test_usb_and_wireless_mdns_identified(self):
        result=device_transports('List of devices attached\nTESTDEVICE001 device usb:3-5 model:moto_g84_5G\n192.168.1.5:40000 device model:moto_g84_5G\nadb-ZT322-test._adb-tls-connect._tcp device\nemulator-5554 device\n')
        self.assertEqual(result, {'TESTDEVICE001':'USB', '192.168.1.5:40000':'Wi-Fi', 'adb-ZT322-test._adb-tls-connect._tcp':'Wi-Fi', 'emulator-5554':'ADB'})

    def test_no_phone_disables_phone_functions_keeps_installation(self):
        app=self.app()
        with patch('ubundroid.shutil.which',return_value=None): App.update_connection_ui(app)
        for button in app.phone_buttons: button.configure.assert_called_with(state='disabled')
        app.disconnect_button.configure.assert_called_with(state='disabled')
        app.install_scrcpy_button.pack.assert_called_once()
        self.assertIn('Bluetooth', app.device_badge.set.call_args.args[0])

    def test_ready_usb_allows_phone_actions_not_wifi_disconnect(self):
        app=self.app(('TESTDEVICE001','device'))
        with patch('ubundroid.shutil.which',return_value='/usr/bin/scrcpy'): App.update_connection_ui(app)
        for button in app.phone_buttons: button.configure.assert_called_with(state='normal')
        app.disconnect_button.configure.assert_called_with(state='disabled')
        self.assertIn('USB',app.device_badge.set.call_args.args[0])
        app.install_scrcpy_button.pack_forget.assert_called_once()

    def test_ready_wifi_allows_disconnect(self):
        app=self.app(('192.168.1.5:40000','device'),transport='Wi-Fi')
        with patch('ubundroid.shutil.which',return_value='/usr/bin/scrcpy'): App.update_connection_ui(app)
        app.disconnect_button.configure.assert_called_with(state='normal')
        self.assertIn('Wi-Fi',app.device_badge.set.call_args.args[0])

    def test_busy_locks_selection_and_phone_actions(self):
        app=self.app(('TESTDEVICE001','device'),busy=True)
        with patch('ubundroid.shutil.which',return_value='/usr/bin/scrcpy'): App.update_connection_ui(app)
        app.selected.configure.assert_called_with(state='disabled')
        for button in app.phone_buttons: button.configure.assert_called_with(state='disabled')

    def test_unauthorized_and_offline_cannot_access_phone(self):
        for state in ('unauthorized','offline','no'):
            with self.subTest(state=state):
                text,ready,wifi=connection_state(('TESTDEVICE001',state),{'TESTDEVICE001':'USB'})
                self.assertFalse(ready);self.assertFalse(wifi)
                self.assertIn('USB', text)

    def test_selection_change_clears_old_information(self):
        app=SimpleNamespace(show_info=Mock(),update_connection_ui=Mock())
        App.selection_changed(app)
        app.show_info.assert_called_once()
        app.update_connection_ui.assert_called_once()

    def test_disconnect_uses_wireless_service_identifier(self):
        serial='adb-ZT322-test._adb-tls-connect._tcp'
        app=SimpleNamespace(serial=lambda:serial,transports={serial:'Wi-Fi'},guarded=lambda f:f(),task=Mock(),refresh=Mock())
        App.disconnect(app)
        with patch('ubundroid.run',return_value='disconnected') as run:
            app.task.call_args.args[1]()
        run.assert_called_once_with(['adb','disconnect',serial])
