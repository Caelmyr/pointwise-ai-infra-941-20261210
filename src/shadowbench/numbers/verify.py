"""Classroom backing-swap check for directional misrecognition.

For a lamp whose two backings may be exchanged, each complete physical pair
keeps both calls.  Under the classroom convention the two backing identities
could have been swapped independently inside every pair, which would reverse
that pair's direction.  Pairs whose two calls agree stay in the ordinary
statistics but carry no directional information and never enter the ratio.

Changed pairs are bucketed by their unordered pair of call names.  Bucket ``b``
holds ``n_b`` effective changed pairs and has net direction ``d_b``.  The lamp
statistic is ``sum(d_b**2 / n_b)`` and its exact tail is enumerated over the
``2**n`` independent within-pair swap choices.
"""
from collections import defaultdict
from fractions import Fraction
from math import comb


MIN_CHANGED = 8
MAX_CHANGED = 24
RAREST_TAIL = Fraction(1, 20)


def fraction_wire(value):
    return {'n': value.numerator, 'd': value.denominator}


def bucket_term_distribution(size):
    """Distribution of S**2/n for one bucket of n independent pair swaps."""
    terms = defaultdict(int)
    for low_first in range(size + 1):
        signed = 2 * low_first - size
        terms[Fraction(signed * signed, size)] += comb(size, low_first)
    return dict(terms)


def swap_distribution(sizes):
    """Exact count of swap configurations for each value of the lamp statistic."""
    distribution = {Fraction(0): 1}
    for size in sizes:
        additions = bucket_term_distribution(size)
        merged = defaultdict(int)
        for value, count in distribution.items():
            for extra, extra_count in additions.items():
                merged[value + extra] += count * extra_count
        distribution = dict(merged)
    return distribution


def _collect(review, lamp):
    buckets = {}
    support = []
    same = 0
    for pair in review.at_lamp(lamp.key):
        if pair.first == pair.second:
            same += 1
            continue
        low, high = sorted((pair.first, pair.second))
        bucket = buckets.setdefault((low, high), {'calls': [low, high], 'size': 0,
                                                  'low_to_high': [], 'high_to_low': []})
        bucket['size'] += 1
        chosen = bucket['low_to_high'] if pair.first == low else bucket['high_to_low']
        chosen.append(pair.trial)
        support.append(pair)
    return buckets, sorted(support, key=lambda pair: pair.trial), same


def lamp_verification(review, catalog, lamp_key):
    lamp = catalog.lamp(lamp_key)
    buckets, support, same = _collect(review, lamp)
    directions = []
    sizes = []
    observed = Fraction(0)
    for key in sorted(buckets):
        bucket = buckets[key]
        size = bucket['size']
        difference = len(bucket['low_to_high']) - len(bucket['high_to_low'])
        term = Fraction(difference * difference, size)
        observed += term
        sizes.append(size)
        directions.append({'calls': bucket['calls'], 'changed': size, 'difference': difference,
                           'term': fraction_wire(term),
                           'low_to_high': sorted(bucket['low_to_high']),
                           'high_to_low': sorted(bucket['high_to_low'])})
    changed = sum(sizes)
    configurations = 2 ** changed
    if lamp.swappable:
        distribution = swap_distribution(sizes)
        tail = sum(count for value, count in distribution.items() if value >= observed)
        p_value = Fraction(tail, configurations)
    else:
        p_value = None
    reasons = []
    if not lamp.swappable:
        reasons.append('fixed-lamp')
    if changed < MIN_CHANGED:
        reasons.append('below-minimum')
    elif changed > MAX_CHANGED:
        reasons.append('above-maximum')
    if p_value is not None and p_value > RAREST_TAIL:
        reasons.append('direction-not-rare')
    return {
        'lamp': lamp.key,
        'swappable': lamp.swappable,
        'window': {'min': MIN_CHANGED, 'max': MAX_CHANGED, 'changed': changed,
                   'same': same, 'in_window': MIN_CHANGED <= changed <= MAX_CHANGED},
        'directions': directions,
        'statistic': fraction_wire(observed),
        'configurations': configurations,
        'p_value': None if p_value is None else fraction_wire(p_value),
        'status': 'approved' if not reasons else 'pending',
        'reasons': reasons,
        'support': [pair.wire() for pair in support],
        'excluded': [entry.wire() for entry in review.exclusions if entry.lamp == lamp.key],
    }


def scene_verification(review, catalog):
    return [lamp_verification(review, catalog, key) for key in sorted(catalog.lamps)]


def approved_lamps(verification):
    return {row['lamp']: row for row in verification if row['status'] == 'approved'}
