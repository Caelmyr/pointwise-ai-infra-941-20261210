from dataclasses import replace
import unittest

from shadowbench.library.glyphs import BenchError
from shadowbench.numbers.by_truth import truth_panel
from shadowbench.numbers.ledger import direction_ledger, readout, trial_index
from shadowbench.numbers.rollup import call_table, summarize
from shadowbench.readings.pairs import Review

from tests.support import sample_book, sample_review


class TestNumbers(unittest.TestCase):
    def setUp(self):
        self.catalog = sample_book()
        self.loop = sample_review()
        self.quiet = sample_review('quiet')

    def test_accuracy_and_margins_are_equal_even_in_each_truth_panel(self):
        active = summarize(self.loop, self.catalog)
        quiet = summarize(self.quiet, self.catalog)
        active.pop('scene')
        quiet.pop('scene')
        self.assertEqual(active, quiet)
        self.assertEqual(active['first']['accuracy'], {'n': 1, 'd': 4})
        self.assertEqual(active['second']['calls'], {'bird': 5, 'fish': 5, 'leaf': 5, 'moon': 1})
        self.assertEqual(truth_panel(self.loop, self.catalog, 'mist'), truth_panel(self.quiet, self.catalog, 'mist'))

    def test_all_masked_view_has_no_numeric_accuracy(self):
        panel = summarize(Review('none', (), self.loop.exclusions), self.catalog)
        self.assertIsNone(panel['first']['accuracy'])
        self.assertIsNone(panel['second']['accuracy'])
        self.assertEqual(panel['accuracy_changes'], [])
        self.assertEqual(panel['excluded'], 3)

    def test_direction_notes_preserve_bucket_totals_and_order(self):
        active = direction_ledger(self.loop, self.catalog, 'mist')[0]
        quiet = direction_ledger(self.quiet, self.catalog, 'mist')[0]
        self.assertEqual(active['changed'], 12)
        self.assertEqual(quiet['same'], 4)
        self.assertEqual([row['difference'] for row in active['directions']], [4, -4, 4])
        self.assertEqual([row['difference'] for row in quiet['directions']], [0, 0, 0])
        self.assertEqual({tuple(row['calls']) for row in quiet['directions']},
                         {tuple(row['calls']) for row in active['directions']})

    def test_lamps_and_nonexchangeable_metadata_stay_separate(self):
        extra = replace(self.loop.viewings[0], lamp='fixed', first='leaf', second='fish', swappable=False)
        review = replace(self.loop, viewings=self.loop.viewings + (extra,))
        fixed, mist = direction_ledger(review, self.catalog)
        self.assertEqual(fixed['changed'], 1)
        self.assertFalse(fixed['swappable'])
        self.assertEqual(mist['changed'], 12)
        self.assertTrue(mist['swappable'])

    def test_source_index_uses_physical_trial_and_truth(self):
        table = readout(self.loop, self.catalog, 'mist')
        row = next(row for row in table['directions'] if row['calls'] == ['fish', 'leaf'])
        self.assertEqual(row['low_to_high_truth'], {'cloud': ['p01', 'p02', 'p03', 'p04']})
        self.assertEqual(row['high_to_low_truth'], {})
        with self.assertRaisesRegex(BenchError, 'absent from the lamp'):
            trial_index(self.loop, ['p01'], 'fixed')

    def test_call_matrix_keeps_diagonal_and_asymmetric_rows(self):
        table = {(row['first'], row['second']): row['count'] for row in call_table(self.loop, 'mist')}
        self.assertEqual(table['moon', 'moon'], 1)
        self.assertEqual(sum(table.values()), 16)
        self.assertEqual(table['bird', 'fish'], 4)
        self.assertNotIn(('fish', 'bird'), table)

    def test_missing_truth_bucket_and_all_wrong_bucket_are_distinct(self):
        panel = {row['truth']: row for row in truth_panel(Review('sub', self.loop.viewings[:2], ()), self.catalog, 'mist')}
        self.assertIsNone(panel['bird']['net_second_gain'])
        self.assertEqual(panel['cloud']['net_second_gain'], {'n': 0, 'd': 1})
        self.assertEqual(panel['cloud']['missed'], 2)

    def test_large_trial_identifiers_are_kept_distinct_from_call_names(self):
        trial = replace(self.loop.viewings[0], trial='fish', truth='leaf')
        other = replace(trial, trial='fish-a', truth='leaf')
        ledger = readout(Review('recheck', (trial, other), ()), self.catalog, 'mist')
        self.assertEqual(ledger['directions'][0]['low_to_high_truth'], {'leaf': ['fish', 'fish-a']})
        self.assertEqual(ledger['directions'][0]['low_to_high'], ['fish', 'fish-a'])
