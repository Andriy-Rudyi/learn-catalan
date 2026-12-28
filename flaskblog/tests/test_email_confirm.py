"""Email confirmation (flaskblog/users/email_confirm.py): a new account opens
once the link in its letter is opened; an address typed on the account page
replaces the old one only then; an address someone registered and never
confirmed can be registered by its owner."""

import re
import socket
from datetime import datetime
from unittest import mock

from flaskblog import db, mail
from flaskblog.models import EMAIL_ACCEPTED, User
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users import email_confirm


class EmailConfirmationTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.app.config['EMAIL_CONFIRMATION'] = True

    def register(self, username='marti', email='marti@example.com', password='secret'):
        with mail.record_messages() as letters:
            response = self.client.post('/register', data={
                'username': username, 'email': email, 'password': password,
                'confirm_password': password}, follow_redirects=True)
        return response, letters

    @staticmethod
    def link(letter):
        return re.search(r'http://localhost(/confirm/\S+)', letter.body).group(1)

    def logged_in(self):
        return self.client.get('/account').status_code == 200

    def test_a_new_account_opens_after_the_link(self):
        response, letters = self.register()
        self.assertIn('marti@example.com', response.get_data(as_text=True))
        self.assertEqual(['marti@example.com'], letters[0].recipients)
        self.assertEqual('site@example.com', letters[0].sender)
        # The password alone does not open it yet; the page offers the letter again.
        page = self.login('marti@example.com').get_data(as_text=True)
        self.assertFalse(self.logged_in())
        self.assertIn('/confirm/resend', page)
        page = self.client.get(self.link(letters[0]), follow_redirects=True).get_data(as_text=True)
        self.assertIn('підтверджено', page)
        self.assertFalse(self.logged_in())  # the link logs nobody in
        self.login('marti@example.com')
        self.assertTrue(self.logged_in())

    def test_wrong_and_old_links(self):
        _, letters = self.register()
        link = self.link(letters[0])
        for bad in (link[:-3] + 'abc', '/confirm/nothing'):
            page = self.client.get(bad, follow_redirects=True).get_data(as_text=True)
            self.assertIn('застаріло', page)
        with mock.patch.object(email_confirm, 'MAX_AGE', -1):
            self.client.get(link)
        self.assertIsNone(User.query.one().email_confirmed_at)

    def test_someone_elses_unconfirmed_registration_gives_the_address_up(self):
        self.register(username='squatter', email='victim@example.com', password='theirs')
        _, letters = self.register(username='victim', email='victim@example.com', password='mine')
        self.assertIsNone(User.query.filter_by(username='squatter').first())
        self.client.get(self.link(letters[0]))
        self.login('victim@example.com', password='mine')
        self.assertTrue(self.logged_in())

    def test_a_confirmed_address_cannot_be_registered_again(self):
        self.create_user(username='anna', email='anna@example.com')  # created confirmed below
        anna = User.query.one()
        anna.email_confirmed_at = datetime.utcnow()
        db.session.commit()
        _, letters = self.register(username='other', email='ANNA@example.com')
        self.assertEqual([], letters)
        self.assertEqual(1, User.query.count())

    def test_a_new_address_waits_for_its_link(self):
        anna = self.create_user(username='anna', email='anna@example.com')
        anna.email_confirmed_at = EMAIL_ACCEPTED
        db.session.commit()
        self.login('anna@example.com')
        with mail.record_messages() as letters:
            self.client.post('/account', data={'username': 'anna', 'email': 'new@example.com'})
        anna = db.session.get(User, anna.id)
        self.assertEqual(('anna@example.com', 'new@example.com'), (anna.email, anna.email_pending))
        self.assertEqual(['new@example.com'], letters[0].recipients)
        self.assertIn('new@example.com', self.client.get('/account').get_data(as_text=True))
        self.client.get(self.link(letters[0]))
        anna = db.session.get(User, anna.id)
        self.assertEqual(('new@example.com', None), (anna.email, anna.email_pending))
        self.assertIsNotNone(anna.email_confirmed_at)

    def test_a_pending_address_taken_meanwhile_is_refused(self):
        anna = self.create_user(username='anna', email='anna@example.com')
        anna.email_confirmed_at = EMAIL_ACCEPTED
        db.session.commit()
        self.login('anna@example.com')
        with mail.record_messages() as letters:
            self.client.post('/account', data={'username': 'anna', 'email': 'new@example.com'})
        bob = self.create_user(username='bob', email='new@example.com')
        bob.email_confirmed_at = EMAIL_ACCEPTED
        db.session.commit()
        page = self.client.get(self.link(letters[0]), follow_redirects=True).get_data(as_text=True)
        self.assertIn('інший акаунт', page)
        self.assertEqual('anna@example.com', db.session.get(User, anna.id).email)

    def test_resend_once_a_minute_and_the_same_answer_for_any_address(self):
        self.register()
        with mail.record_messages() as letters:
            first = self.client.post('/confirm/resend', data={'email': 'marti@example.com'},
                                     follow_redirects=True).get_data(as_text=True)
            self.client.post('/confirm/resend', data={'email': 'marti@example.com'})
        self.assertEqual(1, len(letters))
        with self.client.session_transaction() as session:
            session.pop('confirm_sent_at')
        with mail.record_messages() as letters:
            other = self.client.post('/confirm/resend', data={'email': 'nobody@example.com'},
                                     follow_redirects=True).get_data(as_text=True)
        self.assertEqual([], letters)
        message = 'Якщо ця адреса чекає підтвердження'
        self.assertIn(message, first)
        self.assertIn(message, other)

    def test_a_letter_that_fails_is_said_and_can_be_sent_again(self):
        with mock.patch.object(mail, 'send', side_effect=OSError('no mailbox')):
            response, _ = self.register()
        self.assertIn('не вдалося надіслати', response.get_data(as_text=True))
        self.assertEqual(1, User.query.count())

    def test_a_mail_server_that_never_answers_is_not_waited_for(self):
        """As on Render's free plan: nothing sent to the mail ports arrives."""
        with socket.create_server(('127.0.0.1', 0)) as silent:  # takes the call and says nothing
            self.app.config['MAIL_TIMEOUT'] = 0.2
            state = self.app.extensions['mail']
            with mock.patch.multiple(state, suppress=False, server='127.0.0.1', port=silent.getsockname()[1]):
                response = self.client.post('/register', data={
                    'username': 'marti', 'email': 'marti@example.com', 'password': 'secret',
                    'confirm_password': 'secret'}, follow_redirects=True)
        self.assertIn('не вдалося надіслати', response.get_data(as_text=True))

    def test_the_password_reset_link_confirms_too(self):
        self.register()
        user = User.query.one()
        token = user.get_reset_token()
        self.client.post('/reset_password/' + token, data={'password': 'new', 'confirm_password': 'new'})
        self.assertIsNotNone(db.session.get(User, user.id).email_confirmed_at)
        self.login('marti@example.com', password='new')
        self.assertTrue(self.logged_in())

    def test_without_confirmation_accounts_open_at_once(self):
        self.app.config['EMAIL_CONFIRMATION'] = False
        _, letters = self.register()
        self.assertEqual([], letters)
        self.assertEqual(EMAIL_ACCEPTED, User.query.one().email_confirmed_at)
        self.login('marti@example.com')
        self.assertTrue(self.logged_in())

    def test_the_resend_form_carries_its_token(self):
        self.register()
        self.app.config['WTF_CSRF_ENABLED'] = True
        page = self.client.get('/login').get_data(as_text=True)
        self.assertIn('csrf_token', page)
