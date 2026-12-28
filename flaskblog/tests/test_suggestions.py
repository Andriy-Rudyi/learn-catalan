"""Proposing a book, a video, a lesson or anything else (/suggest) and the
editors' list of proposals (/suggestions)."""

import re

from flaskblog import db
from flaskblog.models import SiteSuggestion, User
from flaskblog.suggestions import routes
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users import accounts


class SuggestTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()

    def send(self, url='/suggest', **data):
        data = dict({'kind': 'book', 'lang': 'ca', 'title': 'Mirall trencat'}, **data)
        return self.client.post(url, data=data, follow_redirects=True).get_data(as_text=True)

    def test_a_visitor_logs_in_first(self):
        self.assertIn('href="/suggest"', self.client.get('/').get_data(as_text=True))
        response = self.client.get('/suggest')
        self.assertEqual(302, response.status_code)
        self.assertIn('/login?next=%2Fsuggest', response.headers['Location'])
        self.client.post('/suggest', data={'kind': 'book', 'title': 'x'})
        self.assertEqual(0, SiteSuggestion.query.count())

    def test_every_kind(self):
        self.login_as(self.user)
        for kind in ('book', 'video', 'lesson', 'other'):
            self.assertIn('Дякуємо!', self.send(kind=kind, title='Title ' + kind))
        page = self.client.get('/suggest').get_data(as_text=True)
        for item in SiteSuggestion.query:
            self.assertEqual((self.user.id, 'open', 'ca'), (item.user_id, item.status, item.lang))
            self.assertIn('Title ' + item.kind, page)
        self.assertEqual(4, page.count('На розгляді'))

    def test_what_is_refused(self):
        self.login_as(self.user)
        for wrong in ({'title': '  '}, {'title': 'x' * 201}, {'kind': 'car'}, {'lang': 'xx'},
                      {'details': 'x' * 2001}, {'link': 'javascript://a.b/%0Aalert(1)'},
                      {'link': 'nothing'}, {'link': 'https://[bad'}, {'link': 'two words.com'}):
            self.assertNotIn('Дякуємо!', self.send(**wrong), wrong)
        self.assertEqual(0, SiteSuggestion.query.count())

    def test_link_without_https_and_text_is_escaped(self):
        self.login_as(self.user)
        page = self.send(link='youtube.com/watch?v=1', lang='', details='<script>bad()</script>')
        self.assertIn('href="https://youtube.com/watch?v=1"', page)
        self.assertNotIn('<script>bad()', page)
        self.assertIsNone(SiteSuggestion.query.one().lang)

    def test_only_so_many_a_day(self):
        self.login_as(self.user)
        for number in range(routes.PER_DAY):
            db.session.add(SiteSuggestion(user_id=self.user.id, kind='book', title=str(number)))
        db.session.commit()
        self.assertIn('Спробуйте завтра', self.send())
        self.assertEqual(routes.PER_DAY, SiteSuggestion.query.count())

    def test_from_a_section(self):
        self.assertIn('href="/suggest?section=ukrainian"', self.client.get('/ukrainian/').get_data(as_text=True))
        self.login_as(self.user)
        page = self.client.get('/suggest?section=ukrainian').get_data(as_text=True)
        self.assertIn('<option selected value="uk">', page)
        self.assertIn('class="lc-logo" href="/ukrainian/"', page)
        self.assertEqual(200, self.client.get('/suggest?section=nowhere').status_code)
        self.send('/suggest?section=ukrainian', lang='uk')
        self.assertEqual('uk', SiteSuggestion.query.one().lang)

    def test_sections_switched_off(self):
        self.app.config['LANGUAGE_SECTIONS'] = False
        self.login_as(self.user)
        page = self.client.get('/suggest?section=ukrainian').get_data(as_text=True)
        self.assertIn('<option selected value="ca">', page)
        self.assertNotIn('value="uk"', page)

    def test_no_cyrillic_in_other_languages(self):
        self.login_as(self.user)
        self.send()
        for lang in ('en', 'es', 'fr', 'ca', 'de'):
            for data in (None, {'link': 'nothing'}):
                url = '/suggest?lang=' + lang
                page = (self.client.post(url, data=data) if data else self.client.get(url)).get_data(as_text=True)
                self.assertIsNone(re.search('[а-яіїєґ]', page.split('<main', 1)[-1], re.I), lang)

    def test_others_do_not_see_it_and_it_goes_with_the_account(self):
        self.login_as(self.user)
        self.send()
        self.client.get('/logout')
        self.login_as(self.create_user('other'))
        self.assertNotIn('Mirall trencat', self.client.get('/suggest').get_data(as_text=True))
        accounts.delete_account(db.session.get(User, self.user.id))
        self.assertEqual(0, SiteSuggestion.query.count())


class ReviewTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.item = SiteSuggestion(user_id=self.user.id, kind='video', title='Un vídeo')
        db.session.add(self.item)
        db.session.commit()

    def test_only_editors(self):
        self.assertEqual(302, self.client.get('/suggestions').status_code)
        self.login_as(self.user)
        self.assertEqual(403, self.client.get('/suggestions').status_code)
        self.assertEqual(403, self.client.post('/suggestions/{}/accept'.format(self.item.id)).status_code)
        self.assertEqual('open', self.item.status)
        self.assertNotIn('href="/suggestions"', self.client.get('/').get_data(as_text=True))

    def test_decisions(self):
        self.login_as(self.create_admin())
        self.assertIn('<span class="beta-badge">1</span>', self.client.get('/').get_data(as_text=True))
        page = self.client.get('/suggestions').get_data(as_text=True)
        self.assertIn('Un vídeo', page)
        self.assertIn(self.user.username, page)
        for action, status in (('accept', 'accepted'), ('reopen', 'open'), ('reject', 'rejected')):
            self.client.post('/suggestions/{}/{}'.format(self.item.id, action))
            self.assertEqual(status, db.session.get(SiteSuggestion, self.item.id).status)
        self.assertNotIn('Un vídeo', self.client.get('/suggestions').get_data(as_text=True))
        self.assertIn('Un vídeo', self.client.get('/suggestions?status=rejected').get_data(as_text=True))
        self.assertEqual(404, self.client.post('/suggestions/999/accept').status_code)
        for lang in ('en', 'es', 'fr', 'ca', 'de'):
            page = self.client.get('/suggestions?status=rejected&lang=' + lang).get_data(as_text=True)
            self.assertIsNone(re.search('[а-яіїєґ]', page.split('<main', 1)[-1], re.I), lang)


class CsrfTests(AppTestCase):
    """The forms carry the token the real site asks for."""

    def setUp(self):
        super().setUp()
        self.admin = self.create_admin()
        self.app.config['WTF_CSRF_ENABLED'] = True

    def token(self, url):
        page = self.client.get(url).get_data(as_text=True)
        return re.search('name="csrf_token"[^>]*value="([^"]+)"', page).group(1)

    def test_with_and_without_the_token(self):
        self.client.post('/login', data={'email': self.admin.email, 'password': 'secret',
                                         'csrf_token': self.token('/login')})
        data = {'kind': 'lesson', 'lang': 'ca', 'title': 'Pronoms febles'}
        page = self.client.post('/suggest', data=data).get_data(as_text=True)
        self.assertIn('форма застаріла', page)
        self.assertEqual(0, SiteSuggestion.query.count())
        self.client.post('/suggest', data=dict(data, csrf_token=self.token('/suggest')))
        item = SiteSuggestion.query.one()
        address = '/suggestions/{}/accept'.format(item.id)
        self.client.post(address)
        self.assertEqual('open', item.status)
        self.client.post(address, data={'csrf_token': self.token('/suggestions')})
        db.session.refresh(item)
        self.assertEqual('accepted', item.status)
