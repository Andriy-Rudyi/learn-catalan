"""The lessons in the neutral shape that render.py prints (see its docstring):
a Catalan grammar unit or phonetics lesson, or a lesson of a language section, in the language
the visitor reads, the way their pages show it."""

from datetime import date

from flask import request

from flaskblog.i18n import content_language, gettext as _


def from_unit(unit):
    """A Catalan grammar unit, through its l_* (the interface language)."""
    blocks = [('html', unit.l_explanation)]
    examples = [(example['ca'], example.get('tr', '')) for example in unit.l_examples()]
    if examples:
        blocks += [('examples_heading', None), ('examples', examples)]
    return {'number': unit.number, 'title': unit.l_title, 'level': unit.level or '',
            'subtitle': unit.l_section, 'blocks': blocks, 'exercises': unit.l_exercises()}


def from_phonetics(lesson):
    """A Catalan phonetics lesson: its explanation, the table of sounds and
    the words to practise, as on its page."""
    lang = content_language()
    blocks = [('html', lesson['explanation'])]
    if lesson.get('sounds'):
        rows = []
        for sound in lesson['sounds']:
            example = sound['example'] + (' [{}]'.format(sound['example_ipa']) if sound.get('example_ipa') else '')
            how = sound.get(lang) or sound.get('uk', '')
            rows.append([sound['spelling'], '[{}]'.format(sound['ipa']), example,
                         how + (' ({})'.format(sound['note']) if sound.get('note') else '')])
        blocks += [('heading', _('Звуки')),
                   ('table', {'head': [_('Літери'), _('Звук'), _('Приклад'), _('Вимова')], 'rows': rows})]
    if lesson.get('words'):
        blocks += [('heading', _('Слова для тренування')),
                   ('examples', [('{} [{}]'.format(word['ca'], word['ipa']), word.get(lang) or word.get('uk', ''))
                                 for word in lesson['words']])]
    return {'number': lesson['number'], 'title': lesson['title'], 'level': lesson['level'],
            'subtitle': _(lesson['section']), 'blocks': blocks, 'exercises': lesson.get('exercises') or []}


def from_section_lesson(item, number, page_name, hand='joined'):
    """One lesson of a section's content.json, as langsites.content.load
    gives it (already in the visitor's language where it has one); *hand*:
    the model of its handwriting (langsites/hands.py)."""
    blocks = [('paragraphs', item.get('paragraphs') or [])]
    if item.get('table'):
        blocks.append(('table', item['table']))
    for part in item.get('more') or ():
        if part.get('title'):
            blocks.append(('heading', part['title']))
        blocks.append(('paragraphs', part.get('paragraphs') or []))
        if part.get('text'):
            blocks.append(('text', part['text']))
        for recording in part.get('listen') or ():
            if recording.get('title'):
                blocks.append(('paragraphs', [recording['title']]))
            blocks.append(('lines', [(speaker, words) for speaker, words in recording.get('lines') or ()]))
        if part.get('table'):
            blocks.append(('table', part['table']))
        if part.get('examples'):
            blocks.append(('examples', [tuple(pair) for pair in part['examples']]))
    if item.get('sheet'):  # letters to trace, each with its word: the words are not listed again
        blocks.append(('sheet', dict(item['sheet'], words=dict(item.get('examples') or ()),
                                     hand=hand if item['sheet']['style'] == 'hand' else None)))
    elif item.get('examples'):
        blocks += [('examples_heading', None), ('examples', [tuple(pair) for pair in item['examples']])]
    if item.get('mistakes'):
        blocks.append(('mistakes', [tuple(three) for three in item['mistakes']]))
    return {'number': number, 'title': item.get('title', ''), 'level': item.get('level') or '',
            'subtitle': page_name, 'blocks': blocks, 'exercises': item.get('exercises') or []}


def labels(site_name, unit_word):
    """The book's own words, in the interface language."""
    host = request.host if request else ''
    return {
        'site': site_name,
        'unit': unit_word,
        'exercises': _('Вправи'),
        'answers': _('Відповіді'),
        'contents': _('Зміст'),
        'examples': _('Приклади'),
        'mistakes': _('Типові помилки'),
        'lines': _('Порожні рядки для вправ'),
        'footer': _('© {year} {site}, {host}. Можна друкувати й роздавати для навчання і занять у класі, '
                    'але не продавати.', year=date.today().year, site=site_name, host=host),
    }
