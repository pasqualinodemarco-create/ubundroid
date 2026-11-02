import os
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from ubundroid import parse_date_range, parse_dated_listing, listing_command, filter_file_entries

class FileDateTests(unittest.TestCase):
    def stamp(self,day,hour=12,minute=0,second=0):
        return datetime(2026,10,day,hour,minute,second).timestamp()

    def test_range_includes_entire_first_and_last_days(self):
        times={'before.jpg':self.stamp(1,23,59,59),'first.jpg':self.stamp(2,0),'last.jpg':self.stamp(3,23,59,59),'after.jpg':self.stamp(4,0)}
        entries=[('f',name) for name in times]
        self.assertEqual(filter_file_entries(entries,mtimes=times,start='02/10/2026',end='03/10/2026'),[('f','first.jpg'),('f','last.jpg')])

    def test_single_bound_and_folders_are_preserved(self):
        entries=[('d','Camera'),('f','a.jpg'),('f','b.jpg')]
        dates={'a.jpg':self.stamp(1),'b.jpg':self.stamp(6)}
        self.assertEqual(filter_file_entries(entries,mtimes=dates,start='06/10/2026'),[('d','Camera'),('f','b.jpg')])
        self.assertEqual(filter_file_entries(entries,mtimes=dates,end='2026-10-01'),[('d','Camera'),('f','a.jpg')])

    def test_invalid_dates_and_reversed_range_are_rejected(self):
        for first,last in [('31/02/2026',''),('junk',''),('06/10/2026','01/10/2026')]:
            with self.subTest(first=first):
                with self.assertRaises(ValueError):parse_date_range(first,last)
        self.assertEqual(parse_date_range('',''),(None,None))

    def test_date_and_category_name_extension_filters_combine(self):
        entries=[('f','IMG_old.jpg'),('f','IMG_new.jpg'),('f','song.mp3')]
        dates={'IMG_old.jpg':self.stamp(1),'IMG_new.jpg':self.stamp(6),'song.mp3':self.stamp(6)}
        self.assertEqual(filter_file_entries(entries,'Immagini','IMG','jpg',mtimes=dates,start='06/10/2026'),[('f','IMG_new.jpg')])

    def test_chronological_order_is_independent_of_name(self):
        entries=[('f','a.jpg'),('f','z.jpg'),('f','unknown.jpg')]
        dates={'a.jpg':self.stamp(6),'z.jpg':self.stamp(1)}
        self.assertEqual(filter_file_entries(entries,mtimes=dates,order='Più recente'),[('f','a.jpg'),('f','z.jpg'),('f','unknown.jpg')])
        self.assertEqual(filter_file_entries(entries,mtimes=dates,order='Meno recente'),[('f','z.jpg'),('f','a.jpg'),('f','unknown.jpg')])
        self.assertNotIn(('f','unknown.jpg'),filter_file_entries(entries,mtimes=dates,start='01/10/2026'))

    def test_dated_native_listing_preserves_names_and_timestamps(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"l'estate $(touch INJECTED).jpg"
            path.touch();stamp=self.stamp(6)
            os.utime(path,(stamp,stamp))
            with patch('ubundroid.remote_path',return_value=directory):command=listing_command(directory,with_dates=True)
            output=subprocess.run(['sh','-c',command],text=True,capture_output=True,check=True).stdout
            entries,dates=parse_dated_listing(output)
            self.assertEqual(entries,[('f',path.name)])
            self.assertAlmostEqual(dates[path.name],stamp,places=3)
            self.assertFalse((Path(directory)/'INJECTED').exists())

    def test_unsupported_and_malformed_date_output_is_rejected(self):
        for output in ['f\x00a.jpg\x00T@\x00','f\x00a.jpg\x00nan\x00','f\x00a.jpg\x00inf\x00','f\x00a.jpg\x00','f\x00../x\x001\x00']:
            with self.subTest(output=output):
                with self.assertRaises(RuntimeError):parse_dated_listing(output)
        self.assertEqual(parse_dated_listing(''),([] ,{}))
