# flaskblog/tests/test_admin_panel.py
"""The admin panel's menu, home page, lists and forms (templates/admin)."""

import re
from datetime import datetime

from flaskblog import db
from flaskblog.admin.routes import GROUPS
from flaskblog.i18n.en import MESSAGES as EN
from flaskblog.models import (EMAIL_ACCEPTED, Comment, FeatureFlag, GrammarUnit, Post, SiteSuggestion,
                              TeacherProfile, User, UserWord)
from flaskblog.tests.helpers import AppTestCase


class PanelTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.admin = self.create_admin()
        self.reader = self.create_user('reader')
        self.login_as(self.admin)

    def _page(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        return response.get_data(as_text=True)

    def _post(self, **fields):
        post = Post(title='Артиклі', content='Текст', user_id=self.admin.id, **fields)
        db.session.add(post)
        db.session.commit()
        return post

    def test_the_menu_has_groups_and_marks_the_page(self):
        page = self._page('/admin/word/')
        for group in GROUPS:
            self.assertIn('<h2>{}</h2>'.format(group), page)
            self.assertIn(group, EN)
        self.assertEqual(['/admin/word/'], re.findall(r'class="admin-link" href="([^"]+)" aria-current="page"', page))
        page = self._page('/admin/word/?lang=en')
        self.assertIn('<h2>Lessons and dictionary</h2>', page)

    def test_home_counts_what_waits(self):
        db.session.add(SiteSuggestion(user_id=self.reader.id, kind='book', title='x'))
        db.session.add(SiteSuggestion(user_id=self.reader.id, kind='book', title='y',
                                      status=SiteSuggestion.REJECTED))
        db.session.add(FeatureFlag(key='teachers', enabled=True))
        db.session.add(TeacherProfile(user_id=self.reader.id, name='x', kind='tutor', headline='x', about='x',
                                      teaches=',ca,', speaks=',uk,', price=10))
        self._post()
        page = self._page('/admin/')
        self.assertIn('<a href="/suggestions" class="some"><strong>1</strong>', page)
        self.assertIn('<a href="/teachers/review" class="some"><strong>1</strong>', page)
        self.assertIn('<a href="/translate/"><strong>0</strong>', page)
        self.assertRegex(page, r'(?s)href="/admin/user/">(?:(?!</li>).)*<b>2</b>')
        FeatureFlag.query.one().enabled = False
        db.session.commit()
        self.assertNotIn('/teachers/review', self._page('/admin/'))

    def test_only_editors_see_the_home_page(self):
        self.client.get('/logout')
        self.assertEqual(403, self.client.get('/admin/').status_code)
        self.login_as(self.reader)
        self.assertEqual(403, self.client.get('/admin/').status_code)

    def test_accounts_without_their_secrets(self):
        self.reader.email_confirmed_at = EMAIL_ACCEPTED
        self.admin.email_confirmed_at = datetime(2026, 12, 1, 9, 5, 33)
        db.session.commit()
        page = self._page('/admin/user/')
        self.assertNotIn(self.reader.password, page)
        self.assertIn('без перевірки', page)
        self.assertIn('01.12.2026 09:05', page)
        self.assertNotIn('/admin/user/new/', page)
        self.assertNotIn(self.admin.username + '</a>', self._page('/admin/user/?search=reader'))
        edit = '/admin/user/edit/?id={}'.format(self.reader.id)
        page = self._page(edit)
        for field in ('password', 'posts', 'saved_words', 'ai_keys', 'notes', 'comments'):
            self.assertNotIn('name="{}"'.format(field), page)

    def test_saving_an_account_keeps_what_is_its_own(self):
        db.session.add(UserWord(user_id=self.reader.id, term='casa', translation='дім'))
        db.session.commit()
        password = self.reader.password
        self.client.post('/admin/user/edit/?id={}'.format(self.reader.id), data={
            'username': 'renamed', 'email': self.reader.email, 'image_file': 'default.jpg'})
        user = db.session.get(User, self.reader.id)
        self.assertEqual(('renamed', password, 1), (user.username, user.password, len(user.saved_words)))

    def test_a_post_can_be_created(self):
        response = self.client.post('/admin/post/new/', data={
            'title': 'Новий допис', 'content': 'Текст', 'author': str(self.admin.id)})
        self.assertEqual(302, response.status_code)
        post = Post.query.one()
        self.assertEqual((self.admin.id, 'novii-dopis'), (post.user_id, post.slug))

    def test_a_comment_names_its_author_and_post(self):
        post = self._post()
        comment = Comment(text='Дякую', user_id=self.reader.id, post_id=post.id)
        db.session.add(comment)
        db.session.commit()
        page = self._page('/admin/comment/')
        self.assertIn('data-label="Допис">Артиклі</td>', page)
        self.assertIn('reader</td>', page)
        self.client.post('/admin/comment/edit/?id={}'.format(comment.id), data={
            'text': 'Дуже дякую', 'date_posted': '2026-12-01 10:00:00', 'author': str(self.reader.id),
            'post': str(post.id)})
        self.assertEqual('Дуже дякую', Comment.query.one().text)

    def test_a_record_is_opened_and_headed_by_its_name(self):
        unit = GrammarUnit(number=1, title='ser та estar', slug='ser', section='x', explanation='x')
        db.session.add(unit)
        db.session.commit()
        page = self._page('/admin/grammarunit/')
        self.assertRegex(page, r'<a href="/admin/grammarunit/edit/\?id={}[^"]*">ser та estar</a>'.format(unit.id))
        self.assertRegex(self._page('/admin/grammarunit/edit/?id={}'.format(unit.id)),
                         r'(?s)<h1>.*Уроки граматики</a> ser та estar</h1>')

    def test_a_name_is_escaped(self):
        self.reader.username = '<b>x</b>'
        db.session.commit()
        self.assertNotIn('<b>x</b>', self._page('/admin/user/'))
        self.assertNotIn('<b>x</b>', self._page('/admin/user/edit/?id={}'.format(self.reader.id)))
