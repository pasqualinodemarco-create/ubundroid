import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ubundroid import listing_command, parse_listing, remote_path

class BrowserTests(unittest.TestCase):
    def test_listing_preserves_names_and_orders_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ['foto con spazi.jpg', "l'estate.jpg", '$(touch INJECTED).jpg', '.nascosto', 'finale ']
            for name in names:
                (root/name).write_text('test')
            (root/'Foto famiglia').mkdir()
            (root/'link').symlink_to(root/'Foto famiglia', target_is_directory=True)
            with patch('ubundroid.remote_path', return_value=directory):
                command = listing_command(directory)
            output = subprocess.run(['sh', '-c', command], capture_output=True, text=True, check=True).stdout
            entries = parse_listing(output)
            self.assertEqual(entries[0], ('d', 'Foto famiglia'))
            self.assertEqual({name for kind, name in entries if kind == 'f'}, set(names))
            self.assertNotIn(('d', 'link'), entries)
            self.assertFalse((root/'INJECTED').exists())
    def test_empty_and_bad_response(self):
        self.assertEqual(parse_listing(''), [])
        for value in ['d\x00', 'f\x00../x\x00', 'x\x00file\x00']:
            with self.assertRaises(RuntimeError): parse_listing(value)
    def test_root_and_traversal(self):
        self.assertEqual(remote_path('/sdcard'), '/sdcard')
        with self.assertRaises(ValueError): remote_path('/sdcard/../../data')
    def test_path_quoted(self):
        path = "/sdcard/l'estate; $(touch /tmp/NO)"
        self.assertIn("'", listing_command(path))
        self.assertTrue(listing_command(path).startswith('cd '))

    def test_large_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            for index in range(2000):
                (Path(directory)/f'foto {index:04}.jpg').touch()
            with patch('ubundroid.remote_path', return_value=directory):
                command = listing_command(directory)
            self.assertNotIn('for item', command)
            output = subprocess.run(['sh', '-c', command], capture_output=True, text=True, check=True, timeout=10).stdout
            self.assertEqual(len(parse_listing(output)), 2000)
