from dataclasses import replace
import unittest

from shadowbench.library.glyphs import BenchError
from shadowbench.press.impression import Pull
from shadowbench.press.outfeed import all_pockets, inspect
from shadowbench.press.projection import overlay_draft, print_receipt

from tests.support import sample_folder, sample_pull, source


class TestPress(unittest.TestCase):
    def test_two_benches_make_different_prints(self):
        first, solo = sample_pull()
        second, flip = sample_pull('flip')
        trace, changeover = inspect(first, solo), inspect(second, flip)
        self.assertEqual(trace['product']['format'], 'single-outline')
        self.assertEqual(changeover['product']['format'], 'backing-reenactment')
        self.assertEqual(changeover['product']['from']['glyph'], 'fish')
        self.assertEqual(changeover['product']['to']['glyph'], 'leaf')
        self.assertEqual(len(changeover['product']['visible_on_first']), 3)
        self.assertEqual(print_receipt(trace, solo)['pages'], 1)
        self.assertIn('Change backing', print_receipt(changeover, flip)['copy'])

    def test_press_uses_face_order_and_valid_station(self):
        pull, card = sample_pull('flip')
        with self.assertRaisesRegex(BenchError, 'only takes solo'):
            inspect(replace(pull, bench='trace'), card)
        with self.assertRaisesRegex(BenchError, 'order disagree'):
            inspect(replace(pull, impressions=pull.impressions[::-1]), card)
        with self.assertRaisesRegex(BenchError, 'unrecognized bench'):
            inspect(replace(pull, bench='lobby'), card)

    def test_short_sheet_stays_in_tray_without_print(self):
        _, card = sample_pull()
        raw = source('fish-short.json')
        result = inspect(Pull.read(raw, card), card)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['shortages'], ['white'])
        self.assertIsNone(result['product'])
        with self.assertRaisesRegex(BenchError, 'no approved print'):
            print_receipt(result, card)

    def test_overlay_reads_current_impression_and_master_independently(self):
        _, card = sample_pull()
        pull = Pull.read(source('fish-shifted.json'), card)
        overlay = overlay_draft(pull, card)['faces'][0]['drawing'].splitlines()
        self.assertEqual(overlay[0][0], '-')
        self.assertEqual(overlay[1][2], '+')
        self.assertEqual(overlay[1][1], 'x')
        self.assertEqual(overlay[2][4], 'x')

    def test_trace_grid_does_not_clamp_a_scanned_bad_coordinate(self):
        pull, card = sample_pull()
        raw = pull.wire()
        raw['impressions'][0]['marks'][0] = [card.width, 1]
        with self.assertRaisesRegex(BenchError, 'outside'):
            Pull.read(raw, card)

    def test_canonical_marks_preserve_receipt_on_reverse_scan(self):
        pull, card = sample_pull()
        raw = pull.wire()
        raw['impressions'][0]['marks'].reverse()
        self.assertEqual(Pull.read(raw, card), pull)

    def test_pockets_read_from_attempts_while_unused_card_stays_waiting(self):
        pull, card = sample_pull()
        short = inspect(Pull.read(source('fish-short.json'), card), card)
        accepted = inspect(pull, card)
        pockets = all_pockets([short, accepted], sample_folder())
        self.assertEqual(pockets[0], {'card': 'fish', 'status': 'pressed', 'receipt': 'return', 'attempts': 2, 'bench': 'trace'})
        self.assertEqual(pockets[1]['status'], 'waiting')
        self.assertEqual(pockets[1]['attempts'], 0)
