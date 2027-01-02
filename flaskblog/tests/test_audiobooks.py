# flaskblog/tests/test_audiobooks.py

import io
import json
import os
import tempfile
import unittest
from unittest import mock

from flaskblog import audiobooks
from flaskblog.tests.helpers import AppTestCase

BASE = 'https://example.org/audio/'
MANIFEST = {
    'base': BASE,
    'voices': {'ca': 'Piper voice "upc_ona"', 'en': 'Piper voice "kristin"', 'uk': 'Piper voice "tetiana"'},
    'works': {
        'ca': {'martin-eden': [{'file': 'ca-martin-eden-%02d.mp3' % n, 'seconds': 1500 + n, 'bytes': 1}
                               for n in range(1, 47)],
               'othello': [{'file': 'ca-othello-%02d.mp3' % n, 'seconds': 600, 'bytes': 1} for n in range(1, 16)]},
        'en': {'othello': [{'file': 'en-othello-%02d.mp3' % n, 'seconds': 600, 'bytes': 1} for n in range(1, 16)]},
        'uk': {'martin-eden': [{'file': 'uk-martin-eden-01.mp3', 'seconds': 1726, 'bytes': 1}]},
    },
}


class AudiobookTests(AppTestCase):

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(audiobooks, 'manifest', return_value=MANIFEST)
        patcher.start()
        self.addCleanup(patcher.stop)

    def config(self, body):
        start = body.index('id="audiobook-config">') + len('id="audiobook-config">')
        return json.loads(body[start:body.index('</script>', start)])

    def test_parts(self):
        parts = audiobooks.parts('ca', 'martin-eden')
        self.assertEqual(46, len(parts))
        self.assertEqual(BASE + 'ca-martin-eden-01.mp3', parts[0]['url'])
        self.assertEqual([], audiobooks.parts('de', 'martin-eden'))
        self.assertEqual('1:02:03', audiobooks.clock(3723))
        self.assertEqual('5:07', audiobooks.clock(307))

    def test_catalan_audiobook_page(self):
        body = self.client.get('/reading/martin-eden/listen').get_data(as_text=True)
        self.assertIn('id="ab-audio"', body)
        self.assertIn('static/audiobook.js', body)
        config = self.config(body)
        self.assertEqual(46, len(config['parts']))
        self.assertEqual(BASE + 'ca-martin-eden-02.mp3', config['parts'][1]['url'])
        self.assertTrue(config['parts'][0]['title'])
        self.assertEqual('audiobook:ca:martin-eden', config['store'])
        self.assertIn('/reading/martin-eden/1', body)  # read the part
        self.assertIn('upc_ona', body)  # the voice is credited
        # The player's settings do not hide the site's: same design and menu as the other pages.
        self.assertNotIn('data-design=""', body)
        self.assertIn('href="/reading"', body)
        self.assertTrue(config['strings']['error'])
        scenes = self.config(self.client.get('/reading/othello/listen').get_data(as_text=True))
        self.assertEqual(15, len(scenes['parts']))

    def test_links_from_the_reading(self):
        self.assertIn('/reading/martin-eden/listen', self.client.get('/reading/martin-eden').get_data(as_text=True))
        self.assertIn('/reading/martin-eden/listen?part=3', self.client.get('/reading/martin-eden/3').get_data(as_text=True))
        self.assertIn('/reading/othello/listen?part=1', self.client.get('/reading/othello/1/1').get_data(as_text=True))
        # The crumbs above the text and the section's logo have no dots between links.
        for url in ('/reading/martin-eden/3', '/reading/othello/1/1', '/english/reading/othello/2'):
            body = self.client.get(url).get_data(as_text=True)
            crumbs = body.split('reading-crumbs', 1)[1].split('</p>', 1)[0]
            self.assertNotIn(' · ', crumbs, url)  # Otel·lo keeps its own
            self.assertIn('nav-divider', crumbs, url)
            self.assertNotIn('LangWave ·', body, url)

    def test_sections(self):
        body = self.client.get('/ukrainian/reading/martin-eden/listen').get_data(as_text=True)
        self.assertEqual(1, len(self.config(body)['parts']))
        self.assertIn('LangWave', body)  # the section's menu
        self.assertIn('/ukrainian/reading/martin-eden/listen', self.client.get('/ukrainian/reading/martin-eden').get_data(as_text=True))
        self.assertIn('/english/reading/othello/listen?part=2', self.client.get('/english/reading/othello/2').get_data(as_text=True))

    def test_no_audio_no_page(self):
        self.assertEqual(404, self.client.get('/german/reading/martin-eden/listen').status_code)
        self.assertEqual(404, self.client.get('/reading/nothing/listen').status_code)
        self.assertNotIn('/listen', self.client.get('/german/reading/martin-eden').get_data(as_text=True))
        with mock.patch.object(audiobooks, 'manifest', return_value={}):
            self.assertEqual(404, self.client.get('/reading/martin-eden/listen').status_code)
            self.assertNotIn('/listen', self.client.get('/reading/martin-eden').get_data(as_text=True))


class AudiobookTextTests(AppTestCase):
    """The text shown while listening, and the sound passed on through the site."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(audiobooks, 'manifest', return_value=MANIFEST)
        patcher.start()
        self.addCleanup(patcher.stop)
        audiobooks.timing.cache_clear()
        self.addCleanup(audiobooks.timing.cache_clear)

    def test_sentences_and_what_is_spoken(self):
        from flaskblog import audiobook_text
        piece = '«Він розуміє», подумав він. «Він мені допоможе.» Та й годі! Кінець'
        spans = audiobook_text.sentences(piece)
        self.assertEqual(['«Він розуміє», подумав він.', '«Він мені допоможе.»', 'Та й годі!', 'Кінець'],
                         [piece[start:end] for start, end in spans])
        self.assertEqual('Він розуміє , подумав він.', audiobook_text.spoken('«Він розуміє», подумав він.'))

    def test_pieces_are_the_ones_read_aloud(self):
        from flaskblog import audiobook_text
        pieces = audiobook_text.pieces('uk', 'martin-eden', 1)
        self.assertEqual('Розділ 1.', pieces[0])
        self.assertTrue(pieces[1].startswith('Перший'))
        self.assertEqual(pieces, [found for slug, number, _title, found in audiobook_text.parts('uk')
                                  if slug == 'martin-eden' and number == 1][0])
        scene = audiobook_text.pieces('ca', 'othello', 1)
        self.assertTrue(scene[0].startswith('Acte 1, escena 1'))
        self.assertIsNone(audiobook_text.pieces('uk', 'martin-eden', 99))

    def test_a_recording_of_another_text_is_made_again(self):
        from flaskblog import audiobook_text
        pieces = ['Розділ 1.', 'Він прийшов. «Хто там?»', '…']
        info = {'text': audiobook_text.fingerprint(pieces)}
        self.assertTrue(audiobook_text.recorded_as_now(info, 'uk-x-01.mp3', pieces))
        self.assertFalse(audiobook_text.recorded_as_now(info, 'uk-x-01.mp3', pieces[:1] + ['Він пришов. «Хто там?»', '…']))
        # Made before the fingerprints: by the places of its sentences.
        with tempfile.TemporaryDirectory() as root, mock.patch.object(audiobook_text, 'ROOT', root):
            self.assertTrue(audiobook_text.recorded_as_now({}, 'uk-x-01.mp3', pieces))  # nothing to judge by
            os.mkdir(os.path.join(root, 'audiobook_timings'))
            with open(os.path.join(root, 'audiobook_timings', 'uk-x-01.json'), 'w') as handle:
                json.dump({'sentences': [[0, 0, 9, 0, 1], [1, 0, 12, 1, 2], [1, 13, 23, 2, 3]]}, handle)
            self.assertTrue(audiobook_text.recorded_as_now({}, 'uk-x-01.mp3', pieces))
            for changed in (pieces[:1] + ['Він пішов. «Хто там?»', '…'], pieces[:1], pieces + ['Кінець.']):
                self.assertFalse(audiobook_text.recorded_as_now({}, 'uk-x-01.mp3', changed))

    def test_text_of_a_part(self):
        timings = [[0, 0, 9, 0.0, 1.25], [1, 0, 115, 1.95, 9.87]]
        with mock.patch.object(audiobooks, 'timing', return_value=timings):
            data = self.client.get('/ukrainian/reading/martin-eden/listen/1.json').get_json()
            self.assertEqual('Розділ 1.', data['pieces'][0])
            self.assertEqual(timings, data['sentences'])
            catalan = self.client.get('/reading/martin-eden/listen/2.json').get_json()
            self.assertTrue(catalan['pieces'][0].startswith('Capítol'))
        with mock.patch.object(audiobooks, 'TIMINGS', '/nonexistent'):  # not made yet: the text alone
            self.assertEqual([], self.client.get('/reading/othello/listen/1.json').get_json()['sentences'])
        self.assertEqual(404, self.client.get('/ukrainian/reading/martin-eden/listen/46.json').status_code)
        self.assertEqual(404, self.client.get('/german/reading/martin-eden/listen/1.json').status_code)

    def test_page_links_text_and_relay(self):
        body = self.client.get('/reading/martin-eden/listen').get_data(as_text=True)
        self.assertIn('id="ab-text"', body)
        start = body.index('id="audiobook-config">') + len('id="audiobook-config">')
        config = json.loads(body[start:body.index('</script>', start)])
        self.assertEqual('/reading/martin-eden/listen/1.json', config['parts'][0]['text'])
        self.assertEqual('/audio/ca-martin-eden-01.mp3', config['parts'][0]['proxy'])

    def test_relay_passes_a_piece(self):
        class Reply(io.BytesIO):
            status = 206

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with mock.patch.object(audiobooks.urllib.request, 'urlopen', return_value=Reply(b'x' * 10)) as opened:
            response = self.client.get('/audio/ca-martin-eden-01.mp3', headers={'Range': 'bytes=0-'})
        self.assertEqual(206, response.status_code)
        self.assertEqual('audio/mpeg', response.mimetype)
        self.assertEqual('bytes 0-9/1', response.headers['Content-Range'])
        self.assertEqual(BASE + 'ca-martin-eden-01.mp3', opened.call_args[0][0].full_url)
        self.assertEqual('bytes=0-0', opened.call_args[0][0].get_header('Range'))
        self.assertEqual(404, self.client.get('/audio/elsewhere.mp3', headers={'Range': 'bytes=0-'}).status_code)
        self.assertEqual(302, self.client.get('/audio/ca-martin-eden-01.mp3').status_code)  # no range: the host


class LibrivoxMatchTests(AppTestCase):
    """scripts/librivox_audiobooks.py: what was heard, matched to the text."""

    def setUp(self):
        super().setUp()
        import importlib.util
        import os
        import sys
        scripts = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(sys.path.remove, scripts)
        spec = importlib.util.spec_from_file_location('librivox_audiobooks', os.path.join(scripts, 'librivox_audiobooks.py'))
        self.librivox = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.librivox)

    def test_words_get_their_own_start(self):
        pieces = ['Chapter 1.', 'The one opened the door. "He understands," he thought.']
        heard = [('This', 0.0, 0.2), ('is', 0.2, 0.3), ('a', 0.3, 0.4), ('LibriVox', 0.4, 0.9), ('recording.', 0.9, 1.4),
                 ('Chapter', 2.0, 2.4), ('one.', 2.4, 2.8),
                 ('The', 3.0, 3.1), ('one', 3.1, 3.3), ('opened', 3.3, 3.7), ('a', 3.7, 3.8), ('door.', 3.8, 4.2),
                 ('He', 4.6, 4.7), ('understands,', 4.7, 5.3), ('he', 5.3, 5.4), ('thought.', 5.4, 5.9)]
        sentences = self.librivox.match(pieces, heard)
        self.assertEqual([0, 1, 1], [item[0] for item in sentences])
        first, second, third = sentences
        self.assertEqual(2.0, first[3])  # the spoken notice before it is skipped
        self.assertEqual([3.0, 3.1, 3.3, 3.7, 3.8], second[5])  # "the" heard as "a": in its place
        self.assertEqual('"He understands," he thought.', pieces[1][third[1]:third[2]])
        self.assertEqual([4.6, 4.7, 5.3, 5.4], third[5])
        self.assertEqual(5.9, third[4])

    def test_works_read_by_people(self):
        self.assertTrue(self.librivox.handled('en', 'martin-eden'))
        self.assertTrue(self.librivox.handled('en', 'othello'))
        self.assertFalse(self.librivox.handled('ca', 'martin-eden'))
        config = self.librivox.config()
        self.assertEqual(46, len(config['en']['martin-eden']['chapters']))

    def test_credit_on_the_page(self):
        manifest = dict(MANIFEST, credits={'en': {'othello': 'Dramatic reading by LibriVox volunteers'}})
        with mock.patch.object(audiobooks, 'manifest', return_value=manifest):
            body = self.client.get('/english/reading/othello/listen').get_data(as_text=True)
        self.assertIn('Dramatic reading by LibriVox volunteers', body)
        self.assertIn('https://librivox.org', body)


class VoicesTests(AppTestCase):
    """Several voices of a work (scripts/azure_audiobooks.py) and the choice in the player."""

    def setUp(self):
        super().setUp()
        manifest = dict(MANIFEST, editions={'uk': {'martin-eden': {'azure': {
            'label': 'Azure · Polina', 'credit': 'Microsoft Azure neural voice "uk-UA-PolinaNeural"',
            'parts': [{'file': 'uk-martin-eden-azure-01.mp3', 'seconds': 1800, 'bytes': 1, 'number': 1}]}}}})
        patcher = mock.patch.object(audiobooks, 'manifest', return_value=manifest)
        patcher.start()
        self.addCleanup(patcher.stop)
        audiobooks.timing.cache_clear()
        self.addCleanup(audiobooks.timing.cache_clear)

    def config(self, body):
        start = body.index('id="audiobook-config">') + len('id="audiobook-config">')
        return json.loads(body[start:body.index('</script>', start)])

    def test_editions(self):
        found = audiobooks.editions('uk', 'martin-eden')
        self.assertEqual(['azure', 'default'], [item['id'] for item in found])  # Azure first, for now
        self.assertEqual(BASE + 'uk-martin-eden-azure-01.mp3', found[0]['parts'][1]['url'])
        self.assertEqual(['default'], [item['id'] for item in audiobooks.editions('ca', 'othello')])

    def test_a_voice_is_offered_only_for_a_whole_book(self):
        two = [{'file': 'uk-martin-eden-%02d.mp3' % n, 'seconds': 1700, 'bytes': 1} for n in (1, 2)]
        manifest = dict(audiobooks.manifest())
        manifest['works'] = dict(manifest['works'], uk={'martin-eden': two})
        with mock.patch.object(audiobooks, 'manifest', return_value=manifest):  # Azure has read one of two
            self.assertEqual(['default'], [item['id'] for item in audiobooks.editions('uk', 'martin-eden')])
            self.assertEqual('default', audiobooks.preferred_voice('uk', 'martin-eden'))
            body = self.client.get('/ukrainian/reading/martin-eden/listen').get_data(as_text=True)
        self.assertNotIn('id="ab-voice"', body)
        self.assertEqual('default', self.config(body)['preferred'])

    def test_picker_on_the_page(self):
        body = self.client.get('/ukrainian/reading/martin-eden/listen').get_data(as_text=True)
        self.assertIn('id="ab-voice"', body)
        self.assertIn('Azure · Polina', body)
        voices = self.config(body)['voices']
        self.assertEqual('azure', voices[0]['id'])
        self.assertEqual('/audio/uk-martin-eden-azure-01.mp3', voices[0]['parts'][0]['proxy'])
        self.assertLess(body.index('value="azure"'), body.index('value="default"'))
        # One voice only: no picker.
        self.assertNotIn('id="ab-voice"', self.client.get('/reading/othello/listen').get_data(as_text=True))

    def test_text_in_the_chosen_voice(self):
        seen = []
        with mock.patch.object(audiobooks, 'timing', side_effect=lambda name: seen.append(name) or []):
            self.client.get('/ukrainian/reading/martin-eden/listen/1.json?voice=azure')
            self.client.get('/ukrainian/reading/martin-eden/listen/1.json')
            self.client.get('/ukrainian/reading/martin-eden/listen/1.json?voice=nothing')
        self.assertEqual(['uk-martin-eden-azure-01.mp3', 'uk-martin-eden-01.mp3', 'uk-martin-eden-01.mp3'], seen)

    def test_default_voice_is_azure_until_listens_decide(self):
        self.assertEqual('azure', audiobooks.preferred_voice('uk', 'martin-eden'))
        self.assertEqual('default', audiobooks.preferred_voice('ca', 'othello'))  # no other voice
        body = self.client.get('/ukrainian/reading/martin-eden/listen').get_data(as_text=True)
        self.assertEqual('azure', self.config(body)['preferred'])

    def test_listens_are_counted_and_pick_the_default(self):
        from flaskblog.models import VoiceListen
        url = '/audio/listened'
        sent = {'lang': 'uk', 'slug': 'martin-eden', 'voice': 'default', 'part': 1}
        self.assertEqual(200, self.client.post(url, json=sent).status_code)
        self.client.post(url, json=sent)  # the same part again in this session: not counted twice
        self.assertEqual(1, VoiceListen.query.filter_by(lang='uk', voice='default').one().count)
        self.assertEqual(400, self.client.post(url, json=dict(sent, voice='nothing')).status_code)
        self.assertEqual(400, self.client.post(url, json=dict(sent, part='1')).status_code)
        # Enough listens in a language: its most listened voice becomes the default.
        row = VoiceListen.query.filter_by(lang='uk', voice='default').one()
        row.count = audiobooks.MIN_LISTENS
        from flaskblog import db
        db.session.commit()
        self.assertEqual('default', audiobooks.favourite_voice('uk'))
        # For now Azure stays first whatever is listened to (ALWAYS_FIRST)...
        self.assertEqual('azure', audiobooks.preferred_voice('uk', 'martin-eden'))
        # ...and without it the listens decide.
        with mock.patch.object(audiobooks, 'ALWAYS_FIRST', None):
            self.assertEqual('default', audiobooks.preferred_voice('uk', 'martin-eden'))
        self.assertIsNone(audiobooks.favourite_voice('ca'))

    def test_relay_knows_the_other_voices(self):
        self.assertIsNotNone(audiobooks._published('uk-martin-eden-azure-01.mp3'))


class ManifestTests(unittest.TestCase):
    """scripts/make_audiobooks.py --manifest: own audio and other voices apart."""

    def test_editions_apart(self):
        import importlib.util
        import os
        import sys
        import tempfile
        scripts = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(sys.path.remove, scripts)
        spec = importlib.util.spec_from_file_location('make_audiobooks', os.path.join(scripts, 'make_audiobooks.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as out:
            parts = {'uk-martin-eden-01.mp3.json': {'lang': 'uk', 'slug': 'martin-eden', 'number': 1, 'seconds': 10, 'bytes': 5},
                     'uk-martin-eden-azure-01.mp3.json': {'lang': 'uk', 'slug': 'martin-eden', 'number': 1, 'seconds': 12,
                                                          'bytes': 6, 'voice': 'azure', 'label': 'Azure · Polina',
                                                          'credit': 'Azure'}}
            for name, info in parts.items():
                with open(os.path.join(out, name), 'w') as handle:
                    json.dump(info, handle)
            target = os.path.join(out, 'manifest.json')
            with mock.patch.object(module, 'MANIFEST', target), mock.patch.object(module, 'TIMINGS', os.path.join(out, 't')):
                module.write_manifest(out, 'https://x/', {'uk-martin-eden-01.mp3'})
                with open(target) as handle:
                    self.assertEqual({}, json.load(handle)['editions'])
                module.write_manifest(out, 'https://x/')
            with open(target) as handle:
                data = json.load(handle)
        self.assertEqual(['uk-martin-eden-01.mp3'], [p['file'] for p in data['works']['uk']['martin-eden']])
        self.assertEqual({}, data['credits'])
        azure = data['editions']['uk']['martin-eden']['azure']
        self.assertEqual('Azure-Polina', azure['label'])  # the name from scripts/azure_voices.json
        self.assertEqual([{'file': 'uk-martin-eden-azure-01.mp3', 'seconds': 12, 'bytes': 6, 'number': 1}], azure['parts'])


FAKE_GH = r"""#!/usr/bin/env bash
# The gh api calls of the two scripts, with a folder for each release.
cd "$RELEASES"
case "$*" in
  *rate_limit*) if [ -e busy ]; then rm busy; echo "3 0"; echo waited >> log; else echo "900 0"; fi ;;
  *--paginate*)
    for file in audiobooks/* audiobooks-uk/*; do
      if [ -f "$file" ]; then echo "${file%%/*} ${file##*/} file://$PWD/$file"; fi
    done ;;
  *"releases/tags/"*) echo "release 7"; for file in audiobooks-uk/*; do echo "${file##*/} ${file##*/}"; done ;;
  *DELETE*) rm "audiobooks-uk/${4##*/}"; echo "delete ${4##*/}" >> log ;;
  *uploads.github.com*)
    if [ -e refuse ]; then rm refuse; echo refused >> log; exit 1; fi
    cp "$8" audiobooks-uk; echo "${4##*name=}" >> log ;;
  "release upload"*) if [ -e other ]; then cp "$6" audiobooks-uk; echo "other ${6##*/}" >> log; else exit 1; fi ;;
  *) exit 1 ;;
esac
"""


class ReleaseScriptTests(unittest.TestCase):
    """scripts/audiobook_publish.sh and audiobook_files.sh, with a gh of our own."""

    def setUp(self):
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        for name in ('bin', 'audiobooks', 'audiobooks-uk', 'audiobooks-empty', 'made'):
            os.mkdir(os.path.join(self.home, name))
        self.put('bin/gh', FAKE_GH)
        os.chmod(os.path.join(self.home, 'bin', 'gh'), 0o755)

    def put(self, name, text=''):
        with open(os.path.join(self.home, name), 'w') as handle:
            handle.write(text)

    def read(self, name):
        with open(os.path.join(self.home, name)) as handle:
            return handle.read()

    def run_script(self, name, *args):
        import subprocess
        script = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts', name)
        return subprocess.run(['bash', script] + list(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(
            os.environ, PATH=os.path.join(self.home, 'bin') + os.pathsep + os.environ['PATH'],
            RELEASES=self.home, GITHUB_REPOSITORY='a/b', RETRY_SECONDS='0', RETRIES='0')).returncode

    def publish(self):
        for end in ('.mp3', '.mp3.json', '.timing.json'):
            self.put('made/uk-othello-01' + end, 'new')
        self.assertEqual(0, self.run_script('audiobook_publish.sh', 'audiobooks-uk',
                                            os.path.join(self.home, 'made', 'uk-othello-01.mp3')))
        return self.read('log').split('\n')[:-1]

    def test_the_description_is_published_last(self):
        self.assertEqual(['uk-othello-01.mp3', 'uk-othello-01.timing.json', 'uk-othello-01.mp3.json'], self.publish())

    def test_it_waits_and_tries_again(self):
        self.put('busy')
        self.put('refuse')
        self.assertEqual(['waited', 'refused', 'uk-othello-01.mp3', 'uk-othello-01.timing.json',
                          'uk-othello-01.mp3.json'], self.publish())

    def test_the_other_way_to_upload(self):
        self.put('refuse')
        self.put('other')
        self.assertEqual(['refused', 'other uk-othello-01.mp3', 'uk-othello-01.timing.json',
                          'uk-othello-01.mp3.json'], self.publish())

    def test_a_part_read_again_takes_the_place_of_the_old_one(self):
        self.put('audiobooks-uk/uk-othello-01.mp3.json', 'old')
        self.put('audiobooks-uk/uk-othello-01.mp3', 'old')
        self.assertEqual(['delete uk-othello-01.mp3.json', 'delete uk-othello-01.mp3'], self.publish()[:2])
        self.assertEqual('new', self.read('audiobooks-uk/uk-othello-01.mp3'))

    def test_from_every_release_the_newer_wins(self):
        self.put('audiobooks/uk-othello-01.mp3.json', 'old')
        self.put('audiobooks/en-othello-01.mp3.json', 'english')
        self.put('audiobooks/en-othello-01.mp3', 'sound')
        self.put('audiobooks-uk/uk-othello-01.mp3.json', 'new')
        out = os.path.join(self.home, 'out')
        self.assertEqual(0, self.run_script('audiobook_files.sh', out, '*.mp3.json', '*.timing.json'))
        self.assertEqual(['en-othello-01.mp3.json', 'uk-othello-01.mp3.json'], sorted(os.listdir(out)))
        self.assertEqual('new', self.read('out/uk-othello-01.mp3.json'))

    def test_a_failed_download_is_an_error(self):
        out = os.path.join(self.home, 'out')
        self.assertEqual(0, self.run_script('audiobook_files.sh', out, '*.mp3'))  # nothing yet
        self.put('bin/gh', '#!/usr/bin/env bash\necho "1 uk-othello-01.mp3 file:///nowhere/uk-othello-01.mp3"\n')
        self.assertNotEqual(0, self.run_script('audiobook_files.sh', out, '*.mp3'))


class R2Tests(unittest.TestCase):
    """scripts/audiobook_r2.py: never over the free 10 GB."""

    def setUp(self):
        import sys
        scripts = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(sys.path.remove, scripts)
        import audiobook_r2
        self.module = audiobook_r2

    def test_order_and_limit(self):
        files = {'uk-othello-azure-01.mp3': 1, 'uk-martin-eden-01.mp3': 5, 'uk-martin-eden-02.mp3': 5,
                 'uk-othello-01.mp3': 4, 'en-othello-01.mp3': 3, 'ca-othello-01.mp3': 2}
        there = {'en-othello-01.mp3': 2, 'ca-othello-01.mp3': 2}
        copied = ['en-othello-01.mp3', 'uk-othello-01.mp3', 'uk-martin-eden-01.mp3', 'uk-martin-eden-02.mp3',
                  'uk-othello-azure-01.mp3']
        self.assertEqual((copied, []), self.module.plan(files, there, 100, 116))
        self.assertEqual((copied[:3], copied[3:]), self.module.plan(files, there, 100, 111))
        self.assertEqual(([], copied), self.module.plan(files, there, 120, 111))

    def test_copy(self):
        sent = {}

        class Bucket:
            def get_paginator(self, _name):
                return self

            def paginate(self, Bucket):
                return [{'Contents': [{'Key': 'clips/ca/1.mp3', 'Size': 7}, {'Key': 'audio/ca-othello-01.mp3', 'Size': 2}]},
                        {}]

            def put_object(self, Key, Body, ContentType, **_rest):
                sent[Key] = (Body.read(), ContentType)

        with tempfile.TemporaryDirectory() as folder, mock.patch('builtins.print') as say:
            for name, sound in (('ca-othello-01.mp3', b'ab'), ('uk-othello-01.mp3', b'abc'), ('uk-othello-02.mp3', b'abc')):
                with open(os.path.join(folder, name), 'wb') as handle:
                    handle.write(sound)
            self.assertEqual(['ca-othello-01.mp3', 'uk-othello-01.mp3'], self.module.copy(Bucket(), 'b', folder, 13))
        self.assertEqual({'audio/uk-othello-01.mp3': (b'abc', 'audio/mpeg')}, sent)
        self.assertIn('::warning::No room in R2 for 1 parts', say.call_args[0][0])


class MakeAudiobooksTests(unittest.TestCase):
    """scripts/make_audiobooks.py: each part is published as soon as it is read."""

    def run_main(self, *args):
        import importlib
        import sys
        import tempfile
        import types
        scripts = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(sys.path.remove, scripts)
        module = importlib.import_module('make_audiobooks')
        done = []
        parts = [('martin-eden', 1, 'M', ['a']), ('othello', 1, 'O', ['b']), ('othello', 2, 'O', ['c'])]
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.dict(sys.modules, piper=types.SimpleNamespace(PiperVoice=mock.Mock())), \
                mock.patch.object(module, 'parts', return_value=parts), \
                mock.patch.object(module, 'synthesize', side_effect=lambda voice, pieces, path: (
                    done.append('read ' + os.path.basename(path)), (1, 1, []))[1]), \
                mock.patch.object(module.subprocess, 'run', side_effect=lambda command, check: done.append(
                    ' '.join(command[:-1] + [os.path.basename(command[-1])]))), \
                mock.patch('builtins.print'), \
                mock.patch.object(sys, 'argv', ['x', '--voices', 'v', '--out', out, '--langs', 'uk'] + list(args)):
            module.main()
        return done

    def test_published_one_by_one(self):
        self.assertEqual(['read uk-othello-01.mp3', 'send uk uk-othello-01.mp3',
                          'read uk-othello-02.mp3', 'send uk uk-othello-02.mp3'],
                         self.run_main('--skip', 'martin-eden', '--publish', 'send uk'))

    def test_one_work(self):
        self.assertEqual(['read uk-martin-eden-01.mp3'], self.run_main('--only', 'martin-eden'))

    def test_out_of_time(self):
        self.assertEqual([], self.run_main('--minutes', '0.0000000001'))


class AzureScriptTests(unittest.TestCase):

    def test_chunks_and_ssml(self):
        import importlib.util
        import os
        import sys
        scripts = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')
        sys.path.insert(0, scripts)
        self.addCleanup(sys.path.remove, scripts)
        spec = importlib.util.spec_from_file_location('azure_audiobooks', os.path.join(scripts, 'azure_audiobooks.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        pieces = ['a' * 2000, 'b' * 900, 'c' * 500, '«Він & вона»']
        self.assertEqual([[0, 1], [2, 3]], module.chunks(pieces))
        document = module.ssml('uk-UA-PolinaNeural', pieces, [3])
        self.assertIn('xml:lang="uk-UA"', document)
        self.assertIn('<voice name="uk-UA-PolinaNeural">Він &amp; вона</voice>', document)
        self.assertEqual('uk-martin-eden-azure-01.mp3', module.file_name('uk', 'martin-eden', 1))
        settings = module.config()
        self.assertEqual(set(settings['order']), set(settings['voices']))
        self.assertEqual('uk-martin-eden-azure2-01.mp3', module.file_name('uk', 'martin-eden', 1, 'azure2'))
        for part in module.VOICES.values():  # each voice reads every language
            self.assertEqual(set(settings['order']), set(settings[part]))
        # A work to its end before the next one: a voice is offered for whole works.
        order = [(lang, slug, number) for lang, slug, number, _title, _pieces in module.queue(settings)]
        # The shortest work of a language first.
        self.assertEqual(('uk', 'first-stories', 1), order[0])
        ukrainian = [item[1] for item in order if item[0] == 'uk']
        self.assertLess(ukrainian.index('rikki-tikki-tavi'), ukrainian.index('martin-eden'))
        start = [item[0] for item in order].index('ca')
        self.assertEqual({'uk', 'es', 'fr', 'de'}, {item[0] for item in order[:start]})
        turns = [item[:2] for item, before in zip(order, [None] + order) if not before or item[:2] != before[:2]]
        self.assertEqual(len(turns), len(set(turns)))
        # The short story collections before the novels.
        self.assertEqual(('ca', 'primeres-histories', 1), order[start])
        catalan = [item[1] for item in order if item[0] == 'ca']
        self.assertLess(catalan.index('primeres-histories'), catalan.index('martin-eden'))
        # Winnie-the-Pooh is recorded before its text is shown ("record_now").
        self.assertTrue({'winnie-the-pooh', 'winnie-l-ourson', 'pu-der-baer'} <= {item[1] for item in order})

    def test_works_not_yet_shown_are_not_recorded(self):
        from flaskblog import audiobook_text
        from flaskblog.langsites import reading
        work = dict(reading.work('en', 'first-stories'), available_from='2999-01-01')
        with mock.patch.object(reading, 'works', return_value=[work]):
            self.assertEqual([], audiobook_text._sources('en'))
            work['record_now'] = True
            self.assertEqual(['first-stories'], [slug for slug, _folder, _title in audiobook_text._sources('en')])
