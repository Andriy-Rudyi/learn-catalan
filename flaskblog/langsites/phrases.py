"""Expressions and whole selections of a language section's texts: what
flaskblog/reader/phrases.py does for Catalan, with the section's dictionary.

A selection has no translator of its own here: it is put together word by
word from the dictionary, its expressions as a whole, and the page says so.
"""

import re

from flaskblog.langsites import dictionary
from flaskblog.reader import phrases

# A key may begin with "to " where the text has the bare verb.
_STARTS = {'en': ('', 'to ')}
_ONES = {'my', 'your', 'his', 'her', 'its', 'our', 'their'}
# Articles: left out where the other language has none (Ukrainian) or the
# dictionary gives no equivalent.
_ARTICLES = {
    'en': {'the', 'a', 'an'},
    'es': {'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas'},
    'fr': {'le', 'la', 'les', "l'", 'un', 'une', 'des'},
    'de': {'der', 'die', 'das', 'den', 'dem', 'des', 'ein', 'eine', 'einen', 'einem', 'einer', 'eines'},
}
_EUPHONY = {'у': 'в', 'в': 'у', 'і': 'й', 'й': 'і'}
# Small words have homonyms ("a", the letter; "for", the conjunction): the
# parts of speech to believe first.
_SMALL = ('article', 'pronoun', 'preposition')
# Not a meaning but a remark about the word.
_REMARK = re.compile(r'(?:initialism|abbreviation|alternative|contraction|obsolete) ')
_PIECE = re.compile(r"^(\W*)(.*?)(\W*)$", re.DOTALL)
ENOUGH = 0.6          # share of the words a language must have to be used


def _forms(code):
    def forms(word):
        from flaskblog.langsites import kaikki
        found = list(kaikki.lemmas(code, word))
        if code == 'en':
            found += dictionary._english_bases(word)
            if word in _ONES:
                found += ["one's", "someone's"]
        if code == 'uk' and word in _EUPHONY:
            found.append(_EUPHONY[word])
        return found
    return forms


def find(code, chunks, focus=None):
    """[(start, end, key)] of the dictionary's expressions in *chunks*."""
    chunks = [chunk.replace(dictionary._STRESS, '') for chunk in chunks]
    return phrases.find(chunks, dictionary.index(code).keys, _forms(code), lang=code, focus=focus,
                        starts=_STARTS.get(code, ('',)))


def _meaning(entries, lang):
    """The first equivalent of the first entry that has one, short."""
    for unsure in (False, True):
        for entry in entries:
            items = [item for item in entry.get(lang, ())
                     if unsure or not (isinstance(item, dict) and item.get('unsure'))]
            texts = [dictionary.item_word(item) for item in items]
            if lang == 'en' and not texts:
                texts = dictionary.translations(entry, 'en')
            for text in texts:
                text = re.split(r'[,;/]', dictionary._BRACKETS.sub(' ', text))[0]
                text = ' '.join(text.replace(dictionary._STRESS, '').split())
                if lang == 'en':
                    text = re.sub(r'^to (?=\S)', '', text)
                if text and not text.startswith('-') and not _REMARK.match(text):
                    return text
    return None


def _pieces(code, chunks, found, lang):
    """[(before, entries, the word, after)] of a text: each expression of
    *found* that has an equivalent in *lang* as one piece, every other word
    on its own, with their punctuation."""
    places = {}
    taken = 0
    for start, end, key in sorted(found):
        if start >= taken and _meaning(dictionary.lookup(code, key), lang):
            places[start] = (end, key)
            taken = end
    queue = []
    index = 0
    while index < len(chunks):
        if index in places:
            end, key = places[index]
            _before, text, after = phrases.cut(chunks, index, end, key)
            queue.append((text, key))
            queue += [(after, None)] if after else []
            index = end
        else:
            queue.append((chunks[index], None))
            index += 1
    pieces = []
    for text, key in queue:
        before, word, after = _PIECE.match(text).groups()
        if key is not None:
            entries = dictionary.lookup(code, key)
            after = after.lstrip("'’")    # "besoin d'", melted into the next word
        else:
            entries = dictionary.find(code, word)[0] if word else []
            entries = sorted(entries, key=lambda entry: (_SMALL.index(entry['pos']) if entry['pos'] in _SMALL
                                                         else len(_SMALL)))
            if phrases.normal(word) in _ARTICLES.get(code, ()):
                entries = [entry for entry in entries if entry['pos'] in _SMALL]
        pieces.append((before, entries, word, after))
    return pieces


def gloss(code, chunks, langs):
    """(language, line): the text word by word in the first of *langs* the
    dictionary has most of its words in, or (None, None)."""
    expressions = find(code, chunks)
    articles = _ARTICLES.get(code, ())
    best = (0, None, None)
    for lang in langs:
        line, done, words = [], 0, 0
        for before, entries, word, after in _pieces(code, chunks, expressions, lang):
            if word and phrases.normal(word) in articles:
                found = '' if lang == 'uk' else (_meaning(entries, lang) or '')
            else:
                found = _meaning(entries, lang) if word else ''
                words += bool(word)
                done += bool(word and found)
            text = before + (word if found is None else found) + after
            if text:
                line.append(text)
        share = done / words if words else 0
        if share > best[0]:
            best = (share, lang, ' '.join(line))
        if share >= ENOUGH:
            break
    return best[1], best[2]
