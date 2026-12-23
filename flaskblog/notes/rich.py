"""Notes with tables, colours and highlights: the HTML of a note.

A note's HTML comes from the editor in the browser or from a model reading
a photo, so it is never trusted: ``clean`` keeps only text formatting,
lists, headings and tables (nh3, the Rust "ammonia" sanitiser), and of the
inline styles only a colour, a highlight, the alignment and, in tables, the
widths of columns and the vertical alignment of cells. Colours are
moved to the nearest of a few that read well on both themes; black and
white ink become no colour (the theme's own), so that a page written in
black is not black on the dark theme.

``plain`` gives the text of the HTML for the search and the list of notes;
``from_text`` the HTML of a note kept as plain text (rows written
"a | b | c" become a table).
"""

import html as html_lib
import re

import nh3

# Text colours and highlights a note may have (the editor offers the same).
COLOURS = ('#e53935', '#f57c00', '#43a047', '#1e88e5', '#8e24aa', '#78909c')
HIGHLIGHTS = ('#fff176', '#a5d6a7', '#90caf9', '#f48fb1', '#ffcc80')
ALIGNS = ('left', 'center', 'right', 'justify')
VALIGNS = ('top', 'middle', 'bottom')
_SIZED = {'table', 'td', 'th'}
HTML_LENGTH = 200000

TAGS = {'p', 'div', 'br', 'h1', 'h2', 'h3', 'h4', 'strong', 'b', 'em', 'i', 'u', 's', 'del', 'sub', 'sup',
        'span', 'mark', 'ul', 'ol', 'li', 'blockquote', 'hr', 'table', 'thead', 'tbody', 'tfoot',
        'tr', 'th', 'td'}
ATTRIBUTES = {'*': {'style'}, 'td': {'colspan', 'rowspan'}, 'th': {'colspan', 'rowspan'},
              'ol': {'start'}}

_NAMED = {'black': (0, 0, 0), 'white': (255, 255, 255), 'red': (255, 0, 0), 'green': (0, 128, 0),
          'blue': (0, 0, 255), 'yellow': (255, 255, 0), 'orange': (255, 165, 0),
          'purple': (128, 0, 128), 'gray': (128, 128, 128), 'grey': (128, 128, 128),
          'pink': (255, 192, 203), 'brown': (165, 42, 42), 'navy': (0, 0, 128)}


def _rgb(value):
    """(r, g, b) of a CSS colour (#abc, #aabbcc, rgb(), rgba(), a few
    names), or None."""
    value = value.strip().lower()
    if value in _NAMED:
        return _NAMED[value]
    match = re.fullmatch(r'#([0-9a-f]{3}|[0-9a-f]{6})', value)
    if match:
        digits = match.group(1)
        if len(digits) == 3:
            digits = ''.join(letter * 2 for letter in digits)
        return tuple(int(digits[index:index + 2], 16) for index in (0, 2, 4))
    match = re.fullmatch(r'rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(,\s*[\d.]+\s*)?\)', value)
    if match:
        return tuple(min(255, int(part)) for part in match.groups()[:3])
    return None


def _nearest(rgb, choices):
    def far(choice):
        other = _rgb(choice)
        return sum((one - two) ** 2 for one, two in zip(rgb, other))
    return min(choices, key=far)


def _ink(rgb):
    """Whether a colour is the ordinary black (or white) of the page."""
    low, high = min(rgb), max(rgb)
    return high < 70 or low > 225


def _width(value):
    """A table's or a cell's width as the editor sets it ("33.3%", "120px"),
    or None."""
    match = re.fullmatch(r'(\d{1,4}(?:\.\d+)?)\s*(%|px)', value.lower())
    if not match:
        return None
    number, unit = float(match.group(1)), match.group(2)
    if not 0 < number <= (100 if unit == '%' else 2000):
        return None
    return '{:g}{}'.format(round(number, 2), unit)


def _style(tag, value):
    """Only a palette colour, a palette highlight, the alignment and, in a
    table, widths and the vertical alignment."""
    kept = {}
    for part in value.split(';'):
        name, _sep, setting = part.partition(':')
        name, setting = name.strip().lower(), setting.strip()
        if name == 'color':
            rgb = _rgb(setting)
            if rgb and not _ink(rgb):
                kept['color'] = _nearest(rgb, COLOURS)
        elif name in ('background-color', 'background'):
            rgb = _rgb(setting)
            if rgb and not _ink(rgb):
                kept['background-color'] = _nearest(rgb, HIGHLIGHTS)
        elif name == 'text-align' and setting.lower() in ALIGNS:
            kept['text-align'] = setting.lower()
        elif name == 'vertical-align' and tag in ('td', 'th') and setting.lower() in VALIGNS:
            kept['vertical-align'] = setting.lower()
        elif name == 'width' and tag in _SIZED and _width(setting):
            kept['width'] = _width(setting)
    return '; '.join('{}: {}'.format(name, setting) for name, setting in kept.items()) or None


def _attribute(tag, name, value):
    if name == 'style':
        return _style(tag, value)
    if name in ('colspan', 'rowspan'):
        return value if value.isdigit() and 1 < int(value) <= 20 else None
    if name == 'start':
        return value if value.isdigit() and int(value) <= 10000 else None
    return None


def clean(html):
    """The note's HTML with nothing but what a note may hold ('' when it
    has no text)."""
    html = nh3.clean(str(html or ''), tags=TAGS, attributes=ATTRIBUTES, attribute_filter=_attribute,
                     clean_content_tags={'script', 'style'}, strip_comments=True, link_rel=None)
    return html.strip() if plain(html) else ''


_BREAKS = re.compile(r'</(p|div|h[1-4]|li|blockquote|tr|table|ul|ol)>|<br\s*/?>|<hr\s*/?>', re.I)


def plain(html):
    """The text of a note's HTML: a line a paragraph or a table row, the
    cells of a row separated by " | "."""
    text = re.sub(r'</t[dh]>\s*<t[dh][^>]*>', ' | ', str(html or ''), flags=re.I)
    text = _BREAKS.sub('\n', text)
    text = html_lib.unescape(re.sub(r'<[^>]+>', '', text))
    lines = (' '.join(line.split()) for line in text.split('\n'))
    return '\n'.join(line for line in lines if line.replace('|', '').strip())


def from_text(text):
    """The HTML of a note kept as plain text: a paragraph a line, rows
    written "a | b | c" (as photos were read before) a table."""
    parts, rows = [], []

    def table():
        if rows:
            width = max(len(row) for row in rows)
            parts.append('<table><tbody>' + ''.join(
                '<tr>' + ''.join('<td>{}</td>'.format(html_lib.escape(cell)) for cell in row)
                + '<td></td>' * (width - len(row)) + '</tr>' for row in rows) + '</tbody></table>')
            rows.clear()

    for line in str(text or '').replace('\r\n', '\n').split('\n'):
        if ' | ' in line:
            rows.append([cell.strip() for cell in line.split(' | ')])
            continue
        table()
        if line.strip():
            parts.append('<p>{}</p>'.format(html_lib.escape(line.strip())))
    table()
    return ''.join(parts)
