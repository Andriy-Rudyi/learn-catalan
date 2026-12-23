"""Log in with Telegram (flaskblog/users/telegram_login.py): the ID token of
the Telegram Login library and the Mini App's initData are accepted only
when Telegram signed them, for this bot, recently; an account is made only
when asked, never with an editor's name, and one Telegram goes to one account."""

import base64
import json
import time
from unittest import mock
from urllib.parse import urlencode

import jwt
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from flaskblog import db
from flaskblog.models import User
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users import telegram_login

BOT = '111222333'
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ED_KEY = ed25519.Ed25519PrivateKey.generate()
ED_PUBLIC = ED_KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


class TelegramLoginTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.app.config['TELEGRAM_BOT_ID'] = BOT
        patches = [mock.patch.object(telegram_login, '_signing_key', return_value=RSA_KEY.public_key()),
                   mock.patch.object(telegram_login, 'INIT_DATA_KEY', ED_PUBLIC)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    # -- what Telegram would send -----------------------------------------
    def nonce(self):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            return session['telegram_nonce']

    def id_token(self, nonce, telegram_id=4242, username='marti', **claims):
        now = int(time.time())
        body = dict({'iss': telegram_login.ISSUER, 'aud': BOT, 'sub': '9' * 19, 'iat': now,
                     'exp': now + 3600, 'id': telegram_id, 'name': 'Martí',
                     'preferred_username': username, 'nonce': nonce}, **claims)
        return jwt.encode(body, RSA_KEY, algorithm='RS256')

    def init_data(self, telegram_id=4242, username='marti', auth_date=None, key=ED_KEY):
        fields = {'auth_date': str(auth_date or int(time.time())), 'query_id': 'AAE',
                  'user': json.dumps({'id': telegram_id, 'first_name': 'Martí', 'username': username})}
        check = '\n'.join(['{}:WebAppData'.format(BOT)] + ['{}={}'.format(k, v) for k, v in sorted(fields.items())])
        fields['signature'] = base64.urlsafe_b64encode(key.sign(check.encode())).decode().rstrip('=')
        fields['hash'] = 'ignored'
        return urlencode(fields)

    def post(self, body, header=True):
        headers = {'X-Requested-With': 'fetch'} if header else {}
        return self.client.post('/login/telegram', json=body, headers=headers)

    def logged_in(self):
        return self.client.get('/account').status_code == 200

    # -- the site: Telegram Login library ---------------------------------
    def test_id_token_makes_an_account_and_logs_in(self):
        answer = self.post({'id_token': self.id_token(self.nonce()), 'next': '/grammar'}).get_json()
        self.assertEqual({'ok': True, 'next': '/grammar'}, answer)
        user = User.query.filter_by(telegram_id=4242).one()
        self.assertEqual('marti', user.username)
        self.assertFalse(user.has_email)
        self.assertTrue(self.logged_in())
        page = self.client.get('/account').get_data(as_text=True)
        self.assertNotIn('telegram.invalid', page)  # no made-up address shown
        self.assertIn('Відключити Telegram', page)

    def test_a_user_id_as_a_string(self):
        answer = self.post({'id_token': self.id_token(self.nonce(), telegram_id='4242')}).get_json()
        self.assertTrue(answer['ok'])
        self.assertEqual(4242, User.query.one().telegram_id)

    def test_no_user_id_says_which_claims_came(self):
        answer = self.post({'id_token': self.id_token(self.nonce(), telegram_id=None)}).get_json()
        self.assertIn('no user id', answer['reason'])
        self.assertIn('preferred_username', answer['reason'])
        self.assertNotIn('marti', answer['reason'])  # names of the claims, not their values

    def test_a_failed_try_keeps_the_nonce(self):
        nonce = self.nonce()
        self.assertEqual(400, self.post({'id_token': self.id_token(nonce, aud='999')}).status_code)
        self.assertTrue(self.post({'id_token': self.id_token(nonce)}).get_json()['ok'])

    def test_the_nonce_is_used_once(self):
        nonce = self.nonce()
        self.assertEqual(200, self.post({'id_token': self.id_token(nonce)}).status_code)
        self.client.get('/logout')
        self.assertEqual(400, self.post({'id_token': self.id_token(nonce)}).status_code)

    def test_bad_id_tokens(self):
        nonce = self.nonce()
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        bad = [self.id_token(nonce, aud='999'),                       # another bot
               self.id_token(nonce, iss='https://evil.example'),
               self.id_token(nonce, exp=now - 10),                    # expired
               self.id_token('another nonce'),
               jwt.encode({'iss': telegram_login.ISSUER, 'aud': BOT, 'iat': now, 'exp': now + 60,
                           'id': 1, 'nonce': nonce}, other, algorithm='RS256'),  # not Telegram's key
               'not.a.token', '']
        for token in bad:
            with self.client.session_transaction() as session:
                session['telegram_nonce'] = nonce
            answer = self.post({'id_token': token})
            self.assertEqual(400, answer.status_code, token)
            self.assertTrue(answer.get_json()['reason'], token)  # says which check refused it
        self.assertEqual(0, User.query.count())

    # -- the Mini App: initData -------------------------------------------
    def test_mini_app_asks_first_then_the_button_makes_the_account(self):
        self.assertEqual({'ok': False, 'known': False},
                         self.post({'init_data': self.init_data(), 'create': False}).get_json())
        self.assertEqual(0, User.query.count())
        self.assertTrue(self.post({'init_data': self.init_data(), 'create': True}).get_json()['ok'])
        self.client.get('/logout')
        self.assertFalse(self.logged_in())
        self.assertTrue(self.post({'init_data': self.init_data(), 'create': False}).get_json()['ok'])
        self.assertTrue(self.logged_in())
        self.assertEqual(1, User.query.count())

    def test_bad_init_data(self):
        bad = [self.init_data(key=ed25519.Ed25519PrivateKey.generate()),     # not Telegram's
               self.init_data(auth_date=int(time.time()) - 2 * 86400),      # too old
               self.init_data().replace('marti', 'marta'),                   # changed after signing
               '', 'user=%7B%7D']
        for data in bad:
            self.assertEqual(400, self.post({'init_data': data, 'create': True}).status_code, data)
        self.assertEqual(0, User.query.count())

    # -- names, connecting, the request itself ----------------------------
    def test_no_editor_name_and_no_taken_name(self):
        self.create_user(username='marti')
        self.post({'init_data': self.init_data(telegram_id=1, username='Andriy'), 'create': True})
        self.client.get('/logout')
        self.post({'init_data': self.init_data(telegram_id=2, username='MARTI'), 'create': True})
        names = {user.telegram_id: user.username for user in User.query.filter(User.telegram_id.isnot(None))}
        self.assertNotEqual('andriy', names[1].lower())
        self.assertNotEqual('marti', names[2].lower())
        self.client.get('/logout')
        self.post({'init_data': self.init_data(telegram_id=3, username=''), 'create': True})
        self.assertEqual('Martí', User.query.filter_by(telegram_id=3).one().username)

    def test_connect_and_disconnect(self):
        user = self.create_user(username='anna')
        self.login_as(user)
        self.assertIn('Підключити Telegram', self.client.get('/account').get_data(as_text=True))
        self.assertTrue(self.post({'id_token': self.id_token(self.nonce_logged_in())}).get_json()['ok'])
        self.assertEqual(4242, db.session.get(User, user.id).telegram_id)
        self.client.post('/account/telegram/disconnect')
        self.assertIsNone(db.session.get(User, user.id).telegram_id)

    def nonce_logged_in(self):
        self.client.get('/account')
        with self.client.session_transaction() as session:
            return session['telegram_nonce']

    def test_an_empty_telegram_account_gives_its_telegram_up(self):
        self.post({'init_data': self.init_data(), 'create': True})
        self.client.get('/logout')
        anna = self.create_user(username='anna')
        self.login_as(anna)
        self.assertTrue(self.post({'init_data': self.init_data()}).get_json()['ok'])
        self.assertEqual(4242, db.session.get(User, anna.id).telegram_id)
        self.assertIsNone(User.query.filter_by(username='marti').first())  # the empty one is gone

    def test_one_telegram_one_account_when_the_other_has_data(self):
        from flaskblog.models import UserNote
        self.post({'init_data': self.init_data(), 'create': True})
        marti = User.query.filter_by(username='marti').one()
        db.session.add(UserNote(user_id=marti.id, title='t', body='b'))
        db.session.commit()
        self.client.get('/logout')
        self.login_as(self.create_user(username='anna'))
        self.assertEqual(409, self.post({'init_data': self.init_data()}).status_code)
        self.assertIsNotNone(User.query.filter_by(username='marti').first())

    def test_editors_log_in_only_with_their_password(self):
        editor = self.create_admin()
        self.login_as(editor)
        page = self.client.get('/account').get_data(as_text=True)
        self.assertNotIn('data-telegram-login', page)
        self.assertIn('лише паролем', page)
        self.assertEqual(403, self.post({'init_data': self.init_data()}).status_code)
        self.assertIsNone(db.session.get(User, editor.id).telegram_id)
        # Even a Telegram connected to an editor before does not log in.
        editor = db.session.get(User, editor.id)
        editor.telegram_id = 4242
        db.session.commit()
        self.client.get('/logout')
        self.assertEqual(403, self.post({'init_data': self.init_data(), 'create': False}).status_code)
        self.assertFalse(self.logged_in())

    def test_a_telegram_only_account_keeps_telegram_until_it_has_an_email(self):
        self.post({'init_data': self.init_data(), 'create': True})
        self.client.post('/account/telegram/disconnect')
        user = User.query.filter_by(username='marti').one()
        self.assertEqual(4242, user.telegram_id)
        # The account form saves without an email...
        self.client.post('/account', data={'username': 'marti2', 'email': ''})
        self.assertEqual('marti2', db.session.get(User, user.id).username)
        # ...and with one, after which Telegram can go.
        self.client.post('/account', data={'username': 'marti2', 'email': 'marti@example.com'})
        self.assertTrue(db.session.get(User, user.id).has_email)
        self.client.post('/account/telegram/disconnect')
        self.assertIsNone(db.session.get(User, user.id).telegram_id)

    def test_only_fetch_from_the_site(self):
        self.assertEqual(400, self.post({'init_data': self.init_data(), 'create': True}, header=False).status_code)
        self.assertEqual(0, User.query.count())

    def test_with_csrf_on(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertTrue(self.post({'init_data': self.init_data(), 'create': True}).get_json()['ok'])

    def test_buttons_and_the_mini_app_script(self):
        page = self.client.get('/login').get_data(as_text=True)
        self.assertIn('data-telegram-login', page)
        self.assertIn('data-client-id="{}"'.format(BOT), page)
        self.assertIn('data-telegram-login', self.client.get('/register').get_data(as_text=True))
        self.assertIn('create: false', page)  # the Mini App's own try
        self.assertNotIn(' data-user', page.split('<head>')[0])
        self.app.config['TELEGRAM_BOT_ID'] = ''
        page = self.client.get('/login').get_data(as_text=True)
        self.assertNotIn('data-telegram-login', page)
        self.assertNotIn('create: false', page)
        self.assertEqual(404, self.post({'init_data': self.init_data()}).status_code)


class ProviderKeysTests(AppTestCase):
    """A provider's JWKS (flaskblog/users/oidc.py): gzipped or not, the key
    is found by its kid."""

    def test_gzipped_keys_and_the_kid(self):
        import gzip
        from jwt.algorithms import RSAAlgorithm
        from flaskblog.users import oidc
        jwk = json.loads(RSAAlgorithm.to_jwk(RSA_KEY.public_key()))
        jwk.update(kid='oidc-1', alg='RS256', use='sig')
        body = json.dumps({'keys': [jwk]}).encode()

        class Answer:
            def __init__(self, data):
                self.data = data

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return self.data

        token = jwt.encode({'a': 1}, RSA_KEY, algorithm='RS256', headers={'kid': 'oidc-1'})
        for data in (gzip.compress(body), body):
            keys = oidc.Keys('https://keys.example/jwks')
            with mock.patch.object(oidc.urllib.request, 'urlopen', return_value=Answer(data)):
                key = keys.key_for(token)
            self.assertEqual(RSA_KEY.public_key().public_numbers(), key.public_numbers())
        other = jwt.encode({'a': 1}, RSA_KEY, algorithm='RS256', headers={'kid': 'nobody'})
        with mock.patch.object(oidc.urllib.request, 'urlopen', return_value=Answer(body)) as urlopen:
            with self.assertRaises(oidc.UnknownKey):
                keys.key_for(other)
        self.assertEqual(0, urlopen.call_count)  # read a moment ago: not again for an unknown kid
