# flaskblog/tests/test_reading.py

import io
import json
import os
import re
import unittest

from flaskblog.reader import works
from flaskblog.tests.helpers import AppTestCase

# Othello has five acts: 3, 3, 4, 3 and 2 scenes.
OTHELLO_SCENES = [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3),
                  (3, 4), (4, 1), (4, 2), (4, 3), (5, 1), (5, 2)]
SPEAKERS = {'OTEL·LO', 'DESDÈMONA', 'IAGO', 'CASSIO', 'RODERIGO', 'BRABANCI', 'EMÍLIA',
            'BIANCA', 'LODOVICO', 'GRACIÀ', 'MONTANO', 'DUX', 'BUFÓ', 'SENADOR PRIMER',
            'SENADOR SEGON', 'SENADORS', 'OFICIAL', 'MISSATGER', 'MARINER', 'CAVALLER PRIMER',
            'CAVALLER SEGON', 'CAVALLER TERCER', 'CAVALLERS', 'HERALD', 'MÚSIC', 'TOTS'}


class OthelloDataTests(unittest.TestCase):

    def setUp(self):
        self.work = works.load('othello')

    def test_every_scene_is_there(self):
        self.assertEqual(OTHELLO_SCENES, [(s.act, s.scene) for s in self.work['scenes']])
        self.assertGreater(self.work['words'], 20000)

    def test_blocks(self):
        for scene in self.work['scenes']:
            self.assertTrue(scene.setting, (scene.act, scene.scene))
            self.assertGreaterEqual(len(scene.blocks), 3, (scene.act, scene.scene))  # 2.2: the herald
            for block in scene.blocks:
                if 'stage' in block:
                    self.assertTrue(block['stage'].strip())
                    continue
                self.assertTrue(block['lines'], block)
                self.assertTrue(all(line.strip() for line in block['lines']), block)
                speakers = set(block['speaker'].replace(' i ', ', ').split(', '))
                self.assertLessEqual(speakers, SPEAKERS, block['speaker'])

    def test_no_english_left(self):
        text = ' '.join(line for scene in self.work['scenes'] for block in scene.blocks
                        for line in block.get('lines', [block.get('stage', '')]))
        for english in (' the ', ' thou ', ' my lord', 'Exeunt', 'Enter '):
            self.assertNotIn(english, text)

    def test_unknown_work(self):
        self.assertIsNone(works.load('../secret'))
        self.assertIsNone(works.load('no-such-work'))


class MartinEdenDataTests(unittest.TestCase):

    def setUp(self):
        self.work = works.load('martin-eden')

    def test_every_chapter_is_there(self):
        self.assertEqual('novel', self.work['kind'])
        self.assertEqual(list(range(1, 47)), [c.number for c in self.work['chapters']])
        self.assertEqual([], self.work['scenes'])
        self.assertGreater(self.work['words'], 120000)

    def test_paragraphs_match_the_original(self):
        folder = os.path.join(works.WORKS_DIR, 'martin-eden', 'original', 'en')
        for chapter in self.work['chapters']:
            with io.open(os.path.join(folder, 'c%02d.json' % chapter.number), encoding='utf-8') as handle:
                original = json.load(handle)
            self.assertEqual(chapter.number, original['chapter'])
            self.assertEqual(len(original['paragraphs']), len(chapter.paragraphs), chapter.number)
            for english, catalan in zip(original['paragraphs'], chapter.paragraphs):
                self.assertTrue(english.strip() and catalan.strip(), chapter.number)

    def test_catalan_text(self):
        for chapter in self.work['chapters']:
            for paragraph in chapter.paragraphs:
                self.assertNotIn('"', paragraph, chapter.number)
                self.assertEqual(paragraph.count('«'), paragraph.count('»'), paragraph[:60])
                self.assertLess(len(re.findall(r'\b(the|and|was|with)\b', paragraph)), 2, paragraph[:80])


class ReadingPagesTests(AppTestCase):

    def test_library_work_and_scene(self):
        self.assertIn('Otel·lo', self.client.get('/reading').data.decode())
        body = self.client.get('/reading/othello').data.decode()
        self.assertIn('Acte cinquè', body)
        self.assertIn('href="/reading/othello/5/2"', body)
        body = self.client.get('/reading/othello/1/1').data.decode()
        self.assertIn('class="play-speaker">RODERIGO', body)
        self.assertIn('"mode": "read"', body)
        self.assertIn('href="/reading/othello/1/2"', body)          # next scene
        last = self.client.get('/reading/othello/5/2').data.decode()
        self.assertIn('href="/reading/othello/5/1"', last)
        self.assertNotIn('rel="next"', last)

    def test_novel(self):
        self.assertIn('Martin Eden', self.client.get('/reading').data.decode())
        body = self.client.get('/reading/martin-eden').data.decode()
        self.assertIn('href="/reading/martin-eden/46"', body)
        self.assertIn('Capítol XLVI', body)
        body = self.client.get('/reading/martin-eden/1').data.decode()
        self.assertIn('Capítol I<', body)
        self.assertIn('class="reader-text prose"', body)
        self.assertIn('href="/reading/martin-eden/2"', body)
        self.assertNotIn('rel="prev"', body)
        self.assertEqual(404, self.client.get('/reading/martin-eden/47').status_code)
        self.assertEqual(404, self.client.get('/reading/othello/1').status_code)
        self.assertIn('/reading/martin-eden/12', self.client.get('/sitemap.xml').data.decode())

    def test_missing(self):
        self.assertEqual(404, self.client.get('/reading/othello/6/1').status_code)
        self.assertEqual(404, self.client.get('/reading/hamlet').status_code)

    def test_menu_and_sitemap(self):
        self.assertIn('href="/reading"', self.client.get('/catalan/').data.decode())
        sitemap = self.client.get('/sitemap.xml').data.decode()
        self.assertIn('/reading/othello/3/3', sitemap)

    def test_switched_off(self):
        self.app.config['READING'] = False
        self.assertEqual(404, self.client.get('/reading').status_code)
        self.assertEqual(404, self.client.get('/reading/othello/1/1').status_code)
        self.assertNotIn('href="/reading"', self.client.get('/catalan/').data.decode())
        self.app.config['READING'] = True
        # Reading stands without the /text page (the main site has only reading).
        self.app.config['READER'] = False
        self.assertEqual(200, self.client.get('/reading').status_code)
        self.assertEqual(200, self.client.get('/reading/othello/1/1').status_code)
        home = self.client.get('/catalan/').data.decode()
        self.assertIn('href="/reading"', home)
        self.assertNotIn('href="/text"', home)


if __name__ == '__main__':
    unittest.main()
