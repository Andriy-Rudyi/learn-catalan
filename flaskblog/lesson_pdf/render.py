"""Lessons as PDF, laid out like a grammar workbook: the explanation on a
left page, the exercises on the right one, the answers apart.

Pure Python (ReportLab), so that neither Render nor the laptop needs system
libraries. Takes lessons in one neutral shape (source.py builds it from a
Catalan grammar unit or a section's lesson):

    {'number', 'title', 'level', 'subtitle', 'lang' (of the examples),
     'blocks': [(kind, value)], 'exercises': [{instruction, items, numbered}]}

with blocks ('html', str) (a Catalan unit's explanation), ('paragraphs',
[str]), ('heading', str), ('text', [str]) (a passage in the language learnt),
('lines', [(speaker, words)]), ('table', {head, rows}), ('examples',
[(original, translation)]) and ('mistakes', [(wrong, right, why)]).
"""

import io
import os
import re
from datetime import date
from xml.sax.saxutils import escape

import lxml.html
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFontFile
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, DocIf, Flowable, Frame, KeepTogether,
                                ListFlowable, ListItem, NextPageTemplate, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

_FONTS = os.path.join(os.path.dirname(__file__), 'fonts')
BRAND = colors.HexColor('#2f80d1')
SOFT = colors.HexColor('#eaf2fb')
LINE = colors.HexColor('#c7d3df')
MUTED = colors.HexColor('#5f6f80')

_registered = []


def _fonts():
    """Noto Sans for the text; DejaVu Sans for the few signs Noto lacks
    (arrows, ≠, ✗), put in by markup()."""
    if not _registered:
        for name, file in (('Noto', 'NotoSans-Regular'), ('Noto-Bold', 'NotoSans-Bold'),
                           ('Noto-Italic', 'NotoSans-Italic'), ('Noto-BoldItalic', 'NotoSans-BoldItalic'),
                           ('DejaVu', 'DejaVuSans')):
            pdfmetrics.registerFont(TTFont(name, os.path.join(_FONTS, file + '.ttf')))
        pdfmetrics.registerFontFamily('Noto', normal='Noto', bold='Noto-Bold', italic='Noto-Italic',
                                      boldItalic='Noto-BoldItalic')
        noto = set(TTFontFile(os.path.join(_FONTS, 'NotoSans-Regular.ttf')).charToGlyph)
        _registered.append(noto)
    return _registered[0]


def markup(text):
    """*text* for a Paragraph: escaped, the signs Noto lacks in DejaVu."""
    noto = _fonts()
    out = []
    for char in escape(str(text or '')):
        if ord(char) > 127 and ord(char) not in noto:
            out.append('<font name="DejaVu">{}</font>'.format(char))
        else:
            out.append(char)
    return ''.join(out)


def _styles():
    _fonts()
    base = ParagraphStyle('base', fontName='Noto', fontSize=10.5, leading=14.5, spaceAfter=5)
    return {
        'base': base,
        'small': ParagraphStyle('small', parent=base, fontSize=9, leading=12, textColor=MUTED),
        'cell': ParagraphStyle('cell', parent=base, fontSize=9.5, leading=12.5, spaceAfter=0),
        'cell_head': ParagraphStyle('cell_head', parent=base, fontName='Noto-Bold', fontSize=9.5, leading=12.5,
                                    spaceAfter=0),
        'muted_cell': ParagraphStyle('muted_cell', parent=base, fontSize=9.5, leading=12.5, spaceAfter=0,
                                     textColor=MUTED),
        'heading': ParagraphStyle('heading', parent=base, fontName='Noto-Bold', fontSize=12.5, leading=16,
                                  spaceBefore=8, spaceAfter=5, textColor=BRAND, keepWithNext=1),
        'title': ParagraphStyle('title', parent=base, fontName='Noto-Bold', fontSize=17, leading=21,
                                spaceAfter=0),
        'subtitle': ParagraphStyle('subtitle', parent=base, fontSize=9.5, leading=12, textColor=MUTED,
                                   spaceAfter=0),
        'number': ParagraphStyle('number', parent=base, fontName='Noto-Bold', fontSize=22, leading=24,
                                 textColor=colors.white, alignment=TA_CENTER, spaceAfter=0),
        'instruction': ParagraphStyle('instruction', parent=base, fontName='Noto-Bold', spaceBefore=6,
                                      keepWithNext=1),
        'item': ParagraphStyle('item', parent=base, spaceAfter=7, leading=17),
        'answer': ParagraphStyle('answer', parent=base, fontSize=9.5, leading=13, spaceAfter=3),
        'text': ParagraphStyle('text', parent=base, fontName='Noto-Italic'),
        'cover_title': ParagraphStyle('cover_title', parent=base, fontName='Noto-Bold', fontSize=30, leading=36,
                                      alignment=TA_LEFT, textColor=BRAND),
        'cover_sub': ParagraphStyle('cover_sub', parent=base, fontSize=14, leading=19, textColor=MUTED),
        'toc': ParagraphStyle('toc', parent=base, fontSize=10, leading=13, spaceAfter=1),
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


def _html_table(element, styles):
    rows = []
    head = 0
    for row in element.iter('tr'):
        cells = [cell for cell in row if cell.tag in ('td', 'th')]
        if not cells:
            continue
        if all(cell.tag == 'th' for cell in cells) and not rows:
            head = 1
        rows.append([Paragraph(_inline(cell), styles['cell_head'] if cell.tag == 'th' else styles['cell'])
                     for cell in cells])
    return _table(rows, head)


def _html_blocks(html, styles):
    out = []
    fragments = lxml.html.fragments_fromstring(html or '')
    loose = []
    for fragment in fragments:
        if isinstance(fragment, str):
            loose.append(markup(fragment))
            continue
        out.extend(_html_element(fragment, styles))
    if ''.join(loose).strip():
        out.insert(0, Paragraph(' '.join(loose), styles['base']))
    return out


def _html_element(element, styles):
    tag = element.tag
    if tag == 'p':
        style = styles['small'] if 'small' in (element.get('class') or '') else styles['base']
        text = _inline(element)
        return [Paragraph(text, style)] if text else []
    if tag in ('ul', 'ol'):
        items = [ListItem(Paragraph(_inline(li), styles['base']), leftIndent=12)
                 for li in element if li.tag == 'li']
        return [ListFlowable(items, bulletType='bullet' if tag == 'ul' else '1', start='•' if tag == 'ul' else 1,
                             leftIndent=12, bulletFontName='Noto', bulletFontSize=9)]
    if tag == 'table':
        return [_html_table(element, styles), Spacer(1, 6)]
    if tag in ('h2', 'h3', 'h4'):
        return [Paragraph(_inline(element), styles['heading'])]
    if tag in ('div', 'section', 'thead', 'tbody'):
        out = []
        if (element.text or '').strip():
            out.append(Paragraph(markup(element.text), styles['base']))
        for child in element:
            out.extend(_html_element(child, styles))
        return out
    text = _inline(element)
    return [Paragraph(text, styles['base'])] if text else []


# -- the parts of a lesson ------------------------------------------------------------------------

def _table(rows, head=0, widths=None):
    table = Table(rows, colWidths=widths, hAlign='LEFT', repeatRows=head)
    style = [('GRID', (0, 0), (-1, -1), 0.4, LINE),
             ('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
             ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    if head:
        style.append(('BACKGROUND', (0, 0), (-1, head - 1), SOFT))
    table.setStyle(TableStyle(style))
    return table


def _data_table(data, styles):
    rows = []
    if data.get('head'):
        rows.append([Paragraph(markup(cell), styles['cell_head']) for cell in data['head']])
    for row in data.get('rows') or ():
        rows.append([Paragraph(markup(cell), styles['cell']) for cell in row])
    return [_table(rows, 1 if data.get('head') else 0), Spacer(1, 6)] if rows else []


def _examples(examples, styles, width):
    rows = [[Paragraph('<b>{}</b>'.format(markup(original)), styles['cell']),
             Paragraph(markup(translation), styles['muted_cell'])] for original, translation in examples]
    if not rows:
        return []
    table = Table(rows, colWidths=[width * 0.52, width * 0.48], hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                               ('LINEBELOW', (0, 0), (-1, -1), 0.3, LINE),
                               ('LEFTPADDING', (0, 0), (-1, -1), 3), ('TOPPADDING', (0, 0), (-1, -1), 3),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    return [table, Spacer(1, 6)]


def _blocks(lesson, labels, styles, width):
    out = []
    for kind, value in lesson.get('blocks') or ():
        if kind == 'html':
            out.extend(_html_blocks(value, styles))
        elif kind == 'paragraphs':
            out.extend(Paragraph(markup(text), styles['base']) for text in value if text)
        elif kind == 'heading':
            out.append(Paragraph(markup(value), styles['heading']))
        elif kind == 'text':
            out.extend(Paragraph(markup(text), styles['text']) for text in value if text)
        elif kind == 'lines':
            out.extend(Paragraph(('<b>{}:</b> '.format(markup(speaker)) if speaker else '') + markup(words),
                                 styles['text']) for speaker, words in value)
        elif kind == 'table':
            out.extend(_data_table(value, styles))
        elif kind == 'examples':
            out.extend(_examples(value, styles, width))
        elif kind == 'examples_heading':
            out.append(Paragraph(markup(labels['examples']), styles['heading']))
        elif kind == 'mistakes':
            out.append(Paragraph(markup(labels['mistakes']), styles['heading']))
            for wrong, right, why in value:
                out.append(Paragraph('<font name="DejaVu" color="#c0392b">✗</font> <strike>{}</strike> '
                                     '<font name="DejaVu" color="#2a7f62">✓</font> <b>{}</b>'
                                     .format(markup(wrong), markup(right)), styles['base']))
                if why:
                    out.append(Paragraph(markup(why), styles['small']))
    return out


_BLANK = re.compile(r'_{3,}|…{2,}|\.{4,}')


def _exercises(lesson, labels, styles):
    out = []
    number = lesson['number']
    for index, block in enumerate(lesson.get('exercises') or (), 1):
        head = Paragraph('{}.{}&nbsp;&nbsp;{}'.format(number, index, markup(block.get('instruction'))),
                         styles['instruction'])
        items = []
        for item_index, item in enumerate(block.get('items') or (), 1):
            question = markup(item.get('q'))
            if _BLANK.search(question):
                question = _BLANK.sub('_' * 16, question)
                tail = ''
            else:
                tail = '<br/>' + '_' * 52
            prefix = '' if block.get('numbered') else '<b>{}</b>&nbsp;&nbsp;'.format(item_index)
            items.append(Paragraph(prefix + question + tail, styles['item']))
        if items:
            out.append(KeepTogether([head] + items[:2]))
            out.extend(items[2:])
            out.append(Spacer(1, 4))
    return out


def _answers(lesson, styles):
    out = []
    for index, block in enumerate(lesson.get('exercises') or (), 1):
        pairs = ['<b>{}</b>&nbsp;{}'.format(item_index, markup(item.get('a')))
                 for item_index, item in enumerate(block.get('items') or (), 1)]
        if pairs:
            out.append(Paragraph('<b>{}.{}</b>&nbsp;&nbsp;&nbsp;'.format(lesson['number'], index)
                                 + '&nbsp;&nbsp;&nbsp; '.join(pairs), styles['answer']))
    return out


class _Mark(Flowable):
    """Sets what the running head and the contents say from here on."""

    def __init__(self, head, toc=None):
        super().__init__()
        self.head, self.toc = head, toc
        self.width = self.height = 0

    def wrap(self, *args):
        return 0, 0

    def draw(self):
        self.canv._lesson_head = self.head


def _unit_header(lesson, labels, styles, width):
    number = Paragraph(str(lesson['number']), styles['number'])
    title = [Paragraph(markup(lesson['title']), styles['title'])]
    sub = '&nbsp;&nbsp;&nbsp;'.join(markup(part) for part in (lesson.get('level'), lesson.get('subtitle')) if part)
    if sub:
        title.append(Paragraph(sub, styles['subtitle']))
    table = Table([[number, title]], colWidths=[16 * mm, width - 16 * mm], hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, 0), BRAND),
                               ('VALIGN', (0, 0), (0, 0), 'MIDDLE'), ('VALIGN', (1, 0), (1, 0), 'MIDDLE'),
                               ('LEFTPADDING', (1, 0), (1, 0), 8),
                               ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                               ('LINEBELOW', (0, 0), (-1, 0), 1.2, BRAND)]))
    return [table, Spacer(1, 8)]


def _exercise_header(lesson, labels, styles):
    return [Paragraph('{} {}'.format(markup(labels['exercises']), lesson['number']), styles['heading'])]


def _lesson_story(lesson, labels, styles, width, book):
    head = '{} {}: {}'.format(labels['unit'], lesson['number'], lesson['title'])
    story = [_Mark(head, toc=('{}. {}'.format(lesson['number'], lesson['title']) if book else None))]
    story += _unit_header(lesson, labels, styles, width)
    story += _blocks(lesson, labels, styles, width)
    if lesson.get('exercises'):
        story.append(PageBreak())
        story.append(_Mark('{} {}: {}'.format(labels['exercises'], lesson['number'], lesson['title'])))
        story += _exercise_header(lesson, labels, styles)
        story += _exercises(lesson, labels, styles)
    return story


class _Doc(BaseDocTemplate):

    def __init__(self, buffer, labels, cover=False, **kwargs):
        super().__init__(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm,
                         bottomMargin=20 * mm, **kwargs)
        self.labels = labels
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id='body')
        page = PageTemplate('page', [frame], onPageEnd=self._decorate)
        self.addPageTemplates([PageTemplate('cover', [frame]), page] if cover else [page])

    def afterFlowable(self, flowable):
        if isinstance(flowable, _Mark) and flowable.toc:
            self.notify('TOCEntry', (0, markup(flowable.toc), self.page))

    def _decorate(self, canvas, doc):
        """The running head and the page number, on the outer side of the
        page; the site and the terms of use at the foot."""
        canvas.saveState()
        width, height = A4
        left_page = doc.page % 2 == 0
        canvas.setFont('Noto', 8)
        canvas.setFillColor(MUTED)
        head = getattr(canvas, '_lesson_head', '')
        if head:
            text = head if len(head) < 95 else head[:92] + '…'
            if left_page:
                canvas.drawString(self.leftMargin, height - 12 * mm, text)
            else:
                canvas.drawRightString(width - self.rightMargin, height - 12 * mm, text)
            canvas.setStrokeColor(LINE)
            canvas.setLineWidth(0.4)
            canvas.line(self.leftMargin, height - 13.5 * mm, width - self.rightMargin, height - 13.5 * mm)
        canvas.setFont('Noto-Bold', 9)
        canvas.setFillColor(BRAND)
        if left_page:
            canvas.drawString(self.leftMargin, 11 * mm, str(doc.page))
        else:
            canvas.drawRightString(width - self.rightMargin, 11 * mm, str(doc.page))
        canvas.setFont('Noto', 7)
        canvas.setFillColor(MUTED)
        canvas.drawCentredString(width / 2, 11 * mm, self.labels['footer'])
        canvas.restoreState()


def _build(doc, story, multi):
    if multi:
        doc.multiBuild(story)
    else:
        doc.build(story)


def _labels(labels):
    out = dict(labels)
    out.setdefault('footer', '© {} {}'.format(date.today().year, labels.get('site', '')))
    return out


def lesson_pdf(lesson, labels):
    """One lesson: the explanation, the exercises from a new page, the
    answers on the last one (a teacher can leave it out)."""
    labels = _labels(labels)
    styles = _styles()
    buffer = io.BytesIO()
    doc = _Doc(buffer, labels, title=lesson['title'], author=labels.get('site', ''))
    width = doc.width
    story = _lesson_story(lesson, labels, styles, width, book=False)
    answers = _answers(lesson, styles)
    if answers:
        story.append(PageBreak())
        story.append(_Mark(labels['answers']))
        story.append(Paragraph(markup(labels['answers']), styles['heading']))
        story += answers
    _build(doc, story, multi=False)
    return buffer.getvalue()


def book_pdf(title, subtitle, lessons, labels):
    """The lessons as one book: a cover, the contents, each lesson from a
    left page with its exercises on the right, the answers at the end."""
    labels = _labels(labels)
    styles = _styles()
    buffer = io.BytesIO()
    doc = _Doc(buffer, labels, cover=True, title=title, author=labels.get('site', ''))
    width = doc.width
    story = [Spacer(1, 60 * mm), Paragraph(markup(title), styles['cover_title']), Spacer(1, 6 * mm),
             Paragraph(markup(subtitle), styles['cover_sub']), Spacer(1, 90 * mm),
             Paragraph(markup(labels.get('site', '')), styles['cover_sub']),
             Paragraph(markup(labels['footer']), styles['small']),
             NextPageTemplate('page'), PageBreak(), PageBreak()]
    toc = TableOfContents(dotsMinLevel=0)
    toc.levelStyles = [styles['toc']]
    story += [_Mark(labels['contents']), Paragraph(markup(labels['contents']), styles['heading']), toc]
    for lesson in lessons:
        # Every lesson opens on a left (even) page, its exercises facing it.
        story.append(PageBreak())
        story.append(_Mark(''))  # a page left blank has no running head
        story.append(DocIf('doc.page % 2 == 1', [PageBreak()]))
        story += _lesson_story(lesson, labels, styles, width, book=True)
    story.append(PageBreak())
    story.append(_Mark(labels['answers'], toc=labels['answers']))
    story.append(Paragraph(markup(labels['answers']), styles['heading']))
    for lesson in lessons:
        answers = _answers(lesson, styles)
        if answers:
            story.append(CondPageBreak(30 * mm))
            story.append(Paragraph('<b>{} {}:</b> {}'.format(markup(labels['unit']), lesson['number'],
                                                              markup(lesson['title'])), styles['base']))
            story += answers
            story.append(Spacer(1, 4))
    _build(doc, story, multi=True)
    return buffer.getvalue()
