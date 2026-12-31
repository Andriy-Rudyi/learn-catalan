"""Log in with Google (flaskblog/users/google_login.py): an ID token is
accepted only when Google signed it for our client, recently, with the page's
nonce and a verified email; it finds the connected account, else the account
with that email, else makes one."""

import time
from unittest import mock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from flaskblog import db
from flaskblog.models import User
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users import google_login

CLIENT = '123-abc.apps.googleusercontent.com'
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class GoogleLoginTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.app.config['GOOGLE_CLIENT_ID'] = CLIENT
        patch = mock.patch.object(google_login, '_signing_key', return_value=RSA_KEY.public_key())
        patch.start()
        self.addCleanup(patch.stop)

    def nonce(self, page='/login'):
        self.client.get(page)
        with self.client.session_transaction() as session:
            return session['google_nonce']

    def token(self, nonce, sub='1098765432109876543', email='marti@gmail.com', **claims):
        now = int(time.time())
        body = dict({'iss': 'https://accounts.google.com', 'aud': CLIENT, 'sub': sub, 'iat': now,
                     'exp': now + 3600, 'email': email, 'email_verified': True,
                     'name': 'Martí Puig', 'given_name': 'Martí', 'nonce': nonce}, **claims)
        return jwt.encode(body, RSA_KEY, algorithm='RS256')

    def post(self, credential, header=True):
        headers = {'X-Requested-With': 'fetch'} if header else {}
        return self.client.post('/login/google', json={'credential': credential, 'next': '/grammar'},
                                headers=headers)

    def test_a_new_account_with_the_google_email(self):
        self.assertEqual({'ok': True, 'next': '/grammar'}, self.post(self.token(self.nonce())).get_json())
        user = User.query.one()
        self.assertEqual(('Martí', 'marti@gmail.com', '1098765432109876543'),  # the first name only
                         (user.username, user.email, user.google_id))
        self.assertEqual(200, self.client.get('/account').status_code)

    def test_an_account_with_that_email_is_not_taken_over(self):
        # Registration does not prove the address: whoever registered it with
        # a password of their own must not get the Google login.
        anna = self.create_user(username='anna', email='Anna@Gmail.com')
        answer = self.post(self.token(self.nonce(), email='anna@gmail.com'))
        self.assertEqual(409, answer.status_code)
        self.assertIn('Забули пароль', answer.get_json()['error'])
        self.assertIsNone(db.session.get(User, anna.id).google_id)
        self.assertEqual(1, User.query.count())
        self.assertEqual(302, self.client.get('/account').status_code)  # not logged in
        # Its owner logs in with the password and connects Google there.
        self.login_as(anna)
        self.assertTrue(self.post(self.token(self.nonce('/account'), email='anna@gmail.com')).get_json()['ok'])
        self.assertEqual('1098765432109876543', db.session.get(User, anna.id).google_id)

    def test_editors_log_in_only_with_their_password(self):
        editor = self.create_admin()
        self.login_as(editor)
        self.assertEqual(403, self.post(self.token(self.nonce('/account'))).status_code)
        self.assertIsNone(db.session.get(User, editor.id).google_id)
        editor = db.session.get(User, editor.id)
        editor.google_id = '1098765432109876543'
        db.session.commit()
        self.client.get('/logout')
        self.assertEqual(403, self.post(self.token(self.nonce())).status_code)
        self.assertEqual(302, self.client.get('/account').status_code)

    def test_bad_tokens(self):
        nonce = self.nonce()
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        bad = [self.token(nonce, aud='someone-else'), self.token(nonce, iss='https://evil.example'),
               self.token(nonce, exp=now - 10), self.token('another nonce'),
               self.token(nonce, email_verified=False), self.token(nonce, email=''),
               jwt.encode({'iss': 'accounts.google.com', 'aud': CLIENT, 'sub': '1', 'iat': now,
                           'exp': now + 60, 'email': 'x@gmail.com', 'email_verified': True,
                           'nonce': nonce}, other, algorithm='RS256'),
               'not.a.token', '']
        for token in bad:
            answer = self.post(token)
            self.assertEqual(400, answer.status_code, token)
            self.assertTrue(answer.get_json()['reason'], token)
        self.assertEqual(0, User.query.count())
        # A failed try keeps the nonce; a good token is used once.
        self.assertTrue(self.post(self.token(nonce)).get_json()['ok'])
        self.client.get('/logout')
        self.assertEqual(400, self.post(self.token(nonce)).status_code)

    def test_no_editor_name(self):
        self.post(self.token(self.nonce(), given_name='Andriy', email='someone@gmail.com'))
        self.assertNotEqual('andriy', User.query.one().username.lower())

    def test_connect_one_google_one_account_and_disconnect(self):
        self.post(self.token(self.nonce()))
        self.client.get('/logout')
        anna = self.create_user(username='anna')
        self.login_as(anna)
        self.assertEqual(409, self.post(self.token(self.nonce('/account'))).status_code)
        self.assertTrue(self.post(self.token(self.nonce('/account'), sub='555')).get_json()['ok'])
        self.assertEqual('555', db.session.get(User, anna.id).google_id)
        self.client.post('/account/google/disconnect')
        self.assertIsNone(db.session.get(User, anna.id).google_id)

    def test_a_telegram_account_gets_the_google_email(self):
        user = self.create_user(username='tg', email='tg42@telegram.invalid')
        self.login_as_id(user)
        self.post(self.token(self.nonce('/account'), email='tg.owner@gmail.com'))
        user = db.session.get(User, user.id)
        self.assertEqual(('tg.owner@gmail.com', '1098765432109876543'), (user.email, user.google_id))

    def login_as_id(self, user):
        """Log in without the form (a Telegram account's address is not valid there)."""
        with self.client.session_transaction() as session:
            session['_user_id'] = str(user.id)
            session['_fresh'] = True

    def test_only_fetch_from_the_site_and_csrf_on(self):
        self.assertEqual(400, self.post(self.token(self.nonce()), header=False).status_code)
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertTrue(self.post(self.token(self.nonce())).get_json()['ok'])

    def test_the_button(self):
        page = self.client.get('/login').get_data(as_text=True)
        self.assertIn('data-google-login', page)
        self.assertIn('google-login-mark', page)  # Google's logo for old browsers
        self.assertIn('data-client-id="{}"'.format(CLIENT), page)
        self.assertIn('accounts.google.com/gsi/client', page)
        # Inside Telegram the account page says where Google is connected.
        self.login_as(self.create_user(username='anna'))
        account = self.client.get('/account').get_data(as_text=True)
        self.assertIn('data-hint=', account)
        self.assertNotIn('data-hint=', self.client.get('/login').get_data(as_text=True))
        self.app.config['GOOGLE_CLIENT_ID'] = ''
        self.assertNotIn('data-google-login', self.client.get('/login').get_data(as_text=True))
        self.assertEqual(404, self.post('x').status_code)

    def test_no_email_in_a_username(self):
        self.client.post('/register', data={'username': 'me@example.com', 'email': 'me@example.com',
                                            'password': 'x', 'confirm_password': 'x'})
        self.assertIsNone(User.query.filter_by(username='me@example.com').first())
        anna = self.create_user(username='anna')
        self.login_as(anna)
        self.client.post('/account', data={'username': 'anna@x.com', 'email': anna.email})
        self.assertEqual('anna', db.session.get(User, anna.id).username)
