# flaskblog/tests/test_section_trainer.py
"""The pronunciation trainer of the English section (/english/phonetics/trainer,
langsites/data/en/trainer.json) and the keyboard both trainers share."""

import json
import re
import unittest

from flaskblog.langsites import content, trainer as section_trainer
from flaskblog.phonetics import trainer as catalan_trainer
from flaskblog.tests.helpers import AppTestCase
from flaskblog.tests.test_i18n import cyrillic_snippets
from flaskblog.tests.test_langsites import _hidden


def _keys_cover(keys, answer):
    """The characters of *answer* that no key of the on-screen keyboard types."""
    typed = set(''.join(''.join(row) for row in keys)) | {' '}
    return sorted(set(answer) - typed)


class EnglishTrainerDataTests(unittest.TestCase):
    """Every task of en/trainer.json can be answered on the page."""

    def setUp(self):
        self.data = section_trainer.data('en')
        self.setup = self.data['setup']
        same = self.setup['same']
        nuclei = re.compile(self.setup['nuclei'])

        def syllables(ipa):
            for written, counted in same:
                ipa = ipa.replace(written, counted)
            return nuclei.findall(ipa)
        self.syllables = syllables

    def test_a_unit_for_every_lesson(self):
        # The lessons with a slug; the newer ones have exercises on their own page.
        lessons = [item for item in content._read('en')['phonetics'] if item.get('slug')]
        self.assertEqual([item['slug'] for item in lessons], list(self.data['units']))
        for unit in section_trainer.units('en', 'uk'):
            self.assertGreaterEqual(len(unit['tasks']), section_trainer.QUESTIONS_PER_ROUND, unit['slug'])

    def test_tasks(self):
        for slug, tasks in self.data['units'].items():
            for task in tasks:
                kind = task['type']
                if kind == 'transcribe':
                    self.assertEqual([], _keys_cover(self.setup['keys'], task['answer']), task)
                    for lang in ('uk', 'ca', 'es', 'fr'):
                        self.assertTrue(task.get(lang), (task, lang))
                    self.assertEqual([], cyrillic_snippets(' '.join(task[lang] for lang in ('ca', 'es', 'fr'))), task)
                    if len(self.syllables(task['answer'])) > 1:
                        self.assertIn('ˈ', task['answer'], task)
                elif kind == 'sound':
                    self.assertIn(task['answer'], task['options'], task)
                    self.assertIn(task['mark'], task['word'], task)
                    self.assertTrue(task.get('ipa'), task)
                elif kind == 'stress':
                    self.assertEqual(task['word'], ''.join(task['syllables']), task)
                    # The syllables are the vowels of the transcription, the
                    # stressed one comes after ˈ.
                    self.assertEqual(len(task['syllables']), len(self.syllables(task['ipa'])), task)
                    before = task['ipa'].split('ˈ')[0]
                    self.assertEqual(task['answer'], len(self.syllables(before)), task)
                else:
                    self.assertEqual('listen', kind, task)
                    self.assertGreaterEqual(len(task['options']), 2, task)

    def test_general_american_notation(self):
        """[e] and [o] as American dictionaries write them, no length marks,
        r and not ɹ, [t] for the flap in what is typed."""
        for tasks in self.data['units'].values():
            for task in tasks:
                if task['type'] == 'transcribe':
                    self.assertNotRegex(task['answer'], 'eɪ|oʊ|ː|ɹ|ɾ|ɒ', task)

    def test_the_catalan_keyboard_types_every_answer(self):
        setup = catalan_trainer.setup()
        for unit in catalan_trainer.units('uk'):
            for task in unit['tasks']:
                if task['type'] == 'transcribe':
                    self.assertEqual([], _keys_cover(setup['keys'], task['answer']), task)


class EnglishTrainerPageTests(AppTestCase):

    def config(self, body):
        return json.loads(body.split('id="trainer-config">')[1].split('</script>')[0])

    def meaning(self, config, slug, word):
        unit = [unit for unit in config['units'] if unit['slug'] == slug][0]
        return [task for task in unit['tasks'] if task.get('word') == word][0]['meaning']

    def test_page(self):
        response = self.client.get('/english/phonetics/trainer')
        self.assertEqual(200, response.status_code)
        body = response.data.decode()
        self.assertIn('phonetics-trainer.js', body)
        self.assertIn('data-unit="r-vowels"', body)
        config = self.config(body)
        self.assertEqual('en-US', config['voice'])
        self.assertIn('ɝ', config['keys'][0])
        self.assertIn('a', config['keys'][0])          # plain letters too
        self.assertIn('ˌ', config['keys'][2])
        self.assertEqual('кіт', self.meaning(config, 'vowels', 'cat'))
        slugs = [item.get('slug') for item in content._read('en')['phonetics']]
        self.assertIn('/english/phonetics/{}'.format(slugs.index('r-vowels') + 1), config['lessonUrls']['r-vowels'])

    def test_in_every_language(self):
        for lang in ('en', 'es', 'fr', 'ca'):
            body = self.client.get('/english/phonetics/trainer?lang=' + lang).data.decode()
            self.assertEqual([], cyrillic_snippets(body), lang)
        catalan = self.client.get('/english/phonetics/trainer?lang=ca').data.decode()
        self.assertIn('Entrenador de pronunciació', catalan)
        self.assertIn('Vocals tenses i relaxades', catalan)
        self.assertEqual('gat', self.meaning(self.config(catalan), 'vowels', 'cat'))

    def test_links(self):
        self.assertIn('href="/english/phonetics/trainer"', self.client.get('/english/phonetics').data.decode())
        self.assertIn('href="/english/phonetics/trainer#alphabet"', self.client.get('/english/phonetics/1').data.decode())
        # Sections without tasks have no trainer.
        self.assertEqual(404, self.client.get('/german/phonetics/trainer').status_code)
        self.assertNotIn('/phonetics/trainer', self.client.get('/german/phonetics').data.decode())
        self.assertNotIn('/phonetics/trainer', self.client.get('/english/grammar').data.decode())

    def test_switched_off(self):
        self.app.config['PHONETICS_TRAINER'] = False
        self.assertEqual(404, self.client.get('/english/phonetics/trainer').status_code)
        self.assertNotIn('/phonetics/trainer', self.client.get('/english/phonetics').data.decode())
        self.assertNotIn('/phonetics/trainer', self.client.get('/english/phonetics/1').data.decode())

    def test_hidden_section(self):
        with _hidden('english'):
            self.assertEqual(404, self.client.get('/english/phonetics/trainer').status_code)

    def test_catalan_trainer_keeps_its_settings(self):
        body = self.client.get('/phonetics/trainer').data.decode()
        config = self.config(body)
        self.assertEqual('ca', config['voice'])
        self.assertIn('ʎ', config['keys'][1])
        self.assertIn('e', config['keys'][0])
        self.assertEqual('learn-catalan:phonetics-trainer:v1', config['store'])


class EnglishPhoneticsLessonTests(AppTestCase):
    """The English phonetics lessons of the trainer (those with a slug):
    Ukrainian, Catalan and Spanish explanations, in General American with the
    Merriam-Webster symbols. The other lessons are in Ukrainian for now."""

    def translated(self):
        """{slug: number on the site}"""
        found = {item['slug']: number for number, item in enumerate(content._read('en')['phonetics'], 1)
                 if item.get('slug')}
        self.assertEqual(12, len(found))
        return found

    def test_catalan_and_spanish_blocks(self):
        for item in content._read('en')['phonetics']:
            if not item.get('slug'):
                continue
            for lang in ('ca', 'es'):
                block = item.get(lang, {})
                self.assertTrue(block.get('title'), (item['title'], lang))
                self.assertEqual([pair[0] for pair in item.get('examples', ())],
                                 [pair[0] for pair in block.get('examples', ())], (item['title'], lang))
                self.assertNotRegex(json.dumps(block, ensure_ascii=False), '[–—]', (item['title'], lang))
                if 'rows' in block.get('table', {}):
                    self.assertEqual(len(item['table']['rows']), len(block['table']['rows']), (item['title'], lang))

    def test_pages(self):
        numbers = self.translated()
        for number in numbers.values():
            url = '/english/phonetics/{}'.format(number)
            catalan = self.client.get(url + '?lang=ca').data.decode()
            # The links to the lessons beside it may lead to one not translated yet.
            self.assertEqual([], cyrillic_snippets(re.sub(r'(?s)<nav class="d-flex justify-content-between.*?</nav>', '', catalan)), url)
            self.assertNotIn('encara no està disponible', catalan, url)
            self.assertIn('lang="ca"', catalan, url)
            self.assertIn('lang="uk"', self.client.get(url + '?lang=uk').data.decode(), url)
        vowels = self.client.get('/english/phonetics/{}?lang=ca'.format(numbers['vowels'])).data.decode()
        self.assertIn('\\ȯ\\', vowels)
        self.assertIn('Com es pronuncia', vowels)
        self.assertIn('la vocal neutra de casa', vowels)
        spanish = self.client.get('/english/phonetics/{}?lang=es'.format(numbers['a-sounds'])).data.decode()
        self.assertIn('Los sonidos de la «a»', spanish)
        self.assertNotIn('todavía no está disponible', spanish)
        self.assertEqual([], cyrillic_snippets(re.sub(r'(?s)<nav class="d-flex justify-content-between.*?</nav>', '', spanish)))
        # French visitors read Spanish, with the note.
        french = self.client.get('/english/phonetics/{}?lang=fr'.format(numbers['a-sounds'])).data.decode()
        self.assertIn('Los sonidos de la «a»', french)
        self.assertIn('pas encore disponible dans votre langue', french)
        ukrainian = self.client.get('/english/phonetics/{}?lang=uk'.format(numbers['vowels'])).data.decode()
        self.assertIn('Як вимовляти', ukrainian)
        self.assertIn('data-lang="en-US"', self.client.get('/english/phonetics/2').data.decode())
