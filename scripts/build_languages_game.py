"""Build the Mini App of the Telegram bot @languages_game (languages_game/).

Copies languages_game/app/ into languages_game/dist/ and writes next to it the
words and sentences of the games: data/<learned>-<explained>.json for each
language to learn and each language of the page, and words/<learned>.json, what
counts as a guess of the word of the day. Everything goes through the
site's Catalan dictionary (flaskblog/vocabulary/data/), which has translations
and examples in the others; what it lacks is in languages_game/data/. Only the
standard library is used, so the workflow "Languages Game" needs no packages.

    python scripts/build_languages_game.py
"""

import csv
import hashlib
import json
import os
import re
import shutil
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
GAME = os.path.join(ROOT, 'languages_game')
VOCABULARY = os.path.join(ROOT, 'flaskblog', 'vocabulary', 'data')
LEARNED = ('ca', 'es', 'fr', 'de', 'en', 'uk')
EXPLAINED = ('uk', 'en', 'es', 'fr', 'ca', 'de')

# The three levels a player chooses from.
GROUPS = {'A1': 1, 'A2': 1, 'B1': 2, 'B2': 2, 'C1': 3}
SENTENCES_PER_GROUP = 300

# Words that can stand in several places of a sentence, or join two things
# that can change places: with them more than one order is right.
MOVABLE = {code: set(words.split()) for code, words in {
    'ca': 'avui demà ahir sempre mai ara aviat després aquí allà també encara ja i o ni però que '
          'normalment potser gairebé només molt molta sovint abans tard junts tots totes tot sol sola no',
    'fr': "aujourd'hui demain hier toujours jamais maintenant déjà bientôt après ici là aussi encore et ou "
          'ni mais que qui où quand si comme trop très beaucoup souvent parfois avant tard ensemble tous '
          'toutes tout toute seul seule presque',
    'en': 'today tomorrow yesterday always never now soon after here there also still already and or nor but '
          'that which who when where while if as because too very much often sometimes usually before late '
          'together all both just only even again almost up down out off back away over',
}.items()}
# Ends of words of the same kind: Catalan and French adverbs, English ones.
ADVERB = {'ca': 'ment', 'fr': 'ment', 'en': 'ly'}
PREPOSITIONS = {code: set(words.split()) for code, words in {
    'ca': 'a al als amb en per pel pels sense des fins sobre entre cap contra segons durant com',
    'fr': 'à au aux avec en dans pour par sans depuis sur sous entre vers contre selon pendant chez',
    'en': 'at in on to for from with without by about into onto through under between against during until since',
}.items()}
# Beginnings of words that have no place in a light game.
GRIM = ('viola', 'violà', 'assassin', 'suïcid', 'tortur', 'drog', 'puta', 'opi', 'mata', 'mort',
        'cadàver', 'afusell', 'decapit', 'nazi')

# Where the Spanish words and the genders of the nouns come from.
APERTIUM = 'Apertium (GPL-2.0)'
WIKTIONARY = 'Wiktionary (CC BY-SA 4.0)'


def read_csv(*path, folder=VOCABULARY):
    with open(os.path.join(folder, *path), encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def read_list(*path):
    """The lines of a file of languages_game/data, each split at its tabs."""
    with open(os.path.join(GAME, 'data', *path), encoding='utf-8') as handle:
        lines = [line.strip() for line in handle]
    return [line.split('\t') for line in lines if line and not line.startswith('#')]


def spanish_words():
    """{Catalan word: {part of speech: [Spanish words]}} from Apertium, whose
    pairs are all the Spanish the dictionary has (no examples)."""
    kinds = {'n': 'noun', 'adj': 'adjective', 'adv': 'adverb', 'preadv': 'adverb',
             'vblex': 'verb', 'vbmod': 'verb', 'vbser': 'verb', 'vbhaver': 'verb'}
    found = {}
    path = os.path.join(VOCABULARY, 'sources', 'apertium', 'ca-es.jsonl')
    with open(path, encoding='utf-8') as handle:
        pairs = [json.loads(line) for line in handle if line.strip()]
    for pair in sorted(pairs, key=lambda pair: pair['dir'] != 'both'):
        if pair['dir'] != 'es-ca':
            words = found.setdefault(pair['ca'], {}).setdefault(kinds.get(pair['pos'], ''), [])
            if pair['es'] not in words:
                words.append(pair['es'])
    return found


def german_words():
    """{Catalan entry: German words}: written for the games, or else the
    entry's own German nouns and words of the day."""
    found = {}
    for word, *_rest, term in read_list('de', 'nouns.tsv') + read_list('de', 'daily.tsv'):
        words = found.setdefault(term, [])
        if word not in words:
            words.append(word)
    return {**{term: ', '.join(words) for term, words in found.items()}, **dict(read_list('de', 'translations.tsv'))}


def dictionary():
    """{language: {Catalan entry: (word, example)}}, '' for what is missing."""
    rows = read_csv('words.csv')
    out = {code: {row['term']: (row['translation'], row['example'])
                  for row in read_csv('translations', code + '.csv')}
           for code in ('uk', 'en', 'fr')}
    out['ca'] = {row['term']: (row['term'], row['example_ca']) for row in rows}
    examples = {term: (spanish, german) for term, spanish, german in read_list('sentences.tsv')}
    german = german_words()
    out['de'] = {row['term']: (german.get(row['term'], ''), examples.get(row['term'], ('', ''))[1]) for row in rows}
    apertium = spanish_words()
    own = {row['term']: row['translation'] for row in read_csv('spanish_extra.csv', folder=os.path.join(GAME, 'data'))}
    out['es'] = {}
    for row in rows:
        pairs = apertium.get(row['term'], {})
        words = pairs.get(row['part_of_speech']) or [word for words in pairs.values() for word in words]
        out['es'][row['term']] = (own.get(row['term']) or ', '.join(words[:2]),
                                  examples.get(row['term'], ('', ''))[0])
    return out


def is_noun_to_ask(row, left_out):
    """A singular Catalan noun with one gender that takes "el" or "la" in full:
    before a vowel or h both are "l'"."""
    term = row['term']
    return (row['part_of_speech'] == 'noun' and row['gender'] in ('m', 'f')
            and ' ' not in term and term not in left_out
            and term[0].lower() not in 'aeiouhàèéíòóú')


def nouns_to_ask(code, rows):
    """[(noun, gender, group, Catalan entry)]"""
    if code == 'en':
        return []
    if code == 'ca':
        left_out = {line[0] for line in read_list('ca', 'nouns_left_out.txt')}
        return [(row['term'], row['gender'], GROUPS[row['level']], row['term'])
                for row in rows if is_noun_to_ask(row, left_out)]
    return [(word, gender, int(group), term) for word, gender, group, term in read_list(code, 'nouns.tsv')]


def is_grim(text):
    return any(part.startswith(GRIM) for part in re.split(r"[\s'’]+", text.lower()))


def is_sentence_to_order(text, code='ca'):
    """A short plain sentence whose words have, as far as rules can tell, one
    natural order (the game gives the first word)."""
    if not re.fullmatch(r'[^.?!…]+[.?!]', text) or re.search(r'[,;:—–"«»()]', text):
        return False
    words = [word.lower() for word in text[:-1].replace('’', "'").split()]
    return (4 <= len(words) <= 8
            and not any(word in MOVABLE[code] or word.endswith(ADVERB[code]) for word in words)
            and sum(word in PREPOSITIONS[code] for word in words) <= 1)


def sentences_to_order(code, rows, texts):
    """[(sentence, group, Catalan entry)]"""
    groups = {row['term']: GROUPS[row['level']] for row in rows}
    if code == 'uk':  # chosen by hand
        return [(texts[code][term][1], groups[term], term) for term, in read_list('uk', 'sentences.txt')]
    written = [line[0] for line in read_list('sentences.tsv')]
    if code in ('es', 'de'):  # all written for this game
        return [(texts[code][term][1], groups[term], term) for term in written]
    out = []
    for group in sorted(set(GROUPS.values())):
        fitting = {}
        for term in written + list(groups):
            text = texts[code][term][1].strip()
            if (groups[term] == group and is_sentence_to_order(text, code)
                    and not is_grim(texts['ca'][term][1])):
                fitting.setdefault(text, term)
        # First those that have a translation into Spanish too, then a choice
        # that looks random but is the same in every build.
        chosen = sorted(fitting, key=lambda text: (
            fitting[text] not in written, hashlib.sha256(text.encode('utf-8')).digest()))
        out += [(text, group, fitting[text]) for text in chosen[:SENTENCES_PER_GROUP]]
    return out


def regular_past(verb):
    """What an irregular English verb would be if it were regular: the mistake
    most often made."""
    if verb.endswith('e'):
        return verb + 'd'
    if re.search('[^aeiou]y$', verb):
        return verb[:-1] + 'ied'
    # A short vowel before the last consonant doubles it, if stressed.
    if re.fullmatch('[^aeiou]*[aeiou][^aeiouwxy]|begin|forget|forbid', verb):
        return verb + verb[-1] + 'ed'
    return verb + 'ed'


def irregular_verbs(explained):
    """[[verb, past simple, past participle, [wrong forms], group, translation]]"""
    languages = ('uk', 'es', 'fr', 'ca', 'de')
    out = []
    for verb, past, participle, wrong, group, *translations in read_list('en', 'verbs.tsv'):
        out.append([verb, past, participle, [form for form in (wrong, regular_past(verb)) if form != '-'],
                    int(group), translations[languages.index(explained)] if explained in languages else ''])
    return out


def collect():
    """{(learned, explained): its json}"""
    rows = read_csv('words.csv')
    texts = dictionary()
    spanish = dict(read_list('es', 'examples.tsv'))  # by the word of the day itself
    out = {}
    for code in LEARNED:
        # A line of the daily words: the word and, if it is not Catalan, its
        # Catalan entry.
        daily = [(line[0], line[-1]) for line in read_list(code, 'daily.tsv')]
        nouns = nouns_to_ask(code, rows)
        sentences = sentences_to_order(code, rows, texts)
        for other in EXPLAINED:
            # Those who play in their own language get no translations.
            own = other == code
            told = dict.fromkeys(texts['ca'], ('', '')) if own else texts[other]
            out[code, other] = {
                'daily': [
                    [word, texts[code].get(term, ('', ''))[1] or (code == 'es' and spanish.get(word)) or '', *told[term]]
                    for word, term in daily],
                'nouns': [[word, gender, group, told[term][0]] for word, gender, group, term in nouns
                          if own or told[term][0]],
                'sentences': [[text, group, told[term][1]] for text, group, term in sentences
                              if own or told[term][1]],
                'credit': ', '.join(
                    [APERTIUM] * ('es' in (code, other)) + [WIKTIONARY] * (code in ('es', 'fr', 'de', 'uk'))),
            }
            if code == 'en':
                out[code, other]['verbs'] = irregular_verbs(other)
    return out


def guesses(code):
    """What counts as a guess of the word of the day: every form of five letters,
    without accents, as the page types it. {first two letters: the other three
    of each word, joined}: the file is a third smaller that way."""
    path = os.path.join(GAME, 'data', 'guesses', code + '.txt')
    with open(path, encoding='utf-8') as handle:
        credit = handle.readline().strip('# \n')
        words = handle.read().split()
    out = {}
    for word in words:
        out[word[:2]] = out.get(word[:2], '') + word[2:]
    return {'credit': credit, 'words': out}


def build(target=os.path.join(GAME, 'dist')):
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(os.path.join(GAME, 'app'), target)
    # The page and the server put two copies of a player's progress together,
    # read the link of a duel and name the games with the same code.
    for name in ('progress.js', 'names.js'):
        shutil.copy(os.path.join(GAME, 'tgcloud', 'lib', name), target)
    shutil.copy(os.path.join(GAME, 'tgcloud', 'lib', 'duel.js'), os.path.join(target, 'duel_link.js'))
    os.makedirs(os.path.join(target, 'data'))
    data = collect()
    for pair, content in data.items():
        with open(os.path.join(target, 'data', '-'.join(pair) + '.json'), 'w', encoding='utf-8') as handle:
            json.dump(content, handle, ensure_ascii=False, separators=(',', ':'))
    os.makedirs(os.path.join(target, 'words'))
    for code in LEARNED:
        with open(os.path.join(target, 'words', code + '.json'), 'w', encoding='utf-8') as handle:
            json.dump(guesses(code), handle, ensure_ascii=False, separators=(',', ':'))
    return data


if __name__ == '__main__':
    for (learned, explained), parts in build().items():
        sys.stdout.write('{}-{}: {} daily words, {} nouns, {} sentences\n'.format(
            learned, explained, len(parts['daily']), len(parts['nouns']), len(parts['sentences'])))
