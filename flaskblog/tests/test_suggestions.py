"""Proposing a book, a video, a lesson or anything else (/suggest) and the
editors' list of proposals (/suggestions)."""

import re

from flaskblog import db
from flaskblog.grammar import service as grammar_service
from flaskblog.models import GrammarUnit, Post, SiteSuggestion, User
from flaskblog.phonetics import service as phonetics_service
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
        self.assertIn('href="/suggest"', self.client.get('/catalan/').get_data(as_text=True))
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
        for wrong in ({'title': '  '}, {'title': 'x' * 501}, {'kind': 'car'}, {'lang': 'xx'},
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
        self.assertRegex(page, r'class="lc-logo"[^>]* href="/ukrainian/"')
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


class BoxTests(AppTestCase):
    """The small form in lessons and lists."""

    JSON = {'Accept': 'application/json'}
    PAGES = ('/grammar', '/phonetics', '/reading', '/reading/othello', '/c1', '/lessons',
             '/ukrainian/grammar', '/ukrainian/grammar/1', '/ukrainian/reading', '/english/phonetics')

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        db.session.commit()
        self.user = self.create_user()
        self.lessons = (url_for_first(GrammarUnit, '/grammar/'),
                        '/phonetics/' + phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]['slug'])

    def send(self, url='/suggest', **data):
        data = dict({'kind': 'video', 'lang': 'ca', 'title': 'Un vídeo', 'page': '/grammar'}, **data)
        return self.client.post(url, data=data, headers=self.JSON)

    def test_on_lessons_and_lists_for_everyone(self):
        for url in self.PAGES + self.lessons:
            page = self.client.get(url).get_data(as_text=True)
            self.assertEqual(1, page.count('id="suggest"'), url)
            self.assertIn('href="/login?next={}%23suggest"'.format(url), page)
        self.login_as(self.user)
        for url in self.PAGES + self.lessons:
            page = self.client.get(url).get_data(as_text=True)
            self.assertIn('name="page" value="{}"'.format(url), page)
            self.assertEqual(1, page.count(' checked>'), url)

    def test_after_logging_in_back_to_the_form(self):
        response = self.client.post('/login?next=%2Fgrammar%23suggest',
                                    data={'email': self.user.email, 'password': 'secret'})
        self.assertTrue(response.headers['Location'].endswith('/grammar#suggest'))

    def test_sent_from_a_lesson(self):
        self.login_as(self.user)
        answer = self.send('/suggest?section=ukrainian', lang='uk', page='/ukrainian/grammar/1')
        self.assertTrue(answer.get_json()['ok'])
        item = SiteSuggestion.query.one()
        self.assertEqual(('video', 'uk', '/ukrainian/grammar/1'), (item.kind, item.lang, item.page))
        self.assertIn('href="/ukrainian/grammar/1"', self.client.get('/suggest').get_data(as_text=True))

    def test_what_is_wrong_is_said_in_place(self):
        self.login_as(self.user)
        for wrong in ({'title': ''}, {'link': 'nothing'}, {'kind': 'car'}):
            answer = self.send(**wrong)
            self.assertEqual(400, answer.status_code)
            self.assertTrue(answer.get_json()['message'])
        self.assertEqual(0, SiteSuggestion.query.count())
        for number in range(routes.PER_DAY):
            self.send()
        self.assertIn('завтра', self.send().get_json()['message'])

    def test_without_javascript_back_to_the_lesson(self):
        self.login_as(self.user)
        data = {'kind': 'book', 'lang': 'ca', 'title': 'x'}
        response = self.client.post('/suggest', data=dict(data, page='/grammar'))
        self.assertEqual('/grammar', response.headers['Location'])
        for bad in ('https://evil.example/', '//evil.example', 'javascript:alert(1)', '/' + 'x' * 300):
            response = self.client.post('/suggest', data=dict(data, page=bad))
            self.assertEqual('/suggest', response.headers['Location'], bad)
        self.assertEqual(1, SiteSuggestion.query.filter(SiteSuggestion.page.isnot(None)).count())

    def test_no_cyrillic_in_other_languages(self):
        for _turn in range(2):  # a visitor, then someone logged in
            for lang in ('en', 'es', 'fr', 'ca', 'de'):
                for url in ('/grammar', '/reading', self.lessons[0], '/reading/othello'):
                    page = self.client.get(url + '?lang=' + lang).get_data(as_text=True)
                    form = page.split('id="suggest"')[1].split('</details>')[0]
                    self.assertIsNone(re.search('[а-яіїєґ]', form, re.I), (lang, url))
            self.login_as(self.user)


class ReportTests(AppTestCase):
    """"Report a mistake" at the end of every lesson."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        self.user = self.create_user()
        db.session.add(Post(title='Old', content='x', slug='old', user_id=self.user.id))
        db.session.commit()
        self.lessons = (url_for_first(GrammarUnit, '/grammar/'),
                        '/phonetics/' + phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]['slug'],
                        '/lesson/old', '/ukrainian/grammar/1', '/english/phonetics/1', '/german/grammar/1')

    def form(self, url):
        return self.client.get(url).get_data(as_text=True).split('id="report"')[1].split('</details>')[0]

    def send(self, url='/suggest', **data):
        data = dict({'kind': 'mistake', 'lang': 'ca', 'title': 'casa, no caza', 'page': '/grammar/x?lang=es'}, **data)
        return self.client.post(url, data=data, headers={'Accept': 'application/json'})

    def test_in_every_lesson_for_everyone(self):
        for url in self.lessons:
            self.assertEqual(1, self.client.get(url).get_data(as_text=True).count('id="report"'), url)
            self.assertIn('href="/login?next={}%23report"'.format(url), self.form(url))
        self.login_as(self.user)
        for url in self.lessons:
            self.assertIn('name="page" value="{}?lang=es"'.format(url), self.form(url + '?lang=es'))

    def test_no_cyrillic_in_other_languages(self):
        for _turn in range(2):  # a visitor, then someone logged in
            for lang in ('en', 'es', 'fr', 'ca', 'de'):
                self.assertIsNone(re.search('[а-яіїєґ]', self.form(self.lessons[0] + '?lang=' + lang), re.I), lang)
            self.login_as(self.user)

    def test_sent_and_answered(self):
        self.login_as(self.user)
        answer = self.send('/suggest?section=german', lang='de', page='/german/grammar/1?lang=es').get_json()
        self.assertEqual((True, 'Дякуємо! Ми перевіримо й виправимо.'), (answer['ok'], answer['message']))
        item = SiteSuggestion.query.one()
        self.assertEqual(('mistake', 'de', '/german/grammar/1?lang=es'), (item.kind, item.lang, item.page))
        self.client.get('/logout')
        self.login_as(self.create_admin())
        page = self.client.get('/suggestions').get_data(as_text=True)
        for text in ('Помилка в уроці', 'casa, no caza', 'href="/german/grammar/1?lang=es"', '>Виправлено</button>',
                     '>Не помилка</button>'):
            self.assertIn(text, page)
        self.assertNotIn('>Прийняти</button>', page)
        self.client.post('/suggestions/{}/accept'.format(item.id))
        self.client.get('/logout')
        self.login_as(self.user)
        self.assertIn('Виправлено', self.client.get('/suggest').get_data(as_text=True))

    def test_not_a_kind_to_propose(self):
        self.login_as(self.user)
        self.assertNotIn('value="mistake"', self.client.get('/suggest').get_data(as_text=True))
        self.assertEqual(400, self.send(title=' ').status_code)

    def test_a_limit_of_its_own(self):
        self.login_as(self.user)
        for number in range(routes.PER_DAY):
            db.session.add(SiteSuggestion(user_id=self.user.id, kind='book', title=str(number)))
        db.session.commit()
        self.assertTrue(self.send().get_json()['ok'])
        for number in range(routes.MISTAKES_PER_DAY):
            db.session.add(SiteSuggestion(user_id=self.user.id, kind='mistake', title=str(number)))
        db.session.commit()
        self.assertIn('завтра', self.send().get_json()['message'])


def url_for_first(model, prefix):
    return prefix + model.query.order_by(model.number).first().slug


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
        self.assertNotIn('href="/suggestions"', self.client.get('/catalan/').get_data(as_text=True))

    def test_decisions(self):
        self.login_as(self.create_admin())
        self.assertIn('<span class="beta-badge">1</span>', self.client.get('/catalan/').get_data(as_text=True))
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
        # The form in a lesson, open for too long: a fresh token, and once more.
        answer = self.client.post('/suggest', data=dict(data, csrf_token='old'),
                                  headers={'Accept': 'application/json'})
        self.assertEqual(400, answer.status_code)
        answer = self.client.post('/suggest', data=dict(data, csrf_token=answer.get_json()['token']),
                                  headers={'Accept': 'application/json'})
        self.assertTrue(answer.get_json()['ok'])
        item = SiteSuggestion.query.one()
        report = {'kind': 'mistake', 'lang': 'ca', 'title': 'x'}
        self.assertEqual(400, self.client.post('/suggest', data=report, headers={'Accept': 'application/json'}).status_code)
        report['csrf_token'] = self.token('/german/grammar/1')
        self.assertTrue(self.client.post('/suggest', data=report, headers={'Accept': 'application/json'}).get_json()['ok'])
        address = '/suggestions/{}/accept'.format(item.id)
        self.client.post(address)
        self.assertEqual('open', item.status)
        self.client.post(address, data={'csrf_token': self.token('/suggestions')})
        db.session.refresh(item)
        self.assertEqual('accepted', item.status)
