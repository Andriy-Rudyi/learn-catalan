# flaskblog/tests/test_book_notes.py
"""Sense and Sensibility, its analysis (flaskblog/reader/analysis.py) and the
reader's own notes to a book (flaskblog/notes/books.py)."""

import html
import json
import os
import re

from flaskblog import db
from flaskblog.langsites import reading
from flaskblog.models import BookNote, User
from flaskblog.reader import analysis
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users.accounts import delete_account

LANGUAGES = ('uk', 'en', 'es', 'fr', 'ca', 'de')
BOOK = '/english/reading/sense-and-sensibility'


class SenseAndSensibilityTests(AppTestCase):

    def test_whole_and_clean(self):
        work = reading.work('en', 'sense-and-sensibility')
        self.assertEqual(list(range(1, 51)), [part['chapter'] for part in work['parts']])
        self.assertGreater(work['words'], 118000)
        paragraphs = [text for number in range(1, 51) for text in reading.part(work, number)['paragraphs']]
        self.assertTrue(paragraphs[0].startswith('The family of Dashwood had long been settled in Sussex.'))
        self.assertTrue(paragraphs[-1].endswith('producing coolness between their husbands.'))
        self.assertNotRegex(' '.join(paragraphs), r'[_*\[\]“”‘’]|--|Gutenberg|Illustration|VOLUME|CHAPTER')
        self.assertIn('"I am, dear Madam, / Your most obedient / humble servant, / JOHN WILLOUGHBY."', paragraphs)

    def test_pages(self):
        self.assertIn(BOOK, self.client.get('/english/reading').get_data(as_text=True))
        self.assertIn('Елінор', self.client.get(BOOK).get_data(as_text=True))
        self.assertEqual(200, self.client.get(BOOK + '/50').status_code)
        self.assertEqual(404, self.client.get(BOOK + '/51').status_code)


def modes(page):
    """What the page tells static/book-notes.js."""
    return json.loads(re.search(r'id="book-notes-config">(.*?)</script>', page, re.S).group(1))


class AnalysisTests(AppTestCase):

    def test_every_note_has_its_place(self):
        work = reading.work('en', 'sense-and-sensibility')
        folder = os.path.dirname(work['files'][0])
        notes = analysis.load(folder)
        exam = analysis.load(folder, 'exam.json')
        known = {item['key'] for item in exam['themes'] + exam['devices']}
        self.assertEqual([str(number) for number in range(1, 51)], list(notes))
        self.assertEqual(186, analysis.count(folder))
        for number, items in notes.items():
            text = '\n'.join(reading.part(work, int(number))['paragraphs'])
            words = text.split()
            for item in items:
                self.assertEqual(1, text.count(item['at']), (number, item['at']))
                self.assertRegex(item['uk'], '[а-яіїєґ]')
                self.assertTrue(set(item['tags']) <= known and item['tags'], item['at'])
                for lang in ('en', 'es', 'fr', 'ca', 'de'):
                    self.assertTrue(item[lang])
                    self.assertNotRegex(item[lang] + item.get('essay', ''), '[а-яіїєґА-ЯІЇЄҐ]')
                self.assertEqual(6, len({item[lang] for lang in LANGUAGES}), item['at'])
            for lang in LANGUAGES:
                found = analysis.chapter(folder, int(number), text.split('\n'), lang)
                self.assertEqual(len(items), len(found))
                self.assertEqual(sorted(note['last'] for note in found), [note['last'] for note in found], number)
                for note in found:
                    self.assertIn(note['quote'], ' '.join(words[note['first']:note['last'] + 1]))

    def test_everybody_sees_it(self):
        page = self.client.get(BOOK + '/1').get_data(as_text=True)
        found = modes(page)
        self.assertEqual([1, 2, 3, 4, 5, 6], [note['number'] for note in found['analysis']])
        self.assertIsNone(found['notes'])
        self.assertIn('Роман починається не з почуттів', page.split('id="analysis"')[1].split('</section>')[0])
        self.assertIn('186', self.client.get(BOOK).get_data(as_text=True))
        # In the language the reader knows, with the English beside it.
        page = self.client.get(BOOK + '/1?lang=fr').get_data(as_text=True)
        note = modes(page)['analysis'][0]
        self.assertEqual('fr', note['lang'])
        self.assertIn('Le roman ne s’ouvre pas', note['text'])
        self.assertIn('The novel opens not with feelings', note['english'])
        self.assertIn('<details class="in-english">', page)
        self.assertIn('exam#money', page)
        page = self.client.get(BOOK + '/1?lang=en').get_data(as_text=True)
        self.assertIsNone(modes(page)['analysis'][0]['english'])
        self.assertNotIn('<details class="in-english">', page)

    def test_exam_page(self):
        self.assertIn(BOOK + '/exam', self.client.get(BOOK).get_data(as_text=True))
        for lang, words in (('uk', 'невласне-пряма мова'), ('ca', 'estil indirecte lliure'), ('de', 'erlebte Rede')):
            page = self.client.get(BOOK + '/exam?lang=' + lang).get_data(as_text=True)
            self.assertIn('Free indirect discourse', page)
            self.assertIn(words, page)
            self.assertIn('Austen is one of the first English novelists', page)
            self.assertIn('She was stronger alone', page)
            self.assertIn(BOOK + '/23?explain=3', page)
            self.assertIn('Marilyn Butler', page)
        for url in ('/english/reading/alice-in-wonderland', '/english/reading/othello', '/english/reading/nothing'):
            self.assertEqual(404, self.client.get(url + '/exam').status_code)
        self.assertNotIn('/exam"', self.client.get('/english/reading/othello').get_data(as_text=True))

    def test_whole_sentences(self):
        text = ['He met Mr. Palmer. "It is folly," said he, "to stay. I go." She wept!']
        self.assertEqual('He met Mr. Palmer.', analysis.sentence(text, 'Palmer'))
        self.assertEqual('"It is folly," said he, "to stay."', analysis.sentence(text, 'folly'))
        self.assertEqual('"I go."', analysis.sentence(text, 'I go'))
        self.assertEqual('She wept!', analysis.sentence(text, 'wept'))

    def test_the_switch_stands_by_the_panel(self):
        for url in (BOOK + '/1', '/reading/othello/1/1', '/reading/martin-eden/1'):
            page = self.client.get(url).get_data(as_text=True)
            side = page.split('class="reader-side"')[1]
            self.assertLess(side.index('class="reading-modes"'), side.index('id="reader-panel"'))
            self.assertNotIn('class="reading-modes"', page.split('class="reader-side"')[0])

    def test_other_books_have_none(self):
        for url in ('/english/reading/alice-in-wonderland/1', '/reading/othello/1/1'):
            page = self.client.get(url).get_data(as_text=True)
            self.assertEqual([], modes(page)['analysis'])
            self.assertNotIn('id="analysis"', page)
            self.assertNotIn('data-mode="analysis"', page)


class BookNotesTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def send(self, url=BOOK + '/notes', **data):
        return self.client.post(url, data=data, headers={'X-Requested-With': 'fetch'})

    def config(self, number=1):
        return modes(self.client.get('{}/{}'.format(BOOK, number)).get_data(as_text=True))['notes']

    def test_needs_login(self):
        self.client.get('/logout')
        self.assertEqual(302, self.client.get(BOOK + '/notes').status_code)
        self.assertEqual(302, self.send(part=1, text='x').status_code)
        self.assertEqual(0, BookNote.query.count())
        page = self.client.get(BOOK + '/1').get_data(as_text=True)
        self.assertNotIn('data-mode="notes"', page)
        self.assertIn('/login?next=', page.split('class="reading-modes"')[1].split('</div>')[0])

    def test_write_change_delete(self):
        answer = self.send(part=1, first=0, last=9, text=' Родина Дешвуд ').json
        self.assertTrue(answer['ok'])
        note = BookNote.query.one()
        self.assertEqual('The family of Dashwood had long been settled in Sussex.', note.quote)
        self.assertEqual(('Родина Дешвуд', 'en', 1), (note.text, note.lang, note.part))
        self.assertEqual([answer['note']], self.config()['items'])
        self.assertEqual([], self.config(2)['items'])
        page = self.client.get(BOOK + '/notes').get_data(as_text=True)
        self.assertIn('Родина Дешвуд', page)
        self.assertIn('{}/1?note={}'.format(BOOK, note.id), page)
        self.assertEqual('Сассекс', self.send(answer['note']['url'], text='Сассекс').json['note']['text'])
        self.assertTrue(self.send(answer['note']['deleteUrl']).json['ok'])
        self.assertEqual(0, BookNote.query.count())
        self.assertIn('Нотаток поки немає', self.client.get(BOOK + '/notes').get_data(as_text=True))

    def test_whole_chapter_and_the_order(self):
        self.send(part=2, first=5, last=6, text='third')
        self.send(part=1, first=5, last=6, text='second')
        self.send(part=1, text='first')
        self.assertEqual([None, 5], [item['first'] for item in self.config()['items']])
        page = self.client.get(BOOK + '/notes').get_data(as_text=True)
        self.assertLess(page.index('first</p>'), page.index('second</p>'))
        self.assertLess(page.index('second</p>'), page.index('third</p>'))

    def test_what_is_refused(self):
        self.assertEqual(400, self.send(part=1, first=0, last=3, text='  ').status_code)
        self.assertEqual(400, self.send(part=1, text='a' * 5001).status_code)
        self.assertEqual(400, self.send(part=1, first=0, last=999999, text='x').status_code)
        self.assertEqual(400, self.send(part=1, first=5, last=2, text='x').status_code)
        self.assertEqual(400, self.send(part=1, first=0, last=300, text='x').status_code)
        self.assertEqual(404, self.send(part=51, text='x').status_code)
        self.assertEqual(0, BookNote.query.count())

    def test_every_book(self):
        """Novels and plays, Catalan and of the sections; the quotation is the text on the page."""
        for book, part, page in (('/english/reading/alice-in-wonderland', 2, '/2'),
                                 ('/english/reading/othello', 5, '/5'),
                                 ('/ukrainian/reading/martin-eden', 1, '/1'),
                                 ('/reading/martin-eden', 3, '/3'),
                                 ('/reading/primeres-histories', 1, '/1'),
                                 ('/reading/othello', 4, '/2/1')):
            url = book + page
            text = self.client.get(url).get_data(as_text=True)
            lines = re.findall(r' data-words>(.*?)</(?:p|span)>', text, re.S)
            words = html.unescape(' '.join(lines)).split()
            self.assertEqual((book + '/notes', part), (modes(text)['notes']['url'], modes(text)['notes']['part']))
            note = self.send(book + '/notes', part=part, first=20, last=60, text='Думка').json['note']
            self.assertEqual(' '.join(words[20:61]), note['quote'], url)
            self.assertEqual([note], modes(self.client.get(url).get_data(as_text=True))['notes']['items'])
            all_notes = self.client.get(book + '/notes').get_data(as_text=True)
            self.assertIn('{}?note={}'.format(url, note['id']), all_notes)
            self.assertIn(book + '/notes', self.client.get(book).get_data(as_text=True))
            self.assertTrue(self.send(note['url'], text='Інша').json['ok'])
            self.assertTrue(self.send(note['deleteUrl']).json['ok'])
        self.assertEqual(404, self.client.get('/reading/nothing/notes').status_code)
        self.assertEqual(404, self.client.get('/english/reading/nothing/notes').status_code)

    def test_reading_switched_off(self):
        self.app.config['READING'] = False
        self.assertEqual(404, self.client.get('/reading/othello/notes').status_code)

    def test_nobody_elses(self):
        urls = self.send(part=1, text='mine').json['note']
        self.client.get('/logout')
        self.login_as(self.create_user('other'))
        self.assertEqual([], self.config()['items'])
        self.assertNotIn('mine', self.client.get(BOOK + '/notes').get_data(as_text=True))
        self.assertEqual(403, self.send(urls['url'], text='x').status_code)
        self.assertEqual(403, self.send(urls['deleteUrl']).status_code)
        self.assertEqual('mine', BookNote.query.one().text)

    def test_text_corrected_since(self):
        self.send(part=1, first=0, last=1, text='x')
        BookNote.query.one().quote = 'Another text'
        db.session.commit()
        item = self.config()['items'][0]
        self.assertEqual((None, None, 'Another text'), (item['first'], item['last'], item['quote']))

    def test_text_is_never_html(self):
        self.send(part=1, text='</script><b>x</b>')
        for url in (BOOK + '/notes', BOOK + '/1'):
            self.assertNotIn('<b>x</b>', self.client.get(url).get_data(as_text=True))

    def test_with_csrf(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        late = self.send(part=1, text='x', csrf_token='old')
        self.assertEqual(419, late.status_code)
        self.assertTrue(self.send(part=1, text='x', csrf_token=late.json['token']).json['ok'])
        self.assertTrue(self.send(part=1, text='y', csrf_token=self.config()['token']).json['ok'])
        # The button on the page of all notes.
        page = self.client.get(BOOK + '/notes').get_data(as_text=True)
        action, token = re.search(r'action="([^"]+/delete)".*?name="csrf_token" value="([^"]+)"', page, re.S).groups()
        self.client.post(action, data={})
        self.assertEqual(2, BookNote.query.count())
        self.assertEqual(302, self.client.post(action, data={'csrf_token': token}).status_code)
        self.assertEqual(1, BookNote.query.count())

    def test_other_languages(self):
        self.send(part=1, first=0, last=2, text='x')
        for lang in ('en', 'fr', 'ca', 'de'):
            for url in (BOOK, BOOK + '/1', BOOK + '/notes'):
                page = self.client.get('{}?lang={}'.format(url, lang)).get_data(as_text=True)
                main = page.split('class="reading', 1)[1].split('</main>')[0]
                self.assertNotRegex(main.split('<footer')[0], '[а-яіїєґ]{3}', (lang, url))

    def test_deleted_with_the_account(self):
        self.send(part=1, text='x')
        delete_account(db.session.get(User, self.user.id))
        self.assertEqual(0, BookNote.query.count())
