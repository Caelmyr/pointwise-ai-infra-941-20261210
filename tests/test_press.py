from dataclasses import replace
import unittest

from shadowbench.library.glyphs import BenchError, Point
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
        self.assertEqual(result['missing_marks'],
                         [{'backing': 'white', 'glyph': 'fish', 'missing': [[2, 1]]}])
        self.assertIsNone(result['product'])
        with self.assertRaisesRegex(BenchError, 'no approved print'):
            print_receipt(result, card)

    def test_coverage_uses_issued_points_not_mark_counts(self):
        pull, card = sample_pull()
        shifted = Pull.read(source('fish-shifted.json'), card)
        result = inspect(shifted, card)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['missing_marks'][0]['missing'], [[2, 1]])
        # an extra valid grid point is harmless once required points are covered
        extra = replace(pull, impressions=(replace(pull.impressions[0],
                                                   marks=pull.impressions[0].marks + (Point(0, 0),)),))
        self.assertEqual(inspect(extra, card)['status'], 'pressed')

    def test_double_sided_faces_are_verified_against_their_own_backing(self):
        pull, card = sample_pull('flip')
        first, second = pull.impressions
        # same count on each face, but first face substitutes a foreign point
        swapped_first = replace(first, marks=tuple(sorted(set(first.marks) - {Point(1, 1)} | {Point(0, 0)})))
        bad = replace(pull, impressions=(swapped_first, second))
        result = inspect(bad, card)
        self.assertEqual(result['shortages'], ['white'])
        self.assertEqual(result['missing_marks'],
                         [{'backing': 'white', 'glyph': 'fish', 'missing': [[1, 1]]}])
        # a missing second-face point cannot be covered by the first face
        short_second = replace(second, marks=second.marks[:-1])
        other = inspect(replace(pull, impressions=(first, short_second)), card)
        self.assertEqual(other['missing_marks'][0]['backing'], 'linen')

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
