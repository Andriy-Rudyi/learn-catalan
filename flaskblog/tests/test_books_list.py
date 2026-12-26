# flaskblog/tests/test_books_list.py
"""The list of planned books (flaskblog/admin/books_view.py): titles only, on
the test site only and for the editors only, with copyright warnings."""

import unittest

from flaskblog.admin import books_view
from flaskblog.langsites import reading
from flaskblog.tests.helpers import AppTestCase
from flaskblog.tests.test_shelf import ShelfCase


class BooksPageTests(ShelfCase):

    def test_editors_only(self):
        self.assertNotEqual(200, self.client.get('/admin/books/').status_code)
        self.login_as(self.create_user('reader'))
        self.assertEqual(403, self.client.get('/admin/books/').status_code)

    def test_page(self):
        self.login_as(self.create_admin())
        page = self.client.get('/admin/books/').get_data(as_text=True)
        for title in ('Аліса в Країні Чудес', 'Гобіт', 'Пігмаліон'):
            self.assertIn(title, page)
        hobbit = page.split('<strong>Гобіт</strong>')[1].split('</tr>')[0]
        self.assertIn('⚠ Публікувати ще не можна', hobbit)
        self.assertIn('в Іспанії 2054', hobbit)
        alice = page.split('<strong>Аліса в Країні Чудес</strong>')[1].split('</tr>')[0]
        self.assertIn('вільна', alice)
        self.assertNotIn('⚠', alice)
        self.assertIn('href="/english/reading/alice-in-wonderland"', alice)
        self.assertIn('/admin/books/', self.client.get('/admin/').get_data(as_text=True))


class MainSiteTests(AppTestCase):

    def test_not_on_the_main_site(self):
        self.login_as(self.create_admin())
        self.assertEqual(404, self.client.get('/admin/books/').status_code)


class CopyrightTests(unittest.TestCase):

    def test_states(self):
        def state(year, **book):
            return books_view.row(book, year).state
        self.assertEqual('free', state(2026))  # Homer
        self.assertEqual('closed', state(2099, living=True))
        shaw = dict(died=1950, published=1913)
        self.assertEqual(['closed', 'partly', 'partly', 'free'],
                         [state(year, **shaw) for year in (2020, 2021, 2030, 2031)])
        self.assertEqual('partly', state(2044, died=1950, published=1949))  # "1984": the United States
        self.assertEqual('free', state(2045, died=1950, published=1949))
        self.assertEqual('closed', state(2081, died=2011, published=2008))
        self.assertEqual('free', state(2082, died=2011, published=2008))

    def test_the_list(self):
        rows = books_view.rows(2026)
        titles = [(row.book['title'], row.book['author']) for row in rows]
        self.assertEqual(len(titles), len(set(titles)))
        for row in rows:
            book = row.book
            if row.state == 'free':
                self.assertIn('language', book, book['title'])
            if 'read' in book:
                self.assertEqual('free', row.state)
                self.assertIsNotNone(reading.work('en', book['read']), book['title'])
            self.assertLessEqual({'title', 'original', 'author', 'grade'}, set(book))
            self.assertLessEqual(set(book), {'title', 'original', 'author', 'grade', 'died', 'published',
                                             'living', 'proposed', 'note', 'language', 'texts', 'read'}, book['title'])
            if book.get('published', 0) >= 1900:
                self.assertTrue(book.get('died') or book.get('living'), book['title'])


if __name__ == '__main__':
    unittest.main()
