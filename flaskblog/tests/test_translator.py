# flaskblog/tests/test_translator.py

import gzip
import json
import os
import re
import shutil
import subprocess
import unittest

from flaskblog import db
from flaskblog.models import Translator, TranslationMemory, Word
from flaskblog.tests.helpers import AppTestCase
from flaskblog.translator import engine, hints, models
from flaskblog.translator.routes import TARGETS


class TranslatorTestCase(AppTestCase):

    def setUp(self):
        super().setUp()
        for term, pos, uk, en, fr, example in (
            ('casa', 'noun', 'дім, будинок', 'house, home', 'maison', ('Soc a casa.', 'Я вдома.')),
            ('gran', 'adjective', 'великий', 'big, large', 'grand', None),
            ('obrir', 'verb', 'відкривати', 'to open', 'ouvrir', None),
            ('porta', 'noun', 'двері', 'door', 'porte', None),
            ('germà', 'noun', 'брат', 'brother', 'frère', None),
            ('ciutat', 'noun', 'місто', 'city, town', 'ville', None),
            ('viure', 'verb', 'жити', 'to live', 'vivre', None),
            ('de debò', 'phrase', 'справді', 'really', 'vraiment', None),
        ):
            word = Word(term=term, part_of_speech=pos, level='A1')
            word.set_translation('uk', uk, example[1] if example else None)
            word.set_translation('en', en)
            word.set_translation('fr', fr)
            if example:
                word.example_ca = example[0]
            db.session.add(word)
        db.session.commit()
        engine.forget()

    def run_(self, text, source, target):
        return self.client.post('/translator/run', json={'text': text, 'source': source, 'target': target})


class EngineTests(TranslatorTestCase):

    def test_memory_sentence(self):
        sentence = engine.translate('Soc a casa.', 'ca', 'uk')['sentences'][0]
        self.assertEqual(('memory', 'Я вдома.'), (sentence['method'], sentence['target']))
        back = engine.translate('Я вдома.', 'uk', 'ca')['sentences'][0]
        self.assertEqual('Soc a casa.', back['target'])

    def test_word_by_word_with_forms_and_articles(self):
        sentence = engine.translate('La porta de la casa gran.', 'ca', 'en')['sentences'][0]
        self.assertEqual('words', sentence['method'])
        self.assertEqual('The door of the house big.', sentence['target'])
        self.assertEqual('Двері з дім великий.',
                         engine.translate('La porta de la casa gran.', 'ca', 'uk')['sentences'][0]['target'])

    def test_periphrastic_past_and_clitics(self):
        sentence = engine.translate("Va obrir la porta de debò.", 'ca', 'uk')['sentences'][0]
        self.assertEqual('Відкривати двері справді.', sentence['target'])
        verb = next(t for t in sentence['tokens'] if t.get('lemma') == 'obrir')
        self.assertEqual('passat perifràstic', verb['form'])

    def test_unknown_words_stay(self):
        sentence = engine.translate('La casa xyzzy.', 'ca', 'en')['sentences'][0]
        self.assertIn('xyzzy', sentence['target'])
        self.assertIsNone(next(t for t in sentence['tokens'] if t['text'] == 'xyzzy')['gloss'])

    def test_into_catalan(self):
        self.assertEqual('Meu germà a gran ciutat.',
                         engine.translate('Мій брат у великому місті.', 'uk', 'ca')['sentences'][0]['target'])
        self.assertEqual('Casa és gran.',
                         engine.translate('The house is big.', 'en', 'ca')['sentences'][0]['target'])

    def test_approved_correction_wins(self):
        engine.propose('ca', 'uk', 'La casa gran.', 'Великий будинок.', None, approved=True)
        db.session.commit()
        engine.forget()
        sentence = engine.translate('la casa gran', 'ca', 'uk')['sentences'][0]
        self.assertEqual(('memory', 'Великий будинок.'), (sentence['method'], sentence['target']))

    def _one(self, text, source, target):
        sentence = engine.translate(text, source, target, words=False)['sentences'][0]
        return sentence['target'], sentence['method'], sentence.get('origin')

    def test_set_phrases(self):
        self.assertEqual(('Смачного!', 'memory', 'phrases'), self._one('Bon profit!', 'ca', 'uk'))
        self.assertEqual('смачного', self._one('bon profit', 'ca', 'uk')[0])
        self.assertEqual('Bon profit!', self._one('Смачного!', 'uk', 'ca')[0])
        self.assertEqual('Bon appétit\u00a0!', self._one('Bon profit!', 'ca', 'fr')[0])
        self.assertEqual("I'm hungry", self._one('tinc gana', 'ca', 'en')[0])
        self.assertEqual('Я втомилася.', self._one('Estic cansada.', 'ca', 'uk')[0])

    def test_a_correction_wins_over_a_set_phrase(self):
        engine.propose('ca', 'uk', 'Bon profit!', 'Приємного апетиту!', None, approved=True)
        db.session.commit()
        engine.forget()
        self.assertEqual(('Приємного апетиту!', 'memory', 'people'), self._one('Bon profit!', 'ca', 'uk'))

    def test_a_word_looked_up_comes_from_the_dictionary(self):
        self.assertEqual(('дім, будинок', 'dictionary', None), self._one('casa', 'ca', 'uk'))
        self.assertEqual('obrir', self._one('to open', 'en', 'ca')[0])
        self.assertEqual('casa', self._one('будинок', 'uk', 'ca')[0])
        self.assertEqual(('', None, None), self._one('Casa!', 'ca', 'uk'))   # a sentence

    def test_without_words_the_rest_is_left_to_the_model(self):
        sentence = engine.translate('La casa gran.', 'ca', 'uk', words=False)['sentences'][0]
        self.assertEqual(('', None, None), (sentence['target'], sentence['method'], sentence['tokens']))

    def test_phrase_file(self):
        with open(engine.PHRASES, encoding='utf-8') as handle:
            rows = json.load(handle)
        seen = set()
        for row in rows:
            self.assertEqual({'ca', *TARGETS}, set(row))
            for wordings in row.values():
                self.assertTrue(wordings and all(text == text.strip() and text for text in wordings), row)
            for text in row['ca']:
                self.assertNotIn(engine.normalise(text), seen)
                seen.add(engine.normalise(text))


class ModelTests(TranslatorTestCase):

    def test_every_pair_has_its_files(self):
        self.assertEqual(['ca-en', 'en-uk'], models.route('ca', 'uk'))
        self.assertEqual(['en-ca'], models.route('en', 'ca'))
        for code in TARGETS + ('es',):
            for direction in models.route('ca', code) + models.route(code, 'ca'):
                self.assertEqual(2, len(models.FILES[direction]))
                for name, size, digest in models.FILES[direction]:
                    self.assertGreater(size, 100000)
                    self.assertRegex(digest, '^[0-9a-f]{64}$')

    def test_page_has_what_the_engine_needs(self):
        page = self.client.get('/translator').data.decode()
        config = json.loads(re.search(r'id="translator-config"[^>]*>(.*?)</script>', page, re.S).group(1))
        self.assertIn(['Смачного'], [row['uk'] for row in config['phrases']])   # known before the server answers
        config = config['model']
        self.assertEqual({'ca-uk', 'uk-ca', 'ca-en', 'en-ca', 'ca-fr', 'fr-ca'}, set(config['routes']))
        for key in ('worker', 'glue', 'wasm', 'hints'):
            with self.client.get(config[key]) as response:
                self.assertEqual(200, response.status_code, key)
        self.assertIn('translator-model.js', page)
        self.assertIn('translator-hints.js', page)

    def test_engine_is_whole(self):
        folder = os.path.join(self.app.static_folder, 'vendor', 'bergamot-0.4.9')
        with gzip.open(os.path.join(folder, 'bergamot-translator-worker.wasm.gz')) as handle:
            self.assertEqual(b'\0asm', handle.read(4))
        self.assertTrue(os.path.exists(os.path.join(folder, 'LICENSE')))

    def test_no_tail_call_into_the_engine(self):
        # Safari 27.2 passes NaN for 0 and 1 in such a call: empty translations.
        with open(os.path.join(self.app.static_folder, 'translator-worker.js'), encoding='utf-8') as handle:
            self.assertIn('try { return Module.asm[GEMM[name]].apply(null, arguments); } finally', handle.read())

    @unittest.skipUnless(shutil.which('node'), 'needs Node.js')
    def test_empty_translation_is_an_error(self):
        script = """
          globalThis.window = globalThis; globalThis.addEventListener = () => {};
          globalThis.localStorage = {getItem() {}, setItem() {}, removeItem() {}};
          Object.defineProperty(globalThis, 'navigator', {value: {}, configurable: true});
          let made = '';
          globalThis.Worker = class { postMessage(m) {
            const result = m.name === 'translate' ? (m.args.text === 'Ok.' ? 'Ok.' : made) : true;
            setTimeout(() => this.onmessage({data: {id: m.id, result}}));
          } };
          (0, eval)(require('fs').readFileSync(process.argv[1], 'utf8'));
          const model = LangWaveModel({routes: {'es-uk': ['es-en', 'en-uk']}, files: {}, onProgress() {}});
          (async () => {
            const out = [await model.translate('es-uk', 'la puerta').catch(e => e.message)];
            made = 'двері';
            out.push(await model.translate('es-uk', 'la puerta'));
            console.log(JSON.stringify(out));
          })();"""
        path = os.path.join(self.app.static_folder, 'translator-model.js')
        made = subprocess.run(['node', '-e', script, path], capture_output=True, text=True, check=True, timeout=60).stdout
        self.assertEqual(['empty translation', 'двері'], json.loads(made))


class HintsTests(unittest.TestCase):
    """What the browser tells the model (translator/hints.py, translator-hints.js)."""

    @classmethod
    def setUpClass(cls):
        cls.data = hints.build()

    def forms(self, meaning):
        return next(row for row in self.data['rare'] if row['en'][0] == meaning)['forms']

    def test_file_is_the_one_the_dictionary_makes(self):
        # Fails after a change of the dictionary or the conjugator: `flask translator hints`.
        with gzip.open(hints.OUTPUT) as handle:
            self.assertEqual(json.loads(json.dumps(self.data)), json.load(handle))

    def test_english_forms(self):
        self.assertEqual(['sleep', 'sleeps', 'slept', 'slept', 'sleeping'], hints.verb_forms('sleep'))
        self.assertEqual(['tie up', 'ties up', 'tied up', 'tied up', 'tying up'], hints.verb_forms('tie up'))
        self.assertEqual(('grey hairs', 'cherries', 'wolves'), tuple(map(hints.plural, ('grey hair', 'cherry', 'wolf'))))

    def test_words(self):
        rare = {form for row in self.data['rare'] for some in row['forms'].values() for form in some.split()}
        self.assertLessEqual({'clapar', 'clapava', 'canes'}, rare)
        # Common words, and forms that are words of their own, stay with the model.
        self.assertFalse({'casa', 'molta', 'molts', 'bastant', 'bomba', 'través'} & rare)
        tu, vos = self.data['tu'].split(), self.data['vos'].split()
        self.assertIn('parles', tu)
        self.assertNotIn('cases', tu)
        self.assertLessEqual({'parleu', 'digueu'}, set(vos))

    @unittest.skipUnless(shutil.which('node'), 'needs Node.js')
    def test_in_javascript(self):
        script = """
          const fs = require('fs'), zlib = require('zlib');
          (0, eval)(fs.readFileSync(process.argv[1] + '/translator-hints.js', 'utf8'));
          const h = LangWaveHints(JSON.parse(zlib.gunzipSync(fs.readFileSync(process.argv[1] + '/translator-hints.json.gz'))));
          const call = (text, english) => (h.address(text, 'ca', 'uk', english) || {}).before || null;
          const words = (text, english) => (h.words(text, {en: english}) || {}).text || null;
          console.log(JSON.stringify([
            call('Què vols?', 'What do you want?'), call('Què voleu?', 'What do you want?'),
            call('Vostè parla català?', 'Do you speak Catalan?'), call('El gat dorm.', 'The cat sleeps.'),
            call('Estic cansada.', 'I am tired.'), call('Les obres són cares.', 'The works are expensive.'),
            words('Vaig clapar deu hores.', 'I clapped for ten hours.'), words('Vaig clapar.', 'I slept.'),
            words('Molts dels manifestats.', 'Many of the protesters.'),
            h.strip({to: 'uk'}, 'Гей, друже, що ти хочеш?', 'Què vols?'), h.strip({to: 'uk'}, 'Що ти хочеш?', 'Què vols?'),
            h.again({before: 'Friends, ', to: 'uk'}, 'Чого ти хочеш?'), h.again({before: 'Friends, ', to: 'uk'}, 'Чого ви хочете?')
          ]));"""
        made = subprocess.run(['node', '-e', script, os.path.dirname(hints.OUTPUT)],
                              capture_output=True, text=True, check=True, timeout=60).stdout
        self.assertEqual(['Hey buddy, ', 'Friends, ', 'Friends, ', None, 'Girls, ', None,
                          'Vaig slept deu hores.', None, None, 'Що ти хочеш?', None,
                          {'before': 'You two, ', 'to': 'uk'}, None], json.loads(made))


class PageTests(TranslatorTestCase):

    def test_page_and_menu(self):
        self.assertIn('id="translator-form"', self.client.get('/translator').data.decode())
        self.assertIn('href="/translator"', self.client.get('/catalan/').data.decode())
        self.assertIn('/translator', self.client.get('/sitemap.xml').data.decode())

    def test_run(self):
        data = self.run_('La porta.', 'ca', 'fr').get_json()
        self.assertEqual('La porte.', data['sentences'][0]['target'])
        token = next(t for t in data['sentences'][0]['tokens'] if t.get('lemma') == 'porta')
        self.assertEqual('/dictionary/porta', token['url'])

    def test_bad_requests(self):
        self.assertEqual(400, self.run_('Hola', 'uk', 'en').status_code)   # no Catalan side
        self.assertEqual(400, self.run_('', 'ca', 'uk').status_code)
        self.assertEqual(413, self.run_('a' * (engine.MAX_TEXT + 1), 'ca', 'uk').status_code)

    def test_sentences_cut_by_the_page(self):
        # The real site has CSRF on; the translator posts without a token.
        self.app.config['WTF_CSRF_ENABLED'] = True
        body = {'text': 'El Sr. Puig ve.\ncasa', 'sentences': ['El Sr. Puig ve.', 'casa'],
                'source': 'ca', 'target': 'uk', 'words': False}
        found = self.client.post('/translator/run', json=body).get_json()['sentences']
        self.assertEqual([None, 'dictionary'], [s['method'] for s in found])
        self.assertEqual('/dictionary/casa', found[1]['url'])
        for wrong in ('casa', [1], ['x' * 50], [''] * (engine.MAX_SENTENCES + 1)):
            self.assertEqual(400, self.client.post('/translator/run', json=dict(body, sentences=wrong)).status_code)

    def test_suggestion_needs_login_and_review(self):
        form = {'source': 'ca', 'target': 'uk', 'source_text': 'La porta gran.', 'target_text': 'Великі двері.'}
        self.assertNotEqual(200, self.client.post('/translator/suggest', data=form).status_code)
        user = self.create_user('olena')
        self.login_as(user)
        self.assertEqual('pending', self.client.post('/translator/suggest', data=form).get_json()['status'])
        row = TranslationMemory.query.one()
        self.assertEqual(TranslationMemory.PENDING, row.status)
        self.assertEqual('words', self.run_('La porta gran.', 'ca', 'uk').get_json()['sentences'][0]['method'])
        self.assertEqual(403, self.client.get('/translator/review').status_code)

        reviewer = self.create_user('taras', email='taras@example.com')
        db.session.add(Translator(user_id=reviewer.id, lang='uk'))
        db.session.commit()
        self.client.get('/logout')
        self.login_as(reviewer)
        self.assertIn('La porta gran.', self.client.get('/translator/review').data.decode())
        self.client.post('/translator/review/%d' % row.id, data={'decision': 'accept'})
        self.assertEqual(TranslationMemory.APPROVED, TranslationMemory.query.one().status)
        sentence = self.run_('La porta gran.', 'ca', 'uk').get_json()['sentences'][0]
        self.assertEqual(('memory', 'Великі двері.'), (sentence['method'], sentence['target']))

    def test_translator_suggestion_is_approved_at_once(self):
        reviewer = self.create_user('taras', email='taras@example.com')
        db.session.add(Translator(user_id=reviewer.id, lang='en'))
        db.session.commit()
        self.login_as(reviewer)
        form = {'source': 'en', 'target': 'ca', 'source_text': 'The big door.', 'target_text': 'La porta gran.'}
        self.assertEqual('approved', self.client.post('/translator/suggest', data=form).get_json()['status'])

    def test_switched_off(self):
        self.app.config['TRANSLATOR'] = False
        self.assertEqual(404, self.client.get('/translator').status_code)
        self.assertNotIn('href="/translator"', self.client.get('/catalan/').data.decode())
