"""Small replay probes with the production sample sheets."""
from dataclasses import replace
from math import ceil
import random
from time import perf_counter
import tracemalloc

from .operator import file_json
from ..library import Catalog
from ..numbers import direction_ledger
from ..numbers import summarize
from ..readings import Review
from ..readings import Sheet, decode_stream


def clip_for_probe(samples):
    catalog = Catalog.read(file_json(samples / 'book.json'))
    with (samples / 'loop.ndjson').open(encoding='utf-8') as entries:
        sheet = decode_stream(entries, catalog)
    return sheet, catalog


def fuzz(samples, repeat, seed):
    sheet, catalog = clip_for_probe(samples)
    reference = Review.build(sheet, catalog)
    expected = reference.wire()
    rng = random.Random(seed)
    for _ in range(repeat):
        document = sheet.wire()
        slips = document['reads']
        slips.extend(rng.sample(slips, rng.randrange(len(slips) + 1)))
        rng.shuffle(slips)
        actual = Review.build(Sheet.read(document, catalog), catalog)
        if actual.wire() != expected:
            raise AssertionError('reordering and resending changed the clerk review')
    return {'passes': repeat, 'seed': seed, 'valid_trials': len(reference.viewings)}


def bench(samples, repeat, scale=8):
    sheet, catalog = clip_for_probe(samples)
    rows = tuple(replace(row, slip=f'{number}-{row.slip}', trial=f'{number}-{row.trial}')
                 for number in range(scale) for row in sheet.reads)
    loaded = replace(sheet, reads=rows)
    timings = []
    tracemalloc.start()
    try:
        for _ in range(repeat):
            start = perf_counter()
            review = Review.build(loaded, catalog)
            rollup = summarize(review, catalog)
            ledger = direction_ledger(review, catalog)
            timings.append(perf_counter() - start)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    duration = sum(timings)
    return {'iterations': repeat, 'seconds': round(duration, 6), 'pairs': rollup['pairs'],
            'lamps': len(ledger), 'slips': len(rows), 'peak_bytes': peak,
            'slips_per_second': round(repeat * len(rows) / duration, 2),
            'p95_ms': round(sorted(timings)[ceil(0.95 * repeat) - 1] * 1000, 4),
            'distinct_calls': sum(len(row['directions']) for row in ledger)}
