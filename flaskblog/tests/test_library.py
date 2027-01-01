"""The library of a language: steps, list, search (flaskblog/reader/library.py)."""

import html
import re

from flaskblog import sites
from flaskblog.reader import library
from flaskblog.tests.helpers import AppTestCase

LIBRARIES = ['/reading'] + ['/{}/reading'.format(site.slug) for site in sites.SECTIONS]


class LibraryTests(AppTestCase):

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True)).split('<main', 1)[-1]

    def books(self, url):
        """The addresses of the books shown, in their order."""
        return re.findall(r'reading-card" href="([^"]+)"', self.page(url))

    def advised(self, url):
        found = re.search(r'library-next">.*?<h2[^>]*>([^<]+)</h2>.*?href="([^"]+)"', self.page(url), re.S)
        return found.groups() if found else None

    def test_every_book_is_in_the_steps_and_in_the_list(self):
        for url in LIBRARIES:
            steps, everything = self.books(url + '?view=order')[1:], self.books(url)
            self.assertGreater(len(steps), 5, url)
            self.assertEqual(sorted(steps), sorted(everything), url)
            self.assertEqual(len(steps), len(set(steps)), url)
            self.assertEqual(everything, self.books(url + '?view=all'), url)  # an older address
            self.assertNotIn('library-steps', self.page(url))
            self.assertIn('href="{}?view=order"'.format(url), self.page(url))
            self.assertEqual(steps[0], self.books(url + '?view=order')[0], url)  # the one to start with

    def test_the_order(self):
        self.assertEqual(['first-stories', 'winnie-the-pooh', 'rikki-tikki-tavi', 'alice-in-wonderland',
                          'the-gift-of-the-magi', 'the-last-leaf', 'martin-eden', 'othello', 'sense-and-sensibility'],
                         [url.split('/')[-1] for url in self.books('/english/reading?view=order')[1:]])

    def test_a_new_book_finds_its_step(self):
        for level, words, step in (('A1–A2', 1000, 0), ('A2', 90000, 0), ('B1', 100, 1), ('B2', 6000, 2),
                                   ('C1', 2000, 3), ('B2', 140000, 4), ('C2', 20000, 5), (None, 5000, 2)):
            self.assertEqual(step, library._step({'level': level, 'words': words}), (level, words))

    def test_my_level(self):
        self.assertEqual(('Почніть із цієї книжки', '/english/reading/first-stories'), self.advised('/english/reading?view=order'))
        self.assertEqual('/english/reading/rikki-tikki-tavi', self.advised('/english/reading?view=order&level=B2')[1])
        self.assertEqual(2, self.page('/english/reading?view=order&level=B2').count('is-easier'))
        self.assertEqual(10, len(self.books('/english/reading?view=order&level=B2')))  # only advice: all are there
        self.assertEqual(0, self.page('/english/reading?view=order&level=Z9').count('is-easier'))

    def test_what_is_next(self):
        self.login_as(self.create_user())
        book = '/english/reading/first-stories'
        self.client.post(book + '/progress', data={'part': 1, 'word': 20})
        self.assertEqual(('Продовжуйте читати', book), self.advised('/english/reading?view=order&level=C1'))
        for part in range(1, 7):
            self.client.post(book + '/progress', data={'part': part, 'finished': 1})
        self.assertEqual(('Далі радимо', '/english/reading/winnie-the-pooh'), self.advised('/english/reading?view=order'))
        self.assertIn('library-step is-done', self.page('/english/reading?view=order'))
        # Read out of order: the next one after it, then those left out.
        for slug, parts in (('othello', 15), ('sense-and-sensibility', 50)):
            for part in range(1, parts + 1):
                self.client.post('/english/reading/{}/progress'.format(slug), data={'part': part, 'finished': 1})
        self.assertEqual('/english/reading/winnie-the-pooh', self.advised('/english/reading?view=order')[1])
        self.assertEqual('/reading/primeres-histories', self.advised('/reading?view=order')[1])  # another language

    def test_the_list(self):
        def slugs(args):
            return [url.split('/')[-1] for url in self.books('/english/reading?' + args)]
        self.assertEqual(['first-stories'], slugs('&level=A1'))
        self.assertEqual(['first-stories'], slugs('&level=A2'))
        self.assertEqual(['rikki-tikki-tavi', 'alice-in-wonderland', 'martin-eden'], slugs('&level=B2'))
        self.assertEqual('sense-and-sensibility', slugs('&sort=length')[-2])
        self.assertEqual(['alice-in-wonderland', 'first-stories'], slugs('&sort=title')[:2])
        self.assertEqual(slugs(''), slugs('&sort=nonsense'))

    def test_search(self):
        for query, slug in (('austen', 'sense-and-sensibility'), ('джейн остін', 'sense-and-sensibility'),
                            ('АЛІСА', 'alice-in-wonderland'),
                            ('шекспір', 'othello'), ('eden london', 'martin-eden'), ('l’última fulla', 'the-last-leaf')):
            self.assertEqual(['/english/reading/' + slug],
                             self.books('/english/reading?q=' + query), query)
        self.assertEqual(['/reading/othello'], self.books('/reading?q=otello'))  # Otel·lo
        # Only in another language.
        self.assertEqual(['/english/reading/sense-and-sensibility'], self.books('/reading?q=sense and'))
        for query in ('dostoevsky', '???', '<script>'):
            self.assertEqual([], self.books('/reading?q=' + query))
        self.assertNotIn('«<script>»', self.client.get('/reading?q=<script>').get_data(as_text=True))
        self.assertEqual(self.books('/reading'), self.books('/reading?q= '))

    def test_hidden_languages_are_not_offered(self):
        self.app.config['LANGUAGE_SECTIONS'] = False
        self.assertEqual([], self.books('/reading?q=sense and'))

    def test_other_languages(self):
        for lang in ('en', 'es', 'fr', 'ca', 'de'):
            for args in ('view=order&level=C1', 'view=order', 'level=C1', 'q=nothing', 'q=sense'):
                body = self.page('/reading?{}&lang={}'.format(args, lang)).split('<footer')[0]
                body = re.sub(r'<script.*?</script>', '', body, flags=re.S)
                self.assertNotRegex(body, '[а-яіїєґ]{3}', (lang, args))
