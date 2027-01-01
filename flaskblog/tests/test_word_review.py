"""Cards of "My dictionary" (flaskblog/vocabulary/review.py)."""

import re
import unittest
from datetime import datetime, timedelta

from flaskblog import db, features
from flaskblog.models import UserWord, Word
from flaskblog.tests.helpers import AppTestCase
from flaskblog.vocabulary import review, service


class ScheduleTests(unittest.TestCase):
    def test_remembering_moves_up_a_box(self):
        self.assertEqual((1, timedelta(days=1), False), review.schedule(0, review.GOOD))
        self.assertEqual((2, timedelta(days=3), False), review.schedule(1, review.GOOD))
        self.assertEqual((6, timedelta(days=60), False), review.schedule(5, review.GOOD))

    def test_the_top_box_means_learnt(self):
        self.assertEqual((6, timedelta(days=60), True), review.schedule(6, review.GOOD))

    def test_hard_keeps_the_box(self):
        self.assertEqual((3, timedelta(days=7), False), review.schedule(3, review.HARD))
        self.assertEqual((1, timedelta(days=1), False), review.schedule(0, review.HARD))

    def test_forgetting_starts_over_in_minutes(self):
        self.assertEqual((0, timedelta(minutes=2), False), review.schedule(4, review.AGAIN))


class CardsTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def add(self, term, translation='переклад', lang=None, **kwargs):
        item = UserWord(user_id=self.user.id, term=term, translation=translation, lang=lang,
                        part_of_speech='noun' if lang else None, **kwargs)
        db.session.add(item)
        db.session.commit()
        return item

    def page(self, url='/my-dictionary/review'):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code)
        return response.get_data(as_text=True)

    def test_needs_login(self):
        item = self.add('poma')
        self.client.get('/logout')
        self.assertEqual(302, self.client.get('/my-dictionary/review').status_code)
        self.assertEqual(302, self.client.post('/my-dictionary/{}/review'.format(item.id),
                                               data={'grade': 'good'}).status_code)

    def test_a_card_and_its_answer(self):
        self.add('poma', 'яблуко', note='фрукт')
        body = self.page()
        self.assertIn('poma', body)
        self.assertIn('яблуко', body)
        self.assertIn('фрукт', body)
        self.assertIn('value="good"', body)
        self.assertIn('через 1 день', body)  # "remember" on a new word
        self.assertIn('за 2 хв', body)

    def test_answering_schedules_the_word(self):
        item = self.add('poma')
        before = datetime.utcnow()
        response = self.client.post('/my-dictionary/{}/review'.format(item.id), data={'grade': 'good'})
        self.assertTrue(response.headers['Location'].endswith('/my-dictionary/review'))
        item = db.session.get(UserWord, item.id)
        self.assertEqual(1, item.box)
        self.assertGreaterEqual(item.due_at, before + timedelta(days=1))
        self.assertIsNotNone(item.last_reviewed)
        # Not due any more: all done until tomorrow.
        body = self.page()
        self.assertIn('На сьогодні все!', body)
        self.assertIn('повернуться завтра', body)

    def test_a_bad_grade_is_refused(self):
        item = self.add('poma')
        self.assertEqual(400, self.client.post('/my-dictionary/{}/review'.format(item.id),
                                               data={'grade': 'perfect'}).status_code)
        self.assertEqual(0, db.session.get(UserWord, item.id).box)

    def test_words_not_yet_due_and_known_words_are_not_shown(self):
        self.add('demà', due_at=datetime.utcnow() + timedelta(days=2), box=2)
        self.add('sabut', status=UserWord.STATUS_KNOWN)
        self.add('avui', due_at=datetime.utcnow() - timedelta(hours=1), box=1)
        body = self.page()
        self.assertIn('avui', body)
        self.assertNotIn('demà', body)
        self.assertNotIn('sabut', body)

    def test_words_seen_before_come_first_then_new_then_forgotten(self):
        now = datetime.utcnow()
        self.add('nova')
        self.add('oblidada', box=0, due_at=now + timedelta(minutes=1))
        self.add('vella', box=2, due_at=now - timedelta(days=1))
        order = []
        for _ in range(3):
            card = review.next_card(self.user.id, None, now)
            order.append(card.term)
            review.answer(card, review.GOOD, now)
            db.session.commit()
        self.assertEqual(['vella', 'nova', 'oblidada'], order)
        self.assertIsNone(review.next_card(self.user.id, None, now))

    def test_the_top_box_marks_the_word_known(self):
        item = self.add('poma', box=review.TOP_BOX, due_at=datetime.utcnow() - timedelta(days=1))
        self.assertIn('вивчено', self.page())
        self.client.post('/my-dictionary/{}/review'.format(item.id), data={'grade': 'good'})
        self.assertTrue(db.session.get(UserWord, item.id).is_known)

    def test_marking_a_word_learning_again_starts_over(self):
        item = self.add('poma', box=4, status=UserWord.STATUS_KNOWN,
                        due_at=datetime.utcnow() + timedelta(days=9))
        self.client.post('/my-dictionary/{}/status'.format(item.id))
        item = db.session.get(UserWord, item.id)
        self.assertEqual((UserWord.STATUS_LEARNING, 0, None), (item.status, item.box, item.due_at))

    def test_other_peoples_words(self):
        other = self.create_user(username='someone')
        item = UserWord(user_id=other.id, term='poma', translation='яблуко')
        db.session.add(item)
        db.session.commit()
        self.assertEqual(403, self.client.post('/my-dictionary/{}/review'.format(item.id),
                                               data={'grade': 'good'}).status_code)
        self.assertNotIn('poma', self.page())

    def test_a_break_every_session(self):
        for number in range(review.SESSION_SIZE + 2):
            self.add('paraula{}'.format(number))
        for _ in range(review.SESSION_SIZE):
            item = review.next_card(self.user.id, None, datetime.utcnow())
            self.client.post('/my-dictionary/{}/review'.format(item.id), data={'grade': 'good'})
        body = self.page()
        self.assertIn('Повторено поспіль: 20 слів', body)
        self.assertIn('До повторення: 2 слова', body)
        self.assertNotIn('value="good"', body)
        self.assertIn('value="good"', self.page('/my-dictionary/review?more=1'))
        self.assertIn('value="good"', self.page())

    def test_empty(self):
        self.assertIn('немає слів, які ви вчите', self.page())

    def test_sections_keep_their_own_words(self):
        house = self.add('house', 'будинок', lang='en')
        self.add('poma', 'яблуко')
        english = self.page('/english/my-dictionary/review')
        self.assertIn('house', english)
        self.assertIn('data-lang="en"', english)
        self.assertNotIn('poma', english)
        catalan = self.page()
        self.assertIn('poma', catalan)
        self.assertNotIn('house', catalan)
        response = self.client.post('/my-dictionary/{}/review'.format(house.id), data={'grade': 'hard'})
        self.assertTrue(response.headers['Location'].endswith('/english/my-dictionary/review'))

    def test_my_dictionary_links_to_the_cards(self):
        self.add('poma')
        self.add('house', lang='en')
        self.assertIn('href="/my-dictionary/review"', self.page('/my-dictionary'))
        self.assertIn('href="/english/my-dictionary/review"', self.page('/english/my-dictionary'))

    def test_the_switch(self):
        item = self.add('poma')
        features.set_override('word_review', False)
        self.assertEqual(404, self.client.get('/my-dictionary/review').status_code)
        self.assertEqual(404, self.client.get('/english/my-dictionary/review').status_code)
        self.assertEqual(404, self.client.post('/my-dictionary/{}/review'.format(item.id),
                                               data={'grade': 'good'}).status_code)
        self.assertNotIn('/my-dictionary/review', self.page('/my-dictionary'))

    def test_other_languages_have_no_cyrillic(self):
        self.add('poma', 'poma')
        cyrillic = re.compile('[а-яіїєґ]', re.IGNORECASE)
        for lang, word in (('en', 'Remembered'), ('fr', 'Je m’en souviens'), ('ca', 'Me’n recordo')):
            body = self.page('/my-dictionary/review?lang=' + lang).split('<main')[-1]
            self.assertIn(word, body)
            self.assertEqual([], cyrillic.findall(re.sub(r'<script.*?</script>', '', body, flags=re.S)), lang)
        self.client.post('/my-dictionary/{}/review'.format(UserWord.query.one().id), data={'grade': 'hard'})
        self.client.get('/my-dictionary/review?lang=fr')
        self.assertIn('reviendront demain', self.page())


class ReminderTests(AppTestCase):
    """The card in the corner of the page: words wait to be repeated."""

    URL = '/my-dictionary/reminder'

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)
        self.now = datetime.utcnow()

    def add(self, lang=None, user=None, **kwargs):
        db.session.add(UserWord(user_id=(user or self.user).id, term='mot', translation='слово', lang=lang, **kwargs))
        db.session.commit()

    def ask(self, url=URL):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code)
        self.assertEqual('no-store', response.headers['Cache-Control'])
        return response.get_json()

    def test_words_of_each_language(self):
        hour = timedelta(hours=1)
        self.add(due_at=self.now - hour)
        self.add(due_at=self.now - hour)
        self.add('en', due_at=self.now - hour)
        self.add('fr', due_at=self.now + 2 * hour)
        self.add('es', due_at=self.now - hour, status=UserWord.STATUS_KNOWN)
        self.add('de', due_at=self.now - hour, user=self.create_user('other'))
        answer = self.ask()
        self.assertEqual([
            {'language': 'Каталанська', 'code': 'ca', 'count': 2, 'words': '2 слова', 'url': '/my-dictionary/review'},
            {'language': 'Англійська', 'code': 'en', 'count': 1, 'words': '1 слово', 'url': '/english/my-dictionary/review'},
        ], answer['items'])
        self.assertAlmostEqual(7200, answer['ask_in'], delta=60)
        self.assertEqual('2 words', self.ask(self.URL + '?lang=en')['items'][0]['words'])

    def test_a_word_just_saved_is_not_a_reminder(self):
        self.add()
        self.assertEqual({'items': [], 'ask_in': None}, self.ask())
        self.add(date_added=self.now - timedelta(days=2))
        self.assertEqual(['1 слово'], [item['words'] for item in self.ask()['items']])

    def test_a_hidden_section_is_left_out(self):
        self.add('en', due_at=self.now - timedelta(hours=1))
        features.set_override('sections', False)
        self.assertEqual([], self.ask()['items'])

    def test_where_the_page_asks(self):
        asks = 'data-reminder="{}"'.format(self.URL)
        self.assertIn(asks, self.client.get('/catalan/').get_data(as_text=True))
        page = self.client.get('/my-dictionary').get_data(as_text=True)
        self.assertIn('Час повторити слова', page)
        # A bell in the header, hidden until words wait; nothing over the page.
        self.assertRegex(page.split('</header>')[0], r'id="word-bell"[^>]* hidden>')
        self.assertLess(page.index('id="themeToggle"'), page.index('id="word-bell"'))  # the bell nearer the edge
        # Not over the cards themselves, nor with the cards off, nor for a visitor.
        self.assertNotIn(asks, self.client.get('/my-dictionary/review').get_data(as_text=True))
        self.assertNotIn(asks, self.client.get('/english/my-dictionary/review').get_data(as_text=True))
        self.add(due_at=self.now - timedelta(hours=1))
        features.set_override('word_review', False)
        self.assertNotIn(asks, self.client.get('/catalan/').get_data(as_text=True))
        self.assertEqual([], self.ask()['items'])
        features.set_override('word_review', True)
        self.client.get('/logout')
        self.assertNotIn(asks, self.client.get('/catalan/').get_data(as_text=True))
        self.assertEqual([], self.ask()['items'])

    def test_messages_are_cards_too(self):
        self.client.post('/my-dictionary/add', data={'term': 'poma', 'translation': 'яблуко'})
        body = self.client.get('/my-dictionary').get_data(as_text=True)
        self.assertRegex(body, r'<div class="popup popup-success" role="status">\s*'
                               r'<div class="popup-body">«poma» додано')
        self.assertNotIn('popup-success', self.client.get('/my-dictionary').get_data(as_text=True))


class CardsWithCsrfTests(AppTestCase):
    """The answer is a form post: it must carry the page's token."""

    def test_the_token_of_the_page(self):
        user = self.create_user()
        self.login_as(user)
        self.app.config['WTF_CSRF_ENABLED'] = True
        try:
            item = UserWord(user_id=user.id, term='poma', translation='яблуко')
            db.session.add(item)
            db.session.commit()
            url = '/my-dictionary/{}/review'.format(item.id)
            self.assertEqual(400, self.client.post(url, data={'grade': 'good'}).status_code)
            body = self.client.get('/my-dictionary/review').get_data(as_text=True)
            token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', body).group(1)
            self.assertEqual(302, self.client.post(url, data={'grade': 'good', 'csrf_token': token}).status_code)
            self.assertEqual(1, db.session.get(UserWord, item.id).box)
        finally:
            self.app.config['WTF_CSRF_ENABLED'] = False


if __name__ == '__main__':
    unittest.main()
