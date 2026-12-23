"""Build the Mini App of the Telegram bot @languages_game (languages_game/).

Copies languages_game/app/ into languages_game/dist/ and writes next to it the
words and sentences of the games, taken from the site's own dictionary
(flaskblog/vocabulary/data/): data/words.json (the Catalan) and
data/<language>.json (the translations, in the same order). Only the standard
library is used, so the workflow "Languages Game" needs no packages.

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
LANGUAGES = ('uk', 'en', 'es', 'fr')

# The three levels a player chooses from.
GROUPS = {'A1': 1, 'A2': 1, 'B1': 2, 'B2': 2, 'C1': 3}
SENTENCES_PER_GROUP = 300

# Words that can stand in several places of a sentence, or join two things
# that can change places: with them more than one order is right.
MOVABLE = set(
    'avui demà ahir sempre mai ara aviat després aquí allà també encara ja i o ni però que '
    'normalment potser gairebé només molt molta sovint abans tard junts tots totes tot sol sola no'
    .split())
PREPOSITIONS = set(
    'a al als amb en per pel pels sense des fins sobre entre cap contra segons durant com'.split())
# Beginnings of words that have no place in a light game.
GRIM = ('viola', 'violà', 'assassin', 'suïcid', 'tortur', 'drog', 'puta', 'opi', 'mata', 'mort',
        'cadàver', 'afusell', 'decapit', 'nazi')


def read_csv(*path, folder=VOCABULARY):
    with open(os.path.join(folder, *path), encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def read_list(name):
    with open(os.path.join(GAME, 'data', name), encoding='utf-8') as handle:
        lines = [line.strip() for line in handle]
    return [line for line in lines if line and not line.startswith('#')]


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


def translations():
    """{language: {term: (translation, example)}}"""
    out = {code: {row['term']: (row['translation'], row['example'])
                  for row in read_csv('translations', code + '.csv')}
           for code in ('uk', 'en', 'fr')}
    apertium = spanish_words()
    out['es'] = {}
    own = {row['term']: row['translation'] for row in read_csv('spanish_extra.csv', folder=os.path.join(GAME, 'data'))}
    for row in read_csv('words.csv'):
        pairs = apertium.get(row['term'], {})
        words = pairs.get(row['part_of_speech']) or [word for words in pairs.values() for word in words]
        out['es'][row['term']] = (own.get(row['term']) or ', '.join(words[:2]), '')
    return out


def is_noun_to_ask(row, left_out):
    """A singular noun with one gender that takes "el" or "la" in full: before
    a vowel or h both are "l'"."""
    term = row['term']
    return (row['part_of_speech'] == 'noun' and row['gender'] in ('m', 'f')
            and ' ' not in term and term not in left_out
            and term[0].lower() not in 'aeiouhàèéíòóú')


def is_sentence_to_order(text):
    """A short plain sentence whose words have, as far as rules can tell, one
    natural order (the game gives the first word)."""
    if not re.fullmatch(r'[^.?!…]+[.?!]', text) or re.search(r'[,;:—–"«»()]', text):
        return False
    words = [word.lower() for word in text[:-1].replace('’', "'").split()]
    return (4 <= len(words) <= 8
            and not any(word in MOVABLE or word.endswith('ment') for word in words)
            and sum(word in PREPOSITIONS for word in words) <= 1
            and not any(part.startswith(GRIM) for word in words for part in word.split("'")))


def collect():
    """(words.json, {language: its json})"""
    rows = read_csv('words.csv')
    by_term = {row['term']: row for row in rows}
    translated = translations()

    daily = [by_term[term] for term in read_list('daily_words.txt')]
    left_out = set(read_list('nouns_left_out.txt'))
    nouns = [row for row in rows if is_noun_to_ask(row, left_out)]

    sentences = []
    for group in sorted(set(GROUPS.values())):
        fitting = {row['example_ca'].strip(): row for row in rows
                   if GROUPS[row['level']] == group and is_sentence_to_order(row['example_ca'].strip())}
        # A choice that looks random but is the same in every build.
        chosen = sorted(fitting, key=lambda text: hashlib.sha256(text.encode('utf-8')).digest())
        sentences += [(text, group, fitting[text]['term']) for text in chosen[:SENTENCES_PER_GROUP]]

    words = {
        'daily': [[row['term'], row['example_ca']] for row in daily],
        'nouns': [[row['term'], row['gender'], GROUPS[row['level']]] for row in nouns],
        'sentences': [[text, group] for text, group, _term in sentences],
    }
    languages = {code: {
        'daily': [list(translated[code][row['term']]) for row in daily],
        'nouns': [translated[code][row['term']][0] for row in nouns],
        'sentences': [translated[code][term][1] for _text, _group, term in sentences],
    } for code in LANGUAGES}
    languages['es']['credit'] = 'Traducciones al español: Apertium (GPL-2.0)'
    return words, languages


def build(target=os.path.join(GAME, 'dist')):
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(os.path.join(GAME, 'app'), target)
    # The page and the server put two copies of a player's progress together
    # with the same code.
    shutil.copy(os.path.join(GAME, 'tgcloud', 'lib', 'progress.js'), target)
    os.makedirs(os.path.join(target, 'data'))
    words, languages = collect()
    for name, content in [('words', words)] + list(languages.items()):
        with open(os.path.join(target, 'data', name + '.json'), 'w', encoding='utf-8') as handle:
            json.dump(content, handle, ensure_ascii=False, separators=(',', ':'))
    return words, languages


if __name__ == '__main__':
    built, _languages = build()
    sys.stdout.write('dist: {} daily words, {} nouns, {} sentences\n'.format(
        len(built['daily']), len(built['nouns']), len(built['sentences'])))
