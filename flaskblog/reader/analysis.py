"""The analysis of a work: numbered notes in its text for every reader.

``analysis.json`` in the work's folder holds them, chapter by chapter, in
the order of the text:

    {"1": [{"at": "strong caricature of himself", "uk": "...", "en": "..."}]}

``at`` is a passage of the chapter, letter for letter and only once in it;
its number stands after it. The notes are in Ukrainian and English: the
other interface languages show the English ones. They do not give away what
happens later in the book. static/book-notes.js puts the numbers in the text;
the page also lists the notes under it.
"""

import functools
import io
import json
import os


@functools.lru_cache(maxsize=32)
def load(folder):
    try:
        with io.open(os.path.join(folder, 'analysis.json'), encoding='utf-8') as handle:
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


def chapter(folder, number, paragraphs, locale):
    """[{number, first, last, quote, text, lang}] of a chapter."""
    lang = 'uk' if locale == 'uk' else 'en'
    found = []
    for note in load(folder).get(str(number), ()):
        where = place(paragraphs, note['at'])
        if where:
            found.append({'number': len(found) + 1, 'first': where[0], 'last': where[1], 'quote': note['at'],
                          'text': note[lang], 'lang': lang})
    return found
