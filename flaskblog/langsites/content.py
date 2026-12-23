"""The starter material of a language section's parts.

``langsites/data/<code>/content.json``::

    {"explained_in": "uk",
     "grammar": [{"title": "...", "level": "A1", "paragraphs": ["..."],
                  "examples": [["text in the language", "translation"]],
                  "table": {"head": ["...", "..."], "rows": [["...", "..."]]},
                  "exercises": [{"instruction": "...",
                                 "items": [{"q": "a sentence with ___", "a": "the answer"}]}]}],
     "vocabulary": [... the same, words by topic; not every section has it ...],
     "phonetics": [... the same ...],
     "conjugator": [... the same, a table of forms per verb ...],
     "course": [... the same ...],
     "text_example": "a short text for the Text page"}

``explained_in`` is the language the explanations are written in:
Ukrainian for the sections learnt from Ukrainian, English for the
Ukrainian section (learnt by people who do not speak it yet).

A lesson may also carry its explanations in other languages, in blocks
named by their codes (``"ca": {"title": ..., "paragraphs": ..., "examples":
...}``), so that a translation stays with its lesson however the lessons are
reordered; a lesson with exercises needs them in every block too, as their
instructions are explanations. The German and French lessons are written in
Catalan and Spanish first (``ca`` and ``es`` blocks, maybe nothing at the top
level yet) and translated into the other languages later.

``load(code, lang)`` picks a language for each lesson: its block in *lang*,
else Spanish, else Catalan, else its top-level text (so that English and
French visitors get a language closer to theirs than Ukrainian). The lesson
then says which (``explained_in``) and whether that is not the visitor's
language (``fallback``), so the page can say so; no note in the section's
own language, whose lessons are explained in another by design.
"""

import functools
import io
import json
import os

from flaskblog.langsites.dictionary import DATA_DIR


_PARTS = ('grammar', 'vocabulary', 'phonetics', 'conjugator', 'course')


@functools.lru_cache(maxsize=8)
def _read(code):
    try:
        with io.open(os.path.join(DATA_DIR, code, 'content.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


# Where a lesson without the visitor's language is read from, before its
# top-level text.
FALLBACK = ('es', 'ca')


@functools.lru_cache(maxsize=32)
def load(code, lang=None):
    """The content of section *code*, each lesson explained in *lang* where
    it can be (see the module's docstring)."""
    content = _read(code)
    base = content.get('explained_in', 'uk')
    if not content:
        return content
    shown = dict(content)
    for part in _PARTS:
        if part in content:
            shown[part] = [_shown(item, lang or base, base, lang == code) for item in content[part]]
    return shown


def _shown(item, lang, base, learnt):
    """*item* in the first language it has: *lang*, Spanish, Catalan, its own.
    *learnt*: the visitor reads the section's own language (the Ukrainian
    section in Ukrainian), whose lessons are meant to be explained in another."""
    for code in (lang,) + FALLBACK + (base,):
        block = item if code == base and item.get('title') else item.get(code)
        if isinstance(block, dict) and block.get('title'):
            out = dict(item, **block) if block is not item else dict(item)
            if 'table' in block and 'table' in item and block is not item:
                out['table'] = dict(item['table'], **block['table'])
            out['explained_in'] = code
            out['fallback'] = code != lang and not learnt
            return out
    return dict(item, explained_in=base, fallback=not learnt)
