import tempfile
import unittest
from pathlib import Path
from PIL import Image
from ubundroid import batch_operation, load_preview, preview_dimensions

class PreviewBatchTests(unittest.TestCase):
    def test_multiple_success(self):
        seen = []
        result = batch_operation(['a', 'b', 'c'], seen.append, 'Download')
        self.assertEqual(seen, ['a', 'b', 'c'])
        self.assertIn('3 riusciti su 3', result)
    def test_partial_failure_does_not_hide_success(self):
        seen = []
        def work(path):
            if path == 'b': raise RuntimeError('Accesso negato')
            seen.append(path)
        with self.assertRaisesRegex(RuntimeError, '2 riusciti su 3') as error:
            batch_operation(['a', 'b', 'c'], work, 'Spostamento')
        self.assertEqual(seen, ['a', 'c'])
        self.assertIn('b: Accesso negato', str(error.exception))
    def test_thumbnail_detached_from_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'foto.png'
            Image.new('RGB', (3200, 1600), 'red').save(path)
            image = load_preview(path)
            path.unlink()
            self.assertEqual(image.size, (1600, 800))
            self.assertEqual(image.getpixel((0, 0)), (255, 0, 0))
    def test_exif_orientation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'foto.jpg'
            exif = Image.Exif(); exif[274] = 6
            Image.new('RGB', (80, 40), 'blue').save(path, exif=exif)
            self.assertEqual(load_preview(path).size, (40, 80))
    def test_zoom_preserves_ratio(self):
        self.assertEqual(preview_dimensions((1600, 800), (400, 400), 100), (400, 200))
        self.assertEqual(preview_dimensions((1600, 800), (400, 400), 200), (800, 400))
        self.assertEqual(preview_dimensions((1600, 800), (400, 400), 25), (100, 50))
    def test_invalid_image(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'bad.jpg'; path.write_text('not an image')
            with self.assertRaises(OSError): load_preview(path)
