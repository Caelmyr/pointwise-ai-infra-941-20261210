from dataclasses import replace
from fractions import Fraction
import unittest

from shadowbench.library.glyphs import BenchError
from shadowbench.numbers.verify import (
    RAREST_TAIL,
    approved_lamps,
    bucket_term_distribution,
    lamp_verification,
    scene_verification,
    swap_distribution,
)
from shadowbench.readings.pairs import Review

from tests.support import sample_book, sample_review

def frac(wire):
    return Fraction(wire['n'], wire['d'])


class TestVerification(unittest.TestCase):
    def setUp(self):
        self.catalog = sample_book()
        self.loop = sample_review('loop')
        self.quiet = sample_review('quiet')

    def test_identical_marginals_but_different_directional_rarity(self):
        active = lamp_verification(self.loop, self.catalog, 'mist')
        calm = lamp_verification(self.quiet, self.catalog, 'mist')
        self.assertEqual(active['window']['changed'], 12)
        self.assertEqual(active['window']['same'], 4)
        self.assertEqual(active['status'], 'approved')
        self.assertEqual(frac(active['p_value']), Fraction(1, 512))
        self.assertEqual(calm['status'], 'pending')
        self.assertEqual(calm['reasons'], ['direction-not-rare'])
        self.assertEqual(frac(calm['p_value']), Fraction(1, 1))
        self.assertLessEqual(frac(active['p_value']), RAREST_TAIL)
        self.assertGreater(frac(calm['p_value']), RAREST_TAIL)

    def test_statistic_sums_squared_net_difference_over_effective_pairs(self):
        row = lamp_verification(self.loop, self.catalog, 'mist')
        self.assertEqual(frac(row['statistic']), Fraction(12, 1))
        self.assertEqual([entry['calls'] for entry in row['directions']],
                         [['bird', 'fish'], ['bird', 'leaf'], ['fish', 'leaf']])
        for entry in row['directions']:
            self.assertEqual(frac(entry['term']), Fraction(entry['difference'] ** 2, entry['changed']))

    def test_tail_includes_equal_outcomes_and_all_swap_choices(self):
        row = lamp_verification(self.loop, self.catalog, 'mist')
        sizes = [entry['changed'] for entry in row['directions']]
        distribution = swap_distribution(sizes)
        self.assertEqual(sum(distribution.values()), row['configurations'])
        self.assertEqual(row['configurations'], 2 ** 12)
        tail = sum(count for value, count in distribution.items() if value >= frac(row['statistic']))
        self.assertEqual(Fraction(tail, row['configurations']), frac(row['p_value']))
        single = bucket_term_distribution(4)
        self.assertEqual(sum(single.values()), 16)
        self.assertEqual(single[Fraction(0)], 6)

    def test_same_call_pairs_remain_in_review_but_never_enter_ratio(self):
        same_only = Review('same', tuple(pair for pair in self.loop.viewings if pair.first == pair.second), ())
        row = lamp_verification(same_only, self.catalog, 'mist')
        self.assertEqual(row['window']['changed'], 0)
        self.assertEqual(row['window']['same'], 4)
        self.assertEqual(row['configurations'], 1)
        self.assertEqual(row['directions'], [])
        self.assertEqual(frac(row['p_value']), Fraction(1, 1))
        self.assertIn('below-minimum', row['reasons'])

    def test_window_bounds_are_eight_through_twenty_four(self):
        first = self.loop.viewings[0]
        small = Review('small', tuple(replace(first, trial=f's{i}') for i in range(7)), ())
        full = Review('full', tuple(replace(first, trial=f'f{i}') for i in range(24)), ())
        overflow = Review('overflow', tuple(replace(first, trial=f'o{i}') for i in range(25)), ())
        self.assertEqual(lamp_verification(small, self.catalog, 'mist')['reasons'], ['below-minimum'])
        self.assertTrue(lamp_verification(full, self.catalog, 'mist')['window']['in_window'])
        self.assertIn('above-maximum', lamp_verification(overflow, self.catalog, 'mist')['reasons'])

    def test_fixed_lamp_never_qualifies_even_with_changed_pairs(self):
        extra = replace(self.loop.viewings[0], lamp='fixed', swappable=False)
        review = replace(self.loop, viewings=(extra,))
        row = lamp_verification(review, self.catalog, 'fixed')
        self.assertIsNone(row['p_value'])
        self.assertIn('fixed-lamp', row['reasons'])
        self.assertEqual(row['status'], 'pending')

    def test_support_keeps_slip_index_and_exclusions_stay_traceable(self):
        row = lamp_verification(self.loop, self.catalog, 'mist')
        supported = {pair['trial']: pair for pair in row['support']}
        self.assertEqual(supported['p01']['first_slips'], ['p01-w', 'p01-wb'])
        self.assertEqual(supported['p01']['second_slips'], ['p01-l'])
        reasons = {entry['reason'] for entry in row['excluded']}
        self.assertEqual(reasons, {'blank-call', 'missing-backing', 'multiple-calls'})
        # repeated same-side copies add no extra pair or swap vote
        self.assertEqual(len(row['support']), 12)

    def test_scene_level_approval_is_keyed_by_lamp_only(self):
        verification = scene_verification(self.loop, self.catalog)
        approved = approved_lamps(verification)
        self.assertEqual(set(approved), {'mist'})
        calm = approved_lamps(scene_verification(self.quiet, self.catalog))
        self.assertEqual(calm, {})
        # another lamp's evidence cannot be borrowed
        self.assertNotIn('fixed', approved)

    def test_mild_directional_bias_in_window_still_pends(self):
        # eight changed pairs with one reversed pair gives a non-rare tail
        base = self.loop.viewings[0]
        flipped = replace(base, first=base.second, second=base.first)
        viewings = tuple(replace(base, trial=f't{i}') for i in range(7)) + (
            replace(flipped, trial='t7'),)
        review = Review('mild', viewings, ())
        row = lamp_verification(review, self.catalog, 'mist')
        self.assertEqual(row['window']['changed'], 8)
        self.assertGreater(frac(row['p_value']), RAREST_TAIL)
        self.assertEqual(row['reasons'], ['direction-not-rare'])


if __name__ == '__main__':
    unittest.main()
