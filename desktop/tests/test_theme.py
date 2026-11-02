import unittest
from ubundroid import check_pair_output, pick_font, PALETTE

class ThemeAndPairTests(unittest.TestCase):
    def test_font_choice_prefers_ubuntu_then_falls_back(self):
        order = ('Ubuntu', 'Noto Sans', 'Sans')
        self.assertEqual(pick_font({'Ubuntu', 'Sans'}, order), 'Ubuntu')
        self.assertEqual(pick_font({'Noto Sans'}, order), 'Noto Sans')
        self.assertEqual(pick_font(set(), order), 'Sans')

    def test_pair_success_is_accepted(self):
        text = 'Successfully paired to 192.168.1.5:40000 [guid=adb-X]'
        self.assertEqual(check_pair_output(text), text)

    def test_pair_failure_with_exit_code_zero_is_an_error(self):
        for text in ('Failed: Wrong password or connection was dropped.', ''):
            with self.assertRaises(RuntimeError):
                check_pair_output(text)

    def test_palette_colors_are_hex(self):
        for value in PALETTE.values():
            self.assertRegex(value, r'^#[0-9A-Fa-f]{6}$')
