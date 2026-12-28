"""Teachers (/teachers): signing up, the editor's approval, the catalogue
and learners' requests."""

import io
import re

from PIL import Image

from flaskblog import db, mail
from flaskblog.models import EMAIL_ACCEPTED, LessonRequest, TeacherProfile, User
from flaskblog.teachers.forms import video_id
from flaskblog.tests.helpers import AppTestCase

ABOUT = 'Проводжу живі уроки: говоримо від першої хвилини, а граматику пояснюю на прикладах. ' * 2


def answers(**changes):
    data = {'name': 'Марта П.', 'kind': 'professional', 'teaches': ['ca', 'es'], 'speaks': ['uk', 'en'],
            'lesson_types': ['conversation'], 'headline': 'Каталанська для життя', 'about': ABOUT,
            'price': '20', 'trial_price': '0', 'accepting': 'y', 'agree': 'y'}
    data.update(changes)
    return {key: value for key, value in data.items() if value is not None}


class TeacherTestCase(AppTestCase):

    def confirmed(self, username):
        user = self.create_user(username=username)
        user.email_confirmed_at = EMAIL_ACCEPTED
        db.session.commit()
        return user

    def teacher(self, username='marta', status=TeacherProfile.APPROVED, **values):
        fields = dict(name=username.title(), kind='tutor', headline='Hola', about=ABOUT, teaches=',ca,',
                      speaks=',uk,', price=15, status=status)
        fields.update(values)
        profile = TeacherProfile(user=self.confirmed(username), **fields)
        db.session.add(profile)
        db.session.commit()
        return profile

    def page(self, url):
        return self.client.get(url).get_data(as_text=True)

    def switch_to(self, user):
        self.client.get('/logout')
        self.login_as(user)


class SignUpTests(TeacherTestCase):

    def test_from_the_visitor_to_the_catalogue(self):
        editor = self.create_admin()
        editor.email_confirmed_at = EMAIL_ACCEPTED
        db.session.commit()
        self.assertIn('/register?next=/teachers/me', self.page('/teachers/join'))
        response = self.client.post('/register?next=/teachers/me', data={
            'username': 'marta', 'email': 'marta@example.com', 'password': 'secret', 'confirm_password': 'secret'})
        self.assertIn('next=/teachers/me', response.headers['Location'].replace('%2F', '/'))
        response = self.client.post(response.headers['Location'],
                                    data={'email': 'marta@example.com', 'password': 'secret'})
        self.assertEqual('/teachers/me', response.headers['Location'])
        with mail.record_messages() as letters:
            page = self.client.post('/teachers/me', data=answers(), follow_redirects=True).get_data(as_text=True)
        self.assertEqual([[editor.email]], [letter.recipients for letter in letters])
        self.assertIn('Анкета чекає перевірки', page)
        profile = TeacherProfile.query.one()
        self.assertEqual((',ca,es,', ',uk,en,', 20, 0), (profile.teaches, profile.speaks, profile.price,
                                                        profile.trial_price))
        # Nobody else sees it yet.
        address = '/teachers/{}'.format(profile.id)
        self.assertEqual(200, self.client.get(address).status_code)
        self.client.get('/logout')
        self.assertEqual(404, self.client.get(address).status_code)
        self.assertNotIn('Марта П.', self.page('/teachers'))
        self.assertNotIn(address + '?', self.page('/sitemap.xml'))
        # The editor publishes it.
        self.login_as(editor)
        self.assertIn('Марта П.', self.page('/teachers/review'))
        with mail.record_messages() as letters:
            self.client.post('/teachers/review', data={
                'id': profile.id, 'action': 'approved', 'seen': profile.date_updated.isoformat()})
        self.assertEqual([['marta@example.com']], [letter.recipients for letter in letters])
        self.client.get('/logout')
        self.assertIn('Марта П.', self.page('/teachers'))
        self.assertNotIn('marta@example.com', self.page(address))
        self.assertIn(address + '?', self.page('/sitemap.xml'))

    def test_the_way_survives_the_confirmation_letter(self):
        self.app.config['EMAIL_CONFIRMATION'] = True
        with mail.record_messages() as letters:
            self.client.post('/register?next=/teachers/me', data={
                'username': 'marta', 'email': 'marta@example.com', 'password': 'secret',
                'confirm_password': 'secret'})
        link = re.search(r'(/confirm/\S+)', letters[0].body).group(1)
        self.assertIn('teachers', self.client.get(link).headers['Location'])
        # An address of another site is not followed.
        response = self.client.post('/register?next=//evil.example', data={
            'username': 'anna', 'email': 'anna@example.com', 'password': 'secret', 'confirm_password': 'secret'})
        self.assertNotIn('evil', response.headers['Location'])

    def test_what_the_form_refuses(self):
        self.login_as(self.confirmed('marta'))
        for wrong in ({'agree': None}, {'teaches': None}, {'speaks': ['xx']}, {'kind': None}, {'about': 'Коротко'},
                      {'price': None}, {'price': '-5'}, {'price': '9999'}, {'video': 'https://example.com/v'},
                      {'picture': (io.BytesIO(b'not a picture'), 'me.png')}):
            response = self.client.post('/teachers/me', data=answers(**wrong))
            self.assertEqual(200, response.status_code, wrong)
            self.assertIn('invalid-feedback', response.get_data(as_text=True), wrong)
        self.assertEqual(0, TeacherProfile.query.count())
        self.client.post('/teachers/me', data=answers(price='0', trial_price='', video=''))
        self.assertEqual((0, None), (TeacherProfile.query.one().price, TeacherProfile.query.one().trial_price))

    def test_the_photo(self):
        from unittest import mock
        self.login_as(self.confirmed('marta'))
        picture = io.BytesIO()
        Image.new('RGB', (20, 20)).save(picture, 'PNG')
        picture.seek(0)
        with mock.patch('flaskblog.teachers.routes.save_picture', return_value='new.png'):
            self.client.post('/teachers/me', data=answers(picture=(picture, 'me.png')))
        self.assertEqual('new.png', User.query.filter_by(username='marta').one().image_file)

    def test_video_addresses(self):
        for link in ('https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'https://youtu.be/dQw4w9WgXcQ?t=3',
                     'https://m.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ&t=1',
                     'youtube.com/shorts/dQw4w9WgXcQ'):
            self.assertEqual('dQw4w9WgXcQ', video_id(link), link)
        for link in ('', None, 'javascript:alert(1)', 'https://evil.example/youtu.be/dQw4w9WgXcQ',
                     'https://youtu.be/dQw4w9WgXcQQ'):
            self.assertIsNone(video_id(link), link)

    def test_with_csrf_on(self):
        self.login_as(self.confirmed('marta'))
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.client.post('/teachers/me', data=answers())
        self.assertEqual(0, TeacherProfile.query.count())
        token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', self.page('/teachers/me')).group(1)
        self.client.post('/teachers/me', data=answers(csrf_token=token))
        self.assertEqual(1, TeacherProfile.query.count())


class ChangeTests(TeacherTestCase):

    def test_a_price_changes_at_once_and_a_text_is_read_again(self):
        self.login_as(self.confirmed('marta'))
        about = ABOUT + '\r\nДругий рядок'
        self.client.post('/teachers/me', data=answers(about=about))
        profile = TeacherProfile.query.one()
        profile.status = TeacherProfile.APPROVED
        db.session.commit()
        self.client.post('/teachers/me', data=answers(about=about, price='25', accepting=None))
        self.assertEqual((25, False, 'approved'), (profile.price, profile.accepting, profile.status))
        self.client.post('/teachers/me', data=answers(about=about, headline='Нове'))
        self.assertEqual('pending', profile.status)

    def test_sent_back_with_a_reason_and_sent_again(self):
        profile = self.teacher(status=TeacherProfile.PENDING)
        editor = self.create_admin()
        self.login_as(editor)
        seen = profile.date_updated.isoformat()
        self.client.post('/teachers/review', data={'id': profile.id, 'action': 'rejected', 'seen': seen})
        self.assertEqual('pending', profile.status)  # no reason given
        self.client.post('/teachers/review', data={'id': profile.id, 'action': 'approved', 'seen': 'older'})
        self.assertEqual('pending', profile.status)  # changed since the editor read it
        self.client.post('/teachers/review', data={'id': profile.id, 'action': 'rejected', 'seen': seen,
                                                   'note': 'Додайте досвід'})
        self.assertEqual('rejected', profile.status)
        self.switch_to(profile.user)
        self.assertIn('Додайте досвід', self.page('/teachers/me'))
        self.client.post('/teachers/me', data=answers())
        self.assertEqual('pending', profile.status)

    def test_only_an_editor_reviews(self):
        profile = self.teacher(status=TeacherProfile.PENDING)
        self.assertEqual(302, self.client.get('/teachers/review').status_code)
        self.login_as(profile.user)
        self.assertEqual(403, self.client.get('/teachers/review').status_code)
        self.assertEqual(403, self.client.post('/teachers/review', data={
            'id': profile.id, 'action': 'approved', 'seen': profile.date_updated.isoformat()}).status_code)
        self.assertEqual('pending', profile.status)

    def test_deleting_the_page_and_the_account(self):
        marta, olga = self.teacher(), self.teacher('olga')
        anna = self.confirmed('anna')
        for profile in (marta, olga):
            db.session.add(LessonRequest(teacher=profile, student=anna, lang='ca', message='Привіт', contact='@anna'))
        db.session.commit()
        self.login_as(marta.user)
        self.client.post('/teachers/me/delete')
        self.assertEqual(['Olga'], [profile.name for profile in TeacherProfile.query])
        self.assertEqual(1, LessonRequest.query.count())
        self.assertIsNotNone(User.query.filter_by(username='marta').first())
        self.switch_to(olga.user)
        self.client.post('/account/delete', data={'confirm': 'olga'})
        self.assertEqual((0, 0), (TeacherProfile.query.count(), LessonRequest.query.count()))
        self.assertIsNotNone(User.query.filter_by(username='anna').first())


class CatalogueTests(TeacherTestCase):

    def test_filters(self):
        self.teacher('marta', teaches=',ca,es,', price=30, kind='professional')
        self.teacher('olga', teaches=',en,', speaks=',uk,ca,', price=10, lesson_types=',exam,')
        for query, names in (('', ('Marta', 'Olga')), ('?language=ca', ('Marta',)), ('?speaks=ca', ('Olga',)),
                             ('?kind=professional', ('Marta',)), ('?price=20', ('Olga',)), ('?type=exam', ('Olga',)),
                             ('?language=de', ()), ('?language=zz&price=x', ('Marta', 'Olga'))):
            page = self.page('/teachers' + query)
            self.assertEqual(names, tuple(name for name in ('Marta', 'Olga') if '>' + name + '</a>' in page), query)
        page = self.page('/teachers?sort=cheap')
        self.assertLess(page.index('>Olga<'), page.index('>Marta<'))
        self.assertIn('noindex', self.page('/teachers?language=ca'))
        self.assertNotIn('noindex', self.page('/teachers?lang=en'))

    def test_what_a_teacher_writes_is_escaped(self):
        profile = self.teacher(about='<script>alert(1)</script>' + ABOUT, headline='"><img src=x>')
        for url in ('/teachers', '/teachers/{}'.format(profile.id)):
            page = self.page(url)
            self.assertNotIn('<script>alert(1)', page)
            self.assertNotIn('<img src=x>', page)

    def test_switched_off(self):
        profile = self.teacher()
        self.app.config['TEACHERS'] = False
        for url in ('/teachers', '/teachers/join', '/teachers/me', '/teachers/{}'.format(profile.id)):
            self.assertEqual(404, self.client.get(url).status_code, url)
        self.assertNotIn('/teachers', self.page('/'))
        self.assertNotIn('/teachers', self.page('/sitemap.xml'))
        self.login_as(profile.user)
        self.assertNotIn('/teachers', self.page('/account'))

    def test_other_languages_have_no_ukrainian(self):
        profile = self.teacher(about='A' * 120, trial_price=0, video_id='dQw4w9WgXcQ', lesson_types=',exam,')
        editor, anna = self.create_admin(), self.confirmed('anna')
        urls = ['/teachers', '/teachers?language=de', '/teachers/join', '/teachers/{}'.format(profile.id)]
        for user, more in ((None, []), (anna, ['/teachers/me', '/teachers/requests']),
                           (profile.user, ['/teachers/me', '/teachers/requests']), (editor, ['/teachers/review'])):
            self.client.get('/logout')
            if user:
                self.login_as(user)
            for lang in ('en', 'es', 'fr', 'ca', 'de'):
                for url in urls + more:
                    body = self.page(url + ('&' if '?' in url else '?') + 'lang=' + lang)
                    main = body.split('<main', 1)[1].split('<script', 1)[0]
                    self.assertIsNone(re.search('[а-яіїєґ]', main, re.I), (lang, url))


class RequestTests(TeacherTestCase):

    def ask(self, profile, **changes):
        data = {'lang': 'ca', 'message': 'Хочу вчити каталанську', 'contact': '@anna_tg'}
        data.update(changes)
        return self.client.post('/teachers/{}'.format(profile.id), data=data)

    def test_ask_and_answer(self):
        profile, anna, bob = self.teacher(trial_price=5), self.confirmed('anna'), self.confirmed('bob')
        profile.locale = 'en'
        db.session.commit()
        self.assertIn('/login?next=/teachers/', self.page('/teachers/{}'.format(profile.id)))
        self.login_as(anna)
        with mail.record_messages() as letters:
            self.ask(profile, trial='y')
        self.assertEqual([profile.user.email], letters[0].recipients)
        self.assertIn('lesson request', letters[0].subject)  # the teacher's language, not Anna's
        self.assertNotIn('anna', letters[0].body)
        lesson = LessonRequest.query.one()
        self.assertTrue(lesson.trial)
        self.assertIn('Ви вже надіслали запит', self.page('/teachers/{}'.format(profile.id)))
        self.ask(profile)
        self.assertEqual(1, LessonRequest.query.count())  # one at a time
        # A stranger neither sees nor answers it.
        self.switch_to(bob)
        self.assertNotIn('@anna_tg', self.page('/teachers/requests'))
        for action in ('accepted', 'cancel'):
            self.assertEqual(404, self.client.post('/teachers/requests/{}'.format(lesson.id), data={
                'action': action, 'reply': 'x'}).status_code)
        self.switch_to(profile.user)
        self.assertIn('@anna_tg', self.page('/teachers/requests'))
        self.client.post('/teachers/requests/{}'.format(lesson.id), data={'action': 'accepted'})
        self.assertEqual('new', lesson.status)  # says how they will meet, or nothing is sent
        with mail.record_messages() as letters:
            self.client.post('/teachers/requests/{}'.format(lesson.id), data={
                'action': 'accepted', 'reply': 'Напишу завтра'})
        self.assertEqual([anna.email], letters[0].recipients)
        self.client.post('/teachers/requests/{}'.format(lesson.id), data={'action': 'declined'})
        self.assertEqual('accepted', lesson.status)
        self.switch_to(anna)
        self.assertIn('Напишу завтра', self.page('/teachers/requests'))
        self.client.post('/teachers/requests/{}'.format(lesson.id), data={'action': 'cancel'})
        self.assertEqual(0, LessonRequest.query.count())

    def test_who_cannot_ask(self):
        profile, anna = self.teacher(), self.confirmed('anna')
        self.ask(profile)  # not logged in
        self.login_as(profile.user)
        self.ask(profile)  # oneself
        self.switch_to(anna)
        self.ask(profile, lang='de')  # a language not taught
        profile.accepting = False
        db.session.commit()
        self.ask(profile)
        profile.accepting, profile.status = True, TeacherProfile.PENDING
        db.session.commit()
        self.assertEqual(404, self.ask(profile).status_code)
        self.assertEqual(0, LessonRequest.query.count())

    def test_no_more_than_ten_a_day(self):
        self.login_as(self.confirmed('anna'))
        for number in range(11):
            self.ask(self.teacher('teacher{}'.format(number)))
        self.assertEqual(10, LessonRequest.query.count())

    def test_with_csrf_on(self):
        profile, anna = self.teacher(), self.confirmed('anna')
        self.login_as(anna)
        self.app.config['WTF_CSRF_ENABLED'] = True

        def token(url):
            return re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', self.page(url)).group(1)

        self.ask(profile)
        self.assertEqual(0, LessonRequest.query.count())
        self.ask(profile, csrf_token=token('/teachers/{}'.format(profile.id)))
        lesson = LessonRequest.query.one()
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.switch_to(profile.user)
        self.app.config['WTF_CSRF_ENABLED'] = True
        address = '/teachers/requests/{}'.format(lesson.id)
        self.client.post(address, data={'action': 'accepted', 'reply': 'Так'})
        self.assertEqual('new', lesson.status)
        self.client.post(address, data={'action': 'accepted', 'reply': 'Так',
                                        'csrf_token': token('/teachers/requests')})
        self.assertEqual('accepted', lesson.status)
