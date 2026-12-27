"""The data of the games of @languages_game (scripts/build_languages_game.py).
The games' own rules are tested in JavaScript: languages_game/tests/."""

import importlib.util
import json
import os
import re
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')


def load_script():
    spec = importlib.util.spec_from_file_location(
        'build_languages_game', os.path.join(ROOT, 'scripts', 'build_languages_game.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LanguagesGameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = load_script()
        with tempfile.TemporaryDirectory() as folder:
            cls.target = os.path.join(folder, 'dist')
            cls.script.build(cls.target)
            cls.files = set(os.listdir(cls.target))
            cls.words = set(os.listdir(os.path.join(cls.target, 'words')))
            cls.data = {}
            for name in os.listdir(os.path.join(cls.target, 'data')):
                with open(os.path.join(cls.target, 'data', name), encoding='utf-8') as handle:
                    cls.data[name[:-len('.json')]] = json.load(handle)

    def test_every_language_can_be_played_on_every_page(self):
        self.assertLessEqual({'index.html', 'main.js', 'style.css', 'progress.js'}, self.files)
        self.assertEqual(set(self.data), {
            learned + '-' + other for learned in ('ca', 'es', 'fr', 'de', 'en', 'uk')
            for other in ('uk', 'en', 'es', 'fr', 'ca', 'de')})

    def test_words_go_with_their_translations(self):
        nouns = {(pair, noun[0]): noun for pair, parts in self.data.items() for noun in parts['nouns']}
        self.assertEqual(nouns['ca-uk', 'gat'], ['gat', 'm', 1, 'кіт'])
        self.assertEqual(nouns['ca-es', 'taula'][3].split(',')[0], 'mesa')
        self.assertEqual(nouns['es-uk', 'mano'][1:], ['f', 1, 'рука (кисть)'])
        self.assertEqual(nouns['fr-en', 'maison'][1:], ['f', 1, 'house, home'])
        self.assertEqual(nouns['de-uk', 'Apfel'][1:], ['m', 1, 'яблуко'])
        self.assertEqual(nouns['de-es', 'Fenster'][1:], ['n', 1, 'ventana'])
        self.assertEqual(nouns['ca-de', 'taula'][3], 'Tisch')     # from the German nouns
        self.assertEqual(nouns['es-de', 'abanico'][3], 'Fächer; Spektrum')
        self.assertEqual(nouns['uk-ca', 'вікно́'][1:], ['n', 1, 'finestra'])

    def test_the_word_of_the_day_is_the_same_in_every_language_of_the_page(self):
        for learned in self.script.LEARNED:
            lists = [[line[0] for line in parts['daily']]
                     for pair, parts in self.data.items() if pair.startswith(learned)]
            self.assertTrue(all(words == lists[0] for words in lists), learned)
            self.assertGreater(len(lists[0]), 200)
            self.assertEqual(len(lists[0]), len(set(lists[0])), learned)

    def test_almost_every_daily_word_has_an_example(self):
        for code in ('ca', 'es', 'fr', 'en', 'uk'):
            daily = self.data[code + '-' + code]['daily']
            self.assertLess(sum(not line[1] for line in daily), 5, code)
        words = {line[0] for line in self.data['es-es']['daily']}
        self.assertLessEqual({line[0] for line in self.script.read_list('es', 'examples.tsv')}, words)

    def test_guesses_are_real_words_and_name_their_source(self):
        for code in self.script.LEARNED:
            parts = self.script.guesses(code)
            self.assertRegex(parts['credit'], r'^\w.*\(.*\)', code)
            words = [start + ends[i:i + 3] for start, ends in parts['words'].items() for i in range(0, len(ends), 3)]
            self.assertGreater(len(words), 6000, code)
            self.assertEqual(len(words), len(set(words)), code)
            self.assertFalse([word for word in words if len(word) != 5], code)
            self.assertIn(code + '.json', self.words)

    def test_nothing_is_left_untranslated(self):
        for pair, parts in self.data.items():
            learned, other = pair.split('-')
            # In one's own language there is nothing to translate.
            check = self.assertFalse if learned == other else self.assertTrue
            for line in parts['daily']:
                check(line[2], (pair, line))
            for line in parts['nouns']:
                check(line[3], (pair, line))
            for line in parts['sentences']:
                self.assertTrue(line[0], pair)
                check(line[2], (pair, line))

    def test_catalan_nouns_take_el_or_la_in_full(self):
        left_out = {line[0] for line in self.script.read_list('ca', 'nouns_left_out.txt')}
        for word, gender, _group, _translation in self.data['ca-uk']['nouns']:
            self.assertIn(gender, ('m', 'f'))
            self.assertNotRegex(word.lower(), '^[aeiouhàèéíòóú]')
            self.assertNotIn(word, left_out)

    def test_every_level_has_enough_to_play(self):
        for pair, parts in self.data.items():
            for group in (1, 2, 3):
                self.assertGreaterEqual(sum(line[1] == group for line in parts['sentences']), 30, pair)
                if not pair.startswith('en'):
                    self.assertGreater(sum(noun[2] == group for noun in parts['nouns']), 70, pair)

    def test_irregular_verbs_are_for_english_only(self):
        for pair, parts in self.data.items():
            self.assertEqual('verbs' in parts, pair.startswith('en'), pair)
        verbs = {verb[0]: verb[1:] for verb in self.data['en-uk']['verbs']}
        self.assertEqual(verbs['go'], ['went', 'gone', ['goed'], 1, 'іти, їхати'])
        self.assertEqual(verbs['buy'], ['bought', 'bought', ['brought', 'buyed'], 1, 'купувати'])
        for pair in ('en-uk', 'en-es', 'en-fr', 'en-ca', 'en-de'):
            for verb, past, participle, wrong, _group, translation in self.data[pair]['verbs']:
                self.assertTrue(translation, verb)
                self.assertFalse({past, participle} & set(wrong), verb)
            for group in (1, 2, 3):
                self.assertGreater(sum(verb[4] == group for verb in self.data[pair]['verbs']), 30)

    def test_a_regular_past_is_spelled_as_one(self):
        past = self.script.regular_past
        for verb, form in (('write', 'writed'), ('cut', 'cutted'), ('fly', 'flied'), ('pay', 'payed'),
                           ('begin', 'beginned'), ('eat', 'eated'), ('draw', 'drawed')):
            self.assertEqual(past(verb), form)

    def test_a_sentence_with_words_that_can_move_is_not_asked(self):
        fits = self.script.is_sentence_to_order
        self.assertTrue(fits('El gat dorm al sofà.'))
        for text in ('Avui el gat dorm.', 'Compro pa i vi blanc.', 'El gat, el gos, tots dormen.',
                     'Visc amb ells a Reus.', 'Dorm molt.', 'Ve. No ve pas ella.'):
            self.assertFalse(fits(text), text)
        self.assertTrue(fits('Le chat est sous la table.', 'fr'))
        self.assertFalse(fits('Il parle lentement au chat.', 'fr'))
        self.assertTrue(fits('The dog is sleeping on the sofa.', 'en'))
        self.assertFalse(fits('He really likes this song.', 'en'))

    def test_only_what_is_ukrainian_has_cyrillic(self):
        for pair, parts in self.data.items():
            learned, other = pair.split('-')
            # A line has the learned language first and the translation last.
            lines = [line for part in ('daily', 'nouns', 'sentences') for line in parts[part]]
            for code, place in ((learned, 0), (other, 2))[:1 if learned == other else 2]:
                text = json.dumps([line[place:][:1] if code == learned else line[2:] for line in lines],
                                  ensure_ascii=False)
                self.assertEqual(bool(re.search('[а-яіїєґ]', text, re.I)), code == 'uk', (pair, code))

    def test_sources_are_credited(self):
        self.assertIn('Apertium', self.data['es-uk']['credit'])
        self.assertIn('Apertium', self.data['de-es']['credit'])
        self.assertIn('Wiktionary', self.data['de-uk']['credit'])
        self.assertEqual(self.data['ca-uk']['credit'], '')


if __name__ == '__main__':
    unittest.main()
