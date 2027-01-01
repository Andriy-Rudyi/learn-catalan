"""Reading reminders (flaskblog/reminders/)."""

import base64
import json
import re
import urllib.error
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest import mock

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from flaskblog import db
from flaskblog.models import PushDevice, ReadingProgress, ReadingReminder, User
from flaskblog.reminders import push, routes, schedule, send
from flaskblog.tests.helpers import AppTestCase
from flaskblog.users.accounts import delete_account

PAGE = '/reading-reminder'
PHONE = 'https://fcm.googleapis.com/fcm/send/abc'
FORM = {'frequency': 'daily', 'time': '20:00', 'timezone': 'Europe/Kyiv', 'month_day': '1'}


def reminder(**values):
    values = dict({'frequency': 'daily', 'days': None, 'time': '20:00', 'timezone': 'Europe/Madrid', 'month_day': 1,
                   'started': date(2027, 1, 1)}, **values)
    return SimpleNamespace(weekdays=lambda: [int(day) for day in values['days'] or ''], **values)


class ScheduleTests(AppTestCase):

    def times(self, item, start, count):
        found = [start]
        for _time in range(count):
            found.append(schedule.following(item, found[-1]))
        return [schedule.local(moment, item.timezone).strftime('%d.%m %H:%M') for moment in found[1:]]

    def test_when(self):
        friday = datetime(2027, 1, 1, 12)
        self.assertEqual(['01.01 20:00', '02.01 20:00'], self.times(reminder(), friday, 2))
        self.assertEqual(['04.01 20:00', '07.01 20:00', '11.01 20:00'],
                         self.times(reminder(frequency='weekly', days='03'), friday, 3))
        self.assertEqual(['31.01 20:00', '28.02 20:00', '31.03 20:00'],
                         self.times(reminder(frequency='monthly', month_day=31), friday, 3))
        every_other = reminder(frequency='biweekly', days='0')
        every_other.started = schedule.first_day(every_other, friday)
        self.assertEqual(['04.01 20:00', '18.01 20:00', '01.02 20:00'], self.times(every_other, friday, 3))

    def test_the_hour_stays_when_the_clocks_change(self):
        days = self.times(reminder(), datetime(2027, 3, 27, 12), 3)  # summer time from 28 March
        self.assertEqual(['27.03 20:00', '28.03 20:00', '29.03 20:00'], days)
        self.assertEqual(datetime(2027, 3, 28, 18), schedule.following(reminder(), datetime(2027, 3, 27, 20)))

    def test_rules_of_a_calendar(self):
        self.assertEqual('FREQ=DAILY', schedule.rule(reminder()))
        self.assertEqual('FREQ=WEEKLY;WKST=MO;BYDAY=MO,SU', schedule.rule(reminder(frequency='weekly', days='06')))
        self.assertEqual('FREQ=WEEKLY;INTERVAL=2;WKST=MO;BYDAY=WE',
                         schedule.rule(reminder(frequency='biweekly', days='2')))
        self.assertEqual('FREQ=MONTHLY;BYMONTHDAY=5', schedule.rule(reminder(frequency='monthly', month_day=5)))

    def test_zones(self):
        self.assertTrue(schedule.known_zone('America/Toronto'))
        for name in ('', 'Nowhere/City', '../../etc/passwd', 'x' * 500, 'Europe'):
            self.assertFalse(schedule.known_zone(name), name)


class PushTests(AppTestCase):

    def test_only_the_services_of_browsers(self):
        for good in (PHONE, 'https://updates.push.services.mozilla.com/wpush/v2/x', 'https://web.push.apple.com/Q',
                     'https://db5p.notify.windows.com/w/?token=x'):
            self.assertTrue(push.good_endpoint(good), good)
        for bad in ('http://fcm.googleapis.com/x', 'https://127.0.0.1/', 'https://fcm.googleapis.com.evil.com/x',
                    'https://evilpush.apple.com/x', 'https://fcm.googleapis.com:8000/x',
                    'https://a@fcm.googleapis.com/x', 'https://fcm.googleapis.com:x/', '', 'file:///etc/passwd'):
            self.assertFalse(push.good_endpoint(bad), bad)

    def sent(self, answer):
        with mock.patch('urllib.request.OpenerDirector.open', side_effect=answer) as opened:
            result = push.send(PHONE, 'https://example.com')
        return result, opened.call_args[0][0]

    def test_signed_and_empty(self):
        result, request = self.sent([mock.MagicMock()])
        self.assertEqual(('sent', b'', 'POST'), (result, request.data, request.get_method()))
        token, key = re.fullmatch(r'vapid t=(\S+), k=(\S+)', request.get_header('Authorization')).groups()
        self.assertEqual(push.public_key(), key)
        point = base64.urlsafe_b64decode(key + '=')
        self.assertEqual(65, len(point))
        public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
        told = jwt.decode(token, public, algorithms=['ES256'], audience='https://fcm.googleapis.com')
        self.assertEqual('https://example.com', told['sub'])

    def test_answers(self):
        def refused(code):
            return urllib.error.HTTPError(PHONE, code, '', {}, None)
        self.assertEqual('gone', self.sent(refused(410))[0])
        self.assertEqual('gone', self.sent(refused(404))[0])
        self.assertEqual('failed', self.sent(refused(403))[0])
        self.assertEqual('failed', self.sent(refused(302))[0])
        self.assertEqual('failed', self.sent(urllib.error.URLError('x'))[0])


class ReminderTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)
        routes._tests.hits.clear()
        self.sent = []
        patch = mock.patch.object(push, 'send', lambda endpoint, contact: self.sent.append(endpoint) or self.answer)
        patch.start()
        self.addCleanup(patch.stop)
        self.answer = 'sent'

    def save(self, **values):
        return self.client.post(PAGE, data=dict(FORM, **values), follow_redirects=True).get_data(as_text=True)

    def switch_on(self, endpoint=PHONE, **more):
        return self.client.post(PAGE + '/device', data=dict(endpoint=endpoint, **more))

    def due(self, **late):
        """Make the reminder due, and send what is."""
        now = datetime.utcnow()
        ReadingReminder.query.update({'next_at': now - timedelta(**late)})
        db.session.commit()
        return send.tick(now)

    def test_set_change_and_turn_off(self):
        self.assertIn('Поставити нагадування', self.client.get(PAGE).get_data(as_text=True))
        self.assertIn('Нагадування збережено', self.save())
        found = ReadingReminder.query.one()
        self.assertEqual('20:00', schedule.local(found.next_at, 'Europe/Kyiv').strftime('%H:%M'))
        self.assertGreater(found.next_at, datetime.utcnow())
        page = self.save(frequency='weekly', days=['6', '2'], time='07:30')
        self.assertIn('Наступне нагадування', page)
        found = ReadingReminder.query.one()
        self.assertEqual(('weekly', '26', '07:30'), (found.frequency, found.days, found.time))
        self.assertIn(schedule.local(found.next_at, 'Europe/Kyiv').weekday(), (2, 6))
        self.client.post(PAGE + '/off')
        self.assertEqual(0, ReadingReminder.query.count())

    def test_what_is_refused(self):
        for bad in ({'frequency': 'hourly'}, {'time': '25:00'}, {'time': ''}, {'frequency': 'weekly'},
                    {'frequency': 'biweekly', 'days': ['9', 'x']}):
            self.assertNotIn('Нагадування збережено', self.save(**bad), bad)
        self.assertEqual(0, ReadingReminder.query.count())
        self.save(timezone='Nowhere/City', month_day='99', book='en/nothing')
        found = ReadingReminder.query.one()
        self.assertEqual(('Europe/Madrid', 28, None), (found.timezone, found.month_day, found.book_work))

    def test_sent_once_and_moved_on(self):
        self.save()
        self.switch_on()
        self.assertEqual(0, send.tick())
        self.assertEqual(1, self.due(minutes=3))
        self.assertEqual(0, send.tick())
        self.assertEqual([PHONE], self.sent)
        self.assertGreater(ReadingReminder.query.one().next_at, datetime.utcnow())

    def test_not_when_late_or_already_read(self):
        self.save()
        self.switch_on()
        self.assertEqual(0, self.due(hours=4))
        self.client.post('/reading/othello/progress', data={'part': 1, 'word': 30})
        self.assertEqual(0, self.due(minutes=3))
        ReadingProgress.query.update({'date_updated': datetime.utcnow() - timedelta(days=1)})
        db.session.commit()
        self.assertEqual(1, self.due(minutes=3))

    def test_a_copy_of_the_database_sends_nothing(self):
        self.save()
        self.switch_on()
        self.app.config['SECRET_KEY'] = 'another site'
        self.assertEqual(0, self.due(minutes=3))
        self.app.config['SECRET_KEY'] = 'and another'
        self.assertEqual([], self.sent)

    def test_devices(self):
        self.assertEqual(400, self.switch_on('https://example.com/x').status_code)
        self.assertEqual(200, self.switch_on().status_code)
        self.switch_on()
        self.assertEqual(1, PushDevice.query.count())
        self.save()
        self.assertIn('Надіслано', self.client.post(PAGE + '/test', follow_redirects=True).get_data(as_text=True))
        self.answer = 'failed'
        self.client.post(PAGE + '/test')
        self.assertTrue(ReadingReminder.query.one().failed)
        self.assertIn('Останнє нагадування не вдалося', self.client.get(PAGE).get_data(as_text=True))
        self.answer = 'gone'
        self.client.post(PAGE + '/test')
        self.assertEqual(0, PushDevice.query.count())
        for number in range(12):
            self.switch_on(PHONE + str(number))
        self.assertEqual(routes.DEVICES, PushDevice.query.count())
        # The browser goes to whoever is logged in there; nobody else turns it off.
        self.client.get('/logout')
        self.assertEqual(302, self.switch_on().status_code)
        self.login_as(self.create_user('other'))
        self.switch_on(PHONE + '11')
        self.switch_on(PHONE + '10', off='1')
        self.assertEqual(routes.DEVICES - 1, PushDevice.query.filter_by(user_id=self.user.id).count())
        self.switch_on(PHONE + '11', off='1')
        self.assertEqual(routes.DEVICES - 1, PushDevice.query.count())

    def said(self):
        return self.client.get(PAGE + '/message.json').json

    def test_what_it_says(self):
        self.assertEqual({}, self.said())
        self.save()
        self.assertEqual('/account', self.said()['url'])
        self.client.post('/reading/othello/progress', data={'part': 4, 'word': 30})
        self.assertEqual('/reading/othello/2/1#continue', self.said()['url'])
        self.assertIn('прочитано 1%. Продовжити: Acte II, escena 1', self.said()['body'])
        alice = '/english/reading/alice-in-wonderland'
        self.assertIn('value="en/alice-in-wonderland" selected',
                      self.client.get(PAGE + '?book=en/alice-in-wonderland').get_data(as_text=True))
        self.save(book='en/alice-in-wonderland')
        self.assertEqual(alice + '/1', self.said()['url'])
        for part in range(1, 13):
            self.client.post(alice + '/progress', data={'part': part, 'finished': 1})
        self.assertEqual('/reading/othello/2/1#continue', self.said()['url'])  # Alice is finished
        self.client.get('/logout')
        self.assertEqual({}, self.said())

    def read(self, url, **ago):
        self.client.post(url + '/progress', data={'part': 1, 'word': 30})
        lang = 'en' if 'english' in url else 'ca'
        ReadingProgress.query.filter_by(lang=lang).update({'date_updated': datetime.utcnow() - timedelta(**ago)})
        db.session.commit()

    def rows(self):
        return {item.study_lang: item.paused for item in ReadingReminder.query}

    def test_one_for_each_language(self):
        self.switch_on()
        self.save(study='ca')
        self.save(study='en', time='09:00', book='ca/othello')  # not a book in English
        self.assertEqual({'ca': False, 'en': False}, self.rows())
        self.assertIsNone(ReadingReminder.query.filter_by(study_lang='en').one().book_work)
        self.read('/reading/othello', days=0)
        self.read('/english/reading/alice-in-wonderland', days=2)
        self.assertEqual(1, self.due(minutes=3))  # Catalan has been read today, English not
        said = self.said()
        self.assertEqual(('Час читати: English', 'readingen', []), (said['title'], said['tag'], said['others']))
        self.assertIn('/english/reading/alice-in-wonderland/1#continue', said['url'])
        self.read('/reading/othello', days=2)
        self.assertEqual(2, self.due(minutes=3))  # both at once: the browser shows both
        said = self.said()
        self.assertEqual({'readingen', 'readingca'}, {said['tag'], said['others'][0]['tag']})
        # The page opens at the language of the book, and one is turned off alone.
        page = self.client.get(PAGE + '?book=en/alice-in-wonderland').get_data(as_text=True)
        self.assertIn('name="study" value="en"', page)
        self.assertIn('value="09:00"', page)
        self.assertNotIn('value="ca/othello"', page)
        self.assertIn('UID:readingen-', self.client.get(PAGE + '/calendar.ics?study=en').get_data(as_text=True))
        self.app.config['LANGUAGE_SECTIONS'] = False
        self.assertEqual(1, self.due(minutes=3))
        self.app.config['LANGUAGE_SECTIONS'] = True
        self.client.post(PAGE + '/off', data={'study': 'en'})
        self.assertEqual({'ca': False}, self.rows())

    def test_without_a_book_it_leads_to_the_library(self):
        self.save(study='en')
        self.assertEqual('/english/reading', self.said()['url'])

    def test_the_way_is_chosen_and_nothing_is_lost(self):
        self.switch_on()
        self.assertNotIn('id="reminder-other-way"', self.client.get(PAGE).get_data(as_text=True))
        self.save(time='21:00')
        # Looking at the other way changes nothing until something is saved there.
        page = self.client.post(PAGE + '/way', data={'each': '1'}, follow_redirects=True).get_data(as_text=True)
        self.assertIn('id="reminder-other-way"', page)
        self.assertEqual({'': False}, self.rows())
        self.save(study='en')
        self.save(study='ca')
        self.assertEqual({'': True, 'en': False, 'ca': False}, self.rows())
        self.assertEqual(2, self.due(minutes=3))  # not the one for all
        # And back: the old one, with its hour, at its next time.
        page = self.client.post(PAGE + '/way', data={'each': ''}, follow_redirects=True).get_data(as_text=True)
        self.assertIn('value="21:00"', page)
        self.assertEqual({'': False, 'en': True, 'ca': True}, self.rows())
        self.assertGreater(ReadingReminder.query.filter_by(study_lang='').one().next_at, datetime.utcnow())
        self.assertEqual(1, self.due(minutes=3))

    def test_no_choice_on_a_site_of_one_language(self):
        self.app.config['LANGUAGE_SECTIONS'] = False
        page = self.client.get(PAGE).get_data(as_text=True)
        self.assertNotIn(PAGE + '/way', page)
        self.assertIn('Нагадування збережено', self.save(study='en'))
        self.assertEqual({'': False}, self.rows())

    def test_warns_when_there_is_nowhere_to_send(self):
        def warned():
            page = self.client.get(PAGE).get_data(as_text=True)
            hidden = bool(re.search(r'id="reminder-test"\s+hidden', page))
            self.assertEqual(hidden, 'id="reminder-nowhere"' in page)
            return hidden
        self.save()
        self.assertTrue(warned())
        self.switch_on()
        self.assertFalse(warned())
        self.switch_on(off='1')
        self.assertTrue(warned())
        self.user.telegram_id = 77
        db.session.commit()
        self.save(telegram='1')
        self.assertTrue(warned())  # the site has no bot
        self.app.config['LANGS_BOT_TOKEN'] = 'secret-token'
        self.assertFalse(warned())

    def test_telegram(self):
        self.assertNotIn('name="telegram"', self.client.get(PAGE).get_data(as_text=True))
        self.app.config['LANGS_BOT_TOKEN'] = 'secret-token'
        self.assertNotIn('name="telegram"', self.client.get(PAGE).get_data(as_text=True))
        self.user.telegram_id = 77
        db.session.commit()
        self.assertIn('name="telegram"', self.client.get(PAGE).get_data(as_text=True))
        self.client.get('/?lang=en')
        self.save(telegram='1')
        self.client.post('/reading/othello/progress', data={'part': 4, 'word': 30})
        ReadingProgress.query.update({'date_updated': datetime.utcnow() - timedelta(days=1)})
        with mock.patch('urllib.request.urlopen') as opened:
            self.assertEqual(1, self.due(minutes=3))
        body = json.loads(opened.call_args[0][0].data)
        self.assertEqual(77, body['chat_id'])
        self.assertNotRegex(body['text'], '[а-яіїєґ]')
        self.assertEqual('http://localhost/reading/othello/2/1#continue',
                         body['reply_markup']['inline_keyboard'][0][0]['web_app']['url'])
        with mock.patch('urllib.request.urlopen', side_effect=urllib.error.URLError('x')), \
                self.assertLogs(self.app.logger, 'WARNING') as logs:
            self.assertEqual(0, self.due(minutes=3))
        self.assertNotIn('secret-token', ' '.join(logs.output))

    def test_calendar(self):
        self.assertEqual(302, self.client.get(PAGE + '/calendar.ics').status_code)
        page = self.save(frequency='weekly', days=['0'], time='07:30')
        found = self.client.get(PAGE + '/calendar.ics')
        self.assertEqual('text/calendar', found.mimetype)
        text = found.get_data(as_text=True)
        self.assertRegex(text, r'\r\nDTSTART:\d{8}T073000\r\n')
        self.assertIn('\r\nRRULE:FREQ=WEEKLY;WKST=MO;BYDAY=MO\r\n', text)
        self.assertIn('https://calendar.google.com/calendar/render?action=TEMPLATE', page)

    def test_worker_and_manifest(self):
        worker = self.client.get('/push-worker.js?lang=en')
        self.assertEqual(('text/javascript', 'no-cache'), (worker.mimetype, worker.headers['Cache-Control']))
        text = worker.get_data(as_text=True)
        self.assertIn('Time to read', text)
        self.assertNotIn("addEventListener('fetch'", text)
        icon = self.client.get('/app.webmanifest').get_json(force=True)['icons'][0]['src']
        self.assertEqual(200, self.client.get(icon).status_code)

    def test_with_csrf(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.save()
        self.assertEqual(0, ReadingReminder.query.count())
        late = self.switch_on(csrf_token='old')
        self.assertEqual(419, late.status_code)
        self.assertEqual(200, self.switch_on(csrf_token=late.json['token']).status_code)
        token = re.search(r'name="csrf_token" value="([^"]+)"', self.client.get(PAGE).get_data(as_text=True)).group(1)
        self.save(csrf_token=token)
        self.assertEqual(1, ReadingReminder.query.count())
        for action in ('/test', '/off', '/way'):
            self.client.post(PAGE + action)
        self.assertEqual(([], 1), (self.sent, ReadingReminder.query.count()))

    def test_needs_login_and_goes_with_the_account(self):
        self.save()
        self.switch_on()
        self.client.get('/logout')
        for url in (PAGE, PAGE + '/calendar.ics'):
            self.assertEqual(302, self.client.get(url).status_code)
        delete_account(db.session.get(User, self.user.id))
        self.assertEqual((0, 0), (ReadingReminder.query.count(), PushDevice.query.count()))

    def test_other_languages(self):
        self.save(frequency='weekly', days=['1'])
        self.switch_on()
        for lang in ('en', 'fr', 'ca', 'de'):
            for study in ('all', 'en'):  # the second: the other way, not set yet
                page = self.client.get('{}?study={}&lang={}'.format(PAGE, study, lang)).get_data(as_text=True)
                body = page.split('<main', 1)[-1].split('<footer')[0].replace('Українська', '')
                self.assertNotRegex(body, '[а-яіїєґ]{2}', (lang, study))
                self.assertNotIn('\\u04', body, (lang, study))
