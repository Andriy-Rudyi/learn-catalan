"""The starter material of a language section's parts.

``langsites/data/<code>/content.json``::

    {"explained_in": "uk",
     "grammar": [{"title": "...", "level": "A1", "section": "Минулі часи", "paragraphs": ["..."],
                  "examples": [["text in the language", "translation"]],
                  "table": {"head": ["...", "..."], "rows": [["...", "..."]]},
                  "exercises": [{"instruction": "...",
                                 "items": [{"q": "a sentence with ___", "a": "the answer"}]}],
                  "picture": {...},
                  "more": [{"title": "...", "paragraphs": ["..."], "table": {...}, "examples": [...],
                            "text": ["..."], "listen": [{"title": "...", "lines": [["Anna", "..."]]}],
                            "picture": {...}}],
                  "mistakes": [["the wrong sentence", "the right one", "why"]]}],
     "vocabulary": [... the same, words by topic; not every section has it ...],
     "phonetics": [... the same ...],
     "writing": [... the same, with letters to trace; not every section has it ...],
     "conjugator": [... the same, a table of forms per verb ...],
     "course": [... the same ...],
     "text_example": "a short text for the Text page"}

``section`` is the topic of the lesson in the list, always in Ukrainian and
translated with the interface (flaskblog/lesson_list.py).

``picture``, ``more`` (the explanation in detail, in parts) and ``mistakes``
are optional. A picture is described, not drawn: the site draws it in its own
colours (``templates/partials/lesson_picture.html``), so that the pictures of
every lesson look alike, on both themes. ``PICTURES`` lists the kinds and the
fields of their items; ``text``, ``title`` and ``items`` are in the language
being learnt, ``note`` and the roles of a scheme in the explaining one, and a
picture may have a ``caption``. A part of ``more`` can also have a ``text`` to
read in the language being learnt, a picture of its own and recordings to
``listen`` to: lines of a speaker and words (no name: one voice), read by the
browser, the words hidden until asked for.
``"numbered": true`` in an exercise: its questions bring their own numbers. Icons are named in ``data/icons.json``
(``flask langsites icons`` adds more).

``"sheet"`` (a writing lesson, once for all its languages) is what one
traces, on the page and on the practice sheets of its PDF: ``{"style":
"print" or "hand", "letters": [["А", "а", "ма́ма"]]}`` (printed letters from
strokes.py, handwritten ones from the fonts of hands.py; an empty capital: only
the small letter) or ``"lines":
["Добрий день!"]``; the words are in the lesson's examples, with their
translations.

``"alphabet": true`` marks the phonetics lesson with the alphabet: the section's
menu begins with it.

``"sound"`` names a phonetics lesson for the tongue twisters of its sound
(phonetics/twisters.py).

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

Videos about the topic of a lesson are in ``data/<code>/videos.json``, by part
and by the lesson's top-level title (the numbers move when lessons are added)::

    {"grammar": {"<title>": [{"id": "YouTube's id", "title": "...", "channel": "..."}]}}

They stay on YouTube. A lesson without a video on its very topic has none.
"""

import functools
import io
import json
import os

from flaskblog.langsites.dictionary import DATA_DIR


# The kinds of pictures, and the fields an item of each may have.
PICTURES = {
    'cards': ('icon', 'text', 'note'),              # things with their names
    'compare': ('icon', 'title', 'note', 'items'),  # two or three choices side by side
    'scheme': ('pieces',),                          # a sentence piece by piece: [text, role(, key)]
    'timeline': ('text', 'note', 'marks'),          # ['point', 30], ['span', 10, 50], ['dots', 10, 20]; 50 is now
    'steps': ('text', 'note'),                      # one after another: check in, security, gate
    'scale': ('text', 'note', 'percent'),           # from always to never, from all to nothing
    'place': ('where', 'text', 'note'),             # a ball and a box: PLACES
    'clock': ('time', 'text', 'note'),              # "3:15"
}
PLACES = ('on', 'in', 'under', 'above', 'front', 'behind', 'beside', 'between', 'near', 'far',
          'around', 'through', 'to', 'from', 'into', 'out', 'along', 'across', 'up', 'down')

# Shown only where the visitor's block of a lesson has them: the ones of
# another language would be half a page in it.
_OWN = ('picture', 'more', 'mistakes')

_PARTS = ('grammar', 'vocabulary', 'phonetics', 'writing', 'conjugator', 'course')


@functools.lru_cache(maxsize=8)
def _read(code):
    try:
        with io.open(os.path.join(DATA_DIR, code, 'content.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


@functools.lru_cache(maxsize=8)
def videos(code):
    """The videos of a section's lessons: part -> title -> list."""
    try:
        with io.open(os.path.join(DATA_DIR, code, 'videos.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


ICONS = os.path.join(DATA_DIR, 'icons.json')


# Where a lesson without the visitor's language is read from, before its
# top-level text.
FALLBACK = ('es', 'ca')


@functools.lru_cache(maxsize=1)
def icons():
    """The drawings of the icons in lesson pictures, by name (24 x 24, lines)."""
    with io.open(ICONS, encoding='utf-8') as handle:
        return json.load(handle)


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
            clips = videos(code).get(part, {})
            shown[part] = [dict(_shown(item, lang or base, base, lang == code), videos=clips.get(item.get('title'), ()))
                           for item in content[part]]
    return shown


def _shown(item, lang, base, learnt):
    """*item* in the first language it has: *lang*, Spanish, Catalan, its own.
    *learnt*: the visitor reads the section's own language (the Ukrainian
    section in Ukrainian), whose lessons are meant to be explained in another."""
    for code in (lang,) + FALLBACK + (base,):
        block = item if code == base and item.get('title') else item.get(code)
        if isinstance(block, dict) and block.get('title'):
            out = dict(item, **block) if block is not item else dict(item)
            for key in _OWN:
                if key not in block:
                    out.pop(key, None)
            if 'table' in block and 'table' in item and block is not item:
                out['table'] = dict(item['table'], **block['table'])
            out['explained_in'] = code
            out['fallback'] = code != lang and not learnt
            return out
    return dict(item, explained_in=base, fallback=not learnt)
