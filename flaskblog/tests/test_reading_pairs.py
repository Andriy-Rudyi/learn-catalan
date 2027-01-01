"""Reading a book together (flaskblog/reader/pairs.py)."""

import html
import re
from datetime import datetime, timedelta

from flask import g

from flaskblog import create_app, db, features
from flaskblog.config import TestConfig
from flaskblog.models import ReadingPair, User
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users.accounts import delete_account

BOOK = '/english/reading/alice-in-wonderland'
CATALAN = '/reading/martin-eden'


class ReadingPairTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.anna = self.create_user('anna')
        self.bohdan = self.create_user('bohdan')
        self.login_as(self.anna)

    def switch(self, user):
        self.client.get('/logout')
        if user:
            self.login_as(user)

    def page(self, url=BOOK, status=200):
        response = self.client.get(url)
        self.assertEqual(status, response.status_code, url)
        return html.unescape(response.get_data(as_text=True))

    def together(self, url=BOOK):
        return re.search(r'id="together">(.*?)</section>', self.page(url), re.S).group(1)

    def invite(self, url=BOOK):
        self.assertEqual(302, self.client.post(url + '/together').status_code)
        return re.search(r'id="together-link"[^>]*value="https?://[^/]+(/[^"]+)"', self.together(url)).group(1)

    def pair(self, url=BOOK):
        link = self.invite(url)
        self.switch(self.bohdan)
        response = self.client.post(link)
        self.assertEqual(url + '#together', response.headers['Location'])
        return link

    def read(self, part, url=BOOK):
        self.client.post(url + '/progress', data={'part': part, 'finished': 1})

    def test_both_see_how_far_the_other_is(self):
        for url in (BOOK, CATALAN):
            self.switch(self.anna)
            self.read(1, url)
            self.pair(url)
            text = self.together(url)
            self.assertIn('<strong>anna</strong>', text)
            self.assertRegex(text, r'Прочитано [1-9]\d*%')
            self.assertIn('Прочитано 0%', text)  # Bohdan's own
            self.read(1, url)
            self.read(2, url)
            self.switch(self.anna)
            text = self.together(url)
            self.assertIn('<strong>bohdan</strong>', text)
            own, other = [int(number) for number in re.findall(r'Прочитано (\d+)%', text)]
            self.assertLess(own, other)
        self.assertEqual(2, self.page('/account').count('bohdan:'))

    def test_only_that_book(self):
        self.read(1, BOOK)
        self.read(1, '/english/reading/othello')
        self.pair()
        self.assertNotIn('anna', self.together('/english/reading/othello'))
        self.assertNotIn('anna', self.together('/reading/alice-in-wonderland'))  # the same work in Catalan

    def test_opening_the_link_does_not_join(self):
        link = self.invite()
        self.assertIn('Це ваше запрошення', self.page(link))
        self.client.post(link)
        self.assertIsNone(ReadingPair.query.one().partner_id)  # not with oneself
        self.switch(None)
        text = self.page(link)
        self.assertIn('anna запрошує вас', text)
        # What a messenger shows under the link.
        preview = ' '.join(re.findall(r'<meta property="og:(?:title|description)" content="([^"]*)"', text))
        self.assertIn('Читаймо разом: Alice', preview)
        self.assertNotIn('атал', preview)
        self.assertIn('/login?next=' + link, text)
        self.assertIn('/register?next=' + link, text)
        self.assertIn('/login', self.client.post(link).headers['Location'])
        self.switch(self.bohdan)
        self.page(link)
        self.assertIsNone(ReadingPair.query.one().partner_id)

    def test_login_leads_back(self):
        link = self.invite()
        self.switch(None)
        self.assertIn('/register?next=' + link, self.page('/login?next=' + link).replace('%2F', '/'))
        self.assertIn('/login?next=' + link, self.page('/register?next=' + link).replace('%2F', '/'))
        response = self.client.post('/login?next=' + link, data={'email': 'bohdan@example.com', 'password': 'secret'})
        self.assertEqual(link, response.headers['Location'])

    def test_a_link_is_for_one(self):
        link = self.pair()
        self.switch(self.create_user('third'))
        self.assertIn('вже не діє', self.page(link, 404))
        self.client.post(link)
        self.assertEqual(self.bohdan.id, ReadingPair.query.one().partner_id)
        self.assertNotIn('anna', self.together())
        self.assertEqual(404, self.client.post('/read-together/1/end').status_code)
        self.assertEqual(1, ReadingPair.query.count())

    def test_one_link_at_a_time(self):
        link = self.invite()
        self.assertEqual(link, self.invite())
        ReadingPair.query.one().date_created = datetime.utcnow() - timedelta(days=15)
        db.session.commit()
        self.page(link, 404)
        self.assertNotEqual(link, self.invite())
        self.assertEqual(1, ReadingPair.query.count())

    def test_the_same_two_once(self):
        self.pair()
        link = self.invite()
        self.switch(self.anna)
        self.client.post(link)
        self.assertEqual(1, ReadingPair.query.filter(ReadingPair.partner_id.isnot(None)).count())

    def test_either_may_stop(self):
        for user in (self.anna, self.bohdan):
            self.switch(self.anna)
            self.pair()
            self.switch(user)
            self.client.post('/read-together/{}/end'.format(ReadingPair.query.one().id))
            self.assertEqual(0, ReadingPair.query.count())
            self.assertNotIn('together-reader', self.together())
        self.switch(self.anna)
        link = self.invite()
        self.client.post('/read-together/{}/end'.format(ReadingPair.query.one().id))
        self.page(link, 404)

    def test_deleted_accounts(self):
        link = self.pair()
        delete_account(db.session.get(User, self.bohdan.id))
        self.switch(self.anna)
        self.assertNotIn('together-reader', self.together())
        self.page(link, 404)  # not open again
        self.page('/account')
        self.invite()
        delete_account(db.session.get(User, self.anna.id))
        self.assertEqual(0, ReadingPair.query.filter(ReadingPair.token.isnot(None)).count())

    def test_an_email_is_not_shown(self):
        self.anna.username = 'anna@mail.com'
        db.session.commit()
        link = self.invite()
        self.switch(None)
        self.assertNotIn('anna@mail', self.page(link))
        self.switch(self.bohdan)
        self.client.post(link)
        self.assertNotIn('anna@mail', self.page())
        self.assertNotIn('anna@mail', self.page('/account'))

    def test_a_book_taken_off(self):
        link = self.pair(CATALAN)
        self.switch(self.anna)
        link = self.invite(CATALAN)
        features.set_override('reading', False)
        self.page(link, 404)
        self.assertNotIn('bohdan:', self.page('/account'))
        self.assertEqual(404, self.client.post(CATALAN + '/together').status_code)

    def test_visitors_and_other_languages(self):
        link = self.invite()
        for lang in ('en', 'es', 'fr', 'ca', 'de'):
            for url in (BOOK, link):
                body = self.page('{}?lang={}'.format(url, lang)).split('<main', 1)[-1].split('<footer')[0]
                part = re.search(r'together.*', re.sub(r'<script.*?</script>', '', body, flags=re.S), re.S).group(0)
                self.assertNotRegex(part, '[а-яіїєґ]{3}', (lang, url))
        self.switch(None)
        self.assertIn('/login?next=' + BOOK, self.together())


class ReadingPairTokenTests(AppTestCase):
    """The forms of the real site, which has CSRF on."""

    def setUp(self):
        super().setUp()
        config = type('CsrfConfig', (TestConfig,), {'WTF_CSRF_ENABLED': True})
        self.app_context.pop()
        self.app = create_app(config)
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def enter(self, user):
        self.client = self.app.test_client()
        for kept in ('_login_user', 'csrf_token'):  # of the one before: the tests share one app context
            g.pop(kept, None)
        text = self.client.get('/login').get_data(as_text=True)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', text).group(1)
        self.client.post('/login', data={'email': user.email, 'password': 'secret', 'csrf_token': token})

    def send(self, page, action):
        """Press the button of the form that goes to *action* on *page*."""
        text = html.unescape(self.client.get(page).get_data(as_text=True))
        form = next(form for form in re.findall(r'<form.*?</form>', text, re.S) if 'action="{}"'.format(action) in form)
        return self.client.post(action, data={'csrf_token': re.search(r'csrf_token" value="([^"]+)"', form).group(1)})

    def test_forms(self):
        anna, bohdan = self.create_user('anna'), self.create_user('bohdan')
        self.enter(anna)
        self.client.post(BOOK + '/together')  # without a token
        self.assertEqual(0, ReadingPair.query.count())
        self.send(BOOK, BOOK + '/together')
        link = '/read-together/' + ReadingPair.query.one().token
        self.enter(bohdan)
        self.client.post(link)
        self.assertIsNone(ReadingPair.query.one().partner_id)
        self.send(link, link)
        pair = ReadingPair.query.one()
        self.assertEqual((bohdan.id, None), (pair.partner_id, pair.token))
        self.send(BOOK, '/read-together/{}/end'.format(pair.id))
        self.assertEqual(0, ReadingPair.query.count())
