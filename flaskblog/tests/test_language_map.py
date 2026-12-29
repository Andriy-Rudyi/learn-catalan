# flaskblog/tests/test_language_map.py
"""The map of the languages in the admin panel (/admin/map/)."""

import json
import os
import re

from flaskblog import db, sites
from flaskblog.admin import map_view
from flaskblog.models import Word
from flaskblog.tests.helpers import AppTestCase


class LanguageMapTests(AppTestCase):

    def _languages(self):
        with self.app.test_request_context():
            return {language['code']: language for language in map_view.languages()}

    def _variety(self, key):
        code = key.split(':')[0]
        return next(item for item in self._languages()[code]['varieties'] if item['key'] == key)

    def test_the_page(self):
        self.login_as(self.create_admin())
        page = self.client.get('/admin/map/').get_data(as_text=True)
        for text in ('Карта мов', 'Каталанська', 'Балеарські острови', 'Квебек', 'language-map.js'):
            self.assertIn(str(text), page)
        self.assertIn('/admin/map/', self.client.get('/admin/').get_data(as_text=True))

    def test_the_table_has_every_place(self):
        """Without the map (or a mouse) the table says the same."""
        self.login_as(self.create_admin())
        page = self.client.get('/admin/map/').get_data(as_text=True)
        for name in map_view.regions()['places']:
            self.assertIn('data-place="{}"'.format(name), page)
        for level, name, text in map_view.LEVELS:
            self.assertIn(str(text), page)

    def test_only_the_editor(self):
        self.assertEqual(403, self.client.get('/admin/map/').status_code)
        self.login_as(self.create_user('someone'))
        self.assertEqual(403, self.client.get('/admin/map/').status_code)

    def test_every_language_and_place_is_described(self):
        """The three lists agree: the varieties, the places, their outlines."""
        regions = map_view.regions()
        self.assertEqual({site.code for site in sites.SITES}, set(regions['varieties']))
        known = {'{}:{}'.format(code, key) for code, items in regions['varieties'].items() for key in items}
        spoken = {key for place in regions['places'].values() for key in place['speaks']}
        self.assertEqual(known, spoken)
        with open(os.path.join(self.app.static_folder, 'language-map.json'), encoding='utf-8') as handle:
            outlines = json.load(handle)
        self.assertEqual(set(regions['places']), set(outlines['places']))
        for name, outline in outlines['places'].items():
            self.assertTrue(outline.get('d') or outline.get('at'), name)

    def test_crimea_is_ukraine(self):
        """One outline with the mainland: no border, no place of its own."""
        places = map_view.regions()['places']
        self.assertEqual([], [name for name, place in places.items() if name != 'UA' and (
            'Крим' in place['name'] or {'UA-43', 'UA-40'} & set(place.get('parts', ())))])
        self.assertIn('Крим', places['UA']['name'])
        with open(os.path.join(self.app.static_folder, 'language-map.json'), encoding='utf-8') as handle:
            outline = json.load(handle)['places']['UA']['d']
        # The largest ring of Ukraine reaches the south of Crimea (44.4 N).
        rings = []
        for ring in outline.split('M')[1:]:
            start, steps = ring.rstrip('z').split('l')
            y = [int(re.findall(r'-?\d+', start)[1])]
            for step in re.findall(r'-?\d+', steps)[1::2]:
                y.append(y[-1] + int(step))
            rings.append(y)
        self.assertGreater(max(max(rings, key=len)), 5350)

    def test_every_listed_lesson_opens(self):
        """A lesson renamed or removed must be changed in language_regions.json."""
        self.login_as(self.create_admin())
        listed = map_view.regions()['varieties']
        urls = set()
        for language in self._languages().values():
            for variety in language['varieties']:
                names = listed[language['code']][variety['key'].split(':')[1]].get('lessons', ())
                self.assertEqual(len(names), len(variety['lessons']), variety['key'])
                urls.update(lesson['url'] for lesson in variety['lessons'])
        self.assertTrue(urls)
        for url in urls:
            self.assertEqual(200, self.client.get(url).status_code, url)

    def test_the_links_of_every_part_open(self):
        self.login_as(self.create_admin())
        for language in self._languages().values():
            for part in language['parts']:
                if part['url'] and part['state'] == 'ready':
                    self.assertEqual(200, self.client.get(part['url']).status_code, part['url'])

    def test_levels(self):
        self.assertEqual(map_view.FULL, self._variety('en:british')['level'])  # words and lessons
        self.assertEqual(map_view.SOME, self._variety('fr:quebec')['level'])  # only words
        self.assertEqual(map_view.SOME, self._variety('en:newzealand')['level'])  # only a lesson
        self.assertEqual(map_view.GENERAL, self._variety('en:african')['level'])
        self.assertEqual(map_view.FULL, self._variety('ca:central')['level'])  # what the site teaches

    def test_catalan_words_are_counted_in_the_dictionary(self):
        self.assertEqual(map_view.GENERAL, self._variety('ca:alguerese')['level'])
        db.session.add(Word(term='zzmot', slug='zzmot', variety='alguerese,balearic'))
        db.session.commit()
        variety = self._variety('ca:alguerese')
        self.assertEqual(map_view.SOME, variety['level'])
        self.assertEqual([1], [item['count'] for item in variety['words']])

    def test_a_part_switched_off(self):
        self.app.config['READER'] = False
        part = next(item for item in self._languages()['ca']['parts'] if item['name'] == 'Текст')
        self.assertEqual(('off', None), (part['state'], part['url']))
