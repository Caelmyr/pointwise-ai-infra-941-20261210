"""Locate excluded readings in the clerk's stack."""
from collections import Counter


def exception_sheet(review, lamp=None):
    entries = [entry for entry in review.exclusions if lamp is None or entry.lamp == lamp]
    by_lamp = Counter(exclusion.lamp for exclusion in entries)
    by_reason = Counter(exclusion.reason for exclusion in entries)
    return {'scene': review.scene, 'count': len(entries), 'by_lamp': dict(sorted(by_lamp.items())),
            'by_reason': dict(sorted(by_reason.items())), 'locations': [entry.wire() for entry in entries]}
