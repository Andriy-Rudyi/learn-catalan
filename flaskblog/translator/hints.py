"""What the browser needs to help the neural model (static/translator-hints.js),
made from the site's dictionary and conjugator by `flask translator hints`:

* forms that tell whom a Catalan sentence speaks to: English, the bridge
  between Catalan and Ukrainian, has one "you" for tu, vostè and vosaltres;
* the dictionary's less common words in all their forms, with their English
  in the matching form: "clapar" is to sleep, the model has it clap its hands.

The common words are left to the model: it chooses between their meanings
better than a list does.
"""

import csv
import gzip
import json
import os
import re

from flaskblog.reader import morphology

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'vocabulary', 'data')
OUTPUT = os.path.join(ROOT, 'static', 'translator-hints.json.gz')
RARE = ('B2', 'C1', 'C2')
NOT_VERBS = {'través'}   # "a través", not travar
MIN_FORM = 4           # letters: shorter forms are too often another word
MAX_WORDS = 2          # of an English translation that can stand in a sentence

# Which of an entry's English forms a Catalan slot takes; after "va" the
# browser turns the infinitive (0) into the past (2).
BASE, THIRD, PAST, PARTICIPLE, GERUND, FUTURE, WOULD, PLURAL = range(8)

IRREGULAR = {row.split()[0]: tuple(row.split()[1:]) for row in '''
bear bore borne|beat beat beaten|become became become|begin began begun|bend bent bent|bet bet bet|bind bound bound
bite bit bitten|bleed bled bled|blow blew blown|break broke broken|breed bred bred|bring brought brought
build built built|burst burst burst|buy bought bought|cast cast cast|catch caught caught|choose chose chosen
cling clung clung|come came come|cost cost cost|creep crept crept|cut cut cut|deal dealt dealt|dig dug dug|do did done
draw drew drawn|drink drank drunk|drive drove driven|eat ate eaten|fall fell fallen|feed fed fed|feel felt felt
fight fought fought|find found found|flee fled fled|fly flew flown|forbid forbade forbidden|foresee foresaw foreseen
forget forgot forgotten|forgive forgave forgiven|freeze froze frozen|get got got|give gave given|go went gone
grind ground ground|grow grew grown|hang hung hung|have had had|hear heard heard|hide hid hidden|hit hit hit
hold held held|hurt hurt hurt|keep kept kept|kneel knelt knelt|know knew known|lay laid laid|lead led led|leave left left
lend lent lent|let let let|lie lay lain|light lit lit|lose lost lost|make made made|mean meant meant|meet met met
overcome overcame overcome|overtake overtook overtaken|pay paid paid|put put put|quit quit quit|read read read
ride rode ridden|ring rang rung|rise rose risen|run ran run|say said said|see saw seen|seek sought sought|sell sold sold
send sent sent|set set set|sew sewed sewn|shake shook shaken|shed shed shed|shine shone shone|shoot shot shot
show showed shown|shrink shrank shrunk|shut shut shut|sing sang sung|sink sank sunk|sit sat sat|sleep slept slept
slide slid slid|sow sowed sown|speak spoke spoken|spend spent spent|spin spun spun|spit spat spat|split split split
spread spread spread|spring sprang sprung|stand stood stood|steal stole stolen|stick stuck stuck|sting stung stung
stink stank stunk|strike struck struck|strip stripped stripped|swear swore sworn|sweep swept swept|swell swelled swollen
swim swam swum|swing swung swung|take took taken|teach taught taught|tear tore torn|tell told told|think thought thought
throw threw thrown|tread trod trodden|undo undid undone|undergo underwent undergone|understand understood understood
upset upset upset|wake woke woken|wear wore worn|weave wove woven|weep wept wept|win won won|wind wound wound
withdraw withdrew withdrawn|withstand withstood withstood|write wrote written|be was been
'''.replace('\n', '|').strip('|').split('|')}
IRREGULAR_PLURALS = {'man': 'men', 'woman': 'women', 'child': 'children', 'foot': 'feet', 'tooth': 'teeth',
                     'person': 'people', 'mouse': 'mice', 'goose': 'geese', 'half': 'halves', 'knife': 'knives',
                     'leaf': 'leaves', 'life': 'lives', 'shelf': 'shelves', 'thief': 'thieves', 'wife': 'wives',
                     'wolf': 'wolves', 'calf': 'calves', 'sheep': 'sheep', 'fish': 'fish'}
# Stress falls on the last syllable: the consonant doubles.
_DOUBLES = re.compile(r'^(?:[^aeiou]*[aeiou][bdgklmnprt]|.*(?:mit|fer|cur|pel|bel|gin|get|cquit))$')
_NEVER = {'offer', 'suffer', 'differ', 'visit', 'open', 'enter', 'look', 'book'}


def _s(word):
    if re.search(r'(?:s|x|z|ch|sh|[^aeiou]o)$', word):
        return word + 'es'
    return word[:-1] + 'ies' if re.search(r'[^aeiou]y$', word) else word + 's'


def _doubled(word):
    return word + word[-1] if _DOUBLES.match(word) and word not in _NEVER else word


def _ed(word):
    if word.endswith('e'):
        return word + 'd'
    return word[:-1] + 'ied' if re.search(r'[^aeiou]y$', word) else _doubled(word) + 'ed'


def _ing(word):
    if word.endswith('ie'):
        return word[:-2] + 'ying'
    return word[:-1] + 'ing' if re.search(r'[^eoy]e$', word) else _doubled(word) + 'ing'


def verb_forms(phrase):
    """[base, 3rd person, past, participle, gerund] of "turn out"."""
    word, _, rest = phrase.partition(' ')
    past, participle = IRREGULAR.get(word, (None, None))
    forms = [word, 'has' if word == 'have' else 'is' if word == 'be' else _s(word),
             past or _ed(word), participle or _ed(word), _ing(word)]
    return [form + (' ' + rest if rest else '') for form in forms]


def plural(phrase):
    first, _, word = phrase.rpartition(' ')
    return (first + ' ' if first else '') + IRREGULAR_PLURALS.get(word, _s(word))


def _meanings(text):
    """The translations in a dictionary cell, without notes and "to"."""
    out = []
    for item in re.split(r'[;,/]', re.sub(r'\([^)]*\)|\[[^\]]*\]', '', text)):
        item = re.sub(r'^(?:to|an?|the) ', '', ' '.join(item.lower().replace('’', "'").split()))
        if item and item not in out:
            out.append(item)
    return out


def _usable(meaning):
    return re.fullmatch(r'[a-z -]+', meaning) and len(meaning.split()) <= MAX_WORDS \
        and not re.search(r"\b(?:sth|sb|something|someone|one's|oneself|its|be|the)\b", meaning)


def _rows(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def _more_english():
    """{lemma: meanings} of the two imported dictionaries: a word the model
    has translated with one of theirs is not mistranslated."""
    more = {}
    folder = os.path.join(DATA, 'sources')
    with open(os.path.join(folder, 'wiktionary', 'ca-en.jsonl'), encoding='utf-8') as handle:
        for row in map(json.loads, handle):
            more.setdefault(row['ca'].lower(), []).extend(m for sense in row['en'] for m in _meanings(sense[0]))
    with open(os.path.join(folder, 'dacco', 'ca-en.jsonl'), encoding='utf-8') as handle:
        for row in map(json.loads, handle):
            more.setdefault(row['head'].lower(), []).extend(
                m for part in row['parts'] for sense in part['senses'] for m in _meanings(sense.get('text', '')))
    return more


def _another_word(form, lemma, kind, more):
    """Is this form of a verb also a word of its own ("bomba" is a bomb
    before it is "pumps"), or of an adjective ("molta": molt, not moldre)?"""
    if form == lemma:
        return False
    if kind.get(form, 'verb') != 'verb' or form in more or form in morphology.DETERMINERS or form in NOT_VERBS:
        return True
    return any(other != lemma and kind.get(other, 'verb') != 'verb'
               for other, _plural, _feminine in morphology.nominal_readings(form, lambda word: word in kind))


def _slot_code(slot):
    mood, tense, person = slot
    if mood == 'indicatiu':
        if tense == 'present':
            return THIRD if person == 2 else BASE
        return FUTURE if tense == 'futur' else PAST
    return {'gerundi': GERUND, 'particip': PARTICIPLE, 'condicional': WOULD}.get(mood, BASE)


def build():
    words = _rows('words.csv')
    level = {row['term'].lower(): row['level'] for row in words}
    kind = {row['term'].lower(): row['part_of_speech'] for row in words}
    english, ukrainian, french = (
        {row['term'].lower(): _meanings(row['translation']) for row in _rows('translations/%s.csv' % lang)}
        for lang in ('en', 'uk', 'fr'))
    more = _more_english()
    verbs = morphology.verbs()

    people = {'tu': set(), 'imperative': set(), 'vos': set(), 'voste': set()}
    slots = {'imperative': {('imperatiu', 'imperatiu-present', 0)}, 'voste': {('imperatiu', 'imperatiu-present', 1)}}
    forms = {}         # lemma -> {code: forms}
    owners = {}        # form -> lemmas
    for term, part in kind.items():
        if ' ' in term:
            continue
        mine = forms.setdefault(term, {})
        if part == 'verb':
            for slot, form in verbs.forms(verbs.service.resolve(re.sub(r"(?:-se|'s)$", '', term)) or term).items():
                form = form.lower()
                mine.setdefault(_slot_code(slot), set()).add(form)
                owners.setdefault(form, set()).add(term)
                mood, tense, person = slot
                if mood in morphology.WITH_PRONOUN and person in (1, 4) and tense != 'passat-simple':
                    people['tu' if person == 1 else 'vos'].add(form)
                for name, wanted in slots.items():
                    if tuple(slot) in wanted:
                        people[name].add(form)
                if mood == 'imperatiu' and person == 3:
                    people['vos'].add(form)
        else:
            feminine = morphology.feminine(term, None) if part == 'adjective' else None
            for form in filter(None, (term, feminine)):
                owners.setdefault(form, set()).add(term)
                mine.setdefault(BASE, set()).add(form)
                if part in ('noun', 'adjective'):
                    many = morphology.plural(form)
                    owners.setdefault(many, set()).add(term)
                    mine.setdefault(PLURAL if part == 'noun' else BASE, set()).add(many)
    # "cases" are houses before they are "you marry", "vols" is "you want"
    # before it is flights.
    for name in ('tu', 'vos'):
        people[name] = {form for form in people[name]
                        if min((level[owner], kind[owner] == 'verb') for owner in owners[form])[1]}

    rare = []
    for term, mine in forms.items():
        usable = [meaning for meaning in english.get(term, ()) if _usable(meaning)]
        if level[term] not in RARE or not usable or kind[term] not in ('verb', 'noun', 'adjective'):
            continue
        kept = {code: sorted(form for form in some if len(form) >= MIN_FORM
                             and all(level[owner] in RARE for owner in owners[form])
                             and not (kind[term] == 'verb' and _another_word(form, term, kind, more)))
                for code, some in mine.items()}
        kept = {code: some for code, some in sorted(kept.items()) if some}
        if not kept:
            continue
        known = [m for m in dict.fromkeys(english[term] + more.get(term, [])) if len(m) < 40]
        if kind[term] == 'verb':       # "slept" is "sleep" too
            known = list(dict.fromkeys(form for m in known for form in (
                [m] + verb_forms(m)[2:4] if m.partition(' ')[0] in IRREGULAR else [m])))
        rare.append({
            'en': verb_forms(usable[0]) if kind[term] == 'verb' else [usable[0], plural(usable[0])],
            'verb': int(kind[term] == 'verb'),
            'known': {'en': known, 'uk': ukrainian.get(term, []), 'fr': french.get(term, [])},
            'forms': {str(code): ' '.join(some) for code, some in kept.items()},
        })
    return dict({name: ' '.join(sorted(some)) for name, some in people.items()}, rare=rare)


def write(path=OUTPUT):
    data = json.dumps(build(), ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    with open(path, 'wb') as handle:
        handle.write(gzip.compress(data, 9, mtime=0))
    return len(data), os.path.getsize(path)
