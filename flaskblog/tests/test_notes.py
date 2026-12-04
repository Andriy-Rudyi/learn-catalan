# flaskblog/tests/test_notes.py

from flaskblog import db
from flaskblog.models import UserNote
from flaskblog.tests.helpers import AppTestCase


class NotesTests(AppTestCase):
    """"My notes": everyone's own, Catalan apart from each section."""

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def test_needs_login(self):
        self.client.get('/logout')
        for url in ('/my-notes', '/my-notes/new', '/english/my-notes'):
            self.assertEqual(302, self.client.get(url).status_code, url)

    def test_write_edit_delete(self):
        response = self.client.post('/my-notes/new', data={'title': 'Verbs', 'body': 'ser / estar'})
        note = UserNote.query.one()
        self.assertTrue(response.headers['Location'].endswith('/my-notes/{}'.format(note.id)))
        self.assertIsNone(note.lang)
        self.assertIn('Verbs', self.client.get('/my-notes').get_data(as_text=True))
        self.client.post('/my-notes/{}'.format(note.id), data={'title': 'Verbs 2', 'body': 'tenir'})
        self.assertEqual('Verbs 2', db.session.get(UserNote, note.id).title)
        self.assertIn('tenir', self.client.get('/my-notes?q=ten').get_data(as_text=True))
        self.assertNotIn('Verbs 2', self.client.get('/my-notes?q=zzz').get_data(as_text=True))
        self.client.post('/my-notes/{}/delete'.format(note.id))
        self.assertEqual(0, UserNote.query.count())

    def test_title_required(self):
        self.client.post('/my-notes/new', data={'title': '  ', 'body': 'x'})
        self.assertEqual(0, UserNote.query.count())

    def test_sections_apart(self):
        self.client.post('/english/my-notes/new', data={'title': 'Phrasal verbs', 'body': 'give up'})
        note = UserNote.query.one()
        self.assertEqual('en', note.lang)
        english = self.client.get('/english/my-notes').get_data(as_text=True)
        self.assertIn('Phrasal verbs', english)
        self.assertIn('href="/english/my-notes/{}"'.format(note.id), english)
        self.assertNotIn('Phrasal verbs', self.client.get('/my-notes').get_data(as_text=True))
        self.assertNotIn('Phrasal verbs', self.client.get('/spanish/my-notes').get_data(as_text=True))
        # The note of a section is not reached through another one.
        self.assertEqual(404, self.client.get('/spanish/my-notes/{}'.format(note.id)).status_code)
        self.assertEqual(404, self.client.get('/my-notes/{}'.format(note.id)).status_code)
        # The menu leads to the section's notes.
        self.assertIn('href="/english/my-notes"', self.client.get('/english/').get_data(as_text=True))
        self.assertIn('href="/my-notes"', self.client.get('/grammar').get_data(as_text=True))

    def test_someone_elses_note(self):
        other = self.create_user(username='other')
        note = UserNote(user_id=other.id, title='Secret', body='mine')
        db.session.add(note)
        db.session.commit()
        self.assertEqual(403, self.client.get('/my-notes/{}'.format(note.id)).status_code)
        self.assertEqual(403, self.client.post('/my-notes/{}/delete'.format(note.id)).status_code)
        self.assertNotIn('Secret', self.client.get('/my-notes').get_data(as_text=True))

    def test_text_is_escaped(self):
        self.client.post('/my-notes/new', data={'title': '<b>x</b>', 'body': '<script>alert(1)</script>'})
        body = self.client.get('/my-notes').get_data(as_text=True)
        self.assertNotIn('<script>alert(1)', body)
        self.assertIn('&lt;b&gt;x&lt;/b&gt;', body)


def _photo_bytes():
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGB', (3000, 2000), 'white').save(out, 'JPEG')
    return out.getvalue()


class PhotoNotesTests(AppTestCase):
    """A note read from a photo by Gemini (the request is replaced here)."""

    ANSWER = {
        'title': 'Vocabulari',
        'text': 'gos - собака\nhouse - дім\nzzqx - щось',
        'words': [
            {'word': 'house', 'lang': 'en', 'translation': 'дім', 'translation_lang': 'uk'},
            {'word': 'zzqxw', 'lang': 'en', 'translation': 'щось', 'translation_lang': 'uk'},
            {'word': 'house', 'lang': 'en', 'translation': 'дім'},  # twice: kept once
            {'word': 'Hund', 'lang': 'xx'},
        ],
    }

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def _upload(self, url='/english/my-notes/photo', answer=None):
        from io import BytesIO
        from unittest import mock
        from flaskblog.notes import scan
        with mock.patch.object(scan, '_ask', return_value=answer or self.ANSWER) as asked:
            response = self.client.post(url, data={'photo': (BytesIO(_photo_bytes()), 'notes.jpg')},
                                        content_type='multipart/form-data')
        return response, asked

    def test_photo_makes_a_note(self):
        response, asked = self._upload()
        note = UserNote.query.one()
        self.assertTrue(response.headers['Location'].endswith('/english/my-notes/{}'.format(note.id)))
        self.assertEqual(('en', 'photo', 'Vocabulari'), (note.lang, note.source, note.title))
        self.assertIn('house - дім', note.body)
        self.assertEqual(['house', 'zzqxw', 'Hund'], [item['word'] for item in note.words()])
        # The photo was made smaller before it was sent.
        from PIL import Image
        import io
        sent = Image.open(io.BytesIO(asked.call_args[0][0]))
        self.assertLessEqual(max(sent.size), 1800)
        page = self.client.get('/english/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('Слова з фото', page)
        self.assertIn('у словнику сайту', page)  # house
        self.assertIn('нове слово', page)  # zzqxw

    def test_table_rows_and_endings(self):
        """A table of words: every translation is kept; "gaitero, -a" is one word."""
        answer = {'title': 'G', 'text': 'gaita | волинка | bagpipe | gaita', 'words': [
            {'word': 'gaitero, -a', 'lang': 'es', 'translations': [
                {'text': 'bagpiper', 'lang': 'en'}, {'text': 'волинщик', 'lang': 'uk'},
                {'text': 'gaiter', 'lang': 'ca'}]},
        ]}
        self._upload('/spanish/my-notes/photo', answer)
        note = UserNote.query.one()
        item = note.words()[0]
        self.assertEqual(('gaitero', '-a'), (item['word'], item['note']))
        self.assertEqual(('волинщик', 'uk'), (item['translation'], item['translation_lang']))  # Ukrainian first
        self.assertEqual(3, len(item['translations']))
        page = self.client.get('/spanish/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('bagpiper', page)
        self.assertIn('gaiter', page)
        # Saved as "gaitero", with its Ukrainian translation.
        from flaskblog.models import UserWord
        self.client.post('/spanish/my-notes/{}/words'.format(note.id), data={'word': ['0']})
        saved = UserWord.query.filter_by(user_id=self.user.id, lang='es').one()
        self.assertEqual(('волинщик',), (saved.translation,))
        self.assertNotIn(',', saved.term)

    def test_old_notes_with_endings(self):
        from flaskblog.notes import words
        self.assertIsNotNone(words.known('gaitero, -a', 'es'))

    def test_unknown_words_become_suggestions(self):
        from flaskblog.models import WordSuggestion
        self._upload()
        self._upload()
        rows = WordSuggestion.query.all()
        self.assertEqual([('en', 'zzqxw', 2)], [(row.lang, row.term, row.count) for row in rows])

    def test_save_words_to_my_dictionary(self):
        from flaskblog.models import UserWord
        self._upload()
        note = UserNote.query.one()
        self.client.post('/english/my-notes/{}/words'.format(note.id), data={'word': ['0', '1', '2']})
        saved = {(item.lang, item.term, item.part_of_speech) for item in
                 UserWord.query.filter_by(user_id=self.user.id)}
        self.assertEqual({('en', 'house', 'noun'), ('en', 'zzqxw', None)}, saved)
        # Twice adds nothing more.
        self.client.post('/english/my-notes/{}/words'.format(note.id), data={'word': ['0', '1']})
        self.assertEqual(2, UserWord.query.filter_by(user_id=self.user.id).count())
        self.assertIn('house', self.client.get('/english/my-dictionary').get_data(as_text=True))

    def test_not_an_image(self):
        from io import BytesIO
        response = self.client.post('/my-notes/photo', data={'photo': (BytesIO(b'not an image'), 'x.jpg')},
                                    content_type='multipart/form-data')
        self.assertIn('не схоже на фото', response.get_data(as_text=True))
        self.assertEqual(0, UserNote.query.count())

    def test_daily_limit(self):
        self.app.config['PHOTOS_PER_DAY'] = 1
        self._upload()
        response, asked = self._upload()
        self.assertFalse(asked.called)
        self.assertEqual(1, UserNote.query.count())

    def test_without_key(self):
        self.app.config['GEMINI_API_KEY'] = None
        self.assertIn('ще не налаштоване', self.client.get('/my-notes/photo').get_data(as_text=True))


class GeminiFallbackTests(AppTestCase):
    """A busy model (503) or a slow one: the next model is asked."""

    def _reply(self, text):
        import io
        import json
        body = {'candidates': [{'content': {'parts': [{'text': json.dumps(text)}]}}]}

        class Reply(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False
        return Reply(json.dumps(body).encode('utf-8'))

    def test_next_model_when_busy(self):
        import io
        import socket
        import urllib.error
        from unittest import mock
        from flaskblog.notes import scan
        busy = urllib.error.HTTPError('u', 503, 'busy', {}, io.BytesIO(b'{"error": "high demand"}'))
        gone = urllib.error.HTTPError('u', 404, 'gone', {}, io.BytesIO(b'{"error": "no longer available"}'))
        good = self._reply({'title': 't', 'text': 'hola', 'words': []})
        with mock.patch('urllib.request.urlopen',
                        side_effect=[busy, gone, socket.timeout('slow'), good]) as opened:
            found = scan._ask(b'jpeg')
        self.assertEqual('hola', found['text'])
        models = [call.args[0].full_url.split('/models/')[1].split(':')[0] for call in opened.call_args_list]
        self.assertEqual(['gemini-flash-latest', 'gemini-3.5-flash-lite', 'gemini-3.5-flash',
                          'gemini-flash-lite-latest'], models)

    def test_all_busy(self):
        import io
        import urllib.error
        from unittest import mock
        from flaskblog.notes import scan
        errors = [urllib.error.HTTPError('u', 503, 'busy', {}, io.BytesIO(b'{}')) for _ in range(5)]
        with mock.patch('urllib.request.urlopen', side_effect=errors):
            with self.assertRaises(scan.ScanError) as caught:
                scan._ask(b'jpeg')
        self.assertIn('перевантажений', str(caught.exception))

    def test_all_refused(self):
        import io
        import urllib.error
        from unittest import mock
        from flaskblog.notes import scan
        errors = [urllib.error.HTTPError('u', 400, 'bad', {}, io.BytesIO(b'{}')) for _ in range(5)]
        with mock.patch('urllib.request.urlopen', side_effect=errors):
            with self.assertRaises(scan.ScanError) as caught:
                scan._ask(b'jpeg')
        self.assertIn('Не вдалося', str(caught.exception))
