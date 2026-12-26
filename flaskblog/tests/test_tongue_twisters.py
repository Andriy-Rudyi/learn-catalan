"""Tongue twisters (/tongue-twisters): the data, the page in every interface
language, the links with the pronunciation lessons, and the switch."""

import html
import re
import unittest

from flaskblog import features
from flaskblog.i18n import LANGUAGES
from flaskblog.phonetics import service, twisters
from flaskblog.tests.helpers import AppTestCase
from flaskblog.tests.test_i18n import cyrillic_snippets

CYRILLIC = re.compile('[Ѐ-ӿ]')
# The sounds the section must cover.
SOUNDS = {'ʎ', 'lː', 'ɲ', 'ʃ', 'tʃ', 'ɾ', 'r', 's', 'z', 'ʒ', 'dʒ', 'ə', 'ɛ', 'e', 'ɔ', 'o'}


class TwistersDataTests(unittest.TestCase):

    def setUp(self):
        self.items = twisters.load()

    def test_every_twister_is_complete(self):
        self.assertTrue(20 <= len(self.items) <= 25)
        lessons = {lesson['slug'] for lesson in service.load_lessons()}
        for key in ('slug', 'text'):
            self.assertEqual(len(self.items), len({item[key] for item in self.items}), key)
        for item in self.items:
            self.assertRegex(item['slug'], r'^[a-z0-9-]+$')
            self.assertIn(item['lesson'], lessons, item['slug'])
            self.assertIn(item['level'], twisters.LEVELS, item['slug'])
            self.assertIn(item['origin'], ('folk', 'site'), item['slug'])
            self.assertRegex(item['uk'], CYRILLIC, item['slug'])
            for key in ('text', 'spelling', 'ipa', 'en', 'es', 'fr'):
                self.assertTrue(item[key], (item['slug'], key))
                self.assertNotRegex(item[key], CYRILLIC, (item['slug'], key))

    def test_the_sounds(self):
        self.assertLessEqual(SOUNDS, {item['ipa'] for item in self.items})
        self.assertIn('ç', {item['spelling'] for item in self.items})
        for item in self.items:   # the letters it trains are in it
            letters = item['spelling'].replace('-', '').split(', ')
            self.assertTrue(any(part in item['text'].lower() for part in letters), item['slug'])


class TwistersPageTests(AppTestCase):

    def _page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    def test_every_interface_language(self):
        for lang in LANGUAGES:
            body = self._page('/tongue-twisters?lang=' + lang)
            for item in twisters.load():
                self.assertIn(item['text'], body)
                if lang in item:
                    self.assertIn(item[lang], body)
            if lang != 'uk':
                self.assertEqual([], cyrillic_snippets(body.replace('Українська', '')), lang)
        self.assertIn('Embarbussaments', body)   # Catalan comes last

    def test_two_speeds(self):
        body = self._page('/tongue-twisters')
        count = len(twisters.load())
        self.assertEqual(count, body.count('data-rate="0.6"'))
        self.assertEqual(count, body.count('data-rate="1"'))
        script = self.client.get('/static/speak.js').get_data(as_text=True)
        self.assertIn("getAttribute('data-rate')", script)

    def test_links_both_ways(self):
        page = self._page('/tongue-twisters')
        for item in twisters.load():
            self.assertIn('id="{}"'.format(item['slug']), page)
            self.assertIn('href="/phonetics/{}"'.format(item['lesson']), page)
            self.assertIn('href="/tongue-twisters#{}"'.format(item['slug']), self._page('/phonetics/' + item['lesson']))
        # A lesson without a sound of its own has no empty block.
        self.assertNotIn('id="tongue-twisters"', self._page('/phonetics/alfabet'))

    def test_the_switch(self):
        self.assertIn('href="/tongue-twisters"', self._page('/'))
        self.assertIn('/tongue-twisters?', self._page('/sitemap.xml'))
        features.set_override('tongue_twisters', False)
        self.assertEqual(404, self.client.get('/tongue-twisters').status_code)
        for url in ('/', '/phonetics', '/phonetics/r-rr', '/sitemap.xml'):
            self.assertNotIn('/tongue-twisters', self._page(url), url)
