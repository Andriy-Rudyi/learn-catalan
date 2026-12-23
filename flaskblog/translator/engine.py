"""The site's own translator, built to get better as it is used.

A sentence is translated, best first, from:

1. the translation memory: sentences people translated, the ones approved
   on /translator (TranslationMemory), the set phrases of everyday talk
   (data/phrases.json: "Bon profit!" is nobody's profit) and the ones
   bundled with the course (dictionary examples, grammar examples);
2. the dictionary, when the text is one of its words or expressions;
3. a neural model in the visitor's browser (models.py): nothing of it is
   here, the page puts its translation where this one has none;
4. without the model, or when asked for, word by word: the dictionary's fixed expressions, contractions (del, al),
   articles as the target language uses them, clitics (l', d', -ho) and the
   reader's analysis of forms (decidiren -> decidir). This is a gloss, not a
   translation, and is shown as one.

When the memory has a sentence close to the one asked for, it is offered
too. Every approved correction goes into the memory, so the next time the
same sentence comes out right.

Catalan is the language of the site: one side of every translation is
Catalan. Into Catalan, word by word uses the dictionary the other way round.
"""

import difflib
import hashlib
import json
import os
import re
import time
import unicodedata
from collections import defaultdict, namedtuple

from flask import current_app

from flaskblog import db
from flaskblog.languages import SOURCE
from flaskblog.models import SenseTranslation, TranslationMemory, Word, WordSense, WordTranslation

MAX_TEXT = 2000           # characters per request
MAX_SENTENCES = 400       # when the page has cut the text itself
CACHE_SECONDS = 3600      # dictionary and bundled memory: seconds of work on a small server
MEMORY_SECONDS = 60       # approved sentences from the database
SIMILAR_RATIO = 0.6       # how close a memory sentence must be to be offered
MAX_PHRASE = 12           # tokens of a fixed expression
MAX_TERM = 5              # words of a text looked up whole in the dictionary
PHRASES = os.path.join(os.path.dirname(__file__), 'data', 'phrases.json')
LEVEL_RANK = {'A1': 0, 'A2': 1, 'B1': 2, 'B2': 3, 'C1': 4}

Pair = namedtuple('Pair', 'source target origin')

APOSTROPHES = "'’"
_SENTENCE = re.compile(r'[^.!?…]+[.!?…]*["»”)]*\s*|\S+')
_TOKEN = re.compile(r"[\w·]+(?:['’][\w·]+)*(?:-[\w·]+)*|[^\w\s]", re.UNICODE)
_ELIDED = re.compile(r"^([ldmtsn])['’](?=\w)", re.IGNORECASE)
_CLITIC = re.compile(r"^(.+?)(-(?:hi|ho|la|les|li|lo|los|me|ne|nos|se|te|us|vos|en|el|m|t|s|n|l|ns|ls))+$",
                     re.IGNORECASE)
_ENDING = re.compile(r'\s*([.!?…]*)\s*$')
_PARENTHESES = re.compile(r'\([^)]*\)')

# Function words the dictionary cannot translate word for word.
ARTICLES = {
    'uk': {},
    'en': {'el': 'the', 'la': 'the', 'els': 'the', 'les': 'the', "l'": 'the', 'lo': 'the',
           'un': 'a', 'una': 'a', 'uns': 'some', 'unes': 'some'},
    'fr': {'el': 'le', 'la': 'la', 'els': 'les', 'les': 'les', "l'": "l'", 'lo': 'le',
           'un': 'un', 'una': 'une', 'uns': 'des', 'unes': 'des'},
    'es': {'el': 'el', 'la': 'la', 'els': 'los', 'les': 'las', "l'": 'el', 'lo': 'lo',
           'un': 'un', 'una': 'una', 'uns': 'unos', 'unes': 'unas'},
}
CONTRACTIONS = {
    'al': {'uk': 'до', 'en': 'to the', 'fr': 'au', 'es': 'al'},
    'als': {'uk': 'до', 'en': 'to the', 'fr': 'aux', 'es': 'a los'},
    'del': {'uk': 'з', 'en': 'of the', 'fr': 'du', 'es': 'del'},
    'dels': {'uk': 'з', 'en': 'of the', 'fr': 'des', 'es': 'de los'},
    'pel': {'uk': 'через', 'en': 'through the', 'fr': 'par le', 'es': 'por el'},
    'pels': {'uk': 'через', 'en': 'through the', 'fr': 'par les', 'es': 'por los'},
    "d'": {'uk': 'з', 'en': 'of', 'fr': "d'", 'es': 'de'},
    'de': {'uk': 'з', 'en': 'of', 'fr': 'de', 'es': 'de'},
    'a': {'uk': 'до', 'en': 'to', 'fr': 'à', 'es': 'a'},
}
# "va obrir", "ha obert": the auxiliary goes, the verb says what tense it is.
PAST_AUXILIARIES = {'vaig', 'vas', 'vares', 'va', 'vam', 'vàrem', 'vau', 'vàreu', 'van', 'varen'}
PERFECT_AUXILIARIES = {'he', 'has', 'ha', 'hem', 'heu', 'han', 'havia', 'havies', 'havíem', 'havíeu', 'havien'}
# Elided and attached pronouns, as the dictionary has them.
CLITICS = {"m'": 'em', "t'": 'et', "s'": 'es', "n'": 'en', "l'": 'el',
           '-me': 'em', '-te': 'et', '-se': 'es', '-ne': 'en', '-n': 'en', '-hi': 'hi', '-ho': 'ho',
           '-la': 'el', '-les': 'el', '-li': 'li', '-lo': 'el', '-los': 'el', '-l': 'el',
           '-nos': 'ens', '-ns': 'ens', '-vos': 'us', '-us': 'us', '-m': 'em', '-t': 'et', '-s': 'es'}


# -- text helpers ---------------------------------------------------------------------

def normalise(text):
    """Lower case, one kind of apostrophe, no punctuation: the key of a sentence."""
    text = unicodedata.normalize('NFC', text or '').lower().replace('’', "'")
    text = re.sub(r"[^\w\s'·-]", ' ', text)
    return ' '.join(text.split())


def key_of(text):
    return hashlib.sha1(normalise(text).encode('utf-8')).hexdigest()


def sentences(text):
    """The text cut into sentences, each with the spaces after it."""
    text = unicodedata.normalize('NFC', (text or '').replace('\r\n', '\n'))
    return [part for part in _SENTENCE.findall(text) if part]


def _first_meaning(translation, lang):
    """'дім, будинок; рід' -> 'дім': the first word of the first meaning."""
    for meaning in (translation or '').split(';'):
        for item in _PARENTHESES.sub('', meaning).split(','):
            text = item.strip()
            if lang == 'en' and text.startswith('to '):
                text = text[3:]
            if text:
                return text
    return None


def _cached(name, seconds, build):
    store = current_app.extensions.setdefault('translator_cache', {})
    entry = store.get(name)
    now = time.monotonic()
    if entry is None or entry[0] < now:
        entry = (now + seconds, build())
        store[name] = entry
    return entry[1]


def forget():
    """Drop the caches (after an approval, and in tests)."""
    current_app.extensions.pop('translator_cache', None)


# -- what the translator knows --------------------------------------------------------------

def _phrases():
    """{tokens: term} of the dictionary's multi-word terms."""
    phrases = {}
    for (term,) in db.session.query(Word.term).filter(Word.term.contains(' ')):
        tokens = tuple(normalise(term).replace("'", "' ").split())
        if len(tokens) > 1:
            phrases[tokens] = term.lower()
    return phrases


def _language(lang):
    """{'words': {term: (gloss, full, slug)}, 'reverse': {phrase: term},
    'rank': {phrase: rank}} for one language, from the database.

    Plain columns, not Word objects, and one language at a time: the
    dictionary has tens of thousands of words and the server little memory."""
    first_meanings = dict(
        db.session.query(WordSense.word_id, SenseTranslation.text)
        .join(SenseTranslation, SenseTranslation.sense_id == WordSense.id)
        .filter(WordSense.position == 1, SenseTranslation.lang == lang, SenseTranslation.text != ''))
    glosses, reverse = {}, {}
    rows = (db.session.query(Word.term, Word.slug, Word.level, WordTranslation.word_id,
                             WordTranslation.translation)
            .join(WordTranslation, WordTranslation.word_id == Word.id)
            .filter(WordTranslation.lang == lang, WordTranslation.translation != ''))
    for term, slug, level, word_id, full in rows:
        first = first_meanings.get(word_id, full)
        glosses[term.lower()] = (_first_meaning(first, lang), full, slug)
        rank = (LEVEL_RANK.get(level, 5), len(term))
        for meaning in full.split(';'):
            for item in _PARENTHESES.sub('', meaning).split(','):
                item = normalise(item)
                if lang == 'en' and item.startswith('to '):
                    item = item[3:]
                if item and (item not in reverse or rank < reverse[item][1]):
                    reverse[item] = (term, rank)
    del first_meanings
    return {'words': glosses, 'reverse': {k: v[0] for k, v in reverse.items()},
            'rank': {k: v[1] for k, v in reverse.items()}}


class _Known(dict):
    """What the translator knows, built a language at a time when asked for
    (known['uk'], known['phrases'])."""

    def __missing__(self, key):
        if key == 'phrases':
            return _cached('phrases', CACHE_SECONDS, _phrases)
        return _cached('dictionary:' + key, CACHE_SECONDS, lambda: _language(key))


def dictionary():
    return _Known()


def _bundled_pairs():
    """{lang: [(catalan, translation)]}: the course's own translated sentences."""
    from flaskblog.grammar import service as grammar
    pairs = defaultdict(list)
    rows = (db.session.query(Word.example_ca, WordTranslation.lang, WordTranslation.example)
            .join(WordTranslation, WordTranslation.word_id == Word.id)
            .filter(Word.example_ca.isnot(None), Word.example_ca != '',
                    WordTranslation.example.isnot(None), WordTranslation.example != ''))
    for example_ca, lang, example in rows:
        pairs[lang].append((example_ca, example))
    try:
        for unit in grammar.load_units():
            for example in unit.get('examples', []):
                if example.get('ca') and example.get('uk'):
                    pairs['uk'].append((example['ca'], example['uk']))
        for version in grammar.load_translations('en').values():
            for example in version.get('examples', []):
                if example.get('ca') and example.get('en'):
                    pairs['en'].append((example['ca'], example['en']))
    except (OSError, ValueError):
        pass
    return dict(pairs)


class Memory(object):
    """Sentences in one direction, found by their key or by likeness."""

    def __init__(self):
        self.exact = {}
        self.items = []
        self.index = defaultdict(set)

    def add(self, source, target, origin, override=False):
        key = normalise(source)
        if not key or (key in self.exact and not override):
            return
        self.exact[key] = Pair(source, target, origin)
        number = len(self.items)
        self.items.append((key, Pair(source, target, origin)))
        for token in set(key.split()):
            if len(token) > 3:
                self.index[token].add(number)

    def find(self, sentence):
        return self.exact.get(normalise(sentence))

    def similar(self, sentence):
        """The closest sentence that is not the same, or None."""
        key = normalise(sentence)
        tokens = [t for t in set(key.split()) if len(t) > 3]
        counts = defaultdict(int)
        for token in tokens:
            for number in self.index.get(token, ()):
                counts[number] += 1
        best, best_ratio = None, SIMILAR_RATIO
        for number, _count in sorted(counts.items(), key=lambda kv: -kv[1])[:40]:
            other, pair = self.items[number]
            if other == key:
                continue
            ratio = difflib.SequenceMatcher(None, key, other).ratio()
            if ratio > best_ratio:
                best, best_ratio = pair, ratio
        return best


def _bundled_memories():
    memories = {}
    for lang, pairs in _bundled_pairs().items():
        forward, backward = memories.setdefault((SOURCE, lang), Memory()), memories.setdefault((lang, SOURCE), Memory())
        for catalan, other in pairs:
            forward.add(catalan, other, 'course')
            backward.add(other, catalan, 'course')
    return memories


def _approved():
    rows = TranslationMemory.query.filter_by(status=TranslationMemory.APPROVED) \
        .order_by(TranslationMemory.id).all()
    return [(row.source_lang, row.target_lang, row.source_text, row.target_text) for row in rows]


def memory(source, target):
    """The Memory for one direction: the course's sentences, and on top of
    them (winning) the ones approved on the site."""
    def build():
        bundled = _cached('bundled', CACHE_SECONDS, _bundled_memories)
        result = Memory()
        for row in _cached('approved', MEMORY_SECONDS, _approved):
            if (row[0], row[1]) == (source, target):
                result.add(row[2], row[3], 'people')
            elif (row[1], row[0]) == (source, target):
                result.add(row[3], row[2], 'people')
        base = bundled.get((source, target))
        if base is not None:
            for _key, pair in base.items:
                result.add(pair.source, pair.target, pair.origin)
        return result
    return _cached('memory:%s:%s' % (source, target), MEMORY_SECONDS, build)


def phrase_rows():
    """The set phrases as data/phrases.json has them. The page gets them too
    (translator.js, setPhrase): a server that has just started needs seconds
    for its first answer, and the model would call "Bon profit!" a profit."""
    def read():
        with open(PHRASES, encoding='utf-8') as handle:
            return json.load(handle)
    return _cached('phrase rows', CACHE_SECONDS, read)


def _set_phrases():
    """{(source, target): {key: translation}} of data/phrases.json: the
    first wording of each language is the one given."""
    phrases = defaultdict(dict)
    for row in phrase_rows():
        for other in row:
            if other != SOURCE:
                for source, target in ((SOURCE, other), (other, SOURCE)):
                    for wording in row[source]:
                        phrases[source, target].setdefault(normalise(wording), row[target][0])
    return dict(phrases)


def _dressed(sentence, text, target):
    """*text* with the capital letter and the final marks of *sentence*."""
    ending = _ENDING.search(sentence).group(1)
    if target == 'fr' and ending[:1] in ('!', '?'):
        ending = '\u00a0' + ending
    first = sentence.lstrip('«"(¡¿ ')[:1]
    if first.isupper():
        text = text[0].upper() + text[1:]
    elif first.islower() and not re.match(r'I\b', text):
        text = text[0].lower() + text[1:]
    return text + ending


def set_phrase(sentence, source, target):
    """What data/phrases.json has for exactly this sentence, or None."""
    phrase = _cached('set phrases', CACHE_SECONDS, _set_phrases).get((source, target), {}).get(normalise(sentence))
    return _dressed(sentence, phrase, target) if phrase else None


def _whole(sentence, source, target, known, mem):
    """The sentence as people, the set phrases or the dictionary translate
    it, or None: what no model does better."""
    pair = mem.find(sentence)
    if pair is None or pair.origin != 'people':
        phrase = set_phrase(sentence, source, target)
        if phrase:
            return {'target': phrase, 'method': 'memory', 'origin': 'phrases'}
    if pair is not None:
        return {'target': pair.target, 'method': 'memory', 'origin': pair.origin}
    # A word or an expression looked up, not a sentence of one word.
    key = normalise(sentence)
    size = len(key.split())
    if size > MAX_TERM or (size == 1 and _ENDING.search(sentence).group(1)):
        return None
    if source == SOURCE:
        gloss, full, slug = known[target]['words'].get(key, (None, None, None))
        return {'target': full, 'method': 'dictionary', 'slug': slug} if gloss else None
    if source == 'en' and key.startswith('to '):
        key = key[3:]
    term = known[source]['reverse'].get(key)
    return {'target': term, 'method': 'dictionary'} if term else None


# -- word by word -------------------------------------------------------------------------------

def _tokens(sentence):
    """Words and punctuation; elided articles and clitic pronouns apart."""
    out = []
    for match in _TOKEN.finditer(sentence):
        text = match.group(0)
        space = match.end() < len(sentence) and sentence[match.end()].isspace()
        if not re.match(r'\w', text):
            out.append({'text': text, 'space': space, 'punct': True})
            continue
        elided = _ELIDED.match(text)
        if elided:
            out.append({'text': text[:2], 'space': False, 'punct': False})
            text = text[2:]
        clitics = []
        attached = _CLITIC.match(text)
        if attached and '-' in text:
            head, _, tail = text.partition('-')
            clitics = ['-' + part for part in tail.split('-')]
            text = head
        out.append({'text': text, 'space': space and not clitics, 'punct': False})
        for number, clitic in enumerate(clitics):
            last = number == len(clitics) - 1
            out.append({'text': clitic, 'space': space and last, 'punct': False})
    return out


def _next_word(tokens, i):
    """The next word after tokens[i], skipping clitics ("va", "-ho"), or None."""
    for token in tokens[i + 1:]:
        if token['punct']:
            return None
        if token['text'].startswith('-') or token['text'].lower().replace('’', "'") in CLITICS:
            continue
        return token['text']
    return None


def _auxiliary(low, following, morphology):
    """A tense label when *low* is "va" before an infinitive or "ha" before a
    participle (those verbs go with the main verb), else None."""
    if following is None or (low not in PAST_AUXILIARIES and low not in PERFECT_AUXILIARIES):
        return None
    slots = [slot for _lemma, kind, slot in morphology.readings(following) if kind == 'verb']
    if low in PAST_AUXILIARIES and any(slot[1] == 'infinitiu-present' for slot in slots):
        return 'passat perifràstic'
    if low in PERFECT_AUXILIARIES and any(slot[0] == 'particip' for slot in slots):
        return 'perfet' if low in ('he', 'has', 'ha', 'hem', 'heu', 'han') else 'plusquamperfet'
    return None


def _from_catalan(sentence, target, known):
    from flaskblog.reader import morphology
    from flaskblog.reader.routes import _form_label
    words = known[target]['words']
    phrases = known['phrases']
    tokens = _tokens(sentence)
    out, i, previous, pending_tense = [], 0, '', None
    while i < len(tokens):
        token = tokens[i]
        if token['punct']:
            out.append({'text': token['text'], 'gloss': token['text'], 'space': token['space'], 'punct': True})
            i += 1
            continue
        # The longest fixed expression of the dictionary starting here.
        matched = None
        for length in range(min(MAX_PHRASE, len(tokens) - i), 1, -1):
            span = tokens[i:i + length]
            if any(t['punct'] for t in span):
                continue
            key = tuple(normalise(t['text']).replace("'", "' ").strip() for t in span)
            key = tuple(part for piece in key for part in piece.split())
            if key in phrases and phrases[key] in words:
                matched = (length, phrases[key])
                break
        if matched:
            length, term = matched
            gloss, full, slug = words[term]
            out.append({'text': ' '.join(t['text'] for t in tokens[i:i + length]), 'gloss': gloss,
                        'full': full, 'lemma': term, 'slug': slug, 'space': tokens[i + length - 1]['space']})
            i += length
            continue
        text = token['text']
        low = text.lower().replace('’', "'")
        entry = {'text': text, 'space': token['space']}
        following = _next_word(tokens, i)
        auxiliary = _auxiliary(low, following, morphology)
        if auxiliary:
            entry.update(gloss='', auxiliary=auxiliary)
            pending_tense = auxiliary
            out.append(entry)
            previous = text
            i += 1
            continue
        if low in CONTRACTIONS:
            entry['gloss'] = CONTRACTIONS[low][target]
        elif low in ARTICLES['fr']:
            entry['gloss'] = ARTICLES[target].get(low, '')
        elif low in CLITICS and CLITICS[low] in words:
            entry['gloss'], entry['full'], entry['slug'] = words[CLITICS[low]]
            entry['lemma'] = CLITICS[low]
        else:
            found = None
            if low in words:
                found = (low, 'word', None)
            else:
                for lemma, kind, slot in morphology.readings(text, previous, known=lambda l: l in words):
                    if lemma.lower() in words:
                        found = (lemma.lower(), kind, slot)
                        break
            if found:
                lemma, kind, slot = found
                entry['gloss'], entry['full'], entry['slug'] = words[lemma]
                entry['lemma'] = lemma
                if kind == 'verb' and slot:
                    entry['form'] = _form_label({'kind': 'verb', 'slot': slot})
                if pending_tense:
                    entry['form'] = pending_tense
            else:
                entry['gloss'] = None    # not known: the word stays as it is
            pending_tense = None
        out.append(entry)
        previous = text
        i += 1
    return out


# Words the dictionary cannot find from these languages (inflected
# pronouns, auxiliaries), straight to Catalan.
FUNCTION_WORDS = {
    'uk': {'я': 'jo', 'ти': 'tu', 'він': 'ell', 'вона': 'ella', 'воно': 'ell', 'ми': 'nosaltres',
           'ви': 'vosaltres', 'вони': 'ells', 'мій': 'meu', 'моя': 'meva', 'моє': 'meu', 'мої': 'meus',
           'твій': 'teu', 'твоя': 'teva', 'твоє': 'teu', 'твої': 'teus', 'наш': 'nostre', 'наша': 'nostra',
           'наше': 'nostre', 'наші': 'nostres', 'ваш': 'vostre', 'ваша': 'vostra', 'ваше': 'vostre',
           'ваші': 'vostres', 'його': 'seu', 'її': 'seva', 'їхній': 'seu', 'їхня': 'seva', 'і': 'i', 'й': 'i',
           'та': 'i', 'але': 'però', 'або': 'o', 'чи': 'o', 'що': 'que', 'не': 'no', 'так': 'sí',
           'в': 'a', 'у': 'a', 'на': 'a', 'до': 'a', 'з': 'de', 'із': 'de', 'зі': 'de', 'для': 'per a'},
    'en': {'i': 'jo', 'you': 'tu', 'he': 'ell', 'she': 'ella', 'we': 'nosaltres', 'they': 'ells',
           'is': 'és', 'are': 'són', 'am': 'soc', 'was': 'era', 'were': 'eren', 'my': 'meu', 'your': 'teu',
           'his': 'seu', 'her': 'seva', 'our': 'nostre', 'their': 'seu', 'and': 'i', 'but': 'però',
           'or': 'o', 'not': 'no', "don't": 'no', "doesn't": 'no', 'to': 'a', 'in': 'a', 'of': 'de'},
    'fr': {'je': 'jo', 'tu': 'tu', 'il': 'ell', 'elle': 'ella', 'nous': 'nosaltres', 'vous': 'vosaltres',
           'ils': 'ells', 'elles': 'elles', 'est': 'és', 'sont': 'són', 'suis': 'soc', 'mon': 'meu',
           'ma': 'meva', 'mes': 'meus', 'et': 'i', 'mais': 'però', 'ou': 'o', 'ne': '', 'pas': 'no',
           'à': 'a', 'au': 'al', 'de': 'de', 'du': 'del', 'en': 'a', 'dans': 'a'},
}

# Endings a Ukrainian stem can have in the dictionary (nominative, infinitive).
NOMINATIVE = {
    'uk': ('', 'о', 'а', 'я', 'ь', 'ий', 'ій', 'е', 'и', 'ти', 'іти', 'ати', 'ити', 'увати', 'ювати'),
    'en': ('',),
    'fr': ('',),
}


def _endings(word, lang):
    """Forms to try for a word not found as it is (very rough stemming)."""
    if lang == 'uk':
        cut = ('ами', 'ями', 'ові', 'еві', 'ого', 'ому', 'ими', 'ій', 'ий', 'ої', 'ою', 'ею', 'ів', 'ах',
               'ях', 'ам', 'ям', 'ом', 'ем', 'ть', 'ла', 'ли', 'ло', 'в', 'а', 'я', 'у', 'ю', 'і', 'и', 'е', 'о')
        stems = [word[:-len(end)] for end in cut if word.endswith(end) and len(word) - len(end) >= 3]
        # Verbs: "живе", "живуть" -> жи(ти); "працює" -> працю(вати)
        for end in ('юють', 'ують', 'ює', 'ує', 'ють', 'ить', 'ать', 'ять', 'уть', 'ете', 'емо', 'ите', 'имо',
                    'еш', 'иш', 'ю', 'у', 'е'):
            if word.endswith(end) and len(word) - len(end) >= 2:
                stems.append(word[:-len(end)])
        return [word] + stems
    if lang == 'en':
        forms = []
        for end, add in (('ies', 'y'), ('es', ''), ('s', ''), ('ed', ''), ('ed', 'e'), ('ing', ''), ('ing', 'e')):
            if word.endswith(end) and len(word) - len(end) >= 2:
                forms.append(word[:-len(end)] + add)
        return forms
    if lang == 'fr':
        return [word[:-1]] if word.endswith(('s', 'x', 'e')) and len(word) > 3 else []
    return []


def _into_catalan(sentence, source, known):
    reverse = known[source]['reverse']
    tokens = _tokens(sentence) if source != 'uk' else [
        {'text': m.group(0), 'space': m.end() < len(sentence) and sentence[m.end()].isspace(),
         'punct': not re.match(r'\w', m.group(0))}
        for m in re.finditer(r"[\w'’-]+|[^\w\s]", sentence)]
    out, i = [], 0
    skip = {'en': {'the', 'a', 'an'}, 'fr': {'le', 'la', 'les', "l'", 'un', 'une', 'des'}, 'uk': set()}[source]
    while i < len(tokens):
        token = tokens[i]
        if token['punct']:
            out.append({'text': token['text'], 'gloss': token['text'], 'space': token['space'], 'punct': True})
            i += 1
            continue
        matched = None
        for length in range(min(4, len(tokens) - i), 0, -1):
            span = tokens[i:i + length]
            if any(t['punct'] for t in span):
                continue
            key = normalise(' '.join(t['text'] for t in span))
            if length == 1 and key in skip:
                break
            if key in FUNCTION_WORDS.get(source, {}) and length == 1:
                matched = (1, FUNCTION_WORDS[source][key])
                break
            if key in reverse:
                matched = (length, reverse[key])
                break
        if matched:
            length, term = matched
            out.append({'text': ' '.join(t['text'] for t in tokens[i:i + length]), 'gloss': term,
                        'lemma': term.lower(), 'space': tokens[i + length - 1]['space']})
            i += length
            continue
        low = normalise(token['text'])
        entry = {'text': token['text'], 'space': token['space']}
        if low in skip:
            entry['gloss'] = ''
        else:
            # Dictionary forms the word can come from ("місті" -> місто, міст),
            # the most common one first.
            rank = known[source]['rank']
            candidates = set()
            for stem in _endings(low, source):
                for end in NOMINATIVE.get(source, ('',)):
                    if stem + end in reverse:
                        candidates.add(stem + end)
            best = min(candidates, key=lambda k: (rank[k][0], abs(len(k) - len(low)), rank[k][1])) \
                if candidates else None
            term = reverse[best] if best else None
            entry['gloss'] = term
            if term:
                entry['lemma'] = term.lower()
                entry['guess'] = True
        out.append(entry)
        i += 1
    return out


OPENING = '«(¿¡"“'


def _join(tokens):
    """The glosses as a line of text: words apart, punctuation attached."""
    line, opened = '', True
    for token in tokens:
        gloss = token.get('gloss')
        if gloss == '':
            continue
        text = gloss if gloss is not None else token['text']
        if token.get('punct') and text not in OPENING:
            line += text
            opened = False
            continue
        if line and not opened and not line.endswith("'"):
            line += ' '
        line += text
        opened = token.get('punct', False)
    return line.strip()


def _capitalise(source, line):
    stripped = source.lstrip('«"(¡¿ ')
    if stripped[:1].isupper() and line:
        return line[0].upper() + line[1:]
    return line


# -- public ----------------------------------------------------------------------------------------

def translate(text, source, target, parts=None, words=True):
    """{'sentences': [{source, target, method, similar, tokens}]} for *text*,
    or for its sentences *parts* when the page has cut it already.

    method: 'memory' (a sentence people translated), 'dictionary' (one of its
    words or expressions), 'words' (word by word) or, with words=False, None:
    the browser's model translates those, and the glosses, the slow part, are
    not made."""
    text = (text or '')[:MAX_TEXT]
    known = dictionary()
    mem = memory(source, target)
    result = []
    for sentence in sentences(text) if parts is None else parts:
        stripped = sentence.strip()
        if not stripped:
            continue
        item = {'source': stripped, 'similar': None}
        whole = _whole(stripped, source, target, known, mem)
        if whole is not None:
            item.update(whole, tokens=None)
        else:
            if not words:
                item.update(target='', method=None, tokens=None)
            else:
                if source == SOURCE:
                    tokens = _from_catalan(stripped, target, known)
                else:
                    tokens = _into_catalan(stripped, source, known)
                item.update(target=_capitalise(stripped, _join(tokens)), method='words', tokens=tokens)
            close = mem.similar(stripped)
            if close is not None:
                item['similar'] = {'source': close.source, 'target': close.target}
        result.append(item)
    return {'source': source, 'target': target, 'sentences': result}


GLOSS_LANGUAGES = tuple(sorted(ARTICLES))


def gloss_lemmas(text, known):
    """The dictionary words a gloss of the Catalan *text* may need, in lower
    case; *known* tells whether a lemma is a word of the dictionary."""
    from flaskblog.reader import morphology
    lemmas, previous = set(), ''
    for token in _tokens(text):
        if token['punct']:
            continue
        low = token['text'].lower().replace('’', "'")
        lemmas.add(CLITICS.get(low, low))
        if low not in ARTICLES['fr'] and low not in CONTRACTIONS:
            lemmas.update(lemma.lower() for lemma, _kind, _slot
                          in morphology.readings(token['text'], previous, known=known))
        previous = token['text']
    return lemmas


def _expression_key(text):
    """The words of an expression as _from_catalan cuts them; it may end in
    the "d'" of the next word ("arran d'")."""
    text, last = text.rsplit(' ', 1) if text.endswith(tuple(APOSTROPHES)) else (text, '')
    return tuple(normalise(token['text']) for token in _tokens(text)) + tuple(normalise(last).split())


def gloss(text, target, translations, expressions=()):
    """The Catalan *text* word by word in *target*, for a few words of a
    book, without the whole dictionary in memory: *translations* is {term in
    lower case: its translation}, *expressions* [(as in the text, term)].
    Returns (the line, how many words got a translation)."""
    words = {term: (_first_meaning(full, target), full, None) for term, full in translations.items()}
    known = {target: {'words': words},
             'phrases': {_expression_key(found): term.lower() for found, term in expressions}}
    tokens = _from_catalan(text, target, known)
    done = sum(1 for token in tokens if 'full' in token and token['gloss'])
    return _capitalise(text, _join(tokens)), done


def propose(source, target, source_text, target_text, user, approved):
    """A better translation of one sentence, from someone on the site."""
    row = TranslationMemory(
        source_lang=source, target_lang=target, source_key=key_of(source_text),
        source_text=source_text.strip(), target_text=target_text.strip(),
        status=TranslationMemory.APPROVED if approved else TranslationMemory.PENDING,
        created_by=user.id if user is not None else None,
    )
    if approved:
        row.decided_by = row.created_by
        from datetime import datetime
        row.decided_at = datetime.utcnow()
    db.session.add(row)
    return row
