"""Messages under the chapters of a book read together (flaskblog/reader/messages.py)."""

import re

from flaskblog import db, features
from flaskblog.models import ReadingMessage, ReadingPair, User
from flaskblog.reader import messages
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users.accounts import delete_account

BOOK = '/english/reading/alice-in-wonderland'
PLAY = '/reading/othello'  # its parts are scenes


class ReadingMessageTests(AppTestCase):

    def setUp(self):
        super().setUp()
        messages._limiter.hits.clear()
        self.anna, self.bohdan = self.create_user('anna'), self.create_user('bohdan')
        self.pair = self.together(self.anna, self.bohdan)
        self.login_as(self.anna)

    def together(self, one, other, lang='en', work='alice-in-wonderland'):
        pair = ReadingPair(user_id=one.id, partner_id=other.id, lang=lang, work=work)
        db.session.add(pair)
        db.session.commit()
        return pair

    def switch(self, user):
        self.client.get('/logout')
        self.login_as(user)

    def write(self, text='Мені сподобався кролик', part=2, book=BOOK, pair=None, status=200):
        response = self.client.post('{}/messages/{}'.format(book, part),
                                    data={'pair': (pair or self.pair).id, 'text': text})
        self.assertEqual(status, response.status_code)
        return response.get_json()

    def talk(self, part=2, book=BOOK):
        response = self.client.get('{}/messages/{}'.format(book, part))
        self.assertEqual(200, response.status_code)
        self.assertEqual('no-store', response.headers['Cache-Control'])
        return response.get_json()['html']

    def finish(self, part=2, book=BOOK, finished=1):
        self.client.post(book + '/progress', data={'part': part, 'finished': finished})

    def bell(self):
        return self.client.get('/my-dictionary/reminder').get_json()['messages']

    def test_it_opens_when_the_chapter_is_finished(self):
        self.assertIn('кролик', self.write()['html'])
        self.switch(self.bohdan)
        text = self.talk()
        self.assertNotIn('кролик', text)
        self.assertIn('talk-closed', text)
        self.assertEqual([], self.bell())
        self.finish(1)
        self.assertNotIn('кролик', self.talk())
        self.finish()
        self.assertEqual([{'name': 'anna', 'code': 'A', 'count': 1, 'url': BOOK + '/2#messages',
                           'text': self.bell()[0]['text']}], self.bell())
        self.assertIn('1 повідомлення', self.bell()[0]['text'])
        self.assertIsNone(ReadingMessage.query.one().read_at)  # asking the bell is not reading
        text = self.talk()
        self.assertIn('кролик', text)
        self.assertNotIn('talk-closed', text)
        self.assertEqual([], self.bell())
        # Once seen it stays.
        self.finish(finished=0)
        self.assertIn('кролик', self.talk())

    def test_the_writer_knows_who_is_behind(self):
        self.assertIn('bohdan побачить текст', self.write()['html'])
        self.switch(self.bohdan)
        self.finish()
        self.switch(self.anna)
        self.assertNotIn('побачить текст', self.talk())

    def test_the_pages(self):
        self.assertIn('data-url="{}/messages/2"'.format(BOOK), self.client.get(BOOK + '/2').get_data(as_text=True))
        self.write()
        self.switch(self.bohdan)
        page = self.client.get(BOOK).get_data(as_text=True)
        self.assertIn('{}/2#continue'.format(BOOK), page)  # to the text: after it the chapter would look read
        self.assertNotIn('#messages', page)
        self.assertNotIn('together-new', page)
        self.finish()
        page = self.client.get(BOOK).get_data(as_text=True)
        self.assertIn('{}/2#messages'.format(BOOK), page)
        self.assertIn('together-new', page)
        self.assertNotIn('кролик', self.client.get(BOOK + '/2').get_data(as_text=True))  # only when asked for
        self.switch(self.create_user('third'))
        self.assertNotIn('id="messages"', self.client.get(BOOK + '/2').get_data(as_text=True))

    def test_a_play_in_catalan(self):
        pair = self.together(self.anna, self.bohdan, 'ca', 'othello')
        self.assertIn('data-url="{}/messages/4"'.format(PLAY), self.client.get(PLAY + '/2/1').get_data(as_text=True))
        self.write('Яго', 4, PLAY, pair)
        self.switch(self.bohdan)
        self.finish(4, PLAY)
        self.assertEqual(PLAY + '/2/1#messages', self.bell()[0]['url'])
        self.assertIn('Яго', self.talk(4, PLAY))
        features.set_override('reading', False)
        self.assertEqual([], self.bell())

    def test_only_the_two_of_them(self):
        self.write()
        third = self.create_user('third')
        other = self.together(self.bohdan, third)
        self.switch(third)
        self.finish()
        self.assertNotIn('кролик', self.talk())
        self.write(status=400)  # of the other pair
        number = ReadingMessage.query.one().id
        self.assertEqual(404, self.client.post('/read-together/messages/{}/delete'.format(number)).status_code)
        self.write('Від третього', pair=other)
        self.switch(self.bohdan)
        self.finish()
        self.assertEqual(['anna', 'third'], [item['name'] for item in self.bell()])
        self.assertEqual(404, self.client.post('/read-together/messages/{}/delete'.format(number)).status_code)
        self.client.get('/logout')
        self.assertEqual(302, self.client.get(BOOK + '/messages/2').status_code)

    def test_what_is_refused(self):
        self.write('  ', status=400)
        self.write('a' * 1001, status=400)
        self.assertEqual(404, self.client.get(BOOK + '/messages/99').status_code)
        for _time in range(messages.A_MINUTE):
            self.write('ще')
        self.write('ще', status=429)

    def test_it_is_text(self):
        self.assertIn('&lt;script&gt;', self.write('<script>alert(1)</script>')['html'])

    def test_delete(self):
        self.write()
        number = ReadingMessage.query.one().id
        answer = self.client.post('/read-together/messages/{}/delete'.format(number)).get_json()
        self.assertTrue(answer['ok'])
        self.assertNotIn('кролик', answer['html'])
        self.assertEqual(0, ReadingMessage.query.count())

    def test_they_end_with_the_pair_or_an_account(self):
        elsewhere = self.together(self.anna, self.bohdan, 'en', 'othello')
        self.write()
        self.write('Інша книжка', 1, '/english/reading/othello', elsewhere)
        self.switch(self.bohdan)
        self.client.post('/read-together/{}/end'.format(self.pair.id))
        self.assertEqual(['othello'], [message.work for message in ReadingMessage.query])
        delete_account(db.session.get(User, self.anna.id))
        self.assertEqual(0, ReadingMessage.query.count())

    def test_other_languages(self):
        self.switch(self.bohdan)
        self.write('ok')
        self.switch(self.anna)
        for lang in ('en', 'es', 'fr', 'ca', 'de'):
            self.client.get('/reading?lang=' + lang)
            self.assertNotRegex(re.sub('<[^>]*>', '', self.talk()), '[а-яіїєґ]{3}', lang)
            self.assertIn('talk-closed', self.talk())


class MessageTokenTests(AppTestCase):

    def test_a_page_open_for_too_long_gets_a_new_token(self):
        anna, bohdan = self.create_user('anna'), self.create_user('bohdan')
        db.session.add(ReadingPair(user_id=anna.id, partner_id=bohdan.id, lang='en', work='alice-in-wonderland'))
        db.session.commit()
        self.login_as(anna)
        self.app.config['WTF_CSRF_ENABLED'] = True
        data = {'pair': ReadingPair.query.one().id, 'text': 'Привіт'}
        answer = self.client.post(BOOK + '/messages/1', data=data)
        self.assertEqual(419, answer.status_code)
        self.assertEqual(0, ReadingMessage.query.count())
        data['csrf_token'] = answer.get_json()['token']
        self.assertTrue(self.client.post(BOOK + '/messages/1', data=data).get_json()['ok'])
        self.assertEqual('Привіт', ReadingMessage.query.one().text)
