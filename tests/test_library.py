import unittest

from shadowbench.library.catalog import Catalog, Lamp
from shadowbench.library.glyphs import BenchError, Point, identifier, points
from shadowbench.library.proof import proof_page

from tests.support import sample_book, source


class TestLibrary(unittest.TestCase):
    def test_catalog_hash_ignores_glyph_lamp_and_point_reordering(self):
        data = source('book.json')
        expected = Catalog.read(data)
        data['glyphs'].reverse()
        data['lamps'].reverse()
        for glyph in data['glyphs']:
            glyph['marks'].reverse()
        actual = Catalog.read(data)
        self.assertEqual(actual.digest(), expected.digest())
        self.assertEqual(actual.wire(), expected.wire())

    def test_coordinate_change_has_a_new_edition_with_same_count(self):
        data = source('book.json')
        expected = Catalog.read(data)
        data['glyphs'][0]['marks'][-1] = [0, 0]
        changed = Catalog.read(data)
        self.assertNotEqual(changed.digest(), expected.digest())
        self.assertEqual(len(changed.glyph('fish').marks), len(expected.glyph('fish').marks))

    def test_outer_sheet_and_duplicate_coordinate_errors(self):
        with self.assertRaisesRegex(BenchError, 'outside'):
            Point.parse([6, 2], 6, 5)
        with self.assertRaisesRegex(BenchError, 'repeats'):
            points([[0, 0], [0, 0]], 6, 5)
        with self.assertRaisesRegex(BenchError, 'integers'):
            Point.parse([False, 2], 6, 5)
        self.assertEqual(Point.parse([5, 4], 6, 5).wire(), [5, 4])

    def test_unknown_label_and_bad_dimensions(self):
        catalog = sample_book()
        with self.assertRaisesRegex(BenchError, 'is not in'):
            catalog.glyph('mist')
        with self.assertRaisesRegex(BenchError, 'labels require'):
            identifier('Café')
        raw = source('book.json')
        raw['height'] = 100
        with self.assertRaisesRegex(BenchError, 'grid side'):
            Catalog.read(raw)

    def test_distinct_backings_and_exact_positions(self):
        with self.assertRaisesRegex(BenchError, 'distinct'):
            Lamp.read({'key': 'a', 'first': 'gold', 'second': 'gold', 'swappable': True})
        lamp = sample_book().lamp('mist')
        self.assertEqual((lamp.position('white'), lamp.position('linen')), (0, 1))
        with self.assertRaisesRegex(BenchError, 'unknown backing'):
            lamp.position('red')

    def test_proof_renders_matched_faces_and_empty_selection(self):
        catalog = sample_book()
        page = proof_page(catalog, 'f')
        self.assertEqual(page['printed'], 1)
        self.assertEqual(page['page'].count('#'), 3)
        self.assertNotIn('bird', page['page'])
        self.assertEqual(proof_page(catalog, 'no')['page'], '')
        with self.assertRaisesRegex(BenchError, 'one to four'):
            proof_page(catalog, columns=0)

    def test_duplicate_catalog_rows_fail_even_when_identical(self):
        raw = source('book.json')
        raw['glyphs'].append(raw['glyphs'][0])
        with self.assertRaisesRegex(BenchError, 'duplicate glyphs'):
            Catalog.read(raw)
