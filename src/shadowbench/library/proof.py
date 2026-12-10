"""Print the reusable masters on gridded proof sheets."""
from ..library import BenchError, identifier


def proof_page(catalog, prefix='', columns=2):
    if type(columns) is not int or not 1 <= columns <= 4:
        raise BenchError('a proof row requires one to four columns')
    if not isinstance(prefix, str):
        raise BenchError('a proof prefix must be text')
    if prefix:
        identifier(prefix)
    masters = [glyph for key, glyph in sorted(catalog.glyphs.items()) if key.startswith(prefix)]
    span = max([catalog.width + 2, *(len(glyph.key) + 2 for glyph in masters)])
    lines = []
    for offset in range(0, len(masters), columns):
        section = masters[offset:offset + columns]
        lines.append(' | '.join(glyph.key.ljust(span) for glyph in section).rstrip())
        columns_ink = [_boxed(glyph, catalog) for glyph in section]
        for row in zip(*columns_ink):
            lines.append(' | '.join(cell.ljust(span) for cell in row).rstrip())
        if offset + columns < len(masters):
            lines.append('')
    return {'book': catalog.key, 'edition': catalog.digest(), 'printed': len(masters), 'page': '\n'.join(lines)}


def _boxed(glyph, catalog):
    cap = '+' + '-' * catalog.width + '+'
    drawing = glyph.preview(catalog.width, catalog.height)
    return [cap, *['|' + entry + '|' for entry in drawing.splitlines()], cap]
