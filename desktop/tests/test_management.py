import posixpath
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ubundroid import child_path, mutation_command

class ManagementTests(unittest.TestCase):
    def execute(self, action, source, target=None):
        with patch('ubundroid.remote_path', side_effect=posixpath.normpath):
            command = mutation_command(action, str(source), str(target) if target else None)
        return subprocess.run(['sh', '-c', command], text=True, capture_output=True)
    def test_create_rename_move_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root/"Foto d'estate; $(touch INJECTED)"
            self.assertEqual(self.execute('mkdir', folder).returncode, 0)
            source = folder/'una foto.jpg'
            source.write_text('foto')
            renamed = folder/'nuovo nome.jpg'
            self.assertEqual(self.execute('move', source, renamed).returncode, 0)
            self.assertEqual(renamed.read_text(), 'foto')
            target = root/'Destinazione'
            target.mkdir()
            self.assertEqual(self.execute('move', renamed, target/renamed.name).returncode, 0)
            self.assertFalse(renamed.exists())
            self.assertEqual(self.execute('delete', target).returncode, 0)
            self.assertFalse(target.exists())
            self.assertTrue(folder.exists())
            self.assertFalse((root/'INJECTED').exists())
    def test_collision_keeps_both_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root/'source', root/'target'
            source.write_text('originale'); target.write_text('esistente')
            self.assertNotEqual(self.execute('move', source, target).returncode, 0)
            self.assertEqual(source.read_text(), 'originale')
            self.assertEqual(target.read_text(), 'esistente')
    def test_protected_root_and_outside_paths(self):
        for action in ['delete', 'move', 'mkdir']:
            for source in ['/sdcard', '/sdcard/x/..', '/data/private']:
                with self.assertRaises(ValueError): mutation_command(action, source, '/sdcard/test')
    def test_move_inside_itself(self):
        with self.assertRaises(ValueError): mutation_command('move', '/sdcard/Foto', '/sdcard/Foto/Nuova/Foto')
    def test_name_validation(self):
        self.assertEqual(child_path('/sdcard/Download', "foto d'estate"), "/sdcard/Download/foto d'estate")
        for name in ['..', '.', '', '../file', 'foto\nnuova', 'a\x00b']:
            with self.assertRaises(ValueError): child_path('/sdcard', name)
