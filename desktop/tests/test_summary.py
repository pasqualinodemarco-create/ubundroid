import unittest
from ubundroid import summarize_info

class SummaryTests(unittest.TestCase):
    def test_motorola_sample(self):
        raw = 'Modello: moto g84 5G\nProduttore: motorola\nAndroid: 15\n  USB powered: true\n  level: 73\n  scale: 100\n  capacity property: 12\n  status property: 2'
        summary, level = summarize_info(raw)
        self.assertEqual(level, 73)
        self.assertIn('Batteria: 73%', summary)
        self.assertIn('Alimentazione USB: Collegata', summary)
        self.assertIn('Android: 15', summary)
        self.assertNotIn('capacity property', summary)
    def test_missing_battery(self):
        summary, level = summarize_info('Modello: Test')
        self.assertIsNone(level)
        self.assertIn('Batteria: Non disponibile', summary)
    def test_invalid_values(self):
        for raw in ['level: 20\nscale: 0', 'level: -1\nscale: 100', 'level: x\nscale: 100', 'level: 101\nscale: 100']:
            self.assertIsNone(summarize_info(raw)[1])
    def test_scale_and_unplugged(self):
        summary, level = summarize_info('level: 4\nscale: 5\nUSB powered: false')
        self.assertEqual(level, 80)
        self.assertIn('Alimentazione USB: Non collegata', summary)
