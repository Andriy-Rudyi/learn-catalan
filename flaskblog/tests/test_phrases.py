# flaskblog/tests/test_phrases.py

import json
import re
import unittest
from unittest import mock

from flaskblog import create_app, db
from flaskblog.ai_keys import providers
from flaskblog.config import TestConfig
from flaskblog.langsites import phrases as section_phrases
from flaskblog.models import TranslationMemory, UserAIKey, Word
from flaskblog.reader import parallel, phrases, routes
from flaskblog.tests.helpers import AppTestCase
from flaskblog.translator import engine


def no_ukrainian_novel():
    """As if no novel had a Ukrainian translation: every one on the site has it."""
    whole = parallel.paragraphs
    return mock.patch.object(parallel, 'paragraphs', lambda code, slug, number:
                             None if code == 'uk' else whole(code, slug, number))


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

    def test_selection_is_a_set_phrase(self):
        data = self.phrase('Tinc gana.')
        self.assertEqual(('memory', 'Я хочу їсти.'), (data['method'], data['translation']))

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


class NeuralModelTests(AppTestCase):
    """A selection translated by the model in the browser, without any key."""

    def config(self, url):
        page = self.client.get(url).get_data(as_text=True)
        found = json.loads(re.search(r'id="reader-config"[^>]*>(.*?)</script>', page, re.S).group(1))
        self.assertEqual(bool(found['model']), 'translator-model.js' in page, url)
        return found['model']

    def test_pair_of_the_page(self):
        for url, pair in (('/text', 'ca-uk'), ('/reading/othello/1/1?lang=es', 'ca-es'),
                          ('/reading/martin-eden/1?lang=ca', 'ca-en'), ('/english/text?lang=uk', 'en-uk'),
                          ('/english/reading/othello/1?lang=fr', 'en-fr')):
            model = self.config(url)
            self.assertEqual(pair, model['pair'], url)
            for direction in model['routes'][pair]:
                self.assertIn(direction, model['files'])
        self.assertIn('MB', self.config('/text?lang=en')['strings']['modelOffer'])

    def test_book_in_another_language(self):
        """A novel's sentences, from its translation or its English original."""
        for url, other, original in (('/reading/martin-eden/1?lang=uk', 'uk', False),
                                     ('/reading/martin-eden/5?lang=uk', 'uk', False),
                                     ('/reading/martin-eden/46?lang=uk', 'uk', False),
                                     ('/reading/martin-eden/2?lang=en', 'en', False),
                                     ('/spanish/reading/martin-eden/1?lang=uk', 'uk', False),
                                     ('/english/reading/martin-eden/2?lang=ca', 'ca', False)):
            page = self.client.get(url).get_data(as_text=True)
            book = json.loads(re.search(r'id="reader-config"[^>]*>(.*?)</script>', page, re.S).group(1))['book']
            self.assertEqual(original, book['original'], url)
            self.assertTrue(book['url'].endswith('/%s.json' % other), url)
            self.assertEqual(page.count('<p data-words>'), len(self.client.get(book['url']).get_json()), url)
        with no_ukrainian_novel():
            page = self.client.get('/reading/martin-eden/46?lang=uk').get_data(as_text=True)
            book = json.loads(re.search(r'id="reader-config"[^>]*>(.*?)</script>', page, re.S).group(1))['book']
            self.assertTrue(book['original'])
            self.assertTrue(book['url'].endswith('/en.json'))
            page = self.client.get('/english/reading/martin-eden/46?lang=uk').get_data(as_text=True)
            self.assertIn('"book": null', page)        # neither Ukrainian nor another English
        for url in ('/reading/beside/ca/othello/1/en.json', '/reading/beside/de/alice-in-wonderland/3/uk.json',
                    '/reading/beside/xx/martin-eden/1/uk.json', '/reading/beside/ca/martin-eden/99/en.json'):
            self.assertEqual(404, self.client.get(url).status_code, url)

    def test_sentence_beside_sentence(self):
        found = parallel.chapter('ca', 'martin-eden', 1, 'uk')
        self.assertIn('стягнув із голови кашкета', found[0][0][1])
        self.assertEqual([(['Ve.'], ['He is coming.']), (['Qui és?', 'Jo.'], ['Who is it, me?'])],
                         [pair for pair in parallel.align('Ve. Qui és? Jo.', 'He is coming. Who is it, me?')])
        self.assertEqual(['«Qui és?», va dir el Sr. Puig.', 'Res.'],
                         parallel.sentences('«Qui és?», va dir el Sr. Puig. Res.'))
        text = parallel.paragraphs('ca', 'martin-eden', 7)
        rows = parallel.chapter('ca', 'martin-eden', 7, 'en')
        self.assertEqual([len(p.split()) for p in text], [sum(row[0] for row in some) for some in rows])

    def test_without_the_translator_only_a_translation_helps(self):
        self.app.config['TRANSLATOR'] = False
        self.assertNotIn('"book": null', self.client.get('/reading/martin-eden/1?lang=uk').get_data(as_text=True))
        with no_ukrainian_novel():
            self.assertIn('"book": null', self.client.get('/reading/martin-eden/1?lang=uk').get_data(as_text=True))

    def test_no_model_no_scripts(self):
        self.assertNotIn('translator-model.js', self.client.get('/german/text').get_data(as_text=True))
        self.app.config['TRANSLATOR'] = False
        self.assertIsNone(self.config('/text'))


class CsrfConfig(TestConfig):
    WTF_CSRF_ENABLED = True


class AITranslationTests(AppTestCase):
    """A selection translated with the visitor's own key, never the site's."""

    def setUp(self):
        super().setUp()
        routes._ai_limiter.hits.clear()
        self.user = self.create_user()

    def key(self, provider='gemini', secret='own-key-12345678'):
        key = UserAIKey(user_id=self.user.id, provider=provider, model='some-model',
                        sealed_key=providers.seal(secret), key_end=secret[-4:])
        db.session.add(key)
        db.session.commit()
        return key

    def ask(self, answers=({'translation': 'Очі хлопця  наповнилися слізьми'},), **data):
        body = dict({'text': 'Els ulls del jove', 'before': 'Llavors', 'after': 'es van omplir', 'source': 'ca'}, **data)
        with mock.patch.object(providers, 'ask_json', side_effect=list(answers)) as asked:
            response = self.client.post('/text/phrase/ai', json=body)
        return response, asked

    def test_own_key(self):
        self.login_as(self.user)
        key = self.key()
        response, asked = self.ask()
        self.assertEqual({'translation': 'Очі хлопця наповнилися слізьми', 'name': 'Google Gemini'},
                         response.get_json())
        provider, api_key, model, prompt = asked.call_args[0][:4]
        self.assertEqual(('gemini', 'own-key-12345678', 'some-model'), (provider, api_key, model))
        for part in ('Catalan', 'Ukrainian', '<passage>Els ulls del jove</passage>', 'Llavors', 'es van omplir'):
            self.assertIn(part, prompt)
        self.assertIsNotNone(key.last_used)

    def test_without_a_login_or_a_key_nothing_is_asked(self):
        response, asked = self.ask()
        self.assertEqual((401, 0), (response.status_code, asked.call_count))
        self.login_as(self.user)
        response, asked = self.ask()
        self.assertEqual((403, 0), (response.status_code, asked.call_count))
        self.assertIn('свій ключ', response.get_json()['error'])

    def test_keys_in_turn_and_all_failing(self):
        self.login_as(self.user)
        first, second = self.key(), self.key('openai')
        refused = providers.ProviderError('key', 'no')
        response, _asked = self.ask([refused, {'translation': 'очі'}])
        self.assertEqual({'translation': 'очі', 'name': 'OpenAI (ChatGPT)'}, response.get_json())
        self.assertEqual(('key', None), (first.last_error, second.last_error))
        response, asked = self.ask([refused, {'other': 'answer'}])
        self.assertEqual((502, 2), (response.status_code, asked.call_count))
        self.assertIn('Google Gemini не прийняв ваш ключ', response.get_json()['error'])

    def test_language_of_the_translation(self):
        self.login_as(self.user)
        self.key()
        self.client.get('/?lang=ca')
        self.assertIn('Catalan text into English', self.ask()[1].call_args[0][3])
        self.client.get('/?lang=en')
        self.assertIn('English text into Ukrainian', self.ask(source='en')[1].call_args[0][3])
        self.assertIn('German text into English', self.ask(source='de')[1].call_args[0][3])

    def test_bad_requests(self):
        self.login_as(self.user)
        self.key()
        for data in ({'text': ''}, {'text': 'a' * 400}, {'source': 'xx'}, {'source': None}, {'source': ['ca']}):
            self.assertEqual(400, self.ask(**data)[0].status_code, data)
        # Not JSON: what a form on another site could send.
        self.assertEqual(415, self.client.post('/text/phrase/ai', data={'text': 'gat', 'source': 'ca'}).status_code)
        for _number in range(routes.AI_PER_MINUTE):
            self.ask()
        response, asked = self.ask()
        self.assertEqual((429, 0), (response.status_code, asked.call_count))

    def test_with_csrf_on(self):
        with create_app(CsrfConfig).app_context():
            db.create_all()
            user = self.create_user('olena')
            db.session.add(UserAIKey(user_id=user.id, provider='gemini', model='m',
                                     sealed_key=providers.seal('own-key-12345678'), key_end='5678'))
            db.session.commit()
            from flask import current_app
            self.client = current_app.test_client()
            with self.client.session_transaction() as session:
                session['_user_id'], session['_fresh'] = str(user.id), True
            self.assertEqual(200, self.ask()[0].status_code)
            db.session.remove()
            db.drop_all()

    def test_what_the_pages_offer(self):
        for url, source in (('/reading/martin-eden/1', 'ca'), ('/english/reading/othello/1', 'en')):
            self.client.get('/logout')
            self.assertIn('"link": "/login?next=%s' % url.split('/')[0], self.client.get(url).get_data(as_text=True))
            self.login_as(self.user)
            self.assertIn('"link": "/account/ai-keys?next=', self.client.get(url).get_data(as_text=True))
            key = self.key()
            body = self.client.get(url).get_data(as_text=True)
            self.assertIn('"source": "%s", "url": "/text/phrase/ai"' % source, body)
            self.assertIn('Google Gemini', body)
            self.assertNotIn('own-key', body)
            db.session.delete(key)
            db.session.commit()


if __name__ == '__main__':
    unittest.main()
