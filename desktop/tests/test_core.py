import unittest
from unittest.mock import patch
import subprocess
from ubundroid import endpoint, remote_path, parse_devices, run

class CoreTests(unittest.TestCase):
    def test_endpoint(self):
        self.assertEqual(endpoint('192.168.1.5:37123'), '192.168.1.5:37123')
        for value in ['host:80', '1.2.3.4:0', '1.2.3.4:65536', '1.2.3.4:22;touch /tmp/x']:
            with self.assertRaises(ValueError): endpoint(value)
    def test_remote_paths(self):
        self.assertEqual(remote_path('/sdcard/DCIM/'), '/sdcard/DCIM')
        for value in ['/data/', '/sdcard/../../data', '/sdcard/x\nrm']:
            with self.assertRaises(ValueError): remote_path(value)
    def test_devices(self):
        self.assertEqual(parse_devices('List of devices attached\nUSB1 device product:a model:Pixel_8\nUSB2 unauthorized\n1.2.3.4:33 offline'),
                         [('USB1', 'device', 'Pixel_8'), ('USB2', 'unauthorized', 'Android'), ('1.2.3.4:33', 'offline', 'Android')])
    @patch('ubundroid.shutil.which', return_value='/usr/bin/adb')
    @patch('ubundroid.subprocess.run')
    def test_no_shell_interpolation(self, runner, which):
        runner.return_value = subprocess.CompletedProcess([], 0, 'ok', '')
        args = ['adb', 'push', '/tmp/a; $(touch x)', '/sdcard/Download/']
        self.assertEqual(run(args), 'ok')
        self.assertEqual(runner.call_args.args[0], args)
        self.assertNotIn('shell', runner.call_args.kwargs)
    @patch('ubundroid.shutil.which', return_value='/usr/bin/adb')
    @patch('ubundroid.subprocess.run')
    def test_failure(self, runner, which):
        runner.return_value = subprocess.CompletedProcess([], 1, '', 'unauthorized')
        with self.assertRaisesRegex(RuntimeError, 'unauthorized'): run(['adb', 'devices'])
    @patch('ubundroid.shutil.which', return_value=None)
    def test_missing_dependency(self, which):
        with self.assertRaises(RuntimeError): run(['adb', 'devices'])

if __name__ == '__main__': unittest.main()
