"""Tongue twisters (/tongue-twisters): the data, the page in every interface
language, the links with the pronunciation lessons, and the switch."""

import gzip
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import unittest

from flaskblog import features, sites
from flaskblog.i18n import LANGUAGES
from flaskblog.langsites import content
from flaskblog.phonetics import service, speech, twisters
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
        self.assertIn('href="/tongue-twisters"', self._page('/catalan/'))
        self.assertIn('/tongue-twisters?', self._page('/sitemap.xml'))
        features.set_override('tongue_twisters', False)
        self.assertEqual(404, self.client.get('/tongue-twisters').status_code)
        for url in ('/catalan/', '/phonetics', '/phonetics/r-rr', '/sitemap.xml'):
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


class SpeechCheckTests(AppTestCase):
    """"What did the program hear" under a recording (phonetics/speech.py)."""

    def _config(self, url):
        body = self.client.get(url).get_data(as_text=True)
        found = re.search(r'id="speech-config">(.*?)</script>', body, re.S)
        self.assertEqual(bool(found), '/speech-check.js' in body, url)
        if found:   # record-compare.js calls it
            self.assertLess(body.index('/speech-check.js'), body.index('/record-compare.js'), url)
        return json.loads(found.group(1)) if found else None

    def test_every_section_has_its_model(self):
        for site in sites.SECTIONS:
            for page in ('tongue-twisters', 'phonetics/2'):
                for lang in LANGUAGES:
                    url = '/{}/{}?lang={}'.format(site.slug, page, lang)
                    config = self._config(url)
                    self.assertEqual(site.code, config['lang'], url)
                    self.assertIn(site.code, config['files'][0]['name'].split('.')[0].split('-'), url)
                    self.assertEqual(2, len(config['files']), url)
                    self.assertIn('{percent}', config['strings']['loading'], url)
                    self.assertNotIn('{size}', config['strings']['note'], url)
                    self.assertEqual(lang == 'uk', bool(CYRILLIC.search(' '.join(config['strings'].values()))), url)
            self.assertIsNone(self._config('/{}/grammar/1'.format(site.slug)))
        for key in ('worker', 'wasm'):
            with self.client.get(config[key]) as response:
                self.assertEqual(200, response.status_code, key)

    def test_catalan_has_the_sites_own_model(self):
        for lang in LANGUAGES:
            config = self._config('/tongue-twisters?lang=' + lang)
            self.assertEqual('ca', config['lang'], lang)
            self.assertIn('каталанськ' if lang == 'uk' else 'atal', config['strings']['note'], lang)
            self.assertEqual(lang == 'uk', bool(CYRILLIC.search(' '.join(config['strings'].values()))), lang)
        model, pauses = config['files']
        self.assertNotIn('url', pauses)
        with self.client.get(model['url']) as response:
            self.assertEqual(200, response.status_code)
            # Sent as it is: unpacked on the way, the download would pass 100 %.
            self.assertIsNone(response.headers.get('Content-Encoding'))
            packed = response.get_data()
        self.assertEqual(model['size'], len(packed))
        self.assertEqual(model['sha256'], hashlib.sha256(gzip.decompress(packed)).hexdigest())
        self.assertIn('data-lang="ca"', self.client.get('/tongue-twisters').get_data(as_text=True))

    def test_other_models_are_tinyasrs(self):
        page = self._config('/english/tongue-twisters')
        self.assertEqual([], [f for f in page['files'] if 'url' in f])

    def test_the_switch(self):
        features.set_override('speech_check', False)
        for url in ('/english/tongue-twisters', '/english/phonetics/2'):
            self.assertIsNone(self._config(url), url)
            self.assertIn('/record-compare.js', self.client.get(url).get_data(as_text=True), url)

    def test_the_files_are_pinned(self):
        for name, size, digest in set(speech.MODELS.values()) | {speech.PAUSES}:
            self.assertRegex(digest, r'^[0-9a-f]{64}$', name)
            self.assertGreater(size, 10 ** 6, name)
        self.assertRegex(speech.MIRRORS[0], r'/[0-9a-f]{40}/')

    def test_the_engine_is_whole(self):
        folder = os.path.join(self.app.static_folder, 'vendor', 'tinyasr-10')
        with gzip.open(os.path.join(folder, 'tinyasr.wasm.gz')) as handle:
            self.assertEqual(b'\0asm', handle.read(4))
        self.assertTrue(os.path.exists(os.path.join(folder, 'LICENSE')))

    @unittest.skipUnless(shutil.which('node'), 'needs Node.js')
    def test_the_words_heard(self):
        cases = (   # the sample, what was heard, the words marked
            ('She sells seashells.', 'She sells seashells.', []),
            ('Can you draw a jaw?', 'Can you draw a jar?', ['jaw?']),
            ('Nine minus four is five.', '9 minus 4 is 5.', []),
            ('Prices are sky-high this year.', 'Prices are skyhigh this year.', []),
            ('Don’t stop', "Don't stop.", []),
            ('хлопець сіно косить', 'Хлопець сінокосить.', []),
            ('та\u0301то вдома', 'Тато вдома...', []),
            ('Weiße Wäsche', 'weisse Wasche', ['Wäsche']),
            ('one two three', 'one three', ['two']),
            ('one two', 'one more two', []),
            ('Mi marido es de Lviv.', 'Mi marido es Delvit.', ['de', 'Lviv.']),
            ('ship', 'Sheep.', ['ship']),
        )
        script = """
          globalThis.window = globalThis;
          globalThis.document = {getElementById() { return null; }};
          (0, eval)(require('fs').readFileSync(process.argv[1], 'utf8'));
          console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([sample, heard]) =>
            speechCheck.compare(sample, heard.split(' ')).filter(word => !word.ok).map(word => word.text))));
        """
        made = subprocess.run(['node', '-e', script, os.path.join(self.app.static_folder, 'speech-check.js'),
                               json.dumps(cases)], capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual('', made.stderr)
        for (sample, heard, marked), found in zip(cases, json.loads(made.stdout)):
            self.assertEqual(marked, found, (sample, heard))


    @unittest.skipUnless(shutil.which('node'), 'needs Node.js')
    def test_the_recorder_on_an_iphone(self):
        """Waits for a microphone still "muted"; the sound goes back to normal
        after the last recording only, not when the next one has begun."""
        script = """
          globalThis.window = globalThis;
          const types = [], tracks = [];
          Object.defineProperty(globalThis, 'navigator', {value: {
            audioSession: {set type(value) { types.push(value); }},
            mediaDevices: {getUserMedia: async () => {
              const track = {muted: true, stop() {}, addEventListener(name, heard) { this.heard = heard; }};
              tracks.push(track);
              return {getTracks: () => [track], getAudioTracks: () => [track]};
            }}}});
          globalThis.MediaRecorder = class {
            start() { types.push('start'); }
            stop() { setTimeout(() => { this.ondataavailable({data: new Blob(['x'])}); this.onstop(); }, 20); }
          };
          (0, eval)(require('fs').readFileSync(process.argv[1], 'utf8'));
          const pause = ms => new Promise(done => setTimeout(done, ms));
          (async () => {
            const first = voiceRecorder.start(() => types.push('done'));
            await pause(10);
            types.push('heard');
            tracks[0].heard();
            const recorder = await first;
            recorder.stop();
            const second = voiceRecorder.start(() => types.push('done'));   // before the first is put away
            await pause(40);
            tracks[1].heard();
            (await second).stop();
            await pause(40);
            console.log(types.join(' '));
            process.exit(0);
          })();
        """
        made = subprocess.run(['node', '-e', script, os.path.join(self.app.static_folder, 'recorder.js')],
                              capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual('', made.stderr)
        self.assertEqual('play-and-record heard start play-and-record done start auto done', made.stdout.strip())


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
