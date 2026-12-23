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
            cls.data = {}
            for name in os.listdir(os.path.join(cls.target, 'data')):
                with open(os.path.join(cls.target, 'data', name), encoding='utf-8') as handle:
                    cls.data[name[:-len('.json')]] = json.load(handle)
        cls.words = cls.data['words']

    def test_everything_the_page_loads_is_built(self):
        self.assertLessEqual({'index.html', 'main.js', 'style.css', 'progress.js'}, self.files)
        self.assertEqual(set(self.data), {'words', 'uk', 'en', 'es', 'fr'})

    def test_translations_go_with_their_words(self):
        for code in ('uk', 'en', 'es', 'fr'):
            for part in ('daily', 'nouns', 'sentences'):
                self.assertEqual(len(self.data[code][part]), len(self.words[part]), (code, part))
        nouns = {word: i for i, (word, _gender, _group) in enumerate(self.words['nouns'])}
        self.assertEqual(self.data['uk']['nouns'][nouns['gat']], 'кіт')
        self.assertEqual(self.data['es']['nouns'][nouns['taula']].split(',')[0], 'mesa')

    def test_nothing_is_left_untranslated(self):
        for code in ('uk', 'en', 'fr'):
            self.assertTrue(all(self.data[code]['nouns']), code)
            self.assertTrue(all(self.data[code]['sentences']), code)
        for code in ('uk', 'en', 'es', 'fr'):
            self.assertTrue(all(word for word, _example in self.data[code]['daily']), code)

    def test_nouns_take_el_or_la_in_full(self):
        left_out = set(self.script.read_list('nouns_left_out.txt'))
        for word, gender, _group in self.words['nouns']:
            self.assertIn(gender, ('m', 'f'))
            self.assertNotRegex(word.lower(), '^[aeiouhàèéíòóú]')
            self.assertNotIn(word, left_out)

    def test_every_level_has_enough_to_play(self):
        for group in (1, 2, 3):
            self.assertGreater(sum(noun[2] == group for noun in self.words['nouns']), 100)
            self.assertGreater(sum(sentence[1] == group for sentence in self.words['sentences']), 100)

    def test_a_sentence_with_words_that_can_move_is_not_asked(self):
        fits = self.script.is_sentence_to_order
        self.assertTrue(fits('El gat dorm al sofà.'))
        for text in ('Avui el gat dorm.', 'Compro pa i vi blanc.', 'El gat, el gos, tots dormen.',
                     'Visc amb ells a Reus.', 'Dorm molt.', 'Ve. No ve pas ella.'):
            self.assertFalse(fits(text), text)

    def test_only_ukrainian_has_cyrillic(self):
        for code in ('en', 'es', 'fr', 'words'):
            self.assertIsNone(re.search('[а-яіїєґ]', json.dumps(self.data[code], ensure_ascii=False), re.I), code)


if __name__ == '__main__':
    unittest.main()
