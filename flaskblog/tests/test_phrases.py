# flaskblog/tests/test_phrases.py

import unittest

from flaskblog import db
from flaskblog.langsites import phrases as section_phrases
from flaskblog.models import TranslationMemory, Word
from flaskblog.reader import phrases
from flaskblog.tests.helpers import AppTestCase
from flaskblog.translator import engine


class CatalanTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dictionary = phrases.Catalan([
            'tenir mala llet', 'costar un ou de la cara', 'quedar-se de pedra', 'cap de setmana', 'tot i que',
            'tot i', 'arran de', 'pel que fa a', 'd’altra banda', 'qui dia passa, any empeny', 'com estàs?',
            'amb tot', 'ésser estimat'])

    def found(self, text, focus=None):
        return [(start, end, term) for start, end, term in self.dictionary.find(text.split(), focus)]

    def test_as_written(self):
        self.assertEqual([(1, 4, 'tot i que')], self.found('Però tot i que plovia'))  # not "tot i" as well
        self.assertEqual([(0, 2, 'd’altra banda')], self.found("D'altra banda, no"))
        self.assertEqual([(0, 2, 'com estàs?')], self.found('Com estàs?'))

    def test_inflected(self):
        self.assertEqual([(1, 4, 'tenir mala llet')], self.found('Sempre tenia mala llet, el veí'))
        self.assertEqual([(1, 7, 'costar un ou de la cara')], self.found('Li costava un ou de la cara.'))
        self.assertEqual([(1, 4, 'cap de setmana')], self.found('Els caps de setmana'))
        for text, place in (('Em vaig quedar de pedra', 2), ('quedant-se de pedra', 0)):
            self.assertEqual([(place, place + 3, 'quedar-se de pedra')], self.found(text), text)
        self.assertEqual([], self.found('amb tota la gent'))

    def test_melted_into_the_next_word(self):
        self.assertEqual([(0, 2, 'arran de')], self.found("arran d'una baralla"))
        self.assertEqual([(0, 4, 'pel que fa a')], self.found('pel que fa al preu'))
        self.assertEqual(('', "arran d'", 'una'), phrases.cut(['arran', "d'una"], 0, 2, 'arran de'))
        self.assertEqual(("l'", 'ésser estimat', ''),
                         phrases.cut(["l'ésser", 'estimat'], 0, 2, 'ésser estimat'))

    def test_not_past_the_end_of_a_sentence(self):
        self.assertEqual([], self.found('Va venir tot. I que plogui'))
        self.assertEqual([], self.found('el cap, de setmana'))
        self.assertEqual([(0, 5, 'qui dia passa, any empeny')], self.found('Qui dia passa, any empeny.'))

    def test_only_around_the_word_clicked(self):
        text = 'Tenia mala llet tot i que reia'
        self.assertEqual(['tot i que'], [term for _s, _e, term in self.found(text, 4)])
        self.assertEqual(['tenir mala llet'], [term for _s, _e, term in self.found(text, 0)])
        self.assertEqual([], self.found(text, 6))


class CatalanPanelTests(AppTestCase):

    def setUp(self):
        super().setUp()
        for term, pos, uk, en in (('tenir mala llet', 'phrase', 'мати поганий характер', 'be bad-tempered'),
                                  ('arran de', 'phrase', None, 'as a result of'),
                                  ('veí', 'noun', 'сусід', 'neighbour'), ('sempre', 'adverb', 'завжди', 'always'),
                                  ('baralla', 'noun', 'сварка', 'quarrel')):
            word = Word(term=term, part_of_speech=pos)
            word.set_translation('uk', uk)
            word.set_translation('en', en)
            db.session.add(word)
        db.session.commit()

    def phrase(self, text, **args):
        return self.client.get('/text/phrase', query_string=dict(args, q=text)).get_json()

    def test_click_shows_the_expression(self):
        data = self.client.get('/text/word', query_string={
            'w': 'mala', 'prev': 'tenia', 'before': 'El veí sempre tenia', 'after': 'llet, segons'}).get_json()
        card, = data['phrases']
        self.assertEqual(('tenir mala llet', 'мати поганий характер'), (card['lemma'], card['translation']))
        self.assertEqual('/dictionary/tenir-mala-llet', card['url'])
        self.assertEqual((4, 3, 3), (data['focus'], card['start'], card['length']))
        self.assertEqual('mala', data['word'])
        self.assertIsNone(card['save_url'])
        # Without the words around it a click works as before.
        self.assertEqual([], self.client.get('/text/word?w=mala&prev=tenia').get_json()['phrases'])

    def test_expression_can_be_saved(self):
        self.login_as(self.create_user('olena'))
        self.assertEqual('/dictionary/tenir-mala-llet/save', self.phrase('tenia mala llet')['phrases'][0]['save_url'])
        self.client.post('/dictionary/tenir-mala-llet/save')
        self.assertTrue(self.phrase('tenia mala llet')['phrases'][0]['saved'])

    def test_selection_that_is_an_expression(self):
        data = self.phrase('Tenia mala llet.')
        self.assertEqual(('dictionary', None), (data['method'], data['translation']))
        self.assertEqual('tenir mala llet', data['phrases'][0]['lemma'])

    def test_selection_word_by_word(self):
        data = self.phrase('El veí sempre\n tenia mala llet')
        self.assertEqual('El veí sempre tenia mala llet', data['text'])
        self.assertEqual(('words', 'Сусід завжди мати поганий характер'), (data['method'], data['translation']))
        self.assertEqual(['tenir mala llet'], [card['lemma'] for card in data['phrases']])
        self.assertEqual('The neighbour always be bad-tempered',
                         self.phrase('El veí sempre tenia mala llet', lang='en')['translation'])
        # The article stays when the expression only takes the "d'"; an
        # expression without Ukrainian shows its English.
        self.assertEqual('As a result of a quarrel', self.phrase("Arran d'una baralla", lang='en')['translation'])
        self.assertEqual('As a result of сварка', self.phrase("Arran d'una baralla", lang='uk')['translation'])

    def test_selection_in_spanish(self):
        word = Word(term='gat', part_of_speech='noun')
        word.set_translation('es', 'gato')
        db.session.add(word)
        db.session.commit()
        self.assertEqual('los gato', self.phrase('els gats', lang='es')['translation'])

    def test_selection_people_translated(self):
        db.session.add(TranslationMemory(
            source_lang='ca', target_lang='uk', source_key=engine.key_of('El veí riu.'), source_text='El veí riu.',
            target_text='Сусід сміється.', status=TranslationMemory.APPROVED))
        db.session.commit()
        data = self.phrase('el veí riu')
        self.assertEqual(('memory', 'Сусід сміється.'), (data['method'], data['translation']))

    def test_selection_nobody_knows(self):
        data = self.phrase('qwxzt zzkwq')
        self.assertIsNone(data['translation'])
        self.assertEqual([], data['phrases'])

    def test_limits_and_switches(self):
        for text in ('', ' ', 'a ' * 200):
            self.assertEqual(400, self.client.get('/text/phrase', query_string={'q': text}).status_code)
        for key in ('READER', 'READING', 'TRANSLATOR'):
            self.assertEqual(200, self.client.get('/text/phrase?q=el+gat').status_code)
            self.app.config[key] = False
        self.assertEqual(404, self.client.get('/text/phrase?q=el+gat').status_code)

    def test_imported_words_switched_off(self):
        word = Word(term='blat de moro', part_of_speech='noun', source='apertium')
        word.set_translation('es', 'maíz')
        db.session.add(word)
        db.session.commit()
        self.assertEqual(1, len(self.phrase('blat de moro')['phrases']))
        self.app.config['APERTIUM_WORDS'] = False
        self.app.extensions.pop('reader_expressions')
        self.assertEqual([], self.phrase('blat de moro')['phrases'])

    def test_pages_have_the_address(self):
        for url in ('/text', '/reading/othello/1/1', '/reading/martin-eden/1', '/translator'):
            self.assertIn('"phraseUrl": "/text/phrase"', self.client.get(url).get_data(as_text=True), url)
        self.assertIn('Виділіть кілька слів', self.client.get('/reading/martin-eden/1').get_data(as_text=True))
        self.assertIn('Select a few words', self.client.get('/reading/martin-eden/1?lang=en').get_data(as_text=True))


class SectionTests(AppTestCase):

    def keys(self, code, text, focus=None):
        return [key for _start, _end, key in section_phrases.find(code, text.split(), focus)]

    def test_find(self):
        self.assertEqual(["make up one's mind", 'give up'], self.keys('en', 'He made up his mind and gave up.'))
        self.assertEqual(['to keep abreast (of something)'], self.keys('en', 'she kept abreast of it'))
        self.assertIn('avoir besoin de', self.keys('fr', "il avait besoin d'une voiture"))
        self.assertIn('echar de menos', self.keys('es', 'el chico echó de menos a su madre'))
        self.assertEqual(['в тому числі'], self.keys('uk', 'у тому́ числі'))
        self.assertEqual(['give up'], self.keys('en', 'He made up his mind and gave up', 7))

    def test_click(self):
        data = self.client.get('/english/word', query_string={
            'w': 'mind', 'before': 'He made up his', 'after': 'and left'}).get_json()
        card, = data['phrases']
        self.assertEqual("make up one's mind", card['lemma'])
        self.assertIn('Українська', card['translation'])
        self.assertEqual((4, 1, 4), (data['focus'], card['start'], card['length']))
        self.assertEqual(200, self.client.get(card['url']).status_code)
        self.assertEqual([], self.client.get('/english/word?w=mind').get_json()['phrases'])

    def test_selection(self):
        data = self.client.get('/english/phrase?q=He+made+up+his+mind+and+gave+up').get_json()
        self.assertEqual(('words', 'він вирішувати і здаватися'), (data['method'], data['translation']))
        self.assertEqual(2, len(data['phrases']))
        data = self.client.get('/spanish/phrase?q=al+fin+y+al+cabo').get_json()
        self.assertEqual(('dictionary', None), (data['method'], data['translation']))
        self.assertIsNone(self.client.get('/german/phrase?q=qwxzt+zzkwq').get_json()['translation'])
        self.assertEqual(400, self.client.get('/german/phrase').status_code)

    def test_pages_have_the_address(self):
        for url in ('/english/text', '/english/reading/othello/1'):
            self.assertIn('"phraseUrl": "/english/phrase"', self.client.get(url).get_data(as_text=True), url)


if __name__ == '__main__':
    unittest.main()
