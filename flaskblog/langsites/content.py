"""The starter material of a language section's parts.

``langsites/data/<code>/content.json``::

    {"explained_in": "uk",
     "grammar": [{"title": "...", "level": "A1", "paragraphs": ["..."],
                  "examples": [["text in the language", "translation"]],
                  "table": {"head": ["...", "..."], "rows": [["...", "..."]]}}],
     "phonetics": [... the same ...],
     "conjugator": [... the same, a table of forms per verb ...],
     "course": [... the same ...],
     "text_example": "a short text for the Text page"}

``explained_in`` is the language the explanations are written in:
Ukrainian for the sections learnt from Ukrainian, English for the
Ukrainian section (learnt by people who do not speak it yet).

An item may also carry its explanations in another language, in a block
named by its code (``"ca": {"title": ..., "paragraphs": ..., "examples":
...}``), so that the translation stays with its lesson however the lessons
are reordered. When the site's language has such a block in every lesson
of a section, ``load(code, lang)`` shows them instead, with ``explained_in``
set to that language; until then the section stays in its own language.
"""

import functools
import io
import json
import os

from flaskblog.langsites.dictionary import DATA_DIR


_PARTS = ('grammar', 'phonetics', 'conjugator', 'course')


@functools.lru_cache(maxsize=8)
def _read(code):
    try:
        with io.open(os.path.join(DATA_DIR, code, 'content.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


@functools.lru_cache(maxsize=32)
def load(code, lang=None):
    """The content of section *code*, explained in *lang* where every
    lesson has a block in it."""
    content = _read(code)
    items = [item for part in _PARTS for item in content.get(part, ())]
    if not lang or lang == content.get('explained_in') or not items \
            or not all(isinstance(item.get(lang), dict) for item in items):
        return content
    translated = dict(content, explained_in=lang)
    for part in _PARTS:
        if part in content:
            translated[part] = [_translated(item, item[lang]) for item in content[part]]
    return translated


def _translated(item, block):
    """*item* with the fields of *block*; a table keeps its lang_columns."""
    out = dict(item, **block)
    if 'table' in block and 'table' in item:
        out['table'] = dict(item['table'], **block['table'])
    return out
