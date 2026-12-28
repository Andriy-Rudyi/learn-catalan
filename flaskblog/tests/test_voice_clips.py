"""The clips of what the 🔊 buttons say (scripts/voice_clips.py)."""

import os
import shutil
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'scripts')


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


if __name__ == '__main__':
    unittest.main()
