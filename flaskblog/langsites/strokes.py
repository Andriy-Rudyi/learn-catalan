"""Ukrainian printed letters as strokes, in the order one writes them.

For the writing lessons (content.json, "sheet") and their practice sheets:
a font only has the outline of a letter, not where the pen starts nor which
way it goes. Each stroke is a small SVG path (M, L and C, absolute); a
capital is 100 high from y 0 to the line at y 100, a small letter begins at
y 35, tails go below 100. ``letter`` gives the strokes and the width.
"""

import math
import re


def _arc(cx, cy, rx, ry, start, end):
    """Curves along an ellipse, in degrees: 0 right, 90 top, going anticlockwise when end > start."""
    parts = max(1, int(math.ceil(abs(end - start) / 90.0)))
    step = math.radians((end - start) / parts)
    k = 4 / 3.0 * math.tan(step / 4)
    out, a = [], math.radians(start)
    for _n in range(parts):
        b = a + step
        points = [(cx + rx * (math.cos(a) - k * math.sin(a)), cy - ry * (math.sin(a) + k * math.cos(a))),
                  (cx + rx * (math.cos(b) + k * math.sin(b)), cy - ry * (math.sin(b) - k * math.cos(b))),
                  (cx + rx * math.cos(b), cy - ry * math.sin(b))]
        out.append('C' + ' '.join('{:.1f} {:.1f}'.format(*point) for point in points))
        a = b
    return ''.join(out)


def _from(cx, cy, rx, ry, start, end):
    a = math.radians(start)
    return 'M{:.1f} {:.1f}'.format(cx + rx * math.cos(a), cy - ry * math.sin(a)) + _arc(cx, cy, rx, ry, start, end)


def _bowl(x, top, bottom, right):
    """From a post at x to the right and back to it, as in Р, Ь or В."""
    ry = (bottom - top) / 2.0
    flat = right - ry * .95
    return 'M{0} {1}L{2:.1f} {1}'.format(x, top, flat) + _arc(flat, top + ry, right - flat, ry, 90, -90) + 'L{} {}'.format(x, bottom)


_BREVE = 'M{0} -22C{1} -6 {2} -6 {3} -22'


def _dot(x, y):
    return 'M{0} {1}L{0} {2}'.format(x, y, y + 1)


CAPITALS = {
    'А': (76, ['M38 0L0 100', 'M38 0L76 100', 'M13 66L63 66']),
    'Б': (58, ['M0 0L0 100', 'M0 0L52 0', _bowl(0, 44, 100, 58)]),
    'В': (60, ['M0 0L0 100', _bowl(0, 0, 47, 52), _bowl(0, 47, 100, 60)]),
    'Г': (50, ['M0 0L0 100', 'M0 0L50 0']),
    'Ґ': (52, ['M0 0L0 100', 'M0 0L52 0L52 -17']),
    'Д': (84, ['M26 0C26 50 24 82 12 100', 'M26 0L68 0L68 100', 'M0 120L0 100L84 100L84 120']),
    'Е': (52, ['M0 0L0 100', 'M0 0L52 0', 'M0 49L44 49', 'M0 100L52 100']),
    'Є': (66, [_from(42, 50, 42, 50, 48, 312), 'M2 49L48 49']),
    'Ж': (100, ['M4 0L42 48L0 100', 'M50 0L50 100', 'M96 0L58 48L100 100']),
    'З': (56, ['M2 14' + 'C10 3 18 0 27 0' + _arc(27, 23, 24, 23, 90, -90) + 'L20 46', 'M27 46' + _arc(27, 73, 29, 27, 90, -90) + 'C16 100 7 96 0 85']),
    'И': (66, ['M0 0L0 100', 'M0 100L66 0', 'M66 0L66 100']),
    'І': (10, ['M5 0L5 100']),
    'Ї': (34, ['M17 0L17 100', _dot(4, -18), _dot(30, -18)]),
    'Й': (66, ['M0 0L0 100', 'M0 100L66 0', 'M66 0L66 100', _BREVE.format(16, 22, 44, 50)]),
    'К': (60, ['M0 0L0 100', 'M56 0L0 56', 'M22 36L60 100']),
    'Л': (68, ['M18 0C18 58 17 100 0 100', 'M18 0L68 0L68 100']),
    'М': (84, ['M0 100L0 0', 'M0 0L42 74L84 0', 'M84 0L84 100']),
    'Н': (66, ['M0 0L0 100', 'M66 0L66 100', 'M0 49L66 49']),
    'О': (84, [_from(42, 50, 42, 50, 90, 450)]),
    'П': (64, ['M0 0L0 100', 'M0 0L64 0L64 100']),
    'Р': (56, ['M0 0L0 100', _bowl(0, 0, 54, 56)]),
    'С': (72, [_from(44, 50, 44, 50, 48, 312)]),
    'Т': (68, ['M0 0L68 0', 'M34 0L34 100']),
    'У': (66, ['M0 0L34 60', 'M66 0L30 76C22 93 14 101 3 99']),
    'Ф': (88, ['M44 -6L44 106', _from(44, 47, 44, 33, 90, 450)]),
    'Х': (66, ['M0 0L66 100', 'M66 0L0 100']),
    'Ц': (76, ['M0 0L0 100L76 100L76 120', 'M62 0L62 100']),
    'Ч': (60, ['M0 0L0 28C0 48 12 57 30 57C42 57 52 54 60 49', 'M60 0L60 100']),
    'Ш': (92, ['M0 0L0 100L92 100', 'M46 0L46 100', 'M92 0L92 100']),
    'Щ': (106, ['M0 0L0 100L106 100L106 120', 'M46 0L46 100', 'M92 0L92 100']),
    'Ь': (56, ['M0 0L0 100', _bowl(0, 44, 100, 56)]),
    'Ю': (112, ['M0 0L0 100', 'M0 49L32 49', _from(72, 50, 40, 50, 90, 450)]),
    'Я': (58, ['M58 0L58 100', 'M58 0L29 0' + _arc(29, 27, 29, 27, 90, 270) + 'L58 54', 'M30 54L0 100']),
}
_NUMBER = re.compile(r'-?\d+(?:\.\d+)?')


def _small(strokes, wide=.72):
    """A capital made small: 65 high, standing on the line."""
    def path(stroke):
        place = [0]

        def number(match):
            place[0] += 1
            value = float(match.group())
            if place[0] % 2:
                value *= wide
            else:
                value = 35 + value * .65 if value <= 100 else value
            return '{:.1f}'.format(value).rstrip('0').rstrip('.')
        return _NUMBER.sub(number, stroke)
    return [path(stroke) for stroke in strokes]


def _all():
    letters = dict(CAPITALS)
    for capital in 'ВГҐДЄЖЗИЙКЛМНОПСТХЦЧШЩЬЮЯ':
        width, strokes = CAPITALS[capital]
        letters[capital.lower()] = (width * .72, _small(strokes))
    letters.update({
        'а': (52, [_from(26, 67.5, 26, 32.5, 45, 315), 'M52 35L52 100']),
        'б': (54, ['M50 0C34 8 0 6 0 66' + _arc(27, 67.5, 27, 32.5, 180, 540)]),
        'е': (54, ['M1 65L53 65' + _arc(27, 67.5, 26.5, 32.5, 5, 318)]),
        'і': (10, ['M5 35L5 100', _dot(5, 12)]),
        'ї': (28, ['M14 35L14 100', _dot(3, 14), _dot(25, 14)]),
        'й': (47.5, _small(CAPITALS['Й'][1][:3]) + ['M11 10C15 23 32 23 36 10']),
        'р': (52, ['M0 35L0 132', 'M0 48' + 'C6 39 14 35 25 35' + _arc(25, 67.5, 27, 32.5, 90, -90) + 'C14 100 6 96 0 87']),
        'у': (48, ['M0 35L25 92', 'M48 35L22 108C16 124 9 132 -3 130']),
        'ф': (68, ['M34 2L34 132', _from(34, 67.5, 34, 32.5, 90, 450)]),
    })
    return letters


LETTERS = _all()


def letter(char):
    """(width, [stroke, ...]) of a letter, or None for one that has no strokes here."""
    return LETTERS.get(char)


def points(path):
    """The path as commands for a PDF: [('M', x, y), ('L', x, y), ('C', x1, y1, x2, y2, x, y)]."""
    out = []
    for command, numbers in re.findall(r'([MLC])([^MLC]*)', path):
        values = [float(number) for number in _NUMBER.findall(numbers)]
        size = 6 if command == 'C' else 2
        for at in range(0, len(values), size):
            out.append((command,) + tuple(values[at:at + size]))
    return out


def start(path):
    """Where a stroke begins and the way the pen goes there: (x, y, angle in degrees, 0 right, 90 down)."""
    line = points(path)
    x, y = line[0][1:3]
    for step in line[1:]:
        for at in range(1, len(step), 2):
            dx, dy = step[at] - x, step[at + 1] - y
            if abs(dx) + abs(dy) > .5:
                return x, y, math.degrees(math.atan2(dy, dx))
    return x, y, 90.0


def marks(strokes):
    """Where the number of each stroke stands: [(x, y, angle or None for a
    dot)]. Two strokes that begin at one point (А, Г) have their numbers a
    little way along, so that both are seen."""
    begin = [start(stroke) for stroke in strokes]
    out = []
    for index, (x, y, angle) in enumerate(begin):
        near = [other[2] for at, other in enumerate(begin)
                if at != index and abs(x - other[0]) + abs(y - other[1]) < 18]
        if near:  # the closer the two ways, the further along
            between = min(abs((angle - other + 180) % 360 - 180) for other in near)
            along = min(24, max(13, 7.6 / max(.2, math.sin(math.radians(between / 2)))))
            x += along * math.cos(math.radians(angle))
            y += along * math.sin(math.radians(angle))
        line = points(strokes[index])
        dot = len(line) == 2 and abs(line[0][1] - line[1][1]) + abs(line[0][2] - line[1][2]) < 3
        out.append((round(x, 1), round(y, 1), None if dot else round(angle, 1)))
    return out
