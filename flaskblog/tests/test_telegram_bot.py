"""The Telegram bot's profile (deploy/telegram/langs_app.json and
scripts/telegram_bot_profile.py): within Telegram's limits, in every
language the site speaks, and sent as the Bot API expects."""

import importlib.util
import os
import unittest

from flaskblog.tests.helpers import AppTestCase

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')


def _script():
    spec = importlib.util.spec_from_file_location(
        'telegram_bot_profile', os.path.join(ROOT, 'scripts', 'telegram_bot_profile.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TelegramBotProfileTests(unittest.TestCase):

    def setUp(self):
        self.script = _script()
        self.profile = self.script.load()

    def test_texts_fit_telegram_limits(self):
        texts = self.script.texts(self.profile)
        self.assertEqual({'', 'uk', 'ru', 'es', 'fr', 'de'}, set(texts))
        for code, entry in texts.items():
            for field, limit in self.script.LIMITS.items():
                self.assertTrue(entry[field].strip(), (code, field))
                self.assertLessEqual(len(entry[field]), limit, (code, field))
        self.assertEqual(texts['uk'], texts['ru'])  # as on the site, Russian goes to Ukrainian

    def test_calls(self):
        calls = self.script.calls(self.profile)
        self.assertEqual(6 * 3 + 2, len(calls))
        self.assertEqual(('setWebhook', {'url': 'https://learn-catalan.onrender.com/telegram/webhook',
                                         'allowed_updates': ['message'], 'drop_pending_updates': True}),
                         calls[-1])
        method, params = calls[-2]
        self.assertEqual('setChatMenuButton', method)
        self.assertEqual('web_app', params['menu_button']['type'])
        self.assertTrue(params['menu_button']['web_app']['url'].startswith('https://'))
        self.assertIn(('setMyName', {'name': 'Langs: aprende catalán', 'language_code': 'es'}), calls)

    def test_without_a_token_nothing_is_sent(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': ''}), \
                mock.patch.object(self.script, 'call') as call:
            self.assertEqual(1, self.script.main([]))
        call.assert_not_called()

    def test_a_dropped_connection_is_tried_again(self):
        import urllib.error
        from unittest import mock

        class Answer:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, *args):
                return b'{"ok": true}'

        with mock.patch.object(self.script.urllib.request, 'urlopen',
                               side_effect=[ConnectionResetError(104, 'reset'), Answer()]) as urlopen, \
                mock.patch.object(self.script.time, 'sleep'):
            self.assertEqual({'ok': True}, self.script.call('x', 'setMyName', {}))
        self.assertEqual(2, urlopen.call_count)

    def test_another_bots_token_is_refused(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': 'x'}), \
                mock.patch.object(self.script, 'call',
                                  return_value={'ok': True, 'result': {'username': 'langsite_alerts_bot'}}) as call:
            self.assertEqual(1, self.script.main([]))
        self.assertEqual(1, call.call_count)  # getMe only


class TelegramWebhookTests(AppTestCase):
    """/telegram/webhook: the bot's answer to a private message, in the
    sender's language, with a button that opens the site as a Mini App."""

    def post(self, update):
        return self.client.post('/telegram/webhook', json=update)

    def message(self, language='uk', chat_type='private', text='/start'):
        return {'update_id': 1, 'message': {
            'message_id': 5, 'text': text, 'chat': {'id': 4242, 'type': chat_type},
            'from': {'id': 4242, 'is_bot': False, 'first_name': 'A', 'language_code': language}}}

    def test_start_in_the_senders_language(self):
        answer = self.post(self.message('uk')).get_json()
        self.assertEqual('sendMessage', answer['method'])
        self.assertEqual(4242, answer['chat_id'])
        self.assertIn('каталанську', answer['text'])
        button = answer['reply_markup']['inline_keyboard'][0][0]
        self.assertEqual('Відкрити Langs', button['text'])
        self.assertTrue(button['web_app']['url'].startswith('https://'))
        for language, word in (('ru', 'каталанську'), ('es', 'catalán'), ('fr', 'catalan'),
                               ('ca', 'catalán'), ('de', 'Katalanisch'), ('pl', 'Catalan'), ('en-GB', 'Catalan'), ('', 'Catalan')):
            self.assertIn(word, self.post(self.message(language)).get_json()['text'], language)

    def test_nothing_to_say(self):
        for update in (self.message(chat_type='group'), {'update_id': 2}, [], None, 'x',
                       {'message': {'chat': {'id': 'x', 'type': 'private'}}}):
            response = self.post(update)
            self.assertEqual(200, response.status_code, update)
            self.assertEqual(b'', response.data, update)
        self.assertEqual(200, self.client.post('/telegram/webhook', data='not json').status_code)

    def test_with_csrf_on(self):
        """Telegram posts without a form token: the real site (CSRF on) must
        still answer."""
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual('sendMessage', self.post(self.message('en')).get_json()['method'])
