# flaskblog/tests/test_word_saving.py
"""Adding to "My dictionary" from the word panel of a text."""

import json
import re

from flaskblog import db
from flaskblog.models import UserWord, Word
from flaskblog.reader import works
from flaskblog.tests.helpers import AppTestCase

SENTENCE = ('It was a bright cold day in April, and the clocks were striking thirteen, and a man walked home '
            'slowly through the wind and the dust.')
ENGLISH = '/english/reading'


class WordSavingTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()

    def send(self, url, **data):
        return self.client.post(url, data=data, headers={'X-Requested-With': 'fetch'})

    def config(self, url):
        page = self.client.get(url).get_data(as_text=True)
        return json.loads(re.search(r'id="reader-config">(.*?)</script>', page, re.S).group(1))

    def chapter(self):
        work = re.search(r'href="(/english/reading/[\w-]+)"', self.client.get(ENGLISH).get_data(as_text=True))
        return work.group(1) + '/1'

    def test_a_sentence_from_an_english_book(self):
        self.login_as(self.user)
        saving = self.config(self.chapter())['saving']
        self.assertEqual('/english/my-dictionary/add', saving['url'])
        self.assertEqual({'ok': True, 'added': True},
                         self.send(saving['url'], term=SENTENCE, translation='Був ясний холодний день').json)
        again = self.send(saving['url'], term=SENTENCE.upper(), translation='Інше').json
        self.assertFalse(again['added'])
        self.assertIn('вже є у вашому словнику', again['error'])
        item, = UserWord.query.all()
        self.assertEqual((SENTENCE, 'en', 'Був ясний холодний день'), (item.term, item.lang, item.translation))
        self.assertIn(SENTENCE, self.client.get('/english/my-dictionary').get_data(as_text=True))
        self.assertIn('review-term is-long', self.client.get('/english/my-dictionary/review').get_data(as_text=True))
        self.assertNotIn(SENTENCE, self.client.get('/my-dictionary').get_data(as_text=True))
        # Nothing waits to be shown on the next page.
        self.assertNotIn('додано до вашого словника', self.client.get('/english/').get_data(as_text=True))

    def test_a_dictionary_word_of_a_section(self):
        self.login_as(self.user)
        card = self.client.get('/english/word?w=houses').json['readings'][0]
        self.assertEqual(('/english/my-dictionary/save', False), (card['save_url'], card['saved']))
        self.assertTrue(self.send(card['save_url'], **card['save_data']).json['added'])
        item, = UserWord.query.all()
        self.assertEqual('house', item.term)
        self.assertNotIn(' · ', item.translation)     # one language, not the card's list of them
        self.assertTrue(self.client.get('/english/word?w=house').json['readings'][0]['saved'])

    def test_the_sentence_goes_with_the_word(self):
        db.session.add(Word(term='casa', slug='casa', part_of_speech='noun', translation='дім'))
        db.session.commit()
        self.login_as(self.user)
        example = 'She <b>ran</b>  home.'
        for url, data in (('/english/my-dictionary/save', {'word': 'house', 'pos': 'noun'}),
                          ('/english/my-dictionary/add', {'term': 'ran home', 'translation': 'побігла'}),
                          ('/dictionary/casa/save', {}),
                          ('/my-dictionary/add', {'term': 'a casa', 'translation': 'додому'})):
            self.assertTrue(self.send(url, example=example, **data).json['added'], url)
        self.assertEqual({'She <b>ran</b> home.'}, {item.example for item in UserWord.query})
        for url in ('/english/my-dictionary', '/my-dictionary', '/english/my-dictionary/review', '/my-dictionary/review'):
            self.assertIn('>She &lt;b&gt;ran&lt;/b&gt; home.</div>', self.client.get(url).get_data(as_text=True), url)
        self.assertIn('She <b>ran</b> home.', self.client.get('/my-dictionary/export.csv').get_data(as_text=True))
        # None sent, or too long a one.
        self.send('/my-dictionary/add', term='x', translation='x')
        self.send('/my-dictionary/add', term='y', translation='y', example='a' * 900)
        self.assertEqual([None, 'a' * 500], [UserWord.query.filter_by(term=term).one().example for term in 'xy'])

    def test_a_catalan_word_and_passage(self):
        word = Word(term='casa', slug='casa', part_of_speech='noun', translation='дім')
        db.session.add(word)
        db.session.commit()
        self.login_as(self.user)
        for url in ('/text', '/translator', self.catalan_chapter()):
            self.assertEqual('/my-dictionary/add', self.config(url)['saving']['url'], url)
        self.assertTrue(self.send('/dictionary/casa/save').json['added'])
        self.assertFalse(self.send('/dictionary/casa/save').json['added'])
        self.assertFalse(self.send('/my-dictionary/add', term='Casa', translation='хата').json['added'])
        for added in (True, False):                   # a passage no dictionary has
            self.assertEqual(added, self.send('/my-dictionary/add', term='la  casa vella',
                                              translation='старий дім').json['added'])
        self.assertEqual([word.id, None], [item.word_id for item in UserWord.query.order_by(UserWord.id)])
        self.assertEqual('la casa vella', UserWord.query.filter_by(word_id=None).one().term)

    def catalan_chapter(self):
        for work in works.shown_works():
            if work.get('chapters'):
                return '/reading/{}/{}'.format(work['slug'], work['chapters'][0].number)
        self.fail('no Catalan novel')

    def test_what_does_not_fit(self):
        self.login_as(self.user)
        for url in ('/my-dictionary/add', '/english/my-dictionary/add'):
            for term, translation in (('a' * 301, 'x'), ('a', 'x' * 601), ('a', ' '), ('', 'x')):
                answer = self.send(url, term=term, translation=translation)
                self.assertEqual(400, answer.status_code)
                self.assertTrue(answer.json['error'])
        self.assertEqual(0, UserWord.query.count())

    def test_a_guest_is_not_told_it_was_saved(self):
        self.assertEqual({'link', 'linkText'}, set(self.config(self.chapter())['saving']))
        self.assertIsNone(self.client.get('/english/word?w=house').json['readings'][0]['save_url'])
        for url in ('/my-dictionary/add', '/dictionary/casa/save', '/english/my-dictionary/add',
                    '/english/my-dictionary/save'):
            answer = self.send(url, term='a', translation='b', word='house')
            self.assertEqual((401, False), (answer.status_code, answer.json['ok']), url)

    def test_with_csrf(self):
        db.session.add(Word(term='casa', slug='casa', part_of_speech='noun', translation='дім'))
        db.session.commit()
        self.login_as(self.user)
        self.app.config['WTF_CSRF_ENABLED'] = True
        fresh = self.config(self.chapter())['saving']['token']
        for number, (url, data) in enumerate((('/my-dictionary/add', {'term': 'a', 'translation': 'b'}),
                                              ('/dictionary/casa/save', {}),
                                              ('/english/my-dictionary/add', {'term': 'a', 'translation': 'b'}),
                                              ('/english/my-dictionary/save', {'word': 'house'}))):
            late = self.send(url, csrf_token='old', **data)
            self.assertEqual(419, late.status_code, url)
            self.assertEqual(number, UserWord.query.count())
            token = late.json['token'] if number % 2 else fresh
            self.assertTrue(self.send(url, csrf_token=token, **data).json['added'], url)
        # A form without a token is still refused.
        self.assertEqual(400, self.client.post('/dictionary/casa/save').status_code)
