"""Check the isolated runner and bitmap summaries with synthetic data only."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runtime_smoke import bitmap_results, test_environment as isolated_environment


class RuntimeSmokeTests(unittest.TestCase):
    def samples(self):
        return [dict(width=width, bpp=depth, draw=draw, raw_bad=0, converted_bad=0, gl_error=0, lines=8)
                for width in (64, 65, 66, 67, 648, 649, 650, 651)
                for depth in (24, 32) for draw in range(3)]

    @staticmethod
    def encode(rows):
        return b'{"window_renderer":"example"}\r\n' + b'\r\n'.join(json.dumps(row).encode() for row in rows)

    def test_bitmaps_distinguish_row_padding_and_pixel_depth(self):
        rows = self.samples()
        self.assertFalse(any(bitmap_results(self.encode(rows)).values()))
        rows[0]['gl_error'] = 1
        rows[3]['lines'] = 0
        rows[6]['converted_bad'] = 1
        rows[7]['raw_bad'] = 7
        self.assertEqual(bitmap_results(self.encode(rows)),
                         {'24-bit aligned': 1, '24-bit padded': 2, '32-bit': 1})

    def test_missing_duplicate_malformed_or_unexpected_bitmap_cases_are_incomplete(self):
        rows = self.samples()
        for data in (b'', self.encode(rows[1:]), self.encode(rows + rows[:1]),
                     self.encode(rows) + b'\n{', self.encode(rows[:-1] + [dict(rows[-1], bpp=16)])):
            self.assertIsNone(bitmap_results(data))

    def test_runner_replaces_application_home_prefix_and_loader_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inherited = dict(WINEPREFIX='/existing', WINELOADER='/existing/loader',
                             GALLIUM_DRIVER='another', SOLIDWORKS_SERIAL_FILE='/existing/input',
                             DBUS_SESSION_BUS_ADDRESS='unused')
            with patch.dict(os.environ, inherited):
                env = isolated_environment(root / 'bin/wine', root)
            self.assertEqual(env['HOME'], str(root / 'home'))
            self.assertEqual(env['WINEPREFIX'], str(root / 'prefix'))
            self.assertEqual(env['WINESERVER'], str(root / 'bin/wineserver'))
            self.assertEqual(env['SOLIDWORKS_WINE_RECOVER_SHARED_INPUT'], '0')
            for name in inherited.keys() - {'WINEPREFIX'}:
                self.assertNotIn(name, env)


if __name__ == '__main__':
    unittest.main()
