"""Lessons as PDF, laid out like a grammar workbook: the explanation on a
left page, the exercises on the right one, the answers apart.

The look is the site's: Inter, ink and greys instead of frames, hairlines,
rounded grey cards, one accent colour, room around everything.

Pure Python (ReportLab), so that neither Render nor the laptop needs system
libraries. Takes lessons in one neutral shape (source.py builds it from a
Catalan grammar unit or a section's lesson):

    {'number', 'title', 'level', 'subtitle',
     'blocks': [(kind, value)], 'exercises': [{instruction, items, numbered}]}

with blocks ('html', str) (a Catalan unit's explanation), ('paragraphs',
[str]), ('heading', str), ('text', [str]) (a passage in the language learnt),
('lines', [(speaker, words)]), ('table', {head, rows}), ('examples_heading',
None), ('examples', [(original, translation)]), ('mistakes', [(wrong,
right, why)]) and ('sheet', {style, letters or lines, words}) (letters to
trace, see _Letters).
"""

import io
import os
import re
from datetime import date
from unicodedata import combining
from xml.sax.saxutils import escape

import lxml.html
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFontFile
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, DocIf, Flowable, Frame, KeepTogether,
                                ListFlowable, ListItem, NextPageTemplate, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from flaskblog.langsites import hands, strokes

_FONTS = os.path.join(os.path.dirname(__file__), 'fonts')

INK = colors.HexColor('#1d1d1f')
SECONDARY = colors.HexColor('#6e6e73')
TERTIARY = colors.HexColor('#a1a1a6')
HAIRLINE = colors.HexColor('#e5e5ea')
FILL = colors.HexColor('#f5f5f7')
ACCENT = colors.HexColor('#2f7fe0')
GREEN = '#1f9d55'
RED = '#e5484d'

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 22 * mm

_registered = []


def _fonts():
    """Inter (the site's font) for the text; DejaVu Sans for the rare
    signs Inter lacks, put in by markup()."""
    if not _registered:
        for name, file in (('Inter', 'Inter-Regular'), ('Inter-SemiBold', 'Inter-SemiBold'),
                           ('Inter-Bold', 'Inter-Bold'), ('Inter-Italic', 'Inter-Italic'),
                           ('Inter-BoldItalic', 'Inter-BoldItalic'), ('DejaVu', 'DejaVuSans')):
            pdfmetrics.registerFont(TTFont(name, os.path.join(_FONTS, file + '.ttf')))
        for hand, path in hands.FILES.items():
            pdfmetrics.registerFont(TTFont('Hand-' + hand, path))
        pdfmetrics.registerFontFamily('Inter', normal='Inter', bold='Inter-SemiBold', italic='Inter-Italic',
                                      boldItalic='Inter-BoldItalic')
        _registered.append(set(TTFontFile(os.path.join(_FONTS, 'Inter-Regular.ttf')).charToGlyph))
    return _registered[0]


def markup(text):
    """*text* for a Paragraph: escaped, the signs Inter lacks in DejaVu."""
    inter = _fonts()
    out = []
    for char in escape(str(text or '')):
        # Inter places a stress mark by rules a PDF does not know: it would stand beside its letter.
        if ord(char) > 127 and (ord(char) not in inter or combining(char)):
            out.append('<font name="DejaVu">{}</font>'.format(char))
        else:
            out.append(char)
    return ''.join(out)


def _grey(text, color='#a1a1a6'):
    return '<font color="{}">{}</font>'.format(color, text)


def _styles():
    _fonts()
    base = ParagraphStyle('base', fontName='Inter', fontSize=10.5, leading=16, spaceAfter=7, textColor=INK)
    return {
        'base': base,
        'small': ParagraphStyle('small', parent=base, fontSize=9, leading=13.5, textColor=SECONDARY),
        'cell': ParagraphStyle('cell', parent=base, fontSize=9.5, leading=13.5, spaceAfter=0),
        'cell_head': ParagraphStyle('cell_head', parent=base, fontName='Inter-SemiBold', fontSize=8.5,
                                    leading=12, spaceAfter=0, textColor=SECONDARY),
        'muted_cell': ParagraphStyle('muted_cell', parent=base, fontSize=9.5, leading=13.5, spaceAfter=0,
                                     textColor=SECONDARY),
        'heading': ParagraphStyle('heading', parent=base, fontName='Inter-SemiBold', fontSize=13, leading=18,
                                  spaceBefore=12, spaceAfter=6, keepWithNext=1),
        'eyebrow': ParagraphStyle('eyebrow', parent=base, fontName='Inter-SemiBold', fontSize=8.5, leading=12,
                                  spaceAfter=6, textColor=ACCENT),
        'title': ParagraphStyle('title', parent=base, fontName='Inter-Bold', fontSize=24, leading=29,
                                spaceAfter=4),
        'subtitle': ParagraphStyle('subtitle', parent=base, fontSize=11, leading=15, textColor=SECONDARY,
                                   spaceAfter=0),
        'instruction': ParagraphStyle('instruction', parent=base, fontName='Inter-SemiBold', spaceBefore=10,
                                      spaceAfter=8, keepWithNext=1),
        'item': ParagraphStyle('item', parent=base, spaceAfter=0, leading=17),
        'item_number': ParagraphStyle('item_number', parent=base, spaceAfter=0, leading=17, textColor=TERTIARY,
                                      alignment=TA_RIGHT),
        'answer': ParagraphStyle('answer', parent=base, fontSize=9.5, leading=14.5, spaceAfter=4),
        'text': ParagraphStyle('text', parent=base, spaceAfter=4),
        'list_item': ParagraphStyle('list_item', parent=base, spaceAfter=3),
        'toc': ParagraphStyle('toc', parent=base, fontSize=10, leading=14, spaceAfter=0),
    }


# -- the explanation of a Catalan unit (simple HTML) -------------------------------------------

def _inline(element):
    """The text of *element* with its bold, italics and underlining."""
    tags = {'strong': 'b', 'b': 'b', 'em': 'i', 'i': 'i', 'u': 'u', 'sup': 'super', 'sub': 'sub'}
    parts = [markup(element.text)]
    for child in element:
        if child.tag == 'br':
            parts.append('<br/>')
        else:
            inner = _inline(child)
            tag = tags.get(child.tag)
            parts.append('<{0}>{1}</{0}>'.format(tag, inner) if tag and inner.strip() else inner)
        parts.append(markup(child.tail))
    return re.sub(r'\s+', ' ', ''.join(parts)).strip()


def _html_table(element, styles, width):
    rows = []
    head = 0
    for row in element.iter('tr'):
        cells = [cell for cell in row if cell.tag in ('td', 'th')]
        if not cells:
            continue
        if all(cell.tag == 'th' for cell in cells) and not rows:
            head = 1
        rows.append([Paragraph(_inline(cell), styles['cell_head'] if head and not rows else styles['cell'])
                     for cell in cells])
    return _table(rows, head, width)


def _html_blocks(html, styles, width):
    out = []
    loose = []
    for fragment in lxml.html.fragments_fromstring(html or ''):
        if isinstance(fragment, str):
            loose.append(markup(fragment))
            continue
        out.extend(_html_element(fragment, styles, width))
    if ''.join(loose).strip():
        out.insert(0, Paragraph(' '.join(loose), styles['base']))
    return out


def _bullets(paragraphs):
    items = [ListItem(paragraph, leftIndent=14, bulletColor=TERTIARY) for paragraph in paragraphs]
    return ListFlowable(items, bulletType='bullet', start='•', leftIndent=14, bulletFontName='Inter',
                        bulletFontSize=9, bulletColor=TERTIARY)


def _html_element(element, styles, width):
    tag = element.tag
    if tag == 'p':
        style = styles['small'] if 'small' in (element.get('class') or '') else styles['base']
        text = _inline(element)
        return [Paragraph(text, style)] if text else []
    if tag in ('ul', 'ol'):
        paragraphs = [Paragraph(_inline(li), styles['list_item']) for li in element if li.tag == 'li']
        if tag == 'ul':
            return [_bullets(paragraphs), Spacer(1, 6)]
        return [ListFlowable([ListItem(p, leftIndent=16) for p in paragraphs], bulletType='1', leftIndent=16,
                             bulletFontName='Inter', bulletFontSize=9.5, bulletColor=SECONDARY), Spacer(1, 6)]
    if tag == 'table':
        return [_html_table(element, styles, width), Spacer(1, 10)]
    if tag in ('h2', 'h3', 'h4'):
        return [Paragraph(_inline(element), styles['heading'])]
    if tag in ('div', 'section', 'thead', 'tbody'):
        out = []
        if (element.text or '').strip():
            out.append(Paragraph(markup(element.text), styles['base']))
        for child in element:
            out.extend(_html_element(child, styles, width))
        return out
    text = _inline(element)
    return [Paragraph(text, styles['base'])] if text else []


# -- the parts of a lesson ------------------------------------------------------------------------

def _table(rows, head, width):
    """A table with no frame: a grey header, hairlines between the rows."""
    if not rows:
        return Spacer(1, 0)
    table = Table(rows, hAlign='LEFT', repeatRows=head)
    style = [('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('LEFTPADDING', (0, 0), (-1, -1), 7), ('RIGHTPADDING', (0, 0), (-1, -1), 7),
             ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
             ('LINEBELOW', (0, head), (-1, -2), 0.5, HAIRLINE)]
    if head:
        style += [('BACKGROUND', (0, 0), (-1, head - 1), FILL), ('ROUNDEDCORNERS', [6, 6, 0, 0])]
    table.setStyle(TableStyle(style))
    return table


def _data_table(data, styles, width):
    rows = []
    if data.get('head'):
        rows.append([Paragraph(markup(cell), styles['cell_head']) for cell in data['head']])
    for row in data.get('rows') or ():
        rows.append([Paragraph(markup(cell), styles['cell']) for cell in row])
    return [_table(rows, 1 if data.get('head') else 0, width), Spacer(1, 10)] if rows else []


def _card(rows, widths, extra=()):
    """Rows on a rounded grey card."""
    table = Table(rows, colWidths=widths, hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), FILL), ('ROUNDEDCORNERS', [8, 8, 8, 8]),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                               ('LEFTPADDING', (0, 0), (-1, -1), 10), ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                               ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                               ('TOPPADDING', (0, 0), (-1, 0), 9), ('BOTTOMPADDING', (0, -1), (-1, -1), 9),
                               ('LINEBELOW', (0, 0), (-1, -2), 0.5, colors.white)] + list(extra)))
    return table


def _examples(examples, styles, width):
    rows = [[Paragraph('<b>{}</b>'.format(markup(original)), styles['cell']),
             Paragraph(markup(translation), styles['muted_cell'])] for original, translation in examples]
    if not rows:
        return []
    return [_card(rows, [width * 0.5, width * 0.5]), Spacer(1, 10)]


def _passage(paragraphs, styles, width):
    """A passage in the language learnt: set off by a line in the accent."""
    if not paragraphs:
        return []
    table = Table([[paragraphs]], colWidths=[width], hAlign='LEFT')
    table.setStyle(TableStyle([('LINEBEFORE', (0, 0), (0, 0), 2, ACCENT),
                               ('LEFTPADDING', (0, 0), (-1, -1), 12), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                               ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
    return [table, Spacer(1, 10)]


def _mistakes(value, labels, styles, width):
    out = [Paragraph(markup(labels['mistakes']), styles['heading'])]
    rows = []
    for wrong, right, why in value:
        cell = [Paragraph('<font color="{}">✕</font>&nbsp;&nbsp;<strike>{}</strike>&nbsp;&nbsp;&nbsp;&nbsp;'
                          '<font color="{}">✓</font>&nbsp;&nbsp;<b>{}</b>'
                          .format(RED, markup(wrong), GREEN, markup(right)), styles['cell'])]
        if why:
            cell.append(Paragraph(markup(why), styles['muted_cell']))
        rows.append([cell])
    out += [_card(rows, [width]), Spacer(1, 10)]
    return out


def _blocks(lesson, labels, styles, width):
    out = []
    for kind, value in lesson.get('blocks') or ():
        if kind == 'html':
            out.extend(_html_blocks(value, styles, width))
        elif kind == 'paragraphs':
            out.extend(Paragraph(markup(text), styles['base']) for text in value if text)
        elif kind == 'heading':
            out.append(Paragraph(markup(value), styles['heading']))
        elif kind == 'text':
            out.extend(_passage([Paragraph(markup(text), styles['text']) for text in value if text], styles, width))
        elif kind == 'lines':
            out.extend(_passage([Paragraph(('<b>{}</b>&nbsp;&nbsp;'.format(markup(speaker)) if speaker else '')
                                           + markup(words), styles['text']) for speaker, words in value],
                                styles, width))
        elif kind == 'table':
            out.extend(_data_table(value, styles, width))
        elif kind == 'examples':
            out.extend(_examples(value, styles, width))
        elif kind == 'examples_heading':
            out.append(Paragraph(markup(labels['examples']), styles['heading']))
        elif kind == 'mistakes':
            out.extend(_mistakes(value, labels, styles, width))
        elif kind == 'sheet':
            out.extend(_sheet(value, labels, styles, width))
    return out


# -- practice sheets ------------------------------------------------------------------------------

GUIDE = colors.HexColor('#b9cbe0')
CONTOUR = colors.HexColor('#7d8b9a')
DASH = colors.HexColor('#9aa9b8')
PALE = colors.HexColor('#b8c4d0')


class _Pen:
    """Draws letters on a line: printed ones from their strokes, handwritten
    ones from the font (*style*: "print" or one of hands.py). A capital is
    *cap* points high."""

    def __init__(self, canvas, style, cap):
        self.canvas, self.style, self.cap = canvas, style, cap
        self.scale = cap / 100.0
        self.hand = style if style in hands.FILES else None

    def width(self, text, gap=20):
        if self.hand:
            left, right = hands.reach(self.hand, text)
            return (right - left) * self.scale
        drawn = [strokes.letter(char) for char in text]
        return (sum(one[0] if one else 40 for one in drawn) + gap * (len(text) - 1)) * self.scale

    def _path(self, path, x, y):
        line = self.canvas.beginPath()
        for command in strokes.points(path):
            spots = [value for at in range(1, len(command), 2)
                     for value in (x + command[at] * self.scale, y + (100 - command[at + 1]) * self.scale)]
            {'M': line.moveTo, 'L': line.lineTo, 'C': line.curveTo}[command[0]](*spots)
        self.canvas.drawPath(line, stroke=1, fill=0)

    def _text(self, text, x, y, mode, thick=0):
        self.canvas.saveState()  # the mode would stay for the next text
        self.canvas.setLineWidth(thick)
        words = self.canvas.beginText(x, y)
        words.setFont('Hand-' + self.hand, hands.size(self.hand) * self.scale)
        words.setTextRenderMode(mode)
        words.textOut(text)
        self.canvas.drawText(words)
        self.canvas.restoreState()

    def write(self, text, x, y, contour=False, numbers=False, gap=20):
        """*text* with its foot on y: dashes to follow, or with a contour around them."""
        canvas = self.canvas
        canvas.saveState()
        canvas.setLineCap(1)
        canvas.setLineJoin(1)
        if self.hand:
            x -= hands.reach(self.hand, text)[0] * self.scale
            if contour:
                wide = max(hands.OUTLINE[self.hand] * self.scale, 1.9)
                for colour, thick in ((CONTOUR, wide), (colors.white, wide - 1.2)):
                    canvas.setStrokeColor(colour)
                    self._text(text, x, y, 1, thick)
            canvas.setFillColor(PALE)
            self._text(text, x, y, 0)
            canvas.restoreState()
            return
        for char in text:
            drawn = strokes.letter(char)
            if drawn is None:
                x += (40 + gap) * self.scale
                continue
            wide, lines = drawn
            if contour:
                for colour, thick in ((CONTOUR, 17 * self.scale), (colors.white, 17 * self.scale - 1.4)):
                    canvas.setStrokeColor(colour)
                    canvas.setLineWidth(thick)
                    for line in lines:
                        self._path(line, x, y)
            canvas.setStrokeColor(DASH)
            canvas.setLineWidth(.8)
            canvas.setDash(2, 2.2)
            for line in lines:
                self._path(line, x, y)
            canvas.setDash()
            if numbers:
                self._numbers(lines, x, y)
            x += (wide + gap) * self.scale
        canvas.restoreState()

    def _numbers(self, lines, x, y):
        canvas = self.canvas
        for number, (at_x, at_y, angle) in enumerate(strokes.marks(lines), 1):
            canvas.saveState()
            canvas.translate(x + at_x * self.scale, y + (100 - at_y) * self.scale)
            canvas.setFillColor(ACCENT)
            canvas.circle(0, 0, 7 * self.scale, stroke=0, fill=1)
            if angle is not None:
                canvas.saveState()
                canvas.rotate(-angle)
                head = canvas.beginPath()
                head.moveTo(15 * self.scale, 0)
                head.lineTo(8 * self.scale, 4.4 * self.scale)
                head.lineTo(8 * self.scale, -4.4 * self.scale)
                head.close()
                canvas.drawPath(head, stroke=0, fill=1)
                canvas.restoreState()
            canvas.setFillColor(colors.white)
            canvas.setFont('Inter-Bold', 10 * self.scale)
            canvas.drawCentredString(0, -3.6 * self.scale, str(number))
            canvas.restoreState()


def _guides(canvas, y, width, cap, style):
    """The lines one writes between: the height of a capital, of a small
    letter (lower in handwriting), the foot."""
    small = hands.small(style) / 100 if style in hands.FILES else .65
    canvas.saveState()
    canvas.setStrokeColor(GUIDE)
    canvas.setLineWidth(.4)
    canvas.line(0, y + cap, width, y + cap)
    canvas.setDash(1.5, 2)
    canvas.line(0, y + cap * small, width, y + cap * small)
    canvas.setDash()
    canvas.setLineWidth(.8)
    canvas.line(0, y, width, y)
    canvas.restoreState()


class _Letters(Flowable):
    """A letter to learn to write: large, with the order of its strokes, and
    a word with it; then rows to trace (contours, dashes, the word) and an
    empty one. Or, given *line* alone, a phrase to trace and rows for it."""

    CAP, SMALL, ROW = 18 * mm, 8 * mm, 12 * mm

    def __init__(self, width, style, pair=None, line='', translation=''):
        super().__init__()
        self.width, self.style, self.pair, self.line, self.translation = width, style, pair, line, translation
        self.height = 30 * mm + 4 * self.ROW + 3 * mm if pair else 7 * mm + 3 * self.ROW + 6 * mm

    def wrap(self, *args):
        return self.width, self.height

    def _row(self, pen, y, pieces, contour, between):
        """*pieces* (the two letters, or a word) again and again along the line."""
        widths = [pen.width(piece, 30) for piece in pieces]
        gap = 30 * pen.scale
        whole, x = sum(widths) + gap * (len(pieces) - 1), 2
        while x + whole <= self.width:
            for piece, wide in zip(pieces, widths):
                pen.write(piece, x, y, contour=contour, gap=30)
                x += wide + gap
            x += between - gap

    def draw(self):
        canvas = self.canv
        top = self.height
        pen = _Pen(canvas, self.style, self.SMALL)
        foot = top - (30 if self.pair else 7) * mm - self.SMALL
        rows = 4 if self.pair else 3
        for row in range(rows):
            _guides(canvas, foot - row * self.ROW, self.width, self.SMALL, self.style)
        canvas.setFillColor(SECONDARY)
        canvas.setFont('Inter', 9)
        if not self.pair:
            canvas.drawString(2, top - 3 * mm, self.translation)
            for row in (0, 1):
                pen.write(self.line, 2, foot - row * self.ROW)
            return
        cap = self.CAP if self.style == 'print' else 15.5 * mm  # room for the loops of handwriting
        large = _Pen(canvas, self.style, cap)
        place = top - 4 * mm - cap
        x = 3 * mm
        for char in self.pair:
            large.write(char, x, place, contour=True, numbers=True)
            x += large.width(char) + 9 * mm
        name = Paragraph('<b>{}</b><br/><font size="9.5" color="#6e6e73">{}</font>'.format(
            markup(self.line), markup(self.translation)),
            ParagraphStyle('sheet_word', fontName='Inter', fontSize=13, leading=16, textColor=INK, alignment=TA_RIGHT))
        _wide, high = name.wrap(self.width / 2, self.CAP * 2)
        name.drawOn(canvas, self.width / 2, place + cap - high)
        self._row(pen, foot, self.pair, True, 7 * mm)
        self._row(pen, foot - self.ROW, self.pair, False, 7 * mm)
        self._row(pen, foot - 2 * self.ROW, [self.line.replace('\u0301', '')], False, 12 * mm)


class _Blank(Flowable):
    """A page of empty lines."""

    def __init__(self, width, style):
        super().__init__()
        self.width, self.height, self.style = width, 15 * 15 * mm, style

    def wrap(self, *args):
        return self.width, self.height

    def draw(self):
        for row in range(15):
            _guides(self.canv, self.height - (row + 1) * 15 * mm + 4 * mm, self.width, _Letters.SMALL,
                    self.style)


def _sheet(sheet, labels, styles, width):
    words = sheet.get('words') or {}
    style = sheet.get('hand') or sheet['style']
    out = [_Letters(width, style, pair=[char for char in (capital, small) if char], line=word, translation=words.get(word, ''))
           for capital, small, word in sheet.get('letters') or ()]
    out += [_Letters(width, style, line=line, translation=words.get(line, '')) for line in sheet.get('lines') or ()]
    return out + [PageBreak(), Paragraph(markup(labels['lines']), styles['heading']), _Blank(width, style)]


class _Rule(Flowable):
    """A line to write on."""

    def __init__(self, width, space=14):
        super().__init__()
        self.width, self.space = width, space

    def wrap(self, *args):
        return self.width, self.space + 1

    def draw(self):
        self.canv.setStrokeColor(colors.HexColor('#d2d2d7'))
        self.canv.setLineWidth(0.6)
        self.canv.line(0, 0.5, self.width, 0.5)


_BLANK = re.compile(r'_{3,}|…{2,}|\.{4,}')
_GAP = '<font color="#c7c7cc">' + '_' * 14 + '</font>'


def _exercises(lesson, labels, styles, width):
    out = []
    number = lesson['number']
    for index, block in enumerate(lesson.get('exercises') or (), 1):
        head = Paragraph('<font color="#2f7fe0">{}.{}</font>&nbsp;&nbsp;&nbsp;{}'
                         .format(number, index, markup(block.get('instruction'))), styles['instruction'])
        rows = []
        for item_index, item in enumerate(block.get('items') or (), 1):
            question = markup(item.get('q'))
            cell = []
            if _BLANK.search(question):
                cell.append(Paragraph(_BLANK.sub(_GAP, question), styles['item']))
            else:
                cell += [Paragraph(question, styles['item']), _Rule(width - 12 * mm, space=18)]
            label = '' if block.get('numbered') else str(item_index)
            rows.append([Paragraph(label, styles['item_number']), cell])
        if rows:
            table = Table(rows, colWidths=[8 * mm, width - 8 * mm], hAlign='LEFT')
            table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                       ('LEFTPADDING', (0, 0), (0, -1), 0), ('RIGHTPADDING', (0, 0), (0, -1), 8),
                                       ('LEFTPADDING', (1, 0), (1, -1), 0),
                                       ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
            out.append(KeepTogether([head, table]) if len(rows) <= 4 else head)
            if len(rows) > 4:
                out.append(table)
            out.append(Spacer(1, 6))
    return out


def _answers(lesson, styles):
    out = []
    for index, block in enumerate(lesson.get('exercises') or (), 1):
        pairs = ['{}&nbsp;{}'.format(_grey(item_index), markup(item.get('a')))
                 for item_index, item in enumerate(block.get('items') or (), 1)]
        if pairs:
            out.append(Paragraph('<font name="Inter-SemiBold" color="#2f7fe0">{}.{}</font>&nbsp;&nbsp;&nbsp;'
                                 .format(lesson['number'], index) + '&nbsp;&nbsp;&nbsp;&nbsp; '.join(pairs),
                                 styles['answer']))
    return out


class _Mark(Flowable):
    """Sets what the running head says from here on, and what the contents
    list: toc = (level, text)."""

    def __init__(self, head, toc=None):
        super().__init__()
        self.head, self.toc = head, toc
        self.width = self.height = 0

    def wrap(self, *args):
        return 0, 0

    def draw(self):
        self.canv._lesson_head = self.head


def _eyebrow(*parts):
    return '&nbsp;&nbsp;&nbsp;'.join(markup(str(part)).upper() for part in parts if part)


def _unit_header(lesson, labels, styles):
    return [Paragraph(_eyebrow('{} {}'.format(labels['unit'], lesson['number']), lesson.get('level')),
                      styles['eyebrow']),
            Paragraph(markup(lesson['title']), styles['title']),
            Paragraph(markup(lesson.get('subtitle')), styles['subtitle']) if lesson.get('subtitle') else Spacer(1, 0),
            Spacer(1, 9 * mm)]


def _exercise_header(lesson, labels, styles):
    return [Paragraph(_eyebrow('{} {}'.format(labels['unit'], lesson['number']), lesson.get('level')),
                      styles['eyebrow']),
            Paragraph(markup(labels['exercises']), styles['title']),
            Paragraph(markup(lesson['title']), styles['subtitle']),
            Spacer(1, 6 * mm)]


def _lesson_story(lesson, labels, styles, width, book):
    toc = None
    if book:
        # The level after the title, in grey (_Contents puts the number in a column of its own).
        level = '&nbsp;&nbsp;&nbsp;' + _grey(markup(lesson['level'])) if lesson.get('level') else ''
        toc = (0, '{}\t{}{}'.format(lesson['number'], markup(lesson['title']), level))
    story = [_Mark('{} {}'.format(labels['unit'], lesson['number']), toc=toc)]
    story += _unit_header(lesson, labels, styles)
    story += _blocks(lesson, labels, styles, width)
    if lesson.get('exercises'):
        story.append(PageBreak())
        story.append(_Mark('{} {}'.format(labels['exercises'], lesson['number'])))
        story += _exercise_header(lesson, labels, styles)
        story += _exercises(lesson, labels, styles, width)
    return story


class _Doc(BaseDocTemplate):

    def __init__(self, buffer, labels, cover=None, **kwargs):
        super().__init__(buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=26 * mm,
                         bottomMargin=24 * mm, **kwargs)
        self.labels = labels
        self.cover = cover
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id='body',
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        page = PageTemplate('page', [frame], onPageEnd=self._decorate)
        if cover:
            self.addPageTemplates([PageTemplate('cover', [frame], onPage=self._draw_cover), page])
        else:
            self.addPageTemplates([page])

    def afterFlowable(self, flowable):
        if isinstance(flowable, _Mark) and flowable.toc:
            level, text = flowable.toc
            self.notify('TOCEntry', (level, text, self.page))

    def _draw_cover(self, canvas, doc):
        """A quiet cover: the site's name, the title low on the page with a
        short accent line above it, what is inside, the terms at the foot."""
        title, subtitle, chips = self.cover
        canvas.saveState()
        canvas.setFillColor(INK)
        canvas.setFont('Inter-SemiBold', 11)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 26 * mm, self.labels.get('site', ''))
        top = PAGE_HEIGHT * 0.42
        canvas.setFillColor(ACCENT)
        canvas.roundRect(MARGIN, top + 18 * mm, 16 * mm, 1.6 * mm, 0.8 * mm, stroke=0, fill=1)
        styles = _styles()
        title_style = ParagraphStyle('cover_title', parent=styles['title'], fontSize=38, leading=44)
        paragraph = Paragraph(markup(title), title_style)
        _w, height = paragraph.wrap(PAGE_WIDTH - 2 * MARGIN, 80 * mm)
        paragraph.drawOn(canvas, MARGIN, top + 10 * mm - height)
        sub = Paragraph(markup(subtitle), ParagraphStyle('cover_sub', parent=styles['subtitle'], fontSize=14,
                                                         leading=19))
        _w, sub_height = sub.wrap(PAGE_WIDTH - 2 * MARGIN, 40 * mm)
        sub.drawOn(canvas, MARGIN, top + 4 * mm - height - sub_height)
        x = MARGIN
        y = top - height - sub_height - 8 * mm
        canvas.setFont('Inter-SemiBold', 9)
        for chip in chips:
            text_width = pdfmetrics.stringWidth(chip, 'Inter-SemiBold', 9)
            canvas.setFillColor(FILL)
            canvas.roundRect(x, y - 2.2 * mm, text_width + 7 * mm, 7 * mm, 3.5 * mm, stroke=0, fill=1)
            canvas.setFillColor(INK)
            canvas.drawString(x + 3.5 * mm, y, chip)
            x += text_width + 9 * mm
        canvas.setFont('Inter', 7.5)
        canvas.setFillColor(TERTIARY)
        canvas.drawString(MARGIN, 16 * mm, self.labels['footer'])
        canvas.restoreState()

    def _decorate(self, canvas, doc):
        """The running head and the page number on the outer side of the
        page, the terms of use at the foot; small and grey."""
        canvas.saveState()
        left_page = doc.page % 2 == 0
        head = getattr(canvas, '_lesson_head', '')
        canvas.setFont('Inter', 7.5)
        canvas.setFillColor(TERTIARY)
        if head:
            text = head if len(head) < 90 else head[:87] + '…'
            if left_page:
                canvas.drawString(MARGIN, PAGE_HEIGHT - 14 * mm, text)
            else:
                canvas.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 14 * mm, text)
        canvas.setFont('Inter-SemiBold', 8.5)
        canvas.setFillColor(SECONDARY)
        if left_page:
            canvas.drawString(MARGIN, 12 * mm, str(doc.page))
        else:
            canvas.drawRightString(PAGE_WIDTH - MARGIN, 12 * mm, str(doc.page))
        canvas.setFont('Inter', 6.5)
        canvas.setFillColor(TERTIARY)
        canvas.drawCentredString(PAGE_WIDTH / 2, 12 * mm, self.labels['footer'])
        canvas.restoreState()


class _Contents(TableOfContents):
    """The contents as three columns: the number (right-aligned, as the
    digits differ in width), the title with its level, the page."""

    def wrap(self, availWidth, availHeight):
        styles = _styles()
        number_style = ParagraphStyle('toc_number', parent=styles['toc'], textColor=TERTIARY, alignment=TA_RIGHT)
        page_style = ParagraphStyle('toc_page', parent=styles['toc'], alignment=TA_RIGHT)
        rows = []
        for _level, text, page, _key in self._lastEntries or [(0, '\t', 0, None)]:
            number, _tab, title = text.partition('\t')
            rows.append([Paragraph(number, number_style), Paragraph(title, styles['toc']),
                         Paragraph(str(page) if page else '', page_style)])
        self._table = Table(rows, colWidths=(9 * mm, availWidth - 23 * mm, 14 * mm), hAlign='LEFT')
        self._table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                         ('LEFTPADDING', (0, 0), (0, -1), 0), ('RIGHTPADDING', (0, 0), (0, -1), 10),
                                         ('LEFTPADDING', (1, 0), (1, -1), 0), ('RIGHTPADDING', (-1, 0), (-1, -1), 0),
                                         ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                                         ('LINEBELOW', (0, 0), (-1, -2), 0.5, HAIRLINE)]))
        self.width, self.height = self._table.wrapOn(self.canv, availWidth, availHeight)
        return self.width, self.height


def _labels(labels):
    out = dict(labels)
    out.setdefault('footer', '© {} {}'.format(date.today().year, labels.get('site', '')))
    return out


def _answers_heading(labels, styles):
    return [Paragraph(markup(labels['answers']), styles['title']), Spacer(1, 6 * mm)]


def lesson_pdf(lesson, labels):
    """One lesson: the explanation, the exercises from a new page, the
    answers on the last one (a teacher can leave it out)."""
    labels = _labels(labels)
    styles = _styles()
    buffer = io.BytesIO()
    doc = _Doc(buffer, labels, title=lesson['title'], author=labels.get('site', ''))
    story = _lesson_story(lesson, labels, styles, doc.width, book=False)
    answers = _answers(lesson, styles)
    if answers:
        story.append(PageBreak())
        story.append(_Mark(labels['answers']))
        story += _answers_heading(labels, styles)
        story += answers
    doc.build(story)
    return buffer.getvalue()


def book_pdf(title, subtitle, lessons, labels):
    """The lessons as one book: a cover, the contents by level, each lesson
    from a left page with its exercises facing it, the answers at the end."""
    labels = _labels(labels)
    styles = _styles()
    buffer = io.BytesIO()
    levels = []
    for lesson in lessons:
        if lesson.get('level') and lesson['level'] not in levels:
            levels.append(lesson['level'])
    doc = _Doc(buffer, labels, cover=(title, subtitle, levels), title=title, author=labels.get('site', ''))
    width = doc.width
    story = [NextPageTemplate('page'), PageBreak(), PageBreak()]
    toc = _Contents()
    story += [_Mark(''), Paragraph(markup(labels['contents']), styles['title']), Spacer(1, 4 * mm), toc]
    for lesson in lessons:
        # Every lesson opens on a left (even) page, its exercises facing it.
        story.append(PageBreak())
        story.append(_Mark(''))  # a page left blank has no running head
        story.append(DocIf('doc.page % 2 == 1', [PageBreak()]))
        story += _lesson_story(lesson, labels, styles, width, book=True)
    story.append(PageBreak())
    story.append(_Mark(labels['answers'], toc=(0, '\t' + markup(labels['answers']))))
    story += _answers_heading(labels, styles)
    for lesson in lessons:
        answers = _answers(lesson, styles)
        if answers:
            story.append(CondPageBreak(30 * mm))
            story.append(Paragraph('{}&nbsp;&nbsp;&nbsp;<b>{}</b>'.format(
                _grey('{} {}'.format(markup(labels['unit']), lesson['number']), '#6e6e73'),
                markup(lesson['title'])), ParagraphStyle('answer_head', parent=styles['base'], spaceBefore=8,
                                                         spaceAfter=4, keepWithNext=1)))
            story += answers
    doc.multiBuild(story)
    return buffer.getvalue()
