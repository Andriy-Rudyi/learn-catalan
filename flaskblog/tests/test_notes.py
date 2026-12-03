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
