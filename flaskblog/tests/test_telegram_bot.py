"""The Telegram bot's profile (deploy/telegram/langs_app.json and
scripts/telegram_bot_profile.py): within Telegram's limits, in every
language the site speaks, and sent as the Bot API expects."""

import importlib.util
import os
import unittest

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
        self.assertEqual({'', 'uk', 'ru', 'es', 'fr'}, set(texts))
        for code, entry in texts.items():
            for field, limit in self.script.LIMITS.items():
                self.assertTrue(entry[field].strip(), (code, field))
                self.assertLessEqual(len(entry[field]), limit, (code, field))
        self.assertEqual(texts['uk'], texts['ru'])  # as on the site, Russian goes to Ukrainian

    def test_calls(self):
        calls = self.script.calls(self.profile)
        self.assertEqual(5 * 3 + 1, len(calls))
        method, params = calls[-1]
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

    def test_another_bots_token_is_refused(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': 'x'}), \
                mock.patch.object(self.script, 'call',
                                  return_value={'ok': True, 'result': {'username': 'langsite_alerts_bot'}}) as call:
            self.assertEqual(1, self.script.main([]))
        self.assertEqual(1, call.call_count)  # getMe only
