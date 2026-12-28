"""Makes the two handwriting fonts of the writing lessons
(flaskblog/static/vendor/propys) from Great Vibes and Marck Script, and
flaskblog/langsites/data/hands.json: how high their letters are and how far
each reaches (langsites/hands.py).

Both draw some letters otherwise than a Ukrainian school does (І with a dot,
ґ like a Latin r), so those are redrawn here from the font's own parts. Ь is left out: both have it like Ъ, and no word begins
with it. The result keeps only Ukrainian and has no layout features: a browser
would use them and a PDF would not. The names are new, as the Open Font
License asks of a changed font.

    pip install fonttools
    python scripts/handwriting_fonts.py <folder with GreatVibes-Regular.ttf
        and MarckScript-Regular.ttf from github.com/google/fonts/tree/main/ofl>
"""

import json
import math
import os
import sys

from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'flaskblog', 'static', 'vendor', 'propys')
MEASURES = os.path.join(ROOT, 'flaskblog', 'langsites', 'data', 'hands.json')
LETTERS = 'абвгґдеєжзиіїйклмнопрстуфхцчшщьюя'
CHARS = LETTERS + LETTERS.upper().replace('Ь', '') + '0123456789 .,:;!?-–—’\'"«»()'


def contours(font, name):
    """The contours of a glyph, each a list of pen commands."""
    pen = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    out = [[]]
    for command in pen.value:
        out[-1].append(command)
        if command[0] in ('closePath', 'endPath'):
            out.append([])
    return out[:-1]


def height(contour):
    ys = [point[1] for _name, points in contour for point in points if point]
    return min(ys), max(ys)


def tick(start, end, wide, narrow):
    """A short stroke with round ends, *wide* at its start."""
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    side = (-math.sin(angle), math.cos(angle))
    ahead = (math.cos(angle), math.sin(angle))

    def at(point, half, forward=0):
        return (round(point[0] + side[0] * half + ahead[0] * forward), round(point[1] + side[1] * half + ahead[1] * forward))
    a, b = wide / 2, narrow / 2
    return [('moveTo', (at(start, a),)), ('lineTo', (at(end, b),)),
            ('qCurveTo', (at(end, b, b), at(end, -b, b), at(end, -b))), ('lineTo', (at(start, -a),)),
            ('qCurveTo', (at(start, -a, -a), at(start, a, -a), at(start, a))), ('closePath', ())]


def exit_stroke(start, corner, end, wide=15):
    """The thin line that leads from a letter to the next one."""
    line = []
    for step in range(9):
        t = step / 8
        x, y = (((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c) for a, b, c in zip(start, corner, end))
        dx, dy = ((1 - t) * (b - a) + t * (c - b) for a, b, c in zip(start, corner, end))
        long = math.hypot(dx, dy)
        line.append((x, y, -dy / long * wide / 2, dx / long * wide / 2))
    points = [(round(x + a), round(y + b)) for x, y, a, b in line] + [(round(x - a), round(y - b)) for x, y, a, b in reversed(line)]
    return [('moveTo', (points[0],))] + [('lineTo', (point,)) for point in points[1:]] + [('closePath', ())]


def put(font, char, parts, advance):
    """Draw *char* anew from contours."""
    name = font.getBestCmap()[ord(char)]
    pen = TTGlyphPen(None)
    for contour in parts:
        for command, points in contour:
            getattr(pen, command)(*points)
    glyph = pen.glyph()
    font['glyf'][name] = glyph
    glyph.recalcBounds(font['glyf'])
    font['hmtx'][name] = (advance, glyph.xMin)


def of(font, char, spare=None, less=0):
    name = spare or font.getBestCmap()[ord(char)]
    return contours(font, name), font['hmtx'][name][0] - less


def space(font, advance):
    font['hmtx'][font.getBestCmap()[ord(' ')]] = (advance, 0)


def joined(font):
    """Great Vibes: letters joined, large loops in the capitals."""
    parts, advance = of(font, 'І')
    put(font, 'І', [part for part in parts if height(part)[0] < 850], advance)
    put(font, 'д', *of(font, 'д', 'uni0434.ALT'))
    parts, advance = of(font, 'т')
    put(font, 'т', [part for part in parts if height(part)[0] < 300], advance)
    parts, advance = of(font, 'ш')
    put(font, 'ш', [part for part in parts if height(part)[1] > 100], advance)
    parts, advance = of(font, 'г')
    put(font, 'ґ', parts + [tick(TICKS['joined'][0], TICKS['joined'][1], 22, 32)], advance)
    space(font, 270)
    for char, (start, corner) in EXITS.items():  # these four stood apart from the next letter
        parts, advance = of(font, char)
        advance += 25
        put(font, char, parts + [exit_stroke(start, corner, (advance + 68, 190))], advance)
    parts, advance = of(font, 'Г')
    put(font, 'Ґ', parts + [tick(TICKS['joined'][2], TICKS['joined'][3], 20, 34)], advance)


def plain(font):
    """Marck Script: letters apart, simple capitals."""
    parts, advance = of(font, 'г')
    put(font, 'ґ', parts + [tick(TICKS['plain'][0], TICKS['plain'][1], 50, 56)], advance)
    parts, _advance = of(font, '’')  # stands on the letter after it
    put(font, '’', [[(name, tuple((x + 60, y) for x, y in points)) for name, points in part] for part in parts], 170)
    put(font, 'О', *of(font, 'О', less=100))  # else a gap: "О лена"
    space(font, 330)


# Where the line to the next letter leaves the bowl, and where it turns up.
EXITS = {'б': ((140, 9), (275, 4)), 'в': ((150, 9), (290, 4)), 'р': ((170, 9), (310, 8)), 'ф': ((345, 9), (490, 8))}
# Where the upturn of ґ and Ґ begins and ends.
TICKS = {'joined': ((258, 338), (372, 470), (1396, 628), (1440, 790)), 'plain': ((262, 358), (388, 498))}


def make(source, change, family):
    font = TTFont(source)
    change(font)
    for record in list(font['name'].names):
        text = {1: family, 3: family + ' 1.0', 4: family, 6: family.replace(' ', ''),
                16: family}.get(record.nameID)
        if text:
            font['name'].setName(text, record.nameID, record.platformID, record.platEncID, record.langID)
        elif record.nameID not in (0, 2, 5, 13, 14):
            font['name'].removeNames(nameID=record.nameID)
    options = subset.Options(layout_features=[], name_IDs=['*'], name_languages=['*'], hinting=False, notdef_outline=True)
    options.drop_tables += ['GSUB', 'GPOS', 'GDEF', 'kern', 'DSIG']
    cut = subset.Subsetter(options)
    cut.populate(text=CHARS)
    cut.subset(font)
    missing = [char for char in CHARS if ord(char) not in font.getBestCmap()]
    path = os.path.join(OUT, family.replace(' ', '') + '.ttf')
    font.save(path)
    print(path, os.path.getsize(path), 'missing:', missing)
    font = TTFont(path)
    glyphs, names = font['glyf'], font.getBestCmap()
    letters = {}
    for char in CHARS:
        glyph = glyphs[names[ord(char)]]
        letters[char] = [getattr(glyph, 'xMin', 0), getattr(glyph, 'xMax', 0), font['hmtx'][names[ord(char)]][0]]
    return {'capital': glyphs[names[ord('П')]].yMax, 'small': glyphs[names[ord('п')]].yMax, 'letters': letters}


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    measures = {
        'joined': make(os.path.join(sys.argv[1], 'GreatVibes-Regular.ttf'), joined, 'Propys Joined'),
        'plain': make(os.path.join(sys.argv[1], 'MarckScript-Regular.ttf'), plain, 'Propys Plain')}
    with open(MEASURES, 'w', encoding='utf-8') as out:
        json.dump(measures, out, ensure_ascii=False)
        out.write('\n')
