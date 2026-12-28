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

    def test_ukrainian_stress_marks_are_not_sent(self):
        self.assertEqual('вода', self.clips.aloud('uk', 'вода\u0301'))
        self.assertEqual('café', self.clips.aloud('fr', 'cafe\u0301'))


if __name__ == '__main__':
    unittest.main()
