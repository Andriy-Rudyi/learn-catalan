"""A PDF of the visitor's own on /text and /<section>/text: its whole text at
once, page by page, and the words of it that the site's dictionary lacks.

The file is read in memory by a separate process (pdf_text.py) and is not
kept; neither is its text, which goes back to the browser. What stays is the
list of the words the dictionary lacks, without the person or the text:
suggestions for the editors (WordSuggestion, /suggestions/words).

A name is not a missing word: what the text writes only with a capital inside
its sentences is left out (not in German, where every noun has one). Nor is a
form of a word we have (``Catalan``, ``VARIANTS``), even if the word panel
cannot tell which.
"""

import json
import os
import re
import subprocess
import sys
import threading
from collections import Counter
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from flaskblog import db
from flaskblog.conjugation.normalizer import strip_accents
from flaskblog.i18n import gettext as _
from flaskblog.langsites import dictionary
from flaskblog.models import WordSuggestion
from flaskblog.reader import morphology

MAX_BYTES = 15 * 1024 * 1024       # under the site's MAX_CONTENT_LENGTH
MAX_PAGES = 600
MAX_CHARACTERS = 1000000           # the browser keeps them (localStorage: about 5 million)
SECONDS = 60
MAX_SUGGESTIONS = 500              # of one file: the words it uses most
LONGEST = 100                      # letters of a word; a longer run of signs is none
MIN_LETTERS = 3                    # shorter ones are mostly pieces and abbreviations
# The share of the running words the dictionary knows in a text of its language
# is above 0.9; in one of a close language (Catalan read as Spanish) below 0.6.
OWN_LANGUAGE = 0.75

_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_text.py')
_reading = threading.BoundedSemaphore(2)

_WORD = re.compile(r"[^\W\d_]+(?:['·-][^\W\d_]+)*")
# What stands around a word. static/reader.js cuts the same (EDGES).
EDGES = '\\s!-/:-@\\[-`{-~\u00a0-\u00b6\u00b8-\u00bf\u2000-\u206f\u3000-\u303f0-9'
_EDGE = re.compile('^[{0}]+|[{0}]+$'.format(EDGES))
# A word divided at the end of a line: PDFium marks the hyphen with U+FFFE.
_DIVIDED = re.compile('([^\\W\\d_]{1,60})(?:\ufffe|\u00ad\\s{0,3})([^\\W\\d_]{1,60})')
# Not words: "xiv", "p-a-u".
_NO_WORD = re.compile(r'[ivx]+|\w(?:-\w)+')
_SENTENCE_END = re.compile('[.!?…:]["\'»”’)\\]]*$')


class PdfError(Exception):
    """A file that could not be read; the message is for the visitor."""


# -- the text ---------------------------------------------------------------------------------

def read(data):
    """(the text of each page as it stands in the file, how many pages the
    file has: more than were read when it is very long)."""
    if b'%PDF-' not in data[:1024]:
        raise PdfError(_('Це не PDF. Виберіть файл .pdf.'))
    if not _reading.acquire(timeout=SECONDS / 2):
        raise PdfError(_('Зараз читається багато файлів. Спробуйте за хвилину.'))
    try:
        done = subprocess.run([sys.executable, '-I', _SCRIPT, str(MAX_PAGES), str(MAX_CHARACTERS)],
                              input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=SECONDS,
                              env={key: os.environ[key] for key in ('SYSTEMROOT',) if key in os.environ})
        found = json.loads(done.stdout.decode('ascii'))
    except (subprocess.TimeoutExpired, ValueError):
        found = {'error': 'broken'}
    finally:
        _reading.release()
    if found.get('error') == 'password':
        raise PdfError(_('Цей PDF захищений паролем. Збережіть його без пароля й завантажте знову.'))
    if found.get('error'):
        raise PdfError(_('Не вдалося прочитати цей PDF: файл пошкоджений або надто складний.'))
    if not any(_WORD.search(page) for page in found['pages']):
        raise PdfError(_('У цьому PDF немає тексту: мабуть, це скан, тобто фото сторінок.'))
    return found['pages'], found['total']


def flow(text, has):
    """The text of a page in paragraphs: its lines are the paper's, and a word
    may be divided between two of them. *has*: whether a word is known."""
    def join(match):
        first, second = match.groups()
        whole, hyphened = first + second, first + '-' + second
        return hyphened if not has(whole.lower()) and has(hyphened.lower()) else whole

    text = text.replace('\x00', '')
    longest = max(map(len, re.split('[\r\n\ufffe]', text)), default=0)
    text = _DIVIDED.sub(join, text)
    lines = [' '.join(line.split()) for line in text.splitlines()]
    paragraphs, going_on = [], False
    for line in lines:
        if not line:
            going_on = False
            continue
        if going_on:
            paragraphs[-1] += ' ' + line
        else:
            paragraphs.append(line)
        # A paragraph ends with a line that is not full: a sentence's end, or a heading.
        going_on = len(line) > longest * (.85 if _SENTENCE_END.search(line[-9:]) else .5)
    return '\n\n'.join(paragraphs)


# -- which words we have ----------------------------------------------------------------------

class Catalan:
    """The Catalan dictionary (the table of words, *terms* in lower case)."""

    # Words of grammar: the dictionary explains them at the word they are forms of.
    GRAMMAR = frozenset((
        'del dels als pel pels cal can las los les una unes uns aquell aquella aquells aquelles aquest aquesta '
        'aquests aquestes aqueix aqueixa aqueixos aqueixes meva meves meus meua meues teva teves teus teua teues '
        'seva seves seus seua seues nostra nostres vostra vostres quina quins quines quanta quants quantes tanta '
        'tants tantes tota tots totes molta molts moltes poca pocs poques alguna alguns algunes altra altres '
        'mateixa mateixos mateixes dues vam vau van vaig vas vàrem vàreu varen vares hem heu han has hagi vés vine'
    ).split())
    # Forms that are no entries of their own, unlike maldestresa or arribada.
    FORMS = ('diminutive', 'augmentative')
    SUPERLATIVE = re.compile(r'[gq]?u?íssim(?:a|s|es)?$')
    # processos, procés; bojos, lletja: boig, lleig; tranquil·la, tranquil.
    ENDINGS = ((re.compile(r'sos$'), ''), (re.compile(r't?(?:ja|jos|ges)$'), 'ig'), (re.compile(r'l·l(?:a|es)$'), 'l'))

    def __init__(self, terms):
        self.terms = terms
        self.unaccented = {strip_accents(term) for term in terms}

    def _entry(self, lemma):
        return lemma.lower() in self.terms

    def has(self, word):
        return self.missing(word) is None

    def missing(self, word):
        """What the dictionary lacks: the dictionary form of *word*, as far as
        it can be told; None when it has it."""
        plain = morphology.clean(word).lower()
        if len(plain) < MIN_LETTERS or plain in self.GRAMMAR or self.SUPERLATIVE.search(plain) \
                or self._entry(plain) or self._entry(word):
            return None
        readings = morphology.readings(plain, known=self._entry)
        if any(self._entry(lemma) for lemma, _kind, _slot in readings):
            return None
        # The accent comes and goes with the ending: pròpia, propi; exàmens, examen; humana, humà.
        singulars = morphology.singulars(plain)
        singulars += [pattern.sub(new, plain) for pattern, new in self.ENDINGS if pattern.search(plain)]
        forms = singulars + [masculine for form in [plain] + singulars for masculine in morphology.masculines(form)]
        if any(strip_accents(form) in self.unaccented for form in forms):
            return None
        if any(kind in self.FORMS or kind.startswith('prefix:no') for _base, kind, _plural
               in morphology.derived_readings(plain, self._entry)):
            return None
        parts = plain.split('-')
        if len(parts) > 1 and all(len(part) < MIN_LETTERS or self.has(part) for part in parts):
            return None                  # vint-i-quatre
        lemmas = [lemma.lower() for lemma, _kind, _slot in readings if ' ' not in lemma]
        return plain if plain in lemmas or not lemmas else lemmas[0]


# (pattern, what takes its place): a word we have may stand in the text like this.
VARIANTS = {lang: [(re.compile(pattern), new) for pattern, new in pairs] for lang, pairs in {
    'es': ((r'(?<=r)(?:[mts]e|nos|os)?(?:l[aeo]s?)?$', ''),
           (r'(?<=ndo)(?:[mts]e|nos|os)?(?:l[aeo]s?)?$', '')),
    'fr': ((r'(?<=[éiu])e?s?$', ''),),
    'de': ((r'ß', 'ss'), (r'(?:e[mnrs]?)$', '')),
    'uk': ((r'^у', 'в'),),
}.items()}
# What is written together with a word and is none of it.
_CUT = {'fr': re.compile(r"^(?:[cdjlmnst]|(?:jus|lors|puis|quoi)?qu)'(?=\w)"),
        'en': re.compile(r"\w*n't$|'(?:s|ll|ve|d|re|m)$")}
_STRESS = str.maketrans('áéíóú', 'aeiou')


class Section:
    """The dictionary of a language section (langsites/dictionary.py)."""

    def __init__(self, code):
        self.code = code

    def has(self, word):
        return self.missing(word) is None

    def missing(self, word):
        if self.code in _CUT:
            word = _CUT[self.code].sub('', word)
        if len(word) < MIN_LETTERS or dictionary.find(self.code, word)[0]:
            return None
        for pattern, new in VARIANTS.get(self.code, ()):
            form = pattern.sub(new, word)
            # dándoselo, decírselo: the verb alone is written without the accent.
            forms = {form, form.translate(_STRESS)} if self.code == 'es' else {form}
            if form != word and any(dictionary.find(self.code, one)[0] for one in forms if one):
                return None
        return word


def of_language(code):
    if code != 'ca':
        return Section(code)
    from flaskblog.reader.routes import _dictionary_terms
    return Catalan(_dictionary_terms())


# -- the analysis -----------------------------------------------------------------------------

def key(chunk):
    """A word of the text for comparing, as static/reader.js makes it."""
    return _EDGE.sub('', chunk).replace('’', "'").lower()


def count_words(pages):
    """(Counter of the words, the set of those with a capital only, inside
    sentences too: names; in German, nouns)."""
    words, small, inside = Counter(), set(), set()
    for page in pages:
        begins = True                    # a sentence, or a heading in capitals
        for paragraph in page.split('\n'):
            begins = True
            for chunk in paragraph.split():
                if len(chunk) > LONGEST:
                    continue
                bare = _EDGE.sub('', chunk)
                name = key(chunk)
                if _WORD.fullmatch(name):
                    words[name] += 1
                    # l'Alícia, d'Artagnan: the capital is after the elision.
                    letters = bare.replace('’', "'")
                    last = letters.rsplit("'", 1)[-1] if re.match(r"\w{1,2}'", letters) else letters
                    if last[:1].islower():
                        small.add(name)
                    elif not begins and not last.isupper():
                        inside.add(name)
                begins = bool(_SENTENCE_END.search(chunk)) or (begins and not name)
    return words, inside - small


def analyse(pages, code):
    """What the page shows of a text: {'words': running words, 'different': how
    many of them, 'own': whether the text is in this language at all, 'missing':
    [[word of the text, times]], the most used first}, and the Counter of what
    to add to the dictionary for them."""
    own = of_language(code)
    words, capitals = count_words(pages)
    names = set() if code == 'de' else capitals
    missing, lemmas = {}, Counter()
    # In order: the verbs that begin alike are conjugated once (morphology.VerbForms).
    for word in sorted(words):
        lemma = None if word in names else own.missing(word)
        if lemma is not None and not _NO_WORD.fullmatch(lemma):
            missing[word] = words[word]
            lemmas[lemma.capitalize() if word in capitals else lemma] += words[word]
    counted = sum(times for word, times in words.items() if word not in names)
    known = bool(counted) and 1 - sum(missing.values()) / counted >= OWN_LANGUAGE
    return {
        'words': sum(words.values()), 'different': len(words), 'own': known,
        'missing': sorted(([word, times] for word, times in missing.items()),
                          key=lambda found: (-found[1], found[0])) if known else [],
    }, lemmas if known else Counter()


def suggest(lemmas, code):
    """Keep the words the dictionary lacks for the editors. One they have
    decided on is counted, but not asked about again."""
    now = datetime.utcnow()
    terms = [term for term, _times in lemmas.most_common()][:MAX_SUGGESTIONS]
    there = {row.term: row for row in WordSuggestion.query.filter(
        WordSuggestion.lang == code, WordSuggestion.term.in_(terms))} if terms else {}
    for term in terms:
        if term in there:
            there[term].count += 1
            there[term].last_seen = now
        else:
            db.session.add(WordSuggestion(lang=code, term=term, first_seen=now, last_seen=now))
    try:
        db.session.commit()
    except IntegrityError:               # the same file, sent twice at once: kept by the other
        db.session.rollback()
