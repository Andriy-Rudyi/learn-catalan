"""Expressions of the dictionary as they stand in a text.

Click "llet" in "sempre tenia mala llet" and the panel shows *tenir mala
llet* before the word; select a few words and every expression among them is
found. The Catalan reader and the language sections share ``find``: they
only differ in the list of expressions and in how a word of the text leads
to its dictionary form.

The words of a text are its runs of non-space characters ("chunks"), as
static/reader.js cuts them, so a place found here is a place on the page.
"""

import bisect
import re

from flaskblog.reader import morphology

MAX_WORDS = 12        # words of the longest expression looked for
CONTEXT = 8           # words the page sends on each side of a click

_CORE = re.compile(r'\w(?:.*\w)?', re.DOTALL)
_ELIDED = re.compile(r"^(?:[ldmtsnjc]|qu)'(?=\w)")
# How an expression's key may go on after the words found: "com va?",
# "to keep abreast (of something)".
_TAILS = ('?', '!', '.', '…')
# The last word of an expression, melted into the next word of the text:
# "arran del", "arran d'una" have "arran de".
_LAST = {
    'ca': {'al': 'a', 'als': 'a', 'del': 'de', 'dels': 'de', 'pel': 'per', 'pels': 'per'},
    'es': {'al': 'a', 'del': 'de'},
    'fr': {'au': 'à', 'aux': 'à', 'du': 'de', 'des': 'de'},
}
_LAST_ELIDED = (("d'", 'de'), ("qu'", 'que'))


def normal(text):
    """Lower case and one kind of apostrophe, as the keys are written."""
    return (text or '').lower().replace('’', "'")


def _split(chunk):
    """(what stands before the word, the word, what stands after it)."""
    match = _CORE.search(chunk)
    if match is None:
        return chunk, '', ''
    return chunk[:match.start()], match.group(), chunk[match.end():]


def _has_prefix(keys, prefix):
    place = bisect.bisect_left(keys, prefix)
    return place < len(keys) and keys[place].startswith(prefix)


def _has(keys, key):
    place = bisect.bisect_left(keys, key)
    return place < len(keys) and keys[place] == key


def _whole(keys, text):
    """The key *text* is, give or take its tail, or None."""
    for key in [text] + [text + tail for tail in _TAILS]:
        if _has(keys, key):
            return key
    place = bisect.bisect_left(keys, text + ' (')
    if place < len(keys) and keys[place].startswith(text + ' ('):
        return keys[place]
    return None


def find(chunks, keys, forms, lang='ca', focus=None, starts=('',)):
    """[(start, end, key)] of the expressions in *chunks*, longest first,
    without the ones inside a longer one; with *focus*, only those that
    have that word.

    *keys*: the sorted expressions, in ``normal`` form. *forms(word)*: the
    dictionary forms a word of the text may have. *starts*: what a key may
    have before its first word (English: "to ")."""
    words = [_split(normal(chunk)) for chunk in chunks]
    known = {}

    def candidates(index):
        if index not in known:
            word = words[index][1]
            known[index] = [word] + [form for form in forms(word) if form != word]
        return known[index]

    found = []

    def follow(start, index, prefix):
        """Read on from *index*: *prefix* is the key so far, with its space."""
        before, word, after = words[index]
        if not word or (before and index > start):
            return
        options = list(candidates(index))
        if index == start and _ELIDED.match(word):
            bare = _ELIDED.sub('', word)
            options += [bare] + list(forms(bare))
        endings = []
        if index > start:
            if word in _LAST.get(lang, ()):
                endings.append(_LAST[lang][word])
            endings += [full for short, full in _LAST_ELIDED if word.startswith(short)]
        if index > start and (focus is None or index >= focus):
            for option in options + endings:
                key = _whole(keys, prefix + option)
                if key is not None:
                    found.append((start, index + 1, key))
                    break
        # An expression does not go on past a full stop; a comma must be its own.
        if after not in ('', ',') or index + 1 >= len(words) or index + 1 - start >= MAX_WORDS:
            return
        for option in options:
            longer = prefix + option + after + ' '
            if _has_prefix(keys, longer):
                follow(start, index + 1, longer)

    first = 0 if focus is None else max(0, focus - MAX_WORDS + 1)
    last = len(words) if focus is None else focus + 1
    for start in range(first, last):
        for opening in starts:
            follow(start, start, opening)
    found.sort(key=lambda item: (item[0] - item[1], item[0]))
    kept = []
    for start, end, key in found:
        if not any(a <= start and end <= b for a, b, _key in kept):
            kept.append((start, end, key))
    return kept


def cut(chunks, start, end, key):
    """(before, expression, after): the words of an expression without what
    is only melted into them: "d'una" of "arran d'una" is (…"d'", "una"),
    "l'ésser estimat" has "l'" before it."""
    text = ' '.join(chunks[start:end])
    low, before, after = normal(text), '', ''
    # Same length as the text: lower case may only differ letter by letter.
    core = _CORE.search(low)
    elided = _ELIDED.match(low[core.start():]) if core and len(low) == len(text) else None
    if elided and not normal(key).startswith(elided.group()):
        place = core.start() + elided.end()
        before, text, low = text[:place], text[place:], low[place:]
    last = low.rfind(' ') + 1
    for short, full in _LAST_ELIDED:
        if last and low.startswith(short, last) and normal(key).endswith(' ' + full):
            place = last + len(short)
            text, after = text[:place], text[place:]
            break
    return before, text, after


def around(args):
    """(chunks, focus) of a click, from the request's ``before``, ``w`` and
    ``after``: the words next to the one clicked, as the page sends them."""
    before = (args.get('before') or '')[-400:].split()[-CONTEXT:]
    after = (args.get('after') or '')[:400].split()[:CONTEXT]
    return before + [(args.get('w') or '')[:80].strip() or '-'] + after, len(before)


# -- Catalan ------------------------------------------------------------------------------------

_FIXED = {'tot'}         # "amb tota" is not "amb tot"
_PRONOMINAL = re.compile(r"(?:-se|'s)$")


class Catalan(object):
    """The multi-word terms of the dictionary (*terms*).

    A click must not wait for the forms of all the verbs its neighbours may
    belong to, so it works the other way round: the forms of the words the
    expressions are made of are written down once."""

    def __init__(self, terms):
        self.terms = {}
        for term in terms:
            self.terms.setdefault(normal(term), term)
        self.keys = sorted(self.terms)
        self.variants = {}
        parts = {part.strip(',') for key in self.keys for part in key.split()} - _FIXED
        verbs = morphology.verbs()
        for part in parts:
            verb = _PRONOMINAL.sub('', part)
            if verb.endswith(('r', 're')) and verbs.service.resolve(verb) == verb:
                for form in set(verbs.forms(verb).values()):
                    self._add(form, part)
                self._add(verb, part)
            elif len(part) > 2 and part.isalpha():
                self._add(morphology.plural(part), part)
        for feminine, masculine in morphology.thesaurus().masculine.items():
            if masculine in parts and len(masculine) > 1:
                self._add(feminine, masculine)
                self._add(morphology.plural(feminine), masculine)

    def _add(self, form, part):
        form = form.lower()
        if form != part and part not in self.variants.get(form, ()):
            self.variants[form] = self.variants.get(form, ()) + (part,)

    def forms(self, word):
        """What *word* may stand for in an expression: "tenia" -> tenir,
        "quedant-se" -> quedar, quedar-se."""
        found = list(self.variants.get(word, ()))
        bare = morphology.clean(word)
        if bare != word and not _ELIDED.match(word):
            found += [bare] + list(self.variants.get(bare, ()))
        return found

    def find(self, chunks, focus=None):
        """[(start, end, term)], as ``find``."""
        return [(start, end, self.terms[key])
                for start, end, key in find(chunks, self.keys, self.forms, focus=focus)]
