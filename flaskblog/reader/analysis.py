"""The analysis of a work: numbered notes in its text for every reader.

``analysis.json`` in the work's folder holds them, chapter by chapter, in
the order of the text:

    {"1": [{"at": "coolness of judgment", "tags": ["sense", "contrast"],
            "uk": "...", "en": "...", "es": ..., "essay": "..."}]}

``at`` is a passage of the chapter, letter for letter and only once in it;
its number stands after it. A note is in every interface language; whoever
reads it in another one can open the English beside it, as the terms and the
exam are English. ``essay`` is a sentence for an essay, in English only. The
notes do not give away what happens later in the book, ``essay`` may.

``exam.json`` beside it makes the exam page: the themes and devices the
``tags`` name, characters, context, critics and essay questions. The
quotations of a theme are collected from the notes.

static/book-notes.js puts the numbers in the text; the page also lists the
notes under it.
"""

import functools
import io
import json
import os
import re


@functools.lru_cache(maxsize=32)
def load(folder, name='analysis.json'):
    try:
        with io.open(os.path.join(folder, name), encoding='utf-8') as handle:
            return json.load(handle)
    except OSError:
        return {}


def count(folder):
    """How many notes the whole work has."""
    return sum(len(notes) for notes in load(folder).values())


def place(paragraphs, passage):
    """(first, last) word of the passage, counted through the chapter as
    static/reader.js counts them, or None when it is not there."""
    before = 0
    for paragraph in paragraphs:
        start = paragraph.find(passage)
        if start >= 0:
            first = before + len(paragraph[:start + 1].split()) - 1
            return first, before + len(paragraph[:start + len(passage)].split()) - 1
        before += len(paragraph.split())
    return None


def _texts(texts, locale):
    """{text, lang, english}: the reader's language, and the English beside it
    when that is another one."""
    lang = locale if locale in texts else 'en'
    return {'text': texts[lang], 'lang': lang, 'english': texts['en'] if lang != 'en' else None}


def _tags(folder, locale):
    """{key: {key, term, name}} of the themes and devices: the English term
    and, for a reader of another language, its translation."""
    exam = load(folder, 'exam.json')
    return {item['key']: {'key': item['key'], 'term': item['name']['en'],
                          'name': item['name'].get(locale) if locale != 'en' else None}
            for item in exam.get('themes', []) + exam.get('devices', [])}


def chapter(folder, number, paragraphs, locale):
    """[{number, first, last, quote, text, lang, english, essay, tags}] of a chapter."""
    tags = _tags(folder, locale)
    found = []
    for note in load(folder).get(str(number), ()):
        where = place(paragraphs, note['at'])
        if where:
            found.append(dict(_texts(note, locale), number=len(found) + 1, first=where[0], last=where[1],
                              quote=note['at'], essay=note.get('essay'), tags=[tags[key] for key in note['tags']]))
    return found


# "Mr." and an initial do not end a sentence.
_SENTENCE = re.compile(r"(?<!\bMr\.)(?<!\bMrs\.)(?<!\bDr\.)(?<!\bSt\.)(?<=[.!?])[\"']*\s+(?=[\"']*[A-Z])")
LONG_SENTENCE = 70  # words: a longer one is quoted by its passage alone


def sentence(paragraphs, passage):
    """The sentence of the passage, to quote it whole."""
    for paragraph in paragraphs:
        start = paragraph.find(passage)
        if start >= 0:
            ends = [match.end() for match in _SENTENCE.finditer(paragraph)]
            first = max([end for end in ends if end <= start], default=0)
            last = min([end for end in ends if end >= start + len(passage)], default=len(paragraph))
            found = paragraph[first:last].strip()
            if len(found.split()) > LONG_SENTENCE:
                return '… {} …'.format(passage)
            # A speech goes on from the sentence before, or into the next one.
            if paragraph[:first].count('"') % 2:
                found = '"' + found
            if found.count('"') % 2:
                found += '"'
            return found
    return passage


def exam(folder, locale, paragraphs):
    """The exam page of a work, or None: its sections, the themes and devices
    with their quotations [{chapter, number, quote, essay}].
    ``paragraphs(number)`` gives the text of a chapter."""
    data = load(folder, 'exam.json')
    if not data:
        return None
    quotes = {}
    for number, notes in load(folder).items():
        text = paragraphs(int(number))
        for order, note in enumerate(notes, 1):
            quote = {'chapter': int(number), 'number': order, 'quote': sentence(text, note['at']),
                     'essay': note.get('essay')}
            for key in note['tags']:
                quotes.setdefault(key, []).append(quote)
    tags = _tags(folder, locale)
    page = {section: [dict(_texts(item['text'], locale), title=item.get('title')) for item in data[section]]
            for section in ('characters', 'context', 'critics', 'questions')}
    for section in ('themes', 'devices'):
        page[section] = [dict(_texts(item['text'], locale), quotes=quotes.get(item['key'], []), **tags[item['key']])
                         for item in data[section]]
    return page
