import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock,Mock,patch
from ubundroid import App,parse_mdns_services,wifi_candidates,ready_wifi_devices,paired_identity,check_connect_output,parse_devices
from test_file_workspace import Variable

class WifiWizardTests(unittest.TestCase):
    pairing='adb-TESTDEVICE001-abc _adb-tls-pairing._tcp 192.0.2.119:41931\n'
    services='adb-TESTDEVICE001-abc _adb-tls-connect._tcp 192.0.2.119:42599\n'
    usb='List of devices attached\nTESTDEVICE001 device usb:3-2 model:moto_g84\n'
    wifi='List of devices attached\nTESTDEVICE001 device usb:3-2 model:moto_g84\n192.0.2.119:42599 device model:moto_g84\n'

    def test_services_distinguish_pairing_and_connection_ports(self):
        listing=self.pairing+self.services+'evil _adb-tls-connect._tcp 1.2.3.4:0\n'
        self.assertEqual(parse_mdns_services(listing,'pairing')[0]['address'],'192.0.2.119:41931')
        self.assertEqual(parse_mdns_services(listing,'connect'),[{'name':'adb-TESTDEVICE001-abc','address':'192.0.2.119:42599'}])

    def test_saved_identity_finds_new_ip(self):
        data=parse_mdns_services(self.services.replace('192.0.2.119','192.168.1.130'),'connect')
        self.assertEqual(wifi_candidates(data,'192.0.2.119','adb-TESTDEVICE001-abc'),data)
        self.assertEqual(wifi_candidates(data,'192.168.1.90','unknown'),[])

    def test_usb_is_not_mistaken_for_wifi(self):
        self.assertEqual(ready_wifi_devices(self.usb),[])
        self.assertEqual(ready_wifi_devices(self.wifi,'192.0.2.119'),['192.0.2.119:42599'])
        self.assertEqual(ready_wifi_devices(self.wifi,'192.168.1.200'),[])

    def test_connect_error_text_is_not_success(self):
        for value in ('not connected to 1.2.3.4:5555','failed to connect','cannot connect'):
            with self.assertRaises(RuntimeError):check_connect_output(value)
        self.assertEqual(check_connect_output('already connected to 1.2.3.4:5555'),'already connected to 1.2.3.4:5555')
        self.assertEqual(paired_identity('Successfully paired [guid=adb-TESTDEVICE001-abc]'),'adb-TESTDEVICE001-abc')

    def environment(self,stack):
        widgets={}
        for name in ('Frame','Label','Button','Combobox','Entry'):
            widgets[name]=stack.enter_context(patch('ubundroid.ttk.'+name))
        widgets['Frame'].return_value.winfo_children.return_value=[]
        top=stack.enter_context(patch('ubundroid.tk.Toplevel'))
        top.return_value.winfo_exists.return_value=True
        stack.enter_context(patch('ubundroid.tk.StringVar',Variable))
        app=SimpleNamespace(busy=False,window_settings={},fonts={'heading':'font','bold':'font'},selected=Mock(),devices={},update_connection_ui=Mock(),save_wifi_preferences=Mock(),notebook=Mock(),file_tab=Mock(),after_idle=Mock(),ensure_file_browser=Mock())
        def task(label,work,callback,on_error=None):callback(work())
        app.task=Mock(side_effect=task)
        def fill(output):app.devices={f'{serial}':(serial,state) for serial,state,_ in parse_devices(output)}
        app.fill_devices=Mock(side_effect=fill)
        return app,widgets,top

    def test_complete_guided_pairing_finds_distinct_port_and_selects_wifi(self):
        with ExitStack() as stack:
            app,widgets,top=self.environment(stack)
            discovered=[self.pairing,self.services]
            devices=[self.usb,self.wifi]
            def run(argv,**kwargs):
                if argv[1:]==['mdns','services']:return discovered.pop(0)
                if argv[1]=='pair':
                    self.assertEqual(argv[2],'192.0.2.119:41931')
                    self.assertEqual(kwargs['input_text'],'123456\n')
                    return 'Successfully paired [guid=adb-TESTDEVICE001-abc]'
                if argv[1]=='connect':
                    self.assertEqual(argv[2],'192.0.2.119:42599')
                    return 'connected to '+argv[2]
                if argv[1:]==['devices','-l']:return devices.pop(0)
                raise AssertionError(argv)
            stack.enter_context(patch('ubundroid.run',side_effect=run))
            App.open_wifi_wizard(app)
            next(c.kwargs['command'] for c in widgets['Button'].call_args_list if c.kwargs.get('text')=='Il telefono è pronto — Cerca')()
            code=next(c.kwargs['textvariable'] for c in widgets['Entry'].call_args_list if c.kwargs.get('show')=='•')
            code.set('123456')
            next(c.kwargs['command'] for c in widgets['Button'].call_args_list if c.kwargs.get('text')=='Associa e collega automaticamente')()
            self.assertEqual(code.get(),'')
            app.selected.set.assert_called_once_with('192.0.2.119:42599')
            self.assertEqual(app.window_settings['wifi_guid'],'adb-TESTDEVICE001-abc')
            app.save_wifi_preferences.assert_called_once()

    def test_mdns_unavailable_keeps_manual_fallback_without_connecting(self):
        with ExitStack() as stack:
            app,widgets,top=self.environment(stack)
            run=stack.enter_context(patch('ubundroid.run',side_effect=RuntimeError('unknown command mdns')))
            App.open_wifi_wizard(app)
            next(c.kwargs['command'] for c in widgets['Button'].call_args_list if c.kwargs.get('text')=='Il telefono è pronto — Cerca')()
            run.assert_called_once_with(['adb','mdns','services'],timeout=8)
            app.fill_devices.assert_not_called()
            messages=[c.kwargs.get('text','') for c in widgets['Label'].call_args_list]
            self.assertTrue(any('IP:porta di associazione' in message for message in messages))

    def test_closing_wizard_stops_followup_actions(self):
        with ExitStack() as stack:
            app,widgets,top=self.environment(stack)
            app.task=Mock()
            App.open_wifi_wizard(app,reconnect=True)
            callback=app.task.call_args.args[2]
            top.return_value.winfo_exists.return_value=False
            callback(('ready',('192.0.2.119:42599',self.wifi)))
            app.fill_devices.assert_not_called()
            app.save_wifi_preferences.assert_not_called()

    def test_preferences_never_save_pairing_code_or_transient_port(self):
        with tempfile.TemporaryDirectory() as d, patch('ubundroid.window_settings_path',return_value=str(Path(d)/'window.json')):
            app=SimpleNamespace(window_settings={'wifi_host':'192.0.2.119','wifi_guid':'adb-phone','code':'123456','port':41931})
            App.save_wifi_preferences(app)
            saved=(Path(d)/'window.json').read_text()
            self.assertNotIn('123456',saved);self.assertNotIn('41931',saved)
            self.assertIn('adb-phone',saved)
