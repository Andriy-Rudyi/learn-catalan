# flaskblog/tests/test_shelf_books.py
"""The reader of the editors' private shelf (flaskblog/admin/shelf_books.py)."""

import io
import json
import os
import re
import unittest

from PIL import Image

from flaskblog.admin import shelf_books
from flaskblog.langsites import content
from flaskblog.tests.test_shelf import ShelfCase

NAME = 'Auteur - Grammaire progressive du français - Niveau débutant complet - 2019'


def pdf(pages):
    """A PDF of *pages* pages, each a small picture."""
    sheets = [Image.new('RGB', (60, 80), (200, number % 256, 40)) for number in range(pages)]
    out = io.BytesIO()
    sheets[0].save(out, 'PDF', save_all=True, append_images=sheets[1:])
    return out.getvalue()


class ReaderTests(ShelfCase):

    def _data(self, path):
        page = self.client.get('/admin/shelf/read/' + path).get_data(as_text=True)
        return json.loads(re.search(r'id="shelf-book-data">(.*?)</script>', page, re.S).group(1)), page

    def _book(self, pages=130):
        self.login_as(self.create_admin())
        archive = self._zip({'d/' + NAME + '.pdf': pdf(pages), 'd/' + NAME + ' Corrigés.pdf': pdf(3),
                             'd/' + NAME + ' Audio/Track 1.wav': b'one', 'd/' + NAME + ' Audio/Track 2.wav': b'two'})
        self.assertTrue(self._send('débutant.zip', archive).get_json()['done'])
        return 'débutant/' + NAME + '.pdf'

    def test_a_known_book_has_topics_recordings_and_answers(self):
        path = self._book()
        data, page = self._data(path)
        self.assertEqual((130, 1, 3), (data['count'], data['offset'], data['key_count']))
        self.assertEqual(9, data['contents'][0]['page'])
        lesson = data['contents'][0]['lessons'][0]
        self.assertIn(lesson['title'], self.client.get(lesson['url']).get_data(as_text=True).replace('&#39;', "'"))
        self.assertEqual([1, 2], [track['number'] for track in data['tracks']])
        self.assertEqual(9, data['tracks'][1]['page'])
        response = self.client.get(data['tracks'][1]['url'])
        self.assertEqual(b'two', response.data)
        response.close()
        self.assertEqual([10, 6], data['answers'][0])
        self.assertIn('Назвати себе', page)
        # The shelf shows the book once: its answers are not a book of their own.
        shelf = self.client.get('/admin/shelf/').get_data(as_text=True)
        self.assertEqual(1, shelf.count('data-book='))
        self.assertIn('Французька граматика A1.1', shelf)

    def test_pages_are_drawn_once_and_forgotten_with_the_book(self):
        path = self._book()
        data, _page = self._data(path)
        for base in (data['page_url'], data['key_url']):
            response = self.client.get(base.replace('/page/0/', '/page/2/'))
            self.assertEqual((200, 'image/webp'), (response.status_code, response.mimetype))
            self.assertIn('private', response.headers['Cache-Control'])
            self.assertEqual('WEBP', Image.open(io.BytesIO(response.data)).format)
            response.close()
        drawn = os.path.join(self.folder, shelf_books.PAGES)
        self.assertEqual(2, len(os.listdir(drawn)))
        for number in ('0', '131'):
            self.assertEqual(404, self.client.get(data['page_url'].replace('/page/0/', '/page/' + number + '/')).status_code)
        # The pictures are hidden like the unfinished uploads.
        self.assertNotIn(shelf_books.PAGES, self.client.get('/admin/shelf/').get_data(as_text=True))
        inside = os.path.join(shelf_books.PAGES, os.listdir(drawn)[0], 'page-2.webp')
        self.assertEqual(404, self.client.get('/admin/shelf/file/' + inside).status_code)
        self.client.post('/admin/shelf/delete', data={'path': 'débutant'})
        self.assertEqual([], os.listdir(drawn))

    def test_editors_only_may_read(self):
        path = self._book(pages=2)
        self.client.get('/logout')
        for person in (None, self.create_user('reader')):
            if person:
                self.login_as(person)
            for address in ('read/' + path, 'page/1/' + path):
                self.assertEqual(403, self.client.get('/admin/shelf/' + address).status_code, address)

    def test_other_books_and_editions_open_without_topics(self):
        path = self._book(pages=2)
        self.assertTrue(self._send('Інша книга.pdf', pdf(1), folder='Різне').get_json()['done'])
        for each, count in ((path, 2), ('Різне/Інша книга.pdf', 1)):
            data, _page = self._data(each)
            self.assertEqual((count, [], []), (data['count'], data['contents'], data['tracks']))
        self.assertEqual(404, self.client.get('/admin/shelf/read/Немає.pdf').status_code)
        self.assertEqual(404, self.client.get('/admin/shelf/read/' + path.replace('.pdf', ' Audio/Track 1.wav')).status_code)

    def test_a_broken_pdf_says_so(self):
        self.login_as(self.create_admin())
        self._send('Livre.pdf', b'%PDF-1.4 broken', folder='A1')
        page = self.client.get('/admin/shelf/read/A1/Livre.pdf', follow_redirects=True).get_data(as_text=True)
        self.assertIn('не відкривається', page)
        self.assertEqual(404, self.client.get('/admin/shelf/page/1/A1/Livre.pdf').status_code)


class KnownBooksTests(unittest.TestCase):

    def test_the_maps_fit_the_books(self):
        lessons = content.load('fr', 'uk')['grammar']
        for book in shelf_books.known():
            last = book['pages'] - book['offset']
            pages = [page for _title, page, _lessons in book['contents']]
            self.assertEqual(sorted(set(pages)), pages, book['title'])
            self.assertLessEqual(pages[-1], last)
            self.assertLessEqual(max(book['tracks']), last)
            self.assertEqual(sorted(book['answers']), book['answers'])
            numbers = [number for _title, _page, found in book['contents'] for number in found]
            self.assertTrue(all(1 <= number <= len(lessons) for number in numbers))

    def test_topics_lead_to_the_lessons_about_them(self):
        """A lesson added in the middle of the grammar moves the numbers."""
        lessons = content.load('fr', 'uk')['grammar']
        found = {(book['title'][-17:], title): [lessons[number - 1]['title'] for number in numbers]
                 for book in shelf_books.known() for title, _page, numbers in book['contents']}
        for topic, word in (('Дієслово vouloir', 'vouloir'), ('Futur antérieur', 'futur antérieur'),
                            ('Plus-que-parfait', 'plus-que-parfait'), ('Passé simple', 'passé simple'),
                            ('Dont', 'Dont'), ('Прийменник en', 'Прийменник en'),
                            ('Мета', 'De façon à'), ('Бачити; оцінити щось', 'Apercevoir')):
            titles = [title for (_book, name), names in found.items() if name == topic for title in names]
            self.assertTrue(any(word in title for title in titles), (topic, titles))

    def test_names(self):
        self.assertIsNone(shelf_books.recognise('Grammaire progressive - Niveau perfectionnement.pdf'))
        self.assertEqual('B Corrigés.pdf', shelf_books.key_of('B.pdf', ['A Corrigés.pdf', 'B Corrigés.pdf', 'B.pdf']))
        self.assertIsNone(shelf_books.key_of('B Corrigés.pdf', ['B Corrigés.pdf', 'B.pdf']))
        # Several books in one folder: each has its own recordings.
        book = shelf_books.recognise('Grammaire progressive avancé.pdf')
        self.assertEqual({1: 'x/Grammaire progressive avancé Audio/Grammaire B1B2 track 1.mp3'}, shelf_books.recordings(
            book, ['x/Grammaire progressive intermédiaire Audio/Track 01.mp3',
                   'x/Grammaire progressive avancé Audio/Grammaire B1B2 track 1.mp3']))


if __name__ == '__main__':
    unittest.main()
