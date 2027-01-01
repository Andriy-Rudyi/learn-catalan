"""How far a reader has got in a book (flaskblog/reader/progress.py)."""

import html
import json
import re
from datetime import datetime, timedelta

from flaskblog import db
from flaskblog.models import ReadingProgress, User
from flaskblog.reader import progress
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users.accounts import delete_account

NOVEL = '/english/reading/alice-in-wonderland'
# (address of the book, number of a part, its page): novels and plays, Catalan and of a section.
BOOKS = ((NOVEL, 2, '/2'), ('/english/reading/othello', 5, '/5'), ('/reading/martin-eden', 3, '/3'),
         ('/reading/othello', 4, '/2/1'))


class ReadingProgressTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    def setup(self, url):
        text = self.client.get(url).get_data(as_text=True)
        return json.loads(re.search(r'id="reading-progress-config">(.*?)</script>', text, re.S).group(1))

    def send(self, book=NOVEL, **data):
        return self.client.post(book + '/progress', data=data, headers={'X-Requested-With': 'fetch'})

    def test_every_kind_of_book(self):
        for book, part, address in BOOKS:
            words = len(re.findall(r'\S+', ' '.join(re.findall(r' data-words>(.*?)</(?:p|span)>',
                                                               self.page(book + address), re.S))))
            setup = self.setup(book + address)
            self.assertEqual((book + '/progress', part, 0, False, 0),
                             tuple(setup[key] for key in ('url', 'part', 'word', 'finished', 'percent')), book)
            self.assertNotIn('reading-resume"', self.page(book + address))
            self.assertIn('Почати читати', self.page(book))
            answer = self.send(book, part=part, word=words // 2).json
            self.assertTrue(answer['ok'])
            self.assertIn(answer['percent'], (49, 50), book)
            self.assertEqual(words // 2, self.setup(book + address)['word'])
            self.assertIn('reading-resume"', self.page(book + address))
            cover = self.page(book)
            self.assertIn('href="{}{}#continue"'.format(book, address), cover)
            self.assertIn('Прочитано {}%'.format(answer['book']), cover)
            self.assertIn('Прочитано {}%'.format(answer['book']), self.page(book.rsplit('/', 1)[0]))
            # To the last word: read, and the next part is the one to go on with.
            answer = self.send(book, part=part, word=words).json
            self.assertEqual((100, True), (answer['percent'], answer['finished']), book)
            self.assertEqual(400, self.send(book, part=part, word=words + 1).status_code)
            self.assertNotIn('reading-resume"', self.page(book + address))
            self.assertNotIn('href="{}{}#continue"'.format(book, address), self.page(book))
            self.assertIn('reading-mark is-done', self.page(book))

    def test_never_backwards(self):
        self.send(part=1, word=500)
        read = ReadingProgress.query.one().date_updated
        self.assertEqual(self.send(part=1, word=20).json, self.send(part=1, word=500).json)
        row = ReadingProgress.query.one()
        self.assertEqual((500, read), (row.word, row.date_updated))

    def test_marked_by_hand(self):
        self.send(part=1, word=500)
        self.assertEqual((100, True), tuple(self.send(part=1, finished=1).json[key] for key in ('percent', 'finished')))
        self.send(part=1, word=600)  # a place that was on its way
        self.assertTrue(ReadingProgress.query.one().finished)
        self.assertFalse(self.send(part=1, finished=0).json['finished'])
        self.assertEqual(500, self.setup(NOVEL + '/1')['word'])  # back to the place reached
        self.send(part=2, finished=1)
        self.send(part=2, finished=0)
        self.send(part=3, finished=0)
        self.assertEqual([1], [row.part for row in ReadingProgress.query])

    def test_place_set_by_hand(self):
        self.send(part=1, word=900)
        self.send(part=2, finished=1)
        answer = self.send(part=1, place=200).json
        self.assertFalse(answer['finished'])
        self.assertEqual(200, self.setup(NOVEL + '/1')['word'])
        self.send(part=1, word=250)  # and reading goes on from there
        self.assertEqual(250, self.setup(NOVEL + '/1')['word'])
        self.assertFalse(self.send(part=2, place=5).json['finished'])  # a chapter read to the end too
        self.assertEqual(0, self.send(part=1, place=0).json['percent'])  # this chapter only
        self.assertEqual([2], [row.part for row in ReadingProgress.query])
        self.send(part=3, place=0)
        for bad in ('-1', 'x', '', 10 ** 9):
            self.assertEqual(400, self.send(part=1, place=bad).status_code, bad)
        self.send(part=2, place=0)
        self.assertEqual(0, ReadingProgress.query.count())
        self.assertIn('Почати читати', self.page(NOVEL))

    def test_what_is_refused(self):
        for data in ({'part': 1}, {'part': 1, 'word': 0}, {'part': 1, 'word': 'x'}, {'part': 1, 'finished': 2},
                     {'part': 1, 'word': 10 ** 9}):
            self.assertEqual(400, self.send(**data).status_code, data)
        self.assertEqual(404, self.send(part=13, word=5).status_code)
        self.assertEqual(404, self.send('/english/reading/nothing', part=1, word=5).status_code)
        self.assertEqual(0, ReadingProgress.query.count())

    def test_the_whole_book(self):
        parts = re.findall(r'href="{}/(\d+)"'.format(NOVEL), self.page(NOVEL))
        for number in range(1, 13):
            answer = self.send(part=number, finished=1).json
            self.assertEqual(number == 12, answer['book'] == 100, number)
        self.assertEqual(12, len(set(parts)))
        cover = self.page(NOVEL)
        self.assertIn('Читати ще раз', cover)
        self.assertNotIn('#continue', cover)
        self.assertIn('reading-progress is-done', self.page('/english/reading'))
        # A correction of the text later does not take the mark away.
        ReadingProgress.query.update({'words': 10 ** 6})
        db.session.commit()
        self.assertIn('Читати ще раз', self.page(NOVEL))
        self.assertEqual(302, self.client.post(NOVEL + '/progress/reset').status_code)
        self.assertEqual(0, ReadingProgress.query.count())
        self.assertIn('Почати читати', self.page(NOVEL))

    def test_my_page_has_all_the_books(self):
        self.assertIn('Моє читання', self.page('/account'))
        self.send(part=1, word=300)
        self.send('/reading/othello', part=4, word=30)
        ReadingProgress.query.filter_by(lang='en').update({'date_updated': datetime.utcnow() - timedelta(days=1)})
        db.session.add(ReadingProgress(user_id=self.user.id, lang='en', work='taken-away', part=1, word=5, words=9))
        db.session.commit()
        page = self.page('/account')
        self.assertLess(page.index('/reading/othello/2/1#continue'), page.index(NOVEL + '/1#continue'))
        self.assertNotIn('taken-away', page)
        self.app.config['READING'] = False
        self.assertNotIn('/reading/othello', self.page('/account'))

    def test_nobody_elses(self):
        self.send(part=1, word=300)
        self.client.get('/logout')
        for url in (NOVEL, NOVEL + '/1', '/english/reading', '/reading/othello/1/1'):
            page = self.page(url)
            self.assertNotIn('reading-progress-track', page, url)
            self.assertNotIn('reading-progress-config', page, url)
        self.assertIn('/login?next=' + NOVEL + '/1"', self.page(NOVEL + '/1').split('id="reading-place"')[1])
        self.assertEqual(302, self.send(part=1, word=400).status_code)
        self.login_as(self.create_user('other'))
        self.assertEqual(0, self.setup(NOVEL + '/1')['word'])
        self.send(part=1, word=100)
        self.client.post(NOVEL + '/progress/reset')
        self.assertEqual([(self.user.id, 300)], [(row.user_id, row.word) for row in ReadingProgress.query])

    def test_with_csrf(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        late = self.send(part=1, word=50, csrf_token='old')
        self.assertEqual(419, late.status_code)
        self.assertTrue(self.send(part=1, word=50, csrf_token=late.json['token']).json['ok'])
        self.assertTrue(self.send(part=1, word=60, csrf_token=self.setup(NOVEL + '/1')['token']).json['ok'])
        self.client.post(NOVEL + '/progress/reset')
        self.assertEqual(1, ReadingProgress.query.count())
        token = re.search(r'progress/reset".*?name="csrf_token" value="([^"]+)"', self.page(NOVEL), re.S).group(1)
        self.client.post(NOVEL + '/progress/reset', data={'csrf_token': token})
        self.assertEqual(0, ReadingProgress.query.count())

    def test_other_languages(self):
        self.send(part=1, word=300)
        for lang in ('en', 'fr', 'ca', 'de'):
            for url in (NOVEL, NOVEL + '/1', '/english/reading', '/account'):
                body = self.page('{}?lang={}'.format(url, lang)).split('<main', 1)[-1].split('<footer')[0]
                body = re.sub(r'<script.*?</script>', '', body, flags=re.S)
                self.assertNotRegex(body, '[а-яіїєґ]{3}', (lang, url))

    def test_deleted_with_the_account(self):
        self.send(part=1, word=300)
        delete_account(db.session.get(User, self.user.id))
        self.assertEqual(0, ReadingProgress.query.count())

    def test_percentages(self):
        self.assertEqual([0, 1, 50, 99, 100], [progress._percent(share) for share in (0, .0001, .5, .9999, 1)])
