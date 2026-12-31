"""The news feed (/updates): visitors get the important news in their own
language, the editors every change; the data files are complete."""

import re
import subprocess
from datetime import date, datetime
from unittest import mock

from flaskblog import db, features, updates
from flaskblog.i18n import LANGUAGES
from flaskblog.models import Update
from flaskblog.tests.helpers import AppTestCase

FIRST_CHANGE = 'Початок проєкту: перший коміт'
LOGGED = 'Сторінка «Новини»: усі оновлення для редакторів'
THE_PAGE = 'Новини сайту'  # the oldest of the news shown
CYRILLIC = re.compile('[а-яіїєґ]', re.I)


class NewsDataTests(AppTestCase):

    def test_news_in_every_language(self):
        for item in updates.load_news():
            date.fromisoformat(item['date'])
            self.assertIn(item.get('feature', 'faq'), features.BY_KEY)
            for part in ('title', 'text'):
                self.assertEqual(set(LANGUAGES), set(item[part]), item)
                for lang, text in item[part].items():
                    self.assertTrue(text.strip(), item)
                    self.assertEqual(lang == 'uk', bool(CYRILLIC.search(text)), text)

    def test_links_open(self):
        for path in {item['path'] for item in updates.load_news() if 'path' in item}:
            self.assertIn(self.client.get(path).status_code, (200, 302), path)

    def test_log_lines(self):
        log = updates.load_log()
        self.assertEqual(('2024-07-21', '3836edb', FIRST_CHANGE), log[0])
        self.assertGreater(len(log), 430)
        for line in log:
            self.assertEqual(3, len(line), line)
            date.fromisoformat(line[0])
            self.assertTrue(line[2].strip(), line)
        commits = [commit for _day, commit, _text in log if commit]
        self.assertEqual(len(commits), len(set(commits)))


class NewsPageTests(AppTestCase):

    def _page(self, url='/updates'):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code)
        return response.get_data(as_text=True)

    def _all_pages(self, view=''):
        text, number = '', 1
        while True:
            page = self._page('/updates?page={}{}'.format(number, view))
            text += page
            if 'page={}'.format(number + 1) not in page:
                return text
            number += 1

    def test_visitors_see_only_the_important_news(self):
        text = self._all_pages()
        self.assertIn(THE_PAGE, text)
        self.assertNotIn(LOGGED, text)
        self.assertNotIn('Усі оновлення', text)
        self.login_as(self.create_user())
        self.assertNotIn(LOGGED, self._all_pages('&view=all'))

    def test_editors_see_everything_or_the_visitors_view(self):
        self.login_as(self.create_admin())
        text = self._all_pages()
        self.assertIn(LOGGED, text)
        self.assertIn(THE_PAGE, text)
        text = self._all_pages('&view=news')
        self.assertNotIn(LOGGED, text)
        self.assertIn(THE_PAGE, text)

    def test_nothing_older_than_the_page(self):
        db.session.add(Update(title='Давнє', content='Давнє', date_posted=datetime(2024, 8, 22)))
        db.session.commit()
        self.login_as(self.create_admin())
        for view in ('', '&view=news'):
            text = self._all_pages(view)
            for old in (FIRST_CHANGE, 'Сайт відкрито', 'Давнє', '27.12.2026'):
                self.assertNotIn(old, text)

    def test_newest_first(self):
        days = re.findall(r'<time datetime="([\d-]+)"', self._all_pages())
        self.assertEqual(sorted(days, reverse=True), days)
        self.assertEqual('2026-12-28', days[-1])

    def test_no_news_of_a_part_switched_off(self):
        item = {'date': '2027-01-01', 'feature': 'translator',
                'title': {'uk': 'Новина перекладача'}, 'text': {'uk': 'Текст'}}
        with mock.patch.object(updates, 'load_news', return_value=[item]):
            self.assertIn('Новина перекладача', self._page())
            features.set_override('translator', False)
            self.assertNotIn('Новина перекладача', self._page())

    def test_every_language(self):
        for lang in set(LANGUAGES) - {'uk'}:
            self.client.get('/catalan/?lang=' + lang)
            main = self._all_pages().replace('Українська', '')
            for body in re.findall(r'<main.*?</main>', main, re.S):
                self.assertIsNone(CYRILLIC.search(body), lang)

    def test_news_posted_in_the_admin_panel(self):
        db.session.add(Update(title='Оголошення', content='<b>Жирне</b>', date_posted=datetime(2027, 1, 1)))
        db.session.commit()
        self.assertIn('<b>Жирне</b>', self._page())

    def test_in_the_menu_and_the_sitemap(self):
        self.assertIn('href="/updates"', self._page('/'))
        self.assertIn('href="/updates"', self._page('/english/'))
        self.assertIn('/updates', self._page('/sitemap.xml'))

    def test_a_page_past_the_end(self):
        self.assertEqual(404, self.client.get('/updates?page=999').status_code)


class UnloggedCommitsTests(AppTestCase):

    def setUp(self):
        super().setUp()
        updates.unlogged_commits.cache_clear()
        self.addCleanup(updates.unlogged_commits.cache_clear)

    def test_only_commits_without_a_line(self):
        known, with_a_line, new = '3836edb' + '0' * 33, 'a' * 40, 'b' * 40
        answers = [[with_a_line], ['2024-07-21\t{}\tInitial commit'.format(known),
                                   '2027-01-01\t{}\tNews'.format(with_a_line),
                                   '2027-01-02\t{}\tA fix'.format(new)]]
        with mock.patch.object(updates, '_git', side_effect=answers):
            self.assertEqual([('2027-01-02', 'bbbbbbb', 'A fix')], updates.unlogged_commits())

    def test_no_git(self):
        for error in (FileNotFoundError(), subprocess.CalledProcessError(128, 'git')):
            updates.unlogged_commits.cache_clear()
            with mock.patch.object(updates, '_git', side_effect=error):
                self.assertEqual([], updates.unlogged_commits())
