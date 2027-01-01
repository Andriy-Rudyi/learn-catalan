"""The list of lessons and the home, the same for every language
(flaskblog/lesson_list.py, flaskblog/language_home.py)."""

import html
import re

from flaskblog import db, sites
from flaskblog.grammar import service as grammar_service
from flaskblog.langsites import content
from flaskblog.lesson_list import LEVELS
from flaskblog.models import GrammarUnit
from flaskblog.tests.helpers import AppTestCase

PARTS = ('grammar', 'vocabulary', 'phonetics', 'writing', 'course')
CYRILLIC = re.compile('[а-яіїєґА-ЯІЇЄҐ]')


class LessonListTests(AppTestCase):

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        db.session.commit()
        self.lists = ['/grammar', '/phonetics']
        for site in sites.SECTIONS:
            self.lists += ['/{}/{}'.format(site.slug, part) for part in PARTS if content._read(site.code).get(part)]

    def body(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    @staticmethod
    def rows(body):
        """[(address, number)] of the lessons shown."""
        return re.findall(r'(?s)list-group-item-action"[^>]* href="([^"]+)">.*?class="unit-number">(\d+)<', body)

    def test_the_same_choice_on_every_list(self):
        for url in self.lists:
            body = self.body(url)
            self.assertIn('за темою</a>', body, url)
            self.assertIn('href="{}?sort=topic"'.format(url), body, url)
            levels = re.findall(r'href="{}\?level=(\w\w)"'.format(re.escape(url)), body)
            self.assertEqual(sorted(levels, key=LEVELS.index), levels, url)
            self.assertNotEqual(1, len(levels), url)
            numbers = [int(number) for _address, number in self.rows(body)]
            self.assertEqual(list(range(1, len(numbers) + 1)), numbers, url)
            # Every link to a level from before (#B1) still has its place.
            for level in levels:
                self.assertEqual(1, body.count(' id="{}"'.format(level)), (url, level))

    def test_levels_and_topics_show_every_lesson_once(self):
        for url in self.lists:
            everything = self.body(url)
            rows = self.rows(everything)
            self.assertEqual(sorted(rows), sorted(self.rows(self.body(url + '?sort=topic'))), url)
            levels = re.findall(r'href="{}\?level=(\w\w)"'.format(re.escape(url)), everything)
            if levels:
                by_level = [row for level in levels for row in self.rows(self.body('{}?level={}'.format(url, level)))]
                self.assertEqual(len(by_level), len(set(by_level)), url)
                self.assertLessEqual(set(by_level), set(rows), url)
                badges = len(re.findall(r'text-body-secondary">[ABC][12]</span>', everything))
                self.assertEqual(badges, len(by_level), url)

    def test_a_link_opens_its_lesson(self):
        for url in ('/grammar?level=B1', '/spanish/grammar?level=B1&sort=topic', '/phonetics?level=A2'):
            address, number = self.rows(self.body(url))[0]
            lesson = self.body(address)
            self.assertIn('unit-number-big">{}<'.format(number), lesson, url)
            self.assertIn('>{}</span>'.format(url.split('level=')[1][:2]), lesson, url)

    def test_each_choice_keeps_the_other(self):
        for url in ('/grammar', '/english/grammar'):
            body = self.body(url + '?level=B1&sort=topic')
            self.assertIn('href="{}?level=A2&sort=topic"'.format(url), body)
            self.assertIn('href="{}?level=B1"'.format(url), body)
            self.assertIn('href="{}?sort=topic"'.format(url), body)
            self.assertEqual({'B1'}, set(re.findall(r'text-body-secondary">([ABC][12])</span>', body)))

    def test_unknown_choice_shows_everything(self):
        for url in ('/grammar', '/french/grammar'):
            self.assertEqual(self.rows(self.body(url)), self.rows(self.body(url + '?level=Z9&sort=nonsense')))

    def test_every_lesson_has_a_topic_with_its_translations(self):
        """A new lesson needs "section", the Ukrainian name of its topic: one
        of those in use, or a new one with its translations in i18n."""
        from flaskblog.i18n.en import MESSAGES
        from flaskblog.lesson_list import NO_TOPIC
        for site in sites.SECTIONS:
            for part in PARTS:
                for lesson in content._read(site.code).get(part, ()):
                    topic = lesson.get('section')
                    name = (site.code, part, lesson.get('title') or lesson.get('ca', {}).get('title'), topic)
                    self.assertTrue(topic and topic != NO_TOPIC, name)
                    self.assertIn(topic, MESSAGES, name)

    def test_topics_in_the_visitors_language(self):
        for lang in ('en', 'fr', 'ca', 'de'):
            for url in ('/phonetics', '/spanish/grammar', '/english/vocabulary', '/ukrainian/writing', '/french/course'):
                body = self.body('{}?sort=topic&lang={}'.format(url, lang))
                headings = re.findall(r'<h3>(.*?) <span class="small text-muted">', body)
                self.assertTrue(headings, url)
                self.assertFalse([name for name in headings if CYRILLIC.search(name)], (url, lang))

    def test_the_line_under_the_title(self):
        unit = GrammarUnit.query.filter_by(number=1).one()
        self.assertRegex(self.body('/grammar/' + unit.slug), r'Граматика, <span lang="ca">Català</span>: ' + unit.section)
        self.assertRegex(self.body('/english/grammar/1'),
                         r'Граматика, <span lang="en">English</span>: Іменник, артикль, прикметник')
        self.assertRegex(self.body('/phonetics/naholos'), r'Фонетика, <span lang="ca">Català</span>: Наголос і склад')

    def test_catalan_phonetics_has_what_the_others_have(self):
        for url in ('/phonetics/naholos', '/spanish/phonetics/3'):
            body = self.body(url)
            self.assertIn('class="btn-record', body, url)
            self.assertIn('record-compare.js', body, url)
            self.assertIn('href="{}/pdf"'.format(url), body, url)
            self.assertIn('id="toggle-answers"', body, url)
        self.assertIn('/phonetics/pdf', self.body('/phonetics'))


class LanguageHomeTests(AppTestCase):

    def test_every_language_has_the_same_home(self):
        words = {'catalan': 'каталонську', 'ukrainian': 'українську', 'english': 'англійську', 'spanish': 'іспанську',
                 'french': 'французьку', 'german': 'німецьку'}
        for site in sites.SITES:
            body = html.unescape(self.client.get('/{}/'.format(site.slug)).get_data(as_text=True))
            self.assertIn('<h1>Вивчайте {}'.format(words[site.slug]), body)
            self.assertIn('>{}</p>'.format(site.native), body)
            self.assertIn('Розпочати навчання', body)
            self.assertIn('Почати з вимови', body)
            self.assertIn('Створити акаунт', body)
            cards = re.findall(r'(?s)class="feature-card".*?<h3>([^<]+)</h3>\s*<p>([^<]+)</p>', body)
            self.assertLessEqual({'Граматика', 'Словник', 'Дієвідміна', 'Фонетика', 'Читання'},
                                 {name for name, _about in cards}, site.slug)
            self.assertTrue(all(about.strip() for _name, about in cards), site.slug)

    def test_the_cards_follow_the_switches(self):
        from unittest import mock
        from flaskblog import features
        real = features.enabled
        with mock.patch.object(features, 'enabled', lambda key: key not in ('translator', 'course_c1') and real(key)):
            body = self.client.get('/catalan/').get_data(as_text=True)
        cards = re.findall(r'class="feature-card" href="([^"]+)"', body)
        self.assertIn('/grammar', cards)
        self.assertNotIn('/translator', cards)
        self.assertNotIn('/c1', cards)
