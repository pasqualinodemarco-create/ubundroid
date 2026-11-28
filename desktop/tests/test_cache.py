import os
import tempfile
import time
import unittest
from unittest.mock import patch
import ubundroid

class OpenedCacheTests(unittest.TestCase):
    def test_session_copies_are_removed_and_foreign_ones_kept(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {'XDG_CACHE_HOME': home}):
            root = ubundroid.opened_cache_root()
            os.makedirs(root)
            mine, other = os.path.join(root, 'file-mine'), os.path.join(root, 'file-other')
            for directory in (mine, other):
                os.mkdir(directory)
                open(os.path.join(directory, 'foto.jpg'), 'w').close()
            ubundroid.OPENED_COPIES.add(mine)
            self.assertEqual(ubundroid.clean_opened_cache(), 1)
            self.assertFalse(os.path.exists(mine))
            self.assertTrue(os.path.exists(other))

    def test_old_copies_are_removed_by_age(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {'XDG_CACHE_HOME': home}):
            root = ubundroid.opened_cache_root()
            old, recent = os.path.join(root, 'file-old'), os.path.join(root, 'file-recent')
            os.makedirs(old); os.makedirs(recent)
            long_ago = time.time() - 3 * 24 * 3600
            os.utime(old, (long_ago, long_ago))
            self.assertEqual(ubundroid.clean_opened_cache(older_than=24 * 3600), 1)
            self.assertFalse(os.path.exists(old))
            self.assertTrue(os.path.exists(recent))

    def test_missing_cache_and_symlinks_are_ignored(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {'XDG_CACHE_HOME': home}):
            self.assertEqual(ubundroid.clean_opened_cache(older_than=0), 0)
            root = ubundroid.opened_cache_root()
            os.makedirs(root)
            target = os.path.join(home, 'importante')
            os.mkdir(target)
            os.symlink(target, os.path.join(root, 'file-link'))
            self.assertEqual(ubundroid.clean_opened_cache(older_than=0), 0)
            self.assertTrue(os.path.exists(target))

if __name__ == '__main__':
    unittest.main()
