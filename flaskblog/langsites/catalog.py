"""The list of words of a section's dictionary, to browse it page by page
with filters, like the Catalan dictionary.

``langsites/data/<code>/catalog.tsv``, written by ``flask langsites
catalog`` (``write_catalog``): its first line is ``#<TAB>size`` (the size
of the dictionary file it was made from); then one line per word that is
listed, in the order of the list (the commonest words first)::

    first line <TAB> lines <TAB> parts of speech <TAB> rank <TAB> topics <TAB> dialects

A word is listed once with all its parts of speech: its entries are
consecutive lines of dictionary.jsonl (sorted by key), the first of them
``first line`` (counted from 0) and their number ``lines``; ``rank`` is its
place in a list of the commonest words of the language (0: not in it),
``topics`` and ``dialects`` comma-separated codes (empty for now: filled
by a later build). Words that do not start with a letter and proper names
are left out of the list (they can still be searched).

The rank gives an approximate level: the 500 commonest words are A1, then
A2 up to 1,200, B1 up to 2,500, B2 up to 5,000, C1 up to 10,000 and C2 up
to 20,000. The lists are FrequencyWords (Hermit Dave, from the subtitles
of OpenSubtitles 2018, CC BY-SA 4.0); an inflected form counts for its
dictionary form.

In memory only compact arrays are kept (about 12 bytes a word: the
server has little memory).
"""

import array
import functools
import io
import os
import re
import urllib.request

from flaskblog.langsites import dictionary

CATALOG_FILE = 'catalog.tsv'
FREQUENCY_URL = 'https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/{0}/{0}_50k.txt'
FREQUENCY_SOURCE = ('FrequencyWords by Hermit Dave (OpenSubtitles 2018), CC BY-SA 4.0: '
                    'approximate levels from how common a word is')

LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
_BANDS = (500, 1200, 2500, 5000, 10000, 20000)  # the last rank of each level

# Parts of speech in the order of the filter.
PARTS_OF_SPEECH = ('noun', 'verb', 'adjective', 'adverb', 'pronoun', 'numeral', 'preposition',
                   'conjunction', 'interjection', 'article', 'phrase')
# Topics: the codes of the Catalan dictionary (vocabulary/constants.py).
TOPICS = ('greetings', 'family', 'food', 'home', 'city', 'work', 'time', 'numbers', 'body',
          'clothes', 'nature', 'animals', 'travel', 'shopping', 'feelings', 'colors',
          'communication', 'leisure', 'society', 'culture', 'basics')
# Varieties of each language, by code (labels in langsites/routes.py).
DIALECTS = {
    'en': ('uk', 'us', 'au', 'ca', 'ie', 'scotland'),
    'es': ('spain', 'latam', 'mexico', 'argentina', 'caribbean', 'andes'),
    'fr': ('france', 'quebec', 'belgium', 'switzerland', 'africa'),
    'de': ('germany', 'austria', 'switzerland', 'south', 'north'),
    'uk': ('dialectal', 'southwestern', 'western', 'eastern'),
}


def path(code):
    return os.path.join(dictionary.DATA_DIR, code, CATALOG_FILE)


def level_of(rank):
    """The approximate level of a word's rank, or '' (rare or not ranked)."""
    if rank:
        for level, last in zip(LEVELS, _BANDS):
            if rank <= last:
                return level
    return ''


def plain(entry):
    """True when an entry is spelt as its key (lower case): French "le",
    not the abbreviation "LE"; German "ich", not the noun "Ich"."""
    return entry['w'].replace('\u0301', '') == entry['k']


_FUNCTION_WORDS = {'pronoun', 'preposition', 'conjunction', 'article'}
# Which part of speech of a word comes first on its card: the one that
# makes the word common (Spanish "ser": to be before the noun "being").
_FIRST = ('pronoun', 'article', 'preposition', 'conjunction', 'verb', 'adverb', 'adjective',
          'numeral', 'noun', 'interjection', 'phrase')


def ordered(entries, pos=None):
    """The entries of a word, the one to show first first: its entry of
    *pos* (the filter), then those spelt in lower case, by _FIRST."""
    def rank(entry):
        return (entry['pos'] != pos, not plain(entry),
                _FIRST.index(entry['pos']) if entry['pos'] in _FIRST else len(_FIRST))
    return sorted(entries, key=rank)


def main_parts(entries):
    """The parts of speech a word is listed under: those of its entries
    spelt in lower case, where it has any ("ich": a pronoun, though there
    is also the noun "Ich"), else all of them; not the noun of a function
    word."""
    chosen = ordered([entry for entry in entries if plain(entry)] or entries)
    parts = []
    for entry in chosen:
        if entry['pos'] not in parts:
            parts.append(entry['pos'])
    # A function word's noun is a rare namesake (Ukrainian "як": how, and
    # the yak; French "la": the, and the note A): not a common noun.
    if 'noun' in parts and len(parts) > 1 and set(parts) & _FUNCTION_WORDS:
        parts.remove('noun')
    return parts


def _listed(key, entry):
    return bool(key) and key[0].isalpha() and not entry.get('proper')


def _ranks(code, frequency_file):
    """{dictionary key: rank} from a frequency list (``word count`` lines,
    the commonest first). A form counts for its dictionary forms; when it
    is also a headword of its own, it keeps the count, unless that
    headword is only a noun and the form belongs to a verb ("habe": the
    noun Habe, but mostly a form of haben; French "est", mostly être)."""
    from flaskblog.langsites import kaikki
    idx = dictionary.index(code)
    known = set(idx.keys)
    ranks = {}
    rank = 0
    with io.open(frequency_file, encoding='utf-8') as handle:
        for line in handle:
            form = dictionary.key(line.rsplit(' ', 1)[0])
            if not form or not form[0].isalpha():
                continue
            rank += 1
            if form in known:
                # A word of its own: it keeps the count, unless it is only a
                # noun and also a form of a verb (Habe / haben, est / être).
                keys = [form]
                if not _parts(idx, form) - {'noun'}:
                    verbs = [lemma for lemma in _single_lemmas(kaikki, code, form, known)
                             if 'verb' in _parts(idx, lemma)]
                    keys = verbs or keys
            else:
                keys = _single_lemmas(kaikki, code, form, known)
                if not keys and code == 'en':
                    keys = [base for base in dictionary._english_bases(form) if base in known][:1]
            for word_key in keys:
                if word_key not in ranks:
                    ranks[word_key] = rank
    return ranks


def _parts(idx, word_key):
    return {idx.read(n)['pos'] for n in idx.positions(word_key)}


def _single_lemmas(kaikki, code, form, known):
    """The one-word dictionary forms of an inflected form (the table of
    forms also links forms to phrases: "der" to "abgeschrägtes Dodekaeder")."""
    return [lemma for lemma in kaikki.lemmas(code, form)
            if lemma in known and lemma != form and ' ' not in lemma]


def download_frequencies(code, folder):
    target = os.path.join(folder, '{}_50k.txt'.format(code))
    if not os.path.exists(target):
        urllib.request.urlretrieve(FREQUENCY_URL.format(code), target)
    return target


def write_catalog(code, frequency_file=None, topics=None, dialects=None):
    """Write catalog.tsv of a section. *topics* and *dialects*:
    {(key, pos): set of codes}, where known. Returns the number of words
    listed."""
    import json
    ranks = _ranks(code, frequency_file) if frequency_file else {}
    topics = topics or {}
    dialects = dialects or {}
    rows = []  # one per word: all its parts of speech (consecutive lines of the file)
    with io.open(dictionary.path(code), encoding='utf-8') as handle:
        position = 0
        for line in handle:
            if not line.strip():
                continue
            entry = json.loads(line)
            word_key = entry['k']
            if _listed(word_key, entry):
                name = (word_key, entry['pos'])
                row = rows[-1] if rows and rows[-1]['key'] == word_key else None
                if row is None:
                    row = {'key': word_key, 'first': position, 'count': 0, 'entries': [],
                           'rank': ranks.get(word_key, 0)}
                    rows.append(row)
                if row['first'] + row['count'] == position:
                    row['count'] += 1
                row['entries'].append({'k': word_key, 'w': entry['w'], 'pos': entry['pos'],
                                       'topics': set(topics.get(name, ())),
                                       'dialects': set(dialects.get(name, ()))})
            position += 1
    for row in rows:
        entries = row['entries']
        # Abbreviations ("IM", "NE") and letters ("s") do not take the
        # place of the common word spelt the same.
        if not any(plain(entry) for entry in entries) and all(
                entry['w'].isupper() and len(entry['w']) > 1 for entry in entries):
            row['rank'] = 0
        if len(row['key']) == 1 and all(entry['pos'] == 'noun' for entry in entries):
            row['rank'] = 0
    # The commonest first; the rest in the order of the file (alphabetical).
    rows.sort(key=lambda row: (row['rank'] or 10 ** 9, row['first']))
    with io.open(path(code), 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('#\t{}\n'.format(os.path.getsize(dictionary.path(code))))
        for row in rows:
            parts = main_parts(row['entries'])
            # Topics and varieties of the word as it is listed: of its main
            # entries; a variety only when all of them belong to it.
            main = [entry for entry in row['entries'] if entry['pos'] in parts and
                    (plain(entry) or not any(plain(other) for other in row['entries']))]
            row_topics = set().union(*(entry['topics'] for entry in main)) if main else set()
            row_dialects = set.intersection(*(entry['dialects'] for entry in main)) if main else set()
            handle.write('{}\t{}\t{}\t{}\t{}\t{}\n'.format(
                row['first'], row['count'], ','.join(parts), row['rank'],
                ','.join(sorted(row_topics)), ','.join(sorted(row_dialects))))
    load.cache_clear()
    return len(rows)


# -- topics and varieties ----------------------------------------------------------------------

# Wiktionary's topics (the fields a meaning belongs to) -> the site's topics.
_WIKTIONARY_TOPICS = {
    'food': ('food', 'cooking', 'beverages', 'drinks', 'gastronomy', 'baking', 'culinary',
             'alcoholic-beverages', 'wine', 'oenology', 'confectionery'),
    'body': ('anatomy', 'medicine', 'physiology', 'pathology', 'health', 'dentistry',
             'pharmacology', 'diseases', 'surgery', 'cardiology', 'ophthalmology'),
    'animals': ('zoology', 'ornithology', 'ichthyology', 'entomology', 'mammalogy', 'herpetology',
                'animals', 'birds', 'fish', 'insects', 'veterinary'),
    'nature': ('botany', 'geology', 'geography', 'meteorology', 'weather', 'ecology',
               'mineralogy', 'mycology', 'oceanography', 'climatology'),
    'work': ('business', 'economics', 'law', 'education', 'employment', 'industry', 'agriculture',
             'management', 'accounting', 'manufacturing'),
    'shopping': ('commerce', 'trading', 'money', 'finance', 'banking', 'retail', 'numismatics'),
    'city': ('architecture', 'urbanism', 'roads', 'railways', 'automotive', 'vehicles'),
    'travel': ('travel', 'tourism', 'nautical', 'aviation', 'aeronautics', 'transport'),
    'clothes': ('clothing', 'fashion', 'textiles', 'sewing', 'footwear'),
    'home': ('furniture', 'household', 'housekeeping', 'gardening'),
    'leisure': ('sports', 'games', 'hobbies', 'music', 'entertainment', 'video-games', 'ball-games',
                'soccer', 'football', 'martial-arts', 'card-games', 'chess', 'film', 'television',
                'dance', 'theater', 'cycling', 'tennis', 'basketball', 'baseball', 'golf'),
    'society': ('politics', 'government', 'military', 'war', 'religion', 'sociology', 'history',
                'nobility', 'monarchy', 'crime', 'christianity', 'islam', 'judaism'),
    'communication': ('linguistics', 'grammar', 'media', 'journalism', 'publishing', 'broadcasting',
                      'telecommunications', 'computing', 'internet', 'telephony', 'writing'),
    'feelings': ('psychology', 'emotions', 'psychiatry'),
    'time': ('calendar', 'chronology', 'time', 'horology'),
    'numbers': ('mathematics', 'arithmetic', 'geometry', 'algebra', 'statistics'),
    'colors': ('colors', 'colours'),
    'family': ('kinship', 'family', 'genealogy'),
}
_TOPIC_OF = {name: topic for topic, names in _WIKTIONARY_TOPICS.items() for name in names}

# Wiktionary's regional labels -> the varieties of catalog.DIALECTS.
_REGIONS = {
    'en': {'UK': ('uk',), 'British': ('uk',), 'England': ('uk',), 'US': ('us',), 'American': ('us',),
           'Australia': ('au',), 'Australian': ('au',), 'New-Zealand': ('au',), 'Canada': ('ca',),
           'Canadian': ('ca',), 'Ireland': ('ie',), 'Irish': ('ie',), 'Scotland': ('scotland',),
           'Scottish': ('scotland',)},
    'es': {'Spain': ('spain',), 'Canary-Islands': ('spain',), 'Andalusia': ('spain',),
           'Aragon': ('spain',), 'Asturias': ('spain',), 'Navarre': ('spain',), 'Galicia': ('spain',),
           'Catalonia': ('spain',), 'Valencia': ('spain',), 'Madrid': ('spain',),
           'Latin-America': ('latam',), 'South-America': ('latam',), 'Central-America': ('latam',),
           'North-America': ('latam',), 'Americas': ('latam',),
           'Mexico': ('mexico', 'latam'), 'Rioplatense': ('argentina', 'latam'),
           'Argentina': ('argentina', 'latam'), 'Uruguay': ('argentina', 'latam'),
           'Paraguay': ('argentina', 'latam'), 'Caribbean': ('caribbean', 'latam'),
           'Cuba': ('caribbean', 'latam'), 'Puerto-Rico': ('caribbean', 'latam'),
           'Dominican-Republic': ('caribbean', 'latam'), 'Venezuela': ('caribbean', 'latam'),
           'Peru': ('andes', 'latam'), 'Bolivia': ('andes', 'latam'), 'Ecuador': ('andes', 'latam'),
           'Colombia': ('andes', 'latam'), 'Chile': ('andes', 'latam'),
           'Guatemala': ('latam',), 'Honduras': ('latam',), 'El-Salvador': ('latam',),
           'Nicaragua': ('latam',), 'Costa-Rica': ('latam',), 'Panama': ('latam',)},
    'fr': {'France': ('france',), 'Paris': ('france',), 'Southern-France': ('france',),
           'Quebec': ('quebec',), 'Canada': ('quebec',), 'Acadia': ('quebec',),
           'Louisiana': ('quebec',), 'Belgium': ('belgium',), 'Switzerland': ('switzerland',),
           'Africa': ('africa',), 'West-Africa': ('africa',), 'Ivory-Coast': ('africa',),
           'Senegal': ('africa',), 'Cameroon': ('africa',), 'Congo': ('africa',),
           'Democratic-Republic-of-the-Congo': ('africa',), 'Maghreb': ('africa',),
           'Algeria': ('africa',), 'Morocco': ('africa',), 'Tunisia': ('africa',),
           'Mali': ('africa',), 'Burkina-Faso': ('africa',), 'Benin': ('africa',),
           'Togo': ('africa',), 'Gabon': ('africa',), 'Madagascar': ('africa',)},
    'de': {'Germany': ('germany',), 'Austria': ('austria',), 'Austrian': ('austria',),
           'Switzerland': ('switzerland',), 'Swiss': ('switzerland',),
           'Southern-Germany': ('south', 'germany'), 'Bavaria': ('south', 'germany'),
           'Swabia': ('south', 'germany'), 'Baden-Württemberg': ('south', 'germany'),
           'South-Tyrol': ('south',), 'Northern-Germany': ('north', 'germany'),
           'Berlin': ('north', 'germany'), 'Hamburg': ('north', 'germany')},
    'uk': {'Southwestern': ('southwestern',), 'Western': ('western',), 'Galicia': ('western',),
           'Eastern': ('eastern',)},
}


# Names of people and places, described in English ("a surname", "a town
# in..."): they take no topic (the Catalan "cognom", surname, is a greeting word).
_NAME_GLOSS = re.compile(
    r'\b(surname|given name|placename|place name|nickname|hypocorism|toponym|'
    r'(a|an|the) (town|village|city|municipality|river|province|region|commune|county|district|'
    r'island|mountain|lake|state|country|capital|department|parish|hamlet|neighbourhood|'
    r'neighborhood|suburb|locality|barrio|valley|company|brand|band|team))\b', re.I)


def _is_name(entry):
    senses = entry.get('senses') or ()
    gloss = senses[0].get('en', '') if senses else ''
    return bool(entry.get('proper') or _NAME_GLOSS.search(gloss))


def _catalan_topics():
    """{Catalan word: topic} from the curated Catalan dictionary (not
    "culture": Catalan culture)."""
    import csv
    found = {}
    data = os.path.join(os.path.dirname(dictionary.DATA_DIR), '..', 'vocabulary', 'data', 'words.csv')
    with io.open(data, encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            if row.get('topic') and row['topic'] != 'culture':
                found.setdefault(dictionary.key(row['term']), row['topic'])
    return found


def section_topics_and_dialects(code, wiktionary_file=None):
    """({(key, pos): topics}, {(key, pos): varieties}) for a section: topics
    from the Catalan words its entries translate into (directly, or through
    the English dictionary for German and French), and from Wiktionary's
    fields; varieties from Wiktionary's regional labels (Ukrainian: also
    the labels kept in the dictionary)."""
    import json
    catalan = _catalan_topics()
    english = dictionary.index('en') if code != 'en' and dictionary.available('en') else None
    topics, dialects = {}, {}

    def catalan_topics_of(entry):
        """The topic of the entry's first Catalan equivalent, its main
        meaning (English "can": poder, not the "llauna" of a tin)."""
        for item in entry.get('ca', ())[:1]:
            topic = catalan.get(dictionary.key(dictionary.item_word(item)))
            if topic:
                return {topic}
        return set()

    with io.open(dictionary.path(code), encoding='utf-8') as handle:
        for line in handle:
            if not line.strip():
                continue
            entry = json.loads(line)
            name = (entry['k'], entry['pos'])
            if _is_name(entry):
                continue
            found = catalan_topics_of(entry)
            if not found and english is not None:
                # Through English: the first meaning's words, when the English
                # dictionary has them with the same part of speech.
                texts = [dictionary.item_word(item) for item in entry.get('en', ())[:1]]
                senses = entry.get('senses') or ()
                if not texts and senses:
                    texts.append(re.split(r'[,;(]', senses[0].get('en', ''))[0])
                for phrase in sorted(dictionary._phrases(texts), key=len)[:1]:
                    for n in english.positions(phrase):
                        other = english.read(n)
                        if other['pos'] == entry['pos'] and not _is_name(other):
                            found |= catalan_topics_of(other)
            if found:
                topics[name] = found
            if code == 'uk' and entry.get('senses'):
                # Regional only when every meaning is ("під" has one dialectal meaning).
                labels = None
                for sense in entry['senses']:
                    own = set(sense.get('tags') or ())
                    labels = own if labels is None else labels & own
                regional = {'dialectal'} if 'dialectal' in labels else set()
                for label in labels:
                    regional.update(_REGIONS['uk'].get(label, ()))
                if regional:
                    dialects[name] = regional
    if wiktionary_file and os.path.exists(wiktionary_file):
        regions = _REGIONS.get(code, {})
        with io.open(wiktionary_file, encoding='utf-8') as handle:
            for line in handle:
                item = json.loads(line)
                name = (dictionary.key(item['k']), item['pos'])
                mapped = {_TOPIC_OF[topic] for topic in item.get('topics', ()) if topic in _TOPIC_OF}
                if mapped:
                    topics.setdefault(name, set()).update(mapped)
                varieties = set()
                for tag in item.get('tags', ()):
                    varieties.update(regions.get(tag, ()))
                if varieties:
                    dialects.setdefault(name, set()).update(varieties)
    return topics, dialects


def ready(code):
    """True when catalog.tsv was made from the dictionary file as it is."""
    try:
        with io.open(path(code), encoding='utf-8') as handle:
            first = handle.readline().rstrip('\n').split('\t')
        return first[0] == '#' and int(first[1]) == os.path.getsize(dictionary.path(code))
    except (OSError, ValueError, IndexError):
        return False


class _Catalog(object):
    """The list of a section, as arrays."""

    def __init__(self, code):
        self.code = code
        self.positions = array.array('I')  # the first line of the word in dictionary.jsonl
        self.counts = array.array('B')  # how many lines (parts of speech) it has
        self.pos = array.array('H')  # bit i: PARTS_OF_SPEECH[i]
        self.levels = array.array('B')  # 0: none, 1: A1 ... 6: C2
        self.topics = array.array('I')  # bit i: TOPICS[i]
        self.dialects = array.array('H')  # bit i: DIALECTS[code][i]
        dialect_codes = DIALECTS.get(code, ())
        with io.open(path(code), encoding='utf-8') as handle:
            handle.readline()
            for line in handle:
                fields = line.rstrip('\n').split('\t')
                if len(fields) < 6:
                    continue
                self.positions.append(int(fields[0]))
                self.counts.append(min(int(fields[1]), 255))
                self.pos.append(_bits(fields[2], PARTS_OF_SPEECH))
                level = level_of(int(fields[3]))
                self.levels.append(LEVELS.index(level) + 1 if level else 0)
                self.topics.append(_bits(fields[4], TOPICS))
                self.dialects.append(_bits(fields[5], dialect_codes))
        self._rows = None  # line -> row (-1: not listed), made on first need
        self._matches = {}  # filters -> the rows that pass them

    def __len__(self):
        return len(self.positions)

    def present(self):
        """Which filters have any word: {'pos': [...], 'levels': [...],
        'topics': [...], 'dialects': [...]}."""
        pos = topics = dialects = 0
        for value in self.pos:
            pos |= value
        for value in self.topics:
            topics |= value
        for value in self.dialects:
            dialects |= value
        return {
            'pos': [name for i, name in enumerate(PARTS_OF_SPEECH) if pos & (1 << i)],
            'levels': [name for i, name in enumerate(LEVELS) if (i + 1) in set(self.levels)],
            'topics': [name for i, name in enumerate(TOPICS) if topics & (1 << i)],
            'dialects': [name for i, name in enumerate(DIALECTS.get(self.code, ())) if dialects & (1 << i)],
        }

    def test(self, pos=None, level=None, topic=None, dialect=None):
        """A function row -> True for the rows that pass the filters."""
        checks = []
        if pos in PARTS_OF_SPEECH:
            pos_bit = 1 << PARTS_OF_SPEECH.index(pos)
            checks.append(lambda row: self.pos[row] & pos_bit)
        if level in LEVELS:
            wanted_level = LEVELS.index(level) + 1
            checks.append(lambda row: self.levels[row] == wanted_level)
        if topic in TOPICS:
            topic_bit = 1 << TOPICS.index(topic)
            checks.append(lambda row: self.topics[row] & topic_bit)
        if dialect in DIALECTS.get(self.code, ()):
            dialect_bit = 1 << DIALECTS[self.code].index(dialect)
            checks.append(lambda row: self.dialects[row] & dialect_bit)
        if not checks:
            return None
        return lambda row: all(check(row) for check in checks)

    def page(self, offset, limit, **filters):
        """(positions of one page of the list, number of words that pass)."""
        name = tuple(sorted((key, value) for key, value in filters.items() if value))
        if not name:
            return list(self.positions[offset:offset + limit]), len(self.positions)
        rows = self._matches.get(name)
        if rows is None:
            test = self.test(**filters)
            rows = array.array('I', (row for row in range(len(self.positions)) if test(row)))
            if len(self._matches) >= 12:  # a few filters kept (4 bytes a word each)
                self._matches.pop(next(iter(self._matches)))
            self._matches[name] = rows
        return [self.positions[row] for row in rows[offset:offset + limit]], len(rows)

    def row_of(self, position):
        if self._rows is None:
            rows = array.array('i', [-1]) * len(dictionary.index(self.code))
            for row, first in enumerate(self.positions):
                for line in range(first, min(first + self.counts[row], len(rows))):
                    rows[line] = row
            self._rows = rows
        if 0 <= position < len(self._rows) and self._rows[position] >= 0:
            return self._rows[position]
        return None

    def info(self, position):
        """{'level': 'A1' or '', 'topics': [...], 'dialects': [...]} of an entry."""
        row = self.row_of(position)
        if row is None:
            return {'level': '', 'topics': [], 'dialects': []}
        return {
            'level': LEVELS[self.levels[row] - 1] if self.levels[row] else '',
            'topics': [name for i, name in enumerate(TOPICS) if self.topics[row] & (1 << i)],
            'dialects': [name for i, name in enumerate(DIALECTS.get(self.code, ()))
                         if self.dialects[row] & (1 << i)],
        }

    def passes(self, position, entry, **filters):
        """True when an entry (a search result) passes the filters."""
        if not any(filters.values()):
            return True
        if filters.get('pos') and entry.get('pos') != filters['pos']:
            return False
        rest = dict(filters, pos=None)
        test = self.test(**rest)
        if test is None:
            return True
        row = self.row_of(position)
        return row is not None and bool(test(row))


def _bits(text, names):
    value = 0
    for name in text.split(',') if text else ():
        if name in names:
            value |= 1 << names.index(name)
    return value


@functools.lru_cache(maxsize=8)
def load(code):
    """The catalog of a section, or None (no file, or out of date)."""
    if not ready(code):
        return None
    return _Catalog(code)
