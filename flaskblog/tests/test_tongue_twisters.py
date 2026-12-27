"""Tongue twisters (/tongue-twisters): the data, the page in every interface
language, the links with the pronunciation lessons, and the switch."""

import html
import re
import unittest

from flaskblog import features, sites
from flaskblog.i18n import LANGUAGES
from flaskblog.langsites import content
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
        self.assertIn('Embarbussaments', self._page('/tongue-twisters?lang=ca'))
        self.assertIn('Zungenbrecher', self._page('/tongue-twisters?lang=de'))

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


class RecordAndCompareTests(AppTestCase):
    """The button "record yourself and compare": on every tongue twister and
    in the phonetics lessons of every language section."""

    def _page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    def _assert_scripts(self, body, url):
        self.assertIn('id="record-strings"', body, url)
        # recorder.js defines what record-compare.js uses.
        self.assertLess(body.index('/recorder.js'), body.index('/record-compare.js'), url)

    def test_tongue_twisters(self):
        body = self._page('/tongue-twisters')
        self.assertEqual(len(twisters.load()), body.count('class="btn-record '))
        self._assert_scripts(body, '/tongue-twisters')

    def test_every_language_section(self):
        for section, voice in (('english', 'en-US'), ('spanish', 'es'), ('french', 'fr'),
                               ('german', 'de'), ('ukrainian', 'uk')):
            url = '/{}/phonetics/2'.format(section)
            for lang in LANGUAGES:
                body = self._page(url + '?lang=' + lang)
                self.assertRegex(body, r'class="btn-record [^>]*data-lang="{}"'.format(voice), url)
                self._assert_scripts(body, url)
            # Only pronunciation is recorded, not grammar examples.
            self.assertNotIn('btn-record', self._page('/{}/grammar/1'.format(section)))

    def test_the_monologue_uses_the_same_recorder(self):
        body = self._page('/c1/monologue')
        self.assertLess(body.index('/recorder.js'), body.index('/course-monologue.js'))


class SectionTwistersTests(AppTestCase):
    """/<section>/tongue-twisters of every other language."""

    def _page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    def test_the_data(self):
        for site in sites.SECTIONS:
            items = twisters.load(site.code)
            self.assertGreaterEqual(len(items), 10, site.code)
            slugs = {twisters.lesson_key(lesson) for lesson in content.load(site.code)['phonetics']}
            for key in ('slug', 'text'):
                self.assertEqual(len(items), len({item[key] for item in items}), (site.code, key))
            for item in items:
                where = (site.code, item['slug'])
                self.assertRegex(item['slug'], r'^[a-z0-9-]+$')
                self.assertIn(item['level'], twisters.LEVELS, where)
                self.assertIn(item['origin'], ('folk', 'site'), where)
                self.assertTrue(item['ipa'], where)
                self.assertTrue(any(part in item['text'].lower()
                                    for part in item['spelling'].replace('-', '').split(', ')), where)
                if 'lesson' in item:
                    self.assertIn(item['lesson'], slugs, where)
                else:   # only the Ukrainian phonetics has too few lessons
                    self.assertEqual('uk', site.code, where)
                for lang in LANGUAGES:
                    if lang == site.code:
                        self.assertNotIn(lang, item, where)
                    else:
                        self.assertEqual(lang == 'uk', bool(CYRILLIC.search(item[lang])), (where, lang))
                self.assertEqual(site.code == 'uk', bool(CYRILLIC.search(item['text'])), where)

    def test_the_page_in_every_interface_language(self):
        for site in sites.SECTIONS:
            items = twisters.load(site.code)
            for lang in LANGUAGES:
                body = self._page('/{}/tongue-twisters?lang={}'.format(site.slug, lang))
                for item in items:
                    self.assertIn(item['text'], body)
                    self.assertIn(item.get(lang, ''), body)
                if lang != 'uk' and site.code != 'uk':
                    self.assertEqual([], cyrillic_snippets(body.replace('Українська', '')), (site.slug, lang))
            self.assertEqual(len(items), body.count('class="btn-record '))
            self.assertEqual(3 * len(items), body.count(
                'data-lang="{}"'.format('en-US' if site.code == 'en' else site.code)))

    def test_links_both_ways(self):
        for site in sites.SECTIONS:
            page = self._page('/{}/tongue-twisters'.format(site.slug))
            numbers = {twisters.lesson_key(lesson): number
                       for number, lesson in enumerate(content.load(site.code)['phonetics'], 1)}
            for item in twisters.load(site.code):
                if 'lesson' in item:
                    url = '/{}/phonetics/{}'.format(site.slug, numbers[item['lesson']])
                    self.assertIn('href="{}"'.format(url), page)
                    self.assertIn('href="/{}/tongue-twisters#{}"'.format(site.slug, item['slug']), self._page(url))

    def test_the_switch(self):
        self.assertIn('href="/german/tongue-twisters"', self._page('/german/'))
        features.set_override('tongue_twisters', False)
        self.assertEqual(404, self.client.get('/german/tongue-twisters').status_code)
        for url in ('/german/', '/german/phonetics/1'):
            self.assertNotIn('/tongue-twisters', self._page(url), url)
