# flaskblog/tests/test_admin_languages.py
"""The admin panel in the language of the page: Flask-Admin's own words, our
pages and the names in their data files."""

import json
import os
import re
import unittest

from flaskblog import db, features
from flaskblog.admin import books_view, map_view, names, panel, shelf_books
from flaskblog.i18n import LANGUAGES
from flaskblog.i18n.en import MESSAGES as EN
from flaskblog.models import FeatureFlag, Update, Word
from flaskblog.tests.test_i18n import CYRILLIC, cyrillic_snippets
from flaskblog.tests.test_shelf import ShelfCase
from flaskblog.tests.test_shelf_books import NAME, pdf


class AdminLanguageTests(ShelfCase):

    def setUp(self):
        super().setUp()
        self.admin = self.create_admin()
        self.login_as(self.admin)

    def _page(self, url, **kwargs):
        response = self.client.get(url, **kwargs)
        self.assertEqual(200, response.status_code, url)
        # The language links name Ukrainian in Ukrainian, like the site's menu;
        # the map has the languages' own names.
        return response.get_data(as_text=True).replace('Українська', '').replace(
            json.dumps('Українська')[1:-1], '')

    def _addresses(self):
        for view in self.app.extensions['admin'][0]._views:
            table = isinstance(view, panel.PanelView)
            with self.app.test_request_context():
                yield view.get_url('{}.{}'.format(view.endpoint, 'index_view' if table else 'index'))
                if table and view.can_create:
                    yield view.get_url('{}.create_view'.format(view.endpoint))
        yield '/admin/user/edit/?id={}'.format(self.admin.id)

    def test_no_page_has_ukrainian_left(self):
        addresses = list(self._addresses())
        self.assertGreater(len(addresses), 25)
        for lang in LANGUAGES:
            if lang == 'uk':
                continue
            self.client.get('/?lang=' + lang)
            for url in addresses:
                body = self._page(url)
                # What is in a <script> as JSON is escaped.
                body = re.sub(r'\\u([0-9a-f]{4})', lambda found: chr(int(found.group(1), 16)), body)
                self.assertEqual([], cyrillic_snippets(body), (lang, url))
                self.assertIn('document.documentElement.lang = "{}"'.format(lang), body, url)

    def test_flask_admins_words(self):
        db.session.add(Update(title='x', content='y'))
        db.session.commit()
        for lang, words in (('uk', ('на сторінці', 'Створити', 'Опубліковано', 'З вибраними')),
                            ('en', ('per page', 'Create', 'Published', 'With selected')),
                            ('ca', ('per pàgina', 'Crea', 'Publicat', 'Amb els seleccionats'))):
            page = self._page('/admin/update/?lang=' + lang)
            for word in words:
                self.assertIn(word, page, lang)
        self.assertIn('Vols suprimir aquest registre?', page)

    def test_filters_search_and_messages(self):
        self.client.get('/?lang=ca')
        page = self._page('/admin/word/')
        self.assertIn('placeholder="Paraula"', page)
        filters = json.loads(re.search(r'id="filter-groups-data"[^>]*>(.*?)</div>', page, re.S).group(1))
        self.assertIn('Nivell', filters)
        self.assertIn('conté', [item['operation'] for item in filters['Nivell']])
        response = self.client.post('/admin/update/new/', data={'title': 'x', 'content': 'y'}, follow_redirects=True)
        self.assertIn('S’ha creat el registre.', response.get_data(as_text=True))
        response = self.client.post('/admin/update/new/', data={'title': '', 'content': 'y'})
        self.assertIn('Aquest camp és obligatori.', response.get_data(as_text=True))
        response = self.client.post('/admin/update/action/', data={
            'action': 'delete', 'rowid': str(Update.query.one().id)}, follow_redirects=True)
        self.assertIn('S’ha suprimit el registre.', response.get_data(as_text=True))

    def test_the_language_links(self):
        page = self._page('/admin/word/?search=casa')
        self.assertIn('href="/admin/word/?search=casa&amp;lang=ca"', page)
        # The language stays with the page, not with its links.
        page = self._page('/admin/word/?search=casa&lang=ca')
        self.assertNotIn('lang=ca&amp;', page)
        self.assertIn('Paraules', self._page('/admin/word/'))

    def test_the_switches(self):
        self.client.get('/?lang=en')
        response = self.client.post('/admin/features/', data={'key': 'reading', 'state': 'off'}, follow_redirects=True)
        self.assertIn('“Reading” is now off.', response.get_data(as_text=True))
        self.assertEqual(1, FeatureFlag.query.count())

    def test_the_map(self):
        db.session.add(Word(term='xiquet', slug='xiquet', translation='хлопчик', variety='valencian', level='A1'))
        db.session.commit()
        for lang, place, variety in (('en', 'Ukraine: Polissia', 'Valencian'), ('ca', 'Ucraïna: Polèsia', 'Valencià'),
                                     ('fr', 'Ukraine: Polissia', 'Valencian')):
            page = self._page('/admin/map/?lang=' + lang)
            data = json.loads(re.search(r'id="map-data">(.*?)</script>', page, re.S).group(1))
            self.assertEqual(place, data['places']['UA-NORTH']['name'])
            found = {item['key']: item for item in data['languages'][0]['varieties']}
            self.assertEqual(variety, found['ca:valencian']['name'])
            self.assertEqual(1, found['ca:valencian']['words'][0]['count'])

    def test_the_books(self):
        page = self._page('/admin/books/?lang=en')
        self.assertIn('<strong>The Hobbit</strong>', page)
        self.assertEqual(1, page.count('The Hobbit'))  # not again as the original title
        self.assertIn('in Spain 2054', page)
        page = self._page('/admin/books/?lang=ca')
        self.assertIn('<strong>El hòbbit</strong>', page)
        self.assertIn('a Espanya 2054', page)

    def test_the_shelf(self):
        self.client.get('/?lang=ca')
        self.assertIn('Prestatge privat', self._page('/admin/shelf/'))
        self.assertIn('El fitxer és buit', self._send('Livre.pdf', b'').get_json()['error'])
        self.assertTrue(self._send(NAME + '.pdf', pdf(130), folder='A1').get_json()['done'])
        page = self._page('/admin/shelf/read/A1/' + NAME + '.pdf')
        data = json.loads(re.search(r'id="shelf-book-data">(.*?)</script>', page, re.S).group(1))
        self.assertEqual('Pàgina {number}', data['words']['page'])
        self.assertEqual('Dir el nom, la nacionalitat i la professió', data['contents'][0]['title'])
        self.assertEqual([], cyrillic_snippets(json.dumps(data, ensure_ascii=False)))


class CompleteTests(unittest.TestCase):

    def test_flask_admin_uses_our_words(self):
        """panel.py replaced gettext before Flask-Admin's modules took it."""
        from flask_admin.model import base  # here: flaskblog must come first
        self.assertIs(panel._panel_text, base.gettext)

    def test_every_label_and_switch_is_translated(self):
        texts = set(panel.WORDS.values()) | {label.text for label in panel.LABELS.values()}
        for feature in features.FEATURES:
            texts |= {feature.label, feature.description}
        self.assertEqual([], sorted(text for text in texts if text not in EN))

    def test_every_name_in_the_data_is_translated(self):
        texts = {place['name'] for place in map_view.regions()['places'].values()}
        for varieties in map_view.regions()['varieties'].values():
            for variety in varieties.values():
                texts |= {variety['name'], variety.get('note', '')}
                texts |= {title for _page, title in variety.get('lessons', ())}
        with open(books_view.LIST, encoding='utf-8') as handle:
            for book in json.load(handle):
                texts |= {book.get(key, '') for key in ('title', 'author', 'language', 'note')}
        for book in shelf_books.known():
            texts |= {book['title']} | {title for title, _page, _lessons in book['contents']}
        table = names.load()
        self.assertEqual([], sorted(text for text in texts if CYRILLIC.search(text) and text not in table))
        self.assertEqual([], sorted(set(table) - texts))  # no line is left behind either
        for text, found in table.items():
            for lang in ('en', 'ca'):
                self.assertTrue(found[lang], (text, lang))
                self.assertIsNone(CYRILLIC.search(found[lang]), (text, lang))

    def test_the_scripts_have_no_words_of_their_own(self):
        static = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')
        for name in ('language-map.js', 'shelf-book.js', 'admin.css'):
            with open(os.path.join(static, name), encoding='utf-8') as handle:
                self.assertIsNone(CYRILLIC.search(handle.read()), name)


if __name__ == '__main__':
    unittest.main()
