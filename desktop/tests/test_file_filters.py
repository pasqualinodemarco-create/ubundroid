import unittest
from ubundroid import filter_file_entries, file_category

class FileFilterTests(unittest.TestCase):
    entries = [('d','Camera'),('d','.secret'),('f','IMG_2024.JPG'),('f','IMG_2023.png'),('f','vacanza.HEIC'),('f','song.FLAC'),('f','film.mp4'),('f','manuale.pdf'),('f','backup.zip'),('f','app.apk'),('f','blob'),('f','.hidden.jpg')]

    def test_category_keeps_navigation_and_ignores_case(self):
        self.assertEqual(filter_file_entries(self.entries,'Immagini'), [('d','Camera'),('f','IMG_2023.png'),('f','IMG_2024.JPG'),('f','vacanza.HEIC')])

    def test_combines_category_name_and_custom_extensions(self):
        self.assertEqual(filter_file_entries(self.entries,'Immagini','img_2024','*.jpg, png',keep_folders=False), [('f','IMG_2024.JPG')])

    def test_folders_do_not_obey_file_name_or_extension_filter(self):
        self.assertEqual(filter_file_entries(self.entries,'Musica','nonexistent','pdf'), [('d','Camera')])

    def test_hidden_applies_to_files_and_directories(self):
        result=filter_file_entries(self.entries,'Immagini',hidden=True)
        self.assertIn(('d','.secret'),result)
        self.assertIn(('f','.hidden.jpg'),result)
        self.assertNotIn(('f','.hidden.jpg'),filter_file_entries(self.entries))

    def test_unknown_category_and_extensionless_files(self):
        self.assertEqual(filter_file_entries(self.entries,'Altri file',keep_folders=False), [('f','blob')])

    def test_reverse_sort_keeps_folders_first(self):
        self.assertEqual(filter_file_entries([('f','a.jpg'),('d','B'),('f','z.jpg'),('d','A')],descending=True), [('d','B'),('d','A'),('f','z.jpg'),('f','a.jpg')])

    def test_extension_separators_and_unicode_search(self):
        self.assertEqual(filter_file_entries([('f','CITTÀ.JPG'),('f','Città.png')],query='città',extensions='JPG; .png'), [('f','CITTÀ.JPG'),('f','Città.png')])

    def test_categories_for_music_video_document_archive_apk(self):
        for name, category in [('song.opus','Musica'),('clip.MKV','Video'),('note.odt','Documenti'),('data.7z','Archivi'),('app.XAPK','Applicazioni APK')]:
            with self.subTest(name=name):self.assertEqual(file_category(name),category)

    def test_filters_do_not_mutate_cached_directory(self):
        original=list(self.entries)
        filter_file_entries(self.entries,'Musica',keep_folders=False)
        self.assertEqual(self.entries,original)
        self.assertEqual(len(filter_file_entries(self.entries,hidden=True)),len(original))
