"""The clips of what the 🔊 buttons say (scripts/voice_clips.py)."""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from flaskblog import audiobooks
from flaskblog.tests.helpers import AppTestCase

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, 'scripts')
STATIC = os.path.join(ROOT, 'flaskblog', 'static')


def read(*path):
    with io.open(os.path.join(*path), encoding='utf-8') as handle:
        return handle.read()


class VoiceClipsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import voice_clips
        cls.clips = voice_clips

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(SCRIPTS)

    def test_what_a_lesson_says(self):
        lesson = {'examples': [['Hola.', 'Привіт.']], 'more': [{'examples': [['Adéu.', 'Бувай.']]}],
                  'table': {'lang_columns': [1], 'rows': [['хліб', 'pa']]},
                  'listen': [{'lines': [['Anna', 'Bon dia!'], ['', 'Bona nit!']]}],
                  'exercises': [{'items': [{'q': 'Jo ___', 'a': 'soc'}]}]}
        self.assertEqual({'Hola.', 'Adéu.', 'pa', 'Bon dia!', 'Bona nit!'},
                         set(self.clips._spoken_in(lesson, True)))
        self.assertNotIn('pa', set(self.clips._spoken_in(lesson, False)))  # no button there

    def test_every_text_once_and_the_common_words_first(self):
        queue = self.clips.queue()
        self.assertEqual(len(queue), len(set(queue)))
        self.assertEqual('ca', queue[0][0])
        self.assertIn(('ca', 'casa'), queue)
        self.assertGreater(len(self.clips.queue(everything=True)), len(queue))
        common = self.clips.headwords('fr', True)
        self.assertIn('de', common[:10])
        self.assertFalse([text for _lang, text in queue if len(text) > self.clips.LONGEST])

    def test_a_pack_is_not_made_again(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        name = self.clips.name_of('ca', 'casa')
        self.assertNotEqual(name, self.clips.name_of('es', 'casa'))
        self.clips.write_pack(folder, 'ca', 3, [(name, 'casa', b'ID3')], 'ca-ES-JoanaNeural', None)
        self.assertEqual(({name}, {'ca': 3}), self.clips.known(folder))

    def test_many_texts_in_a_request_are_cut_apart(self):
        texts = ['casa', 'el pa & el vi', 'Hola, què tal?']
        ssml, places = self.clips.document('ca-ES-JoanaNeural', 'ca', texts)
        self.assertIn('<s>el pa &amp; el vi</s>', ssml)
        said = []
        for (start, _end), text, begin in zip(places, texts, (0.2, 1.5, 4.0)):
            words = text.replace(' &', '').replace(',', '').replace('?', '').split()
            said += [(start + 3 * n, word, begin + n * 0.3, begin + n * 0.3 + 0.25) for n, word in enumerate(words)]
        cuts = self.clips.cuts(places, texts, said)
        self.assertEqual([(0.1, 0.85), (1.4, 3.05), (3.9, 5.25)], [tuple(round(t, 2) for t in cut) for cut in cuts])
        # A text with a word not heard is not kept.
        self.assertIsNone(self.clips.cuts(places, texts, said[:-1])[-1])
        self.assertEqual([100, 100, 5], [len(group) for group in self.clips.together(['a'] * 205)])

    def test_the_answers_in_their_sentences(self):
        filled = self.clips.filled
        self.assertEqual('Si no fueras tan lento, ayer habríamos llegado a tiempo.', filled(
            'Si no fueras tan lento, ayer ___ a tiempo. (llegaríamos / habríamos llegado)', 'habríamos llegado'))
        self.assertEqual('Have you ever touched a snake?', filled('___ you ever ___ a snake? (touch)', 'Have, touched'))
        self.assertEqual("J'y tiens beaucoup.", filled("J'___ tiens beaucoup.", 'y'))
        self.assertEqual('Era de noche.', filled('Es de noche. → ___ de noche.', 'Era'))
        for question, answer in (('M’adono ___ que és tard.', 'без прийменника'), ('Vull ___ pa.', 'el / un'),
                                 ('casa (o)', '[u]: [ˈkazə]'), ('___ ella.', 'I'), ('Ell ___ i ___ aquí.', 'és')):
            self.assertIsNone(filled(question, answer), question)

    def test_the_second_voice_has_clips_of_its_own(self):
        queue = self.clips.queue(everything=True)
        self.assertIn(('ca2', 'casa'), queue)
        self.assertNotEqual(self.clips.name_of('ca', 'casa'), self.clips.name_of('ca2', 'casa'))

    def test_ukrainian_stress_marks_are_not_sent(self):
        self.assertEqual('вода', self.clips.aloud('uk', 'вода\u0301'))
        self.assertEqual('café', self.clips.aloud('fr', 'cafe\u0301'))

    @unittest.skipUnless(shutil.which('node'), 'needs node')
    def test_the_page_names_a_clip_as_the_script_does(self):
        script = read(STATIC, 'speak.js')
        sha1 = script[script.index('  function sha1('):script.index('  function showHint(')]
        # Around 55 and 64 bytes the padding takes another block.
        texts = ['casa', 'соба\u0301ка', 'L’àvia', ''] + ['a' * size for size in (54, 55, 56, 63, 64, 65, 200)]
        found = subprocess.run(['node', '-e', sha1 + 'console.log(JSON.stringify(' + json.dumps(texts) +
                                '.map(function (text) { return clipOf("ca2", text); })))'],
                               capture_output=True, check=True, timeout=30)
        self.assertEqual(['ca2/{}.mp3'.format(self.clips.name_of('ca2', text)) for text in texts],
                         json.loads(found.stdout.decode('utf-8')))

    def test_the_trainers_know_which_words_have_no_clip(self):
        listed = re.search(r'NOT_RECORDED = \[(.*?)\]', read(STATIC, 'phonetics-trainer.js')).group(1)
        listed = {word.strip(" '") for word in listed.split(',')}
        said = {'ca': {text for lang, text in self.clips.queue() if lang == 'ca'},
                'en': set(self.clips.lessons('en')) | set(self.clips.headwords('en', True)) |
                set(self.clips.headwords('en', False))}
        for lang, path in (('ca', ('phonetics',)), ('en', ('langsites', 'data', 'en'))):
            folder = ('data',) if lang == 'ca' else ()
            trainer = read(ROOT, 'flaskblog', *path, *folder, 'trainer.json')
            options = {word for found in re.findall(r'"type": "listen".*?"options": (\[.*?\])', trainer, re.S)
                       for word in json.loads(found)}
            self.assertTrue(options, lang)
            self.assertLessEqual(options - said[lang], listed, lang)

    def test_only_new_clips_go_to_the_bucket(self):
        import voice_clips_upload

        class Bucket:
            files = {'clips/ca/old.mp3': b'old'}

            def get_paginator(self, _name):
                return self

            def paginate(self, Bucket, Prefix):
                yield {'Contents': [{'Key': key} for key in self.files if key.startswith(Prefix)]}

            def put_object(self, Key, Body, ContentType, **_other):
                assert ContentType == 'audio/mpeg'
                self.files[Key] = Body

        with tempfile.TemporaryDirectory() as folder:
            for lang in ('ca', 'ca2'):
                with tarfile.open(os.path.join(folder, 'clips-{}-001.tar'.format(lang)), 'w') as tar:
                    for name in ('old', 'new-' + lang):
                        item = tarfile.TarInfo(name + '.mp3')
                        item.size = 3
                        tar.addfile(item, io.BytesIO(b'mp3'))
            self.assertEqual((1, 1), voice_clips_upload.upload(Bucket(), 'b', folder, 'ca'))
            self.assertEqual((0, 2), voice_clips_upload.upload(Bucket(), 'b', folder, 'ca'))
        self.assertEqual({'clips/ca/old.mp3': b'old', 'clips/ca/new-ca.mp3': b'mp3'}, Bucket.files)


class ListenButtonTests(AppTestCase):
    def test_where_the_clips_are(self):
        for base, clips in (('https://sound.example/audio/', 'https://sound.example/clips/'),
                            ('https://andriy-rudyi.github.io/learn-catalan/audio/', ''), ('', '')):
            with mock.patch.object(audiobooks, 'manifest', return_value={'base': base}):
                self.assertEqual(clips, audiobooks.clips_base())
                self.assertIn('window.CLIPS = "{}";'.format(clips), self.client.get('/faq').get_data(as_text=True))

    def test_the_words_of_a_section_can_be_heard(self):
        for url in ('/ukrainian/dictionary/собака', '/ukrainian/dictionary?q=собака'):
            body = self.client.get(url).get_data(as_text=True)
            self.assertIn('data-say="соба\u0301ка" data-lang="uk"', body, url)

    def test_the_translator_buttons_speak(self):
        body = self.client.get('/translator').get_data(as_text=True)
        for name in ('translator-say', 'translator-say-result'):
            tag = re.search(r'<button[^>]*id="{}"[^>]*>'.format(name), body).group(0)
            self.assertIn('btn-speak', tag)     # what speak.js listens to
            self.assertIn('data-typed', tag)    # a visitor's own text: the device reads it


if __name__ == '__main__':
    unittest.main()
