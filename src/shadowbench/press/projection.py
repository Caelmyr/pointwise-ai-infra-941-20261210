"""Produce a printable copy of the actual paper received at a bench."""
from ..library import BenchError, points


def draw_face(face, width, height):
    grid = [['·'] * width for _ in range(height)]
    for mark in points(face['marks'], width, height):
        grid[mark.y][mark.x] = '■'
    columns = '  ' + ' '.join(str(index % 10) for index in range(width))
    rows = [f'{index % 10} ' + ' '.join(line) for index, line in enumerate(grid)]
    return '\n'.join([f'{face["backing"]} / {face["glyph"]}', columns, *rows])


def print_receipt(outcome, card):
    product = outcome['product']
    if product is None:
        raise BenchError('the bench has no approved print to copy')
    if product['format'] == 'single-outline':
        sheets = [product['outline']]
        separators = []
    elif product['format'] == 'backing-reenactment':
        sheets = [product['from'], product['to']]
        first = len(product['visible_on_first'])
        second = len(product['visible_on_second'])
        separators = [f'Change backing. Visible only on first: {first}. Visible only on second: {second}.']
    else:
        raise BenchError('unrecognized pressure print format')
    pages = [draw_face(sheet, card.width, card.height) for sheet in sheets]
    appendix = [f'{outcome["envelope"]}/{card.number} · {outcome["receipt"]}']
    for index, page in enumerate(pages):
        appendix.append(page)
        if index < len(separators):
            appendix.append(separators[index])
    return {'receipt': outcome['receipt'], 'pages': len(pages), 'copy': '\n\n'.join(appendix)}


def overlay_draft(pull, card):
    """Show incoming marks and the issued face together for manual alignment."""
    if len(pull.impressions) != len(card.faces):
        raise BenchError('the incoming draft and issued card have different face counts')
    rows = []
    for master, impression, backing in zip(card.faces, pull.impressions, card.backing):
        if impression.glyph != master.key or impression.backing != backing:
            raise BenchError('the incoming face labels do not match the issued order')
        issued = set(master.marks)
        received = set(impression.marks)
        sketch = [['.'] * card.width for _ in range(card.height)]
        for point in issued | received:
            if point in issued and point in received:
                symbol = 'x'
            elif point in issued:
                symbol = '+'
            else:
                symbol = '-'
            sketch[point.y][point.x] = symbol
        rows.append({'backing': backing, 'glyph': master.key,
                     'drawing': '\n'.join(''.join(line) for line in sketch)})
    return {'receipt': pull.receipt, 'card': card.number, 'faces': rows,
            'legend': {'x': 'both', '+': 'issued', '-': 'received', '.': 'empty'}}
