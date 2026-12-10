import json
import random
import unittest
from copy import deepcopy

from shadowbench.library.glyphs import BenchError
from shadowbench.readings.pairs import Review
from shadowbench.readings.seams import exception_sheet
from shadowbench.readings.sheet import Sheet, decode_stream

from tests.support import sample_book, sample_scene


class TestReadings(unittest.TestCase):
    def setUp(self):
        self.book = sample_book()
        self.sheet = sample_scene(catalog=self.book)

    def rebuild(self, rows):
        raw = self.sheet.wire()
        raw['reads'] = rows
        return Review.build(Sheet.read(raw, self.book), self.book)

    def test_reorder_and_resend_preserves_entity_and_evidence(self):
        ref = Review.build(self.sheet, self.book).wire()
        document = self.sheet.wire()
        rows = document['reads']
        rows.extend(deepcopy(rows[-3:]))
        random.Random(57).shuffle(rows)
        self.assertEqual(self.rebuild(rows).wire(), ref)
        self.assertEqual(len(ref['viewings']), 16)

    def test_blank_reads_and_omitted_reads_have_different_reasons(self):
        review = Review.build(self.sheet, self.book)
        self.assertEqual(exception_sheet(review)['by_reason'], {'blank-call': 1, 'missing-backing': 1, 'multiple-calls': 1})
        self.assertEqual(exception_sheet(review, 'fixed')['count'], 0)
        self.assertEqual(len(list(review.at_lamp('mist'))), 16)

    def test_repeated_same_backing_counts_once_retains_raw_slips(self):
        pair = Review.build(self.sheet, self.book).viewings[0]
        self.assertEqual(pair.first_slips, ('p01-w', 'p01-wb'))
        self.assertEqual(pair.second_slips, ('p01-l',))
        self.assertEqual(pair.truth, 'cloud')
        self.assertEqual(pair.first, 'fish')

    def test_lamps_with_same_trial_key_do_not_cross_join(self):
        rows = self.sheet.wire()['reads']
        original = next(row for row in rows if row['slip'] == 'p01-l')
        rows.append({**original, 'slip': 'fixed-l', 'lamp': 'fixed'})
        review = self.rebuild(rows)
        result = [(item.lamp, item.reason) for item in review.exclusions if item.trial == 'p01']
        self.assertEqual(result, [('fixed', 'missing-backing')])
        self.assertEqual(len(review.viewings), 16)

    def test_same_slip_under_changed_evidence_is_an_error(self):
        rows = self.sheet.wire()['reads']
        selected = next(row for row in rows if row['slip'] == 'p01-w')
        rows.append({**selected, 'call': 'moon'})
        with self.assertRaisesRegex(BenchError, 'conflicting record'):
            self.rebuild(rows)

    def test_source_format_equivalence_keeps_single_tail_slip(self):
        rows = self.sheet.wire()['reads']
        tail = {'trial': 'tail', 'slip': 'tail-r', 'lamp': 'mist', 'backing': 'white', 'truth': 'bird', 'call': 'bird'}
        input_lines = map(json.dumps, [{'scene': 'loop', 'book': 'autumn'}, *rows, tail])
        decoded = Review.build(decode_stream(input_lines, self.book), self.book)
        direct = self.rebuild(rows + [tail])
        self.assertEqual(decoded.wire(), direct.wire())
        self.assertIn('tail-r', [slip for row in decoded.exclusions for slip in row.slips])

    def test_different_truth_cannot_be_paired_even_with_matching_calls(self):
        rows = self.sheet.wire()['reads']
        next(row for row in rows if row['slip'] == 'p13-l')['truth'] = 'moon'
        reviewed = self.rebuild(rows)
        self.assertEqual(len(reviewed.viewings), 15)
        self.assertEqual(next(row.reason for row in reviewed.exclusions if row.trial == 'p13'), 'truth-disagrees')

    def test_edition_and_ledger_shape_are_checked(self):
        document = self.sheet.wire()
        document['edition'] = 'legacy'
        with self.assertRaisesRegex(BenchError, 'another sample book'):
            Sheet.read(document, self.book)
        with self.assertRaisesRegex(BenchError, 'ledger is empty'):
            decode_stream([], self.book)
        with self.assertRaisesRegex(BenchError, 'invalid JSON'):
            decode_stream(['{"book":"autumn","scene":"small"}', 'fail'], self.book)
