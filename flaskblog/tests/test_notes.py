# flaskblog/tests/test_notes.py

import json

from flaskblog import db
from flaskblog.ai_keys import providers
from flaskblog.models import UserAIKey, UserNote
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

    def test_title_or_text_required(self):
        self.client.post('/my-notes/new', data={'title': '  ', 'body': ' '})
        self.assertEqual(0, UserNote.query.count())
        self.client.post('/my-notes/new', data={'title': '  ', 'body_html': '<table><tr><td>gos</td><td>пес</td></tr>'
                                                                            '</table><p>x</p>'})
        self.assertEqual('gos, пес', UserNote.query.one().title)  # called by its first line
        self.client.post('/my-notes/new', data={'title': '', 'body': 'a' * 300})
        self.assertEqual(80, max(len(note.title) for note in UserNote.query))

    def script(self, url, **data):
        """The editor's own way of saving (static/notes-editor.js)."""
        return self.client.post(url, data=data, headers={'X-Requested-With': 'fetch'})

    def test_saved_without_leaving_the_page(self):
        answer = self.script('/my-notes/new', title='T', body_html='<p>a</p>', auto='1')
        note = UserNote.query.one()
        self.assertEqual('/my-notes/{}'.format(note.id), answer.json['url'])
        self.assertEqual('/my-notes/{}/delete'.format(note.id), answer.json['delete_url'])
        again = self.script(answer.json['url'], title='T', body_html='<p>b</p>', auto='1',
                            version=answer.json['version']).json
        self.assertNotEqual(answer.json['version'], again['version'])
        self.assertEqual('<p>b</p>', db.session.get(UserNote, note.id).body_html)
        # Nothing changed: the note does not come to the top of the list.
        same = self.script(answer.json['url'], title='T', body_html='<p>b</p>', version=again['version']).json
        self.assertEqual(again['version'], same['version'])
        self.assertIn('name="version" value="{}"'.format(same['version']),
                      self.client.get(answer.json['url']).get_data(as_text=True))
        bad = self.script('/my-notes/new', title='', body_html='')
        self.assertEqual((400, False), (bad.status_code, bad.json['ok']))
        section = self.script('/english/my-notes/new', title='E', body_html='<p>a</p>').json
        self.assertTrue(section['url'].startswith('/english/my-notes/'))

    def test_changed_on_another_device(self):
        """A page open since before does not write over the newer text by itself; the button does."""
        first = self.script('/my-notes/new', title='T', body_html='<p>a</p>').json
        self.script(first['url'], title='T', body_html='<p>phone</p>', auto='1', version=first['version'])
        late = self.script(first['url'], title='T', body_html='<p>desk</p>', auto='1', version=first['version'])
        self.assertEqual(409, late.status_code)
        self.assertEqual('<p>phone</p>', UserNote.query.one().body_html)
        self.assertTrue(self.script(first['url'], title='T', body_html='<p>desk</p>', version=first['version']).json['ok'])
        self.assertEqual('<p>desk</p>', UserNote.query.one().body_html)

    def test_old_token_is_renewed(self):
        import re
        self.app.config['WTF_CSRF_ENABLED'] = True
        page = self.client.get('/my-notes/new').get_data(as_text=True)
        self.assertIsNotNone(re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', page))
        answer = self.script('/my-notes/new', title='T', body_html='<p>a</p>', csrf_token='old')
        self.assertEqual(419, answer.status_code)
        self.assertEqual(0, UserNote.query.count())
        self.assertTrue(self.script('/my-notes/new', title='T', body_html='<p>a</p>',
                                    csrf_token=answer.json['token']).json['ok'])

    def test_logged_out_or_someone_elses(self):
        url = self.script('/my-notes/new', title='T', body_html='<p>a</p>').json['url']
        self.client.get('/logout')
        self.assertEqual(302, self.script(url, title='X', body_html='<p>x</p>').status_code)
        self.login_as(self.create_user('other'))
        self.assertEqual(403, self.script(url, title='X', body_html='<p>x</p>').status_code)
        self.assertEqual('T', UserNote.query.one().title)

    def test_preview_in_the_list(self):
        self.client.post('/my-notes/new', data={'title': 'T', 'body': 'gos | пес'})
        self.assertIn('gos, пес', self.client.get('/my-notes').get_data(as_text=True))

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


    def test_tables_and_colours_kept(self):
        """The editor sends HTML: kept cleaned, its text searchable."""
        html = ('<h2 style="text-align: center">Verbs</h2>'
                '<table><tbody><tr><th>jo</th><td colspan="2" style="background-color: yellow">sóc</td></tr>'
                '<tr><td>tu</td><td><span style="color: rgb(255, 0, 0)">ets</span></td><td>x</td></tr>'
                '</tbody></table><p><s>estic</s> <u>soc</u></p>')
        self.client.post('/my-notes/new', data={'title': 'Ser', 'body_html': html})
        note = UserNote.query.one()
        self.assertIn('<td colspan="2" style="background-color: #fff176">sóc</td>', note.body_html)
        self.assertIn('<span style="color: #e53935">ets</span>', note.body_html)
        self.assertIn('<h2 style="text-align: center">Verbs</h2>', note.body_html)
        self.assertIn('<s>estic</s>', note.body_html)
        self.assertEqual('Verbs\njo | sóc\ntu | ets | x\nestic soc', note.body)
        self.assertIn('Ser', self.client.get('/my-notes?q=ets').get_data(as_text=True))
        # The page gives the editor the note as it was saved.
        page = self.client.get('/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('&lt;span style=&#34;color: #e53935&#34;&gt;ets&lt;/span&gt;', page)
        self.assertIn('vendor/jodit-4.22.3/jodit.min.js', page)
        self.assertIn('notes-editor.js', page)

    def test_html_is_cleaned(self):
        html = ('<p onclick="alert(1)">a<script>alert(2)</script><img src=x onerror=alert(3)>'
                '<a href="javascript:alert(4)">b</a><iframe src="//x"></iframe>'
                '<span style="color: #000; position: fixed; background: url(javascript:x)">c</span></p>'
                '<td rowspan="9999">d</td><style>body{}</style>')
        self.client.post('/my-notes/new', data={'title': 'X', 'body_html': html})
        stored = UserNote.query.one().body_html
        for bad in ('onclick', 'script', 'img', 'onerror', 'javascript', 'iframe', 'position', 'url(',
                    'rowspan', '<style', 'href'):
            self.assertNotIn(bad, stored)
        self.assertIn('a', stored)

    def test_editor_in_every_language(self):
        """The editor's buttons speak the interface's language."""
        import json
        import re
        for lang, bold in (('uk', 'Жирний'), ('en', 'Bold'), ('es', 'Negrita'), ('fr', 'Gras'),
                           ('ca', 'Negreta')):
            page = self.client.get('/my-notes/new?lang=' + lang).get_data(as_text=True)
            found = re.search(r'<script type="application/json" id="notes-editor-config">(.*?)</script>',
                              page, re.S)
            config = json.loads(found.group(1))
            self.assertEqual(lang, config['language'])
            self.assertEqual(bold, config['strings']['Bold'])
            if lang != 'uk':
                self.assertIsNone(re.search('[а-яіїєґ]', json.dumps(config, ensure_ascii=False), re.I), lang)

    def test_old_note_opens_with_its_table(self):
        """A note written before the editor: its "a | b" rows become a table."""
        note = UserNote(user_id=self.user.id, title='Old', body='Words\ngos | собака\ncasa | дім')
        db.session.add(note)
        db.session.commit()
        page = self.client.get('/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('&lt;td&gt;gos&lt;/td&gt;&lt;td&gt;собака&lt;/td&gt;', page)
        # Saved again from a page without the editor (text only), it stays the same.
        self.client.post('/my-notes/{}'.format(note.id), data={'title': 'Old', 'body': 'gos | собака'})
        self.assertIn('<td>gos</td>', db.session.get(UserNote, note.id).body_html)

    def test_too_long(self):
        self.client.post('/my-notes/new', data={'title': 'X', 'body_html': '<p>{}</p>'.format('a' * 20001)})
        self.assertEqual(0, UserNote.query.count())

    def test_saved_with_csrf(self):
        """The real site checks the form's token."""
        import re
        self.app.config['WTF_CSRF_ENABLED'] = True
        page = self.client.get('/my-notes/new').get_data(as_text=True)
        token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', page).group(1)
        self.client.post('/my-notes/new', data={'title': 'T', 'body_html': '<p><u>u</u></p>',
                                                'csrf_token': token})
        self.assertEqual('<p><u>u</u></p>', UserNote.query.one().body_html)


class RichTests(AppTestCase):
    """notes/rich.py: what a note's HTML may hold."""

    def test_colours_go_to_the_palette(self):
        from flaskblog.notes import rich
        self.assertEqual('<p style="color: #43a047">g</p>', rich.clean('<p style="color: green">g</p>'))
        self.assertEqual('<p style="color: #1e88e5">b</p>', rich.clean('<p style="color: #0000ff">b</p>'))
        self.assertEqual('<mark style="background-color: #f48fb1">p</mark>',
                         rich.clean('<mark style="background-color: pink">p</mark>'))
        # Black and white ink are the page's own colour.
        self.assertEqual('<p>k</p>', rich.clean('<p style="color: #111">k</p>'))
        self.assertEqual('', rich.clean('<p> </p><table><tr><td></td></tr></table>'))

    def test_table_widths_and_cells(self):
        """What the editor's table buttons set is kept, within bounds."""
        from flaskblog.notes import rich
        html = ('<table style="border-collapse:collapse;width: 100%;"><tbody><tr>'
                '<td style="width: 15.4031%; vertical-align: middle">a</td>'
                '<td style="width: 999%; vertical-align: baseline">b</td>'
                '<td style="width: 120px">c</td></tr></tbody></table>'
                '<p style="width: 10px; vertical-align: top">d</p><div>e</div><div>f</div>')
        self.assertEqual('<table style="width: 100%"><tbody><tr>'
                         '<td style="width: 15.4%; vertical-align: middle">a</td><td>b</td>'
                         '<td style="width: 120px">c</td></tr></tbody></table><p>d</p><div>e</div><div>f</div>',
                         rich.clean(html))
        self.assertEqual('a | b | c\nd\ne\nf', rich.plain(rich.clean(html)))

    def test_plain_and_back(self):
        from flaskblog.notes import rich
        html = rich.from_text('Title\na | b | c\nd | e\n\nend')
        self.assertEqual('<p>Title</p><table><tbody><tr><td>a</td><td>b</td><td>c</td></tr>'
                         '<tr><td>d</td><td>e</td><td></td></tr></tbody></table><p>end</p>', html)
        self.assertEqual('Title\na | b | c\nd | e |\nend', rich.plain(html))
        self.assertEqual('<p>&lt;b&gt;</p>', rich.from_text('<b>'))


def _photo_bytes():
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGB', (3000, 2000), 'white').save(out, 'JPEG')
    return out.getvalue()


class PhotoNotesTests(AppTestCase):
    """A note read from a photo with the person's own key (the request is replaced here)."""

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
        db.session.add(UserAIKey(user_id=self.user.id, provider='gemini', model='gemini-flash-latest',
                                 sealed_key=providers.seal('own-key-12345678'), key_end='5678'))
        db.session.commit()

    def _upload(self, url='/english/my-notes/photo', answer=None, turn=1):
        from io import BytesIO
        from unittest import mock
        from flaskblog.notes import scan
        turns = [{'upright': turn}, {'upright': 1}]
        with mock.patch.object(scan, '_ask_turn', side_effect=turns), \
                mock.patch.object(scan, '_ask', return_value=answer or self.ANSWER) as asked:
            response = self.client.post(url, data={'photo': (BytesIO(_photo_bytes()), 'notes.jpg')},
                                        content_type='multipart/form-data')
        return response, asked

    def test_photo_makes_a_note(self):
        response, asked = self._upload()
        note = UserNote.query.one()
        self.assertTrue(response.headers['Location'].endswith('/english/my-notes/{}'.format(note.id)))
        self.assertEqual(('en', 'photo', 'Vocabulari'), (note.lang, note.source, note.title))
        self.assertIn('house - дім', note.body)
        self.assertEqual('<p>gos - собака</p><p>house - дім</p><p>zzqx - щось</p>', note.body_html)
        self.assertEqual(['house', 'zzqxw', 'Hund'], [item['word'] for item in note.words()])
        # The photo was made smaller before it was sent.
        from PIL import Image
        import io
        sent = Image.open(io.BytesIO(asked.call_args[0][2]))
        self.assertLessEqual(max(sent.size), 1800)
        page = self.client.get('/english/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('Слова з фото', page)
        self.assertIn('у словнику сайту', page)  # house
        self.assertIn('нове слово', page)  # zzqxw

    def test_a_page_on_its_side_is_turned(self):
        import io
        from PIL import Image
        sizes = {}
        for turn in (1, 2, 3, 4, 9):
            _response, asked = self._upload(turn=turn)
            sizes[turn] = Image.open(io.BytesIO(asked.call_args[0][2])).size
        self.assertEqual(sizes[1], sizes[3])
        self.assertEqual(sizes[1], sizes[9])  # not one of the four: left as it is
        self.assertEqual(sizes[1][::-1], sizes[2])
        self.assertEqual(sizes[1][::-1], sizes[4])

    def test_which_copy_is_which(self):
        """The copy the model calls upright is the page the reading gets."""
        import io
        from unittest import mock
        from PIL import Image
        from flaskblog.ai_keys.providers import ProviderError
        from flaskblog.notes import scan
        page = Image.new('RGB', (300, 400), 'white')
        page.paste('blue', (0, 0, 300, 80))  # the top of the page
        on_its_side = io.BytesIO()
        page.rotate(-90, expand=True).save(on_its_side, 'JPEG')
        with mock.patch.object(scan, '_ask_turn', side_effect=[{'upright': 2}, {'upright': 1}]) as asked:
            turned = Image.open(io.BytesIO(scan.upright(on_its_side.getvalue(), [UserAIKey(model='m')])))
        sheet = Image.open(io.BytesIO(asked.call_args_list[0][0][2]))
        for image, corner in ((turned, 0), (sheet, scan.TURN_SIDE + 20)):  # copy 2: the top right one
            red, _green, blue = image.getpixel((corner + 150, 20))
            self.assertGreater(blue, 200)
            self.assertLess(red, 60)
        # Taken for a page on its side by mistake: the second look puts it back.
        with mock.patch.object(scan, '_ask_turn', side_effect=[{'upright': 2}, {'upright': 4}]):
            self.assertEqual(on_its_side.getvalue(), scan.upright(on_its_side.getvalue(), [UserAIKey(model='m')]))
        for failure in ({'side_effect': ProviderError('busy', '503')}, {'return_value': ['?']}, {'return_value': {}}):
            with mock.patch.object(scan, '_ask_turn', **failure):
                self.assertEqual(on_its_side.getvalue(), scan.upright(on_its_side.getvalue(), [UserAIKey(model='m')]))

    MISTAKES = {
        'title': 'Verbs', 'html': '<p>Ells <span style="color:red">regalan</span> un cotxe.</p><p>Tu canta.</p>',
        'words': [{'word': 'regalan', 'lang': 'ca'}],
        'mistakes': [
            {'written': 'regalan', 'suggested': 'regalen', 'why': 'Закінчення -en'},
            {'written': 'Tu canta', 'suggested': 'Tu cantes', 'why': ''},
            {'written': 'cotx', 'suggested': 'cotxos'},  # only a part of a word there
            {'written': 'gos', 'suggested': 'gossos'},  # not in the text
            {'written': 'un cotxe', 'suggested': 'un cotxe'},  # nothing to correct
            'x', {'written': 'canta'},
        ],
    }

    def test_mistakes_are_suggested_not_corrected(self):
        self._upload('/my-notes/photo', answer=self.MISTAKES)
        note = UserNote.query.one()
        self.assertIn('regalan', note.body_html)
        self.assertNotIn('regalen', note.body_html)
        self.assertEqual(['regalan', 'Tu canta'], [item['written'] for item in note.mistakes()])
        page = self.client.get('/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('Можливі помилки', page)
        self.assertIn('data-written="regalan" data-suggested="regalen"', page)
        self.assertIn('Закінчення -en', page)
        self.assertIn('Можливо, правильно: regalen', page)  # beside the word found

    def test_what_the_model_corrected_itself_is_shown(self):
        """The list says "regalan", but the text "regalen"."""
        self._upload('/my-notes/photo', answer={
            'title': 'V', 'html': '<p>Ells regalen' + '&nbsp;' * 90 + 'flors</p>', 'words': [],
            'mistakes': [{'written': 'regalan', 'suggested': 'regalen', 'why': 'Закінчення -en'}]})
        note = UserNote.query.one()
        self.assertEqual('<p>Ells regalen flors</p>', note.body_html)  # nor an empty line of spaces
        self.assertEqual([{'written': 'regalen', 'suggested': 'regalan', 'why': '', 'corrected': True}],
                         note.mistakes())
        page = self.client.get('/my-notes/{}'.format(note.id)).get_data(as_text=True)
        self.assertIn('Звірте зі своїм записом', page)
        self.assertNotIn('Закінчення -en', page)

    def test_suggestions_dealt_with_are_gone(self):
        self._upload('/my-notes/photo', answer=self.MISTAKES)
        note = UserNote.query.one()
        url = '/my-notes/{}'.format(note.id)
        # Saved untouched: both stay.
        self.client.post(url, data={'title': 'Verbs', 'body_html': note.body_html})
        self.assertEqual(2, len(note.mistakes()))
        # One corrected in the text, the other left as it is.
        self.client.post(url, data={'title': 'Verbs', 'dismissed': 'Tu canta',
                                    'body_html': '<p>Ells regalen un cotxe.</p><p>Tu canta.</p>'})
        self.assertEqual([], note.mistakes())
        self.assertIn('Tu canta', note.body)
        self.assertNotIn('Можливі помилки', self.client.get(url).get_data(as_text=True))

    def test_suggestions_and_saving_by_itself(self):
        """Saved by itself, a word may be half-typed: a suggestion stays until it is dismissed."""
        found = [{'written': 'som', 'suggested': 'soc', 'why': ''}, {'written': 'cassa', 'suggested': 'casa', 'why': ''}]
        note = UserNote(user_id=self.user.id, title='T', body='som cassa', body_html='<p>som cassa</p>',
                        mistakes_json=json.dumps(found))
        db.session.add(note)
        db.session.commit()
        url = '/my-notes/{}'.format(note.id)
        saved = self.client.post(url, headers={'X-Requested-With': 'fetch'}, data={
            'title': 'T', 'body_html': '<p>som cass</p>', 'auto': '1', 'dismissed': 'som',
            'version': note.date_updated.isoformat()})
        self.assertTrue(saved.json['ok'])
        self.assertEqual(['cassa'], [item['written'] for item in db.session.get(UserNote, note.id).mistakes()])
        self.assertNotIn('data-written="cassa"', self.client.get(url).get_data(as_text=True))  # not in the text now
        self.client.post(url, data={'title': 'T', 'body_html': '<p>som cassa</p>'})
        self.assertIn('data-written="cassa"', self.client.get(url).get_data(as_text=True))

    def test_the_request_says_not_to_correct(self):
        """The reasons are asked for in the language of the interface."""
        from unittest import mock
        from flaskblog.ai_keys import providers as ai
        from flaskblog.notes import scan
        from flaskblog.i18n import LANGUAGES
        self.assertEqual(set(LANGUAGES), set(scan._LANGUAGE_NAMES))
        for lang, name in (('uk', 'Ukrainian'), ('ca', 'Catalan'), ('de', 'German')):
            with self.app.test_request_context('/?lang=' + lang), \
                    mock.patch.object(ai, 'ask_json', return_value={}) as asked:
                scan._ask(UserAIKey.query.one(), 'm', b'', 10)
            prompt = asked.call_args[0][3]
            self.assertIn('always written in ' + name, prompt)
            self.assertIn('copy every mistake as it is', prompt)
            self.assertNotIn('{language}', prompt)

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

    def test_look_kept(self):
        """The model answers HTML: tables, coloured ink and highlights stay."""
        answer = {'title': 'Ser', 'words': [], 'html': (
            '<h3>Present</h3><table><tr><td>jo</td><td><span style="color: red">sóc</span></td></tr>'
            '<tr><td>tu</td><td><mark style="background-color: green">ets</mark></td></tr></table>'
            '<p>✓ <s>soc</s></p><script>x</script>')}
        self._upload('/my-notes/photo', answer)
        note = UserNote.query.one()
        self.assertEqual('<h3>Present</h3><table><tbody><tr><td>jo</td><td><span style="color: #e53935">'
                         'sóc</span></td></tr><tr><td>tu</td><td><mark style="background-color: #a5d6a7">'
                         'ets</mark></td></tr></tbody></table><p>✓ <s>soc</s></p>', note.body_html)
        self.assertEqual('Present\njo | sóc\ntu | ets\n✓ soc', note.body)

    def test_page_too_long(self):
        """An answer cut at the length limit: the person is told to photograph
        the page in parts; Claude is given room for a long page."""
        from io import BytesIO
        from unittest import mock
        from flaskblog.ai_keys import providers as keys
        from flaskblog.notes import scan
        with mock.patch.object(keys, 'ask_json', side_effect=keys.ProviderError('long', 'cut')) as asked:
            response = self.client.post('/my-notes/photo', data={'photo': (BytesIO(_photo_bytes()), 'n.jpg')},
                                        content_type='multipart/form-data', follow_redirects=True)
        self.assertIn('сфотографуйте її частинами', response.get_data(as_text=True))
        self.assertIsNone(asked.call_args.kwargs['max_tokens'])  # Gemini: up to its own limit
        self.assertEqual(0, UserNote.query.count())
        key = UserAIKey.query.one()
        key.provider, key.model = 'anthropic', 'claude-haiku-5-5'
        db.session.commit()
        with mock.patch.object(keys, 'ask_json', return_value=self.ANSWER) as asked:
            self.client.post('/my-notes/photo', data={'photo': (BytesIO(_photo_bytes()), 'n.jpg')},
                             content_type='multipart/form-data')
        self.assertEqual(scan.OUTPUT_TOKENS, asked.call_args.kwargs['max_tokens'])

    def test_old_notes_with_endings(self):
        from flaskblog.notes import words
        self.assertIsNotNone(words.known('gaitero, -a', 'es'))

    def test_words_with_an_article(self):
        """"el cuello" is the dictionary's "cuello"; an unknown word is
        suggested without its article and saved as it was written."""
        from flaskblog.models import UserWord, WordSuggestion
        from flaskblog.notes import words
        self.assertEqual('cuello', words.known('el cuello', 'es')['w'].replace('\u0301', ''))
        self.assertIsNotNone(words.known('the house', 'en'))
        for word, lang, bare in (("l'aigüera", 'ca', 'aigüera'), ('els armaris', 'ca', 'armaris'),
                                 ('l’eau', 'fr', 'eau'), ('der Hund', 'de', 'Hund'), ('to envy', 'en', 'envy'),
                                 ('elefant', 'ca', 'elefant'), ('la', 'es', 'la'), ('the', 'en', 'the')):
            self.assertEqual(bare, words.without_article(word, lang))
        answer = {'title': 'C', 'html': '<p>x</p>', 'words': [
            {'word': 'el cuello', 'lang': 'es', 'translations': [{'text': 'шия', 'lang': 'uk'}]},
            {'word': 'el zzqxo', 'lang': 'es', 'translations': [{'text': 'щось', 'lang': 'uk'}]}]}
        self._upload('/spanish/my-notes/photo', answer)
        note = UserNote.query.one()
        self.assertEqual(['zzqxo'], [row.term for row in WordSuggestion.query.all()])
        self.client.post('/spanish/my-notes/{}/words'.format(note.id), data={'word': ['0', '1']})
        self.assertEqual({'cuello', 'el zzqxo'}, {row.term for row in UserWord.query.all()})

    def test_catalan_word_with_an_article(self):
        from flaskblog.models import Word
        from flaskblog.notes import words
        word = Word(term='cuina', translation='кухня', slug='cuina')
        db.session.add(word)
        db.session.commit()
        self.assertEqual(word.id, words.known('la cuina', 'ca').id)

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
        self.app.config['OWN_KEY_PHOTOS_PER_DAY'] = 1
        self._upload()
        response, asked = self._upload()
        self.assertFalse(asked.called)
        self.assertEqual(1, UserNote.query.count())
