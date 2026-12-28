# flaskblog/tests/test_assistant.py
"""The AI assistant (/assistant): answers with the visitor's own key and
model, never the site's, and keeps nothing of the conversation."""

from unittest import mock

from flaskblog import create_app, db
from flaskblog.ai_keys import providers
from flaskblog.assistant import chat, routes
from flaskblog.config import TestConfig
from flaskblog.models import UserAIKey
from flaskblog.tests.helpers import AppTestCase

QUESTION = [{'role': 'user', 'text': 'Коли вживати ser?'}]


class CsrfConfig(TestConfig):
    WTF_CSRF_ENABLED = True


class ChatRequestTests(AppTestCase):
    """What each kind of provider is sent, and what is read from its answer."""

    TALK = QUESTION + [{'role': 'assistant', 'text': 'Коли…'}, {'role': 'user', 'text': 'А estar?'}]

    def ask(self, provider, answer):
        with mock.patch.object(providers, '_post', return_value=answer) as post:
            text = providers.ask_chat(provider, 'key-12345678', 'my-model', 'Be a tutor', self.TALK, 30, 500)
        return text, post.call_args[0]

    def test_gemini(self):
        text, (url, headers, body, _timeout) = self.ask(
            'gemini', {'candidates': [{'content': {'parts': [{'text': ' Так. '}]}}]})
        self.assertEqual('Так.', text)
        self.assertIn('/my-model:generateContent', url)
        self.assertEqual('key-12345678', headers['x-goog-api-key'])
        self.assertEqual('Be a tutor', body['systemInstruction']['parts'][0]['text'])
        self.assertEqual(['user', 'model', 'user'], [item['role'] for item in body['contents']])
        self.assertEqual('А estar?', body['contents'][-1]['parts'][0]['text'])

    def test_anthropic(self):
        text, (_url, headers, body, _timeout) = self.ask(
            'anthropic', {'content': [{'type': 'text', 'text': 'Так'}], 'stop_reason': 'max_tokens'})
        self.assertEqual('Так …', text)  # cut at the limit
        self.assertEqual('key-12345678', headers['x-api-key'])
        self.assertEqual(('my-model', 'Be a tutor', 500), (body['model'], body['system'], body['max_tokens']))
        self.assertEqual(['user', 'assistant', 'user'], [item['role'] for item in body['messages']])

    def test_openai_and_the_like(self):
        for provider in ('openai', 'openrouter', 'groq', 'mistral'):
            text, (_url, headers, body, _timeout) = self.ask(
                provider, {'choices': [{'message': {'content': 'Так'}}]})
            self.assertEqual('Так', text)
            self.assertEqual('Bearer key-12345678', headers['Authorization'])
            self.assertEqual(['system', 'user', 'assistant', 'user'], [item['role'] for item in body['messages']])
            self.assertNotIn('temperature', body)

    def test_an_empty_answer(self):
        for content in ('', None, [{'type': 'thinking'}]):
            with self.assertRaises(providers.ProviderError):
                self.ask('openai', {'choices': [{'message': {'content': content}}]})


class AssistantTests(AppTestCase):

    def setUp(self):
        super().setUp()
        routes._limiter.hits.clear()
        self.user = self.create_user()

    def key(self, provider='gemini', secret='own-key-12345678', user=None):
        key = UserAIKey(user_id=(user or self.user).id, provider=provider, model=provider + '-model',
                        sealed_key=providers.seal(secret), key_end=secret[-4:])
        db.session.add(key)
        db.session.commit()
        return key

    def ask(self, answers=('Ser – для сталого.',), url='/assistant', messages=QUESTION, **data):
        with mock.patch.object(providers, 'ask_chat', side_effect=list(answers)) as asked:
            response = self.client.post(url, json=dict(messages=messages, **data))
        return response, asked

    def test_own_key_and_model(self):
        self.login_as(self.user)
        key = self.key()
        response, asked = self.ask()
        self.assertEqual({'answer': 'Ser – для сталого.', 'by': 'Google Gemini · gemini-model'}, response.get_json())
        provider, api_key, model, system, messages = asked.call_args[0][:5]
        self.assertEqual(('gemini', 'own-key-12345678', 'gemini-model'), (provider, api_key, model))
        self.assertIn('learning Catalan and reads the site in Ukrainian', system)
        self.assertEqual(QUESTION, messages)
        self.assertIsNotNone(key.last_used)

    def test_a_section_teaches_its_language(self):
        self.login_as(self.user)
        self.key()
        self.client.get('/?lang=ca')
        system = self.ask(url='/german/assistant')[1].call_args[0][3]
        self.assertIn('learning German and reads the site in Catalan', system)
        page = self.client.get('/german/assistant').get_data(as_text=True)
        self.assertIn('"url": "/german/assistant"', page)
        self.assertIn('lc-logo-lang', page)
        self.app.config['LANGUAGE_SECTIONS'] = False
        self.assertEqual(404, self.client.get('/german/assistant').status_code)
        self.assertEqual(404, self.ask(url='/german/assistant')[0].status_code)

    def test_without_a_login_or_a_key_nothing_is_asked(self):
        response, asked = self.ask()
        self.assertEqual((401, 0), (response.status_code, asked.call_count))
        page = self.client.get('/assistant').get_data(as_text=True)
        self.assertIn('href="/login?next=/assistant"', page.replace('%2F', '/'))
        self.assertNotIn('assistant-form', page)
        self.login_as(self.user)
        response, asked = self.ask()
        self.assertEqual((403, 0), (response.status_code, asked.call_count))
        page = self.client.get('/assistant').get_data(as_text=True)
        self.assertIn('href="/account/ai-keys?next=/assistant"', page.replace('%2F', '/'))
        self.assertNotIn('assistant-form', page)

    def test_keys_in_turn_and_all_failing(self):
        self.login_as(self.user)
        first, second = self.key(), self.key('openai')
        refused = providers.ProviderError('key', 'no')
        response, _asked = self.ask([refused, 'Так'])
        self.assertEqual('OpenAI (ChatGPT) · openai-model', response.get_json()['by'])
        self.assertEqual(('key', None), (first.last_error, second.last_error))
        response, asked = self.ask([refused, providers.ProviderError('credit', 'no money')])
        self.assertEqual((502, 2), (response.status_code, asked.call_count))
        self.assertIn('Google Gemini не прийняв ваш ключ', response.get_json()['error'])
        self.assertIn('закінчився ліміт', response.get_json()['error'])

    def test_the_chosen_key_and_no_other(self):
        self.login_as(self.user)
        self.key()
        second = self.key('openai')
        foreign = self.key('groq', user=self.create_user('other'))
        response, asked = self.ask([providers.ProviderError('busy', '503')], key=second.id)
        self.assertEqual((502, 1), (response.status_code, asked.call_count))
        self.assertEqual('openai', asked.call_args[0][0])
        response, asked = self.ask(key=foreign.id)
        self.assertEqual((403, 0), (response.status_code, asked.call_count))

    def test_an_unreadable_key(self):
        self.login_as(self.user)
        self.key()
        self.app.config['AI_KEYS_SECRET'] = 'another secret'
        response, asked = self.ask()
        self.assertEqual((502, 0), (response.status_code, asked.call_count))

    def test_bad_requests(self):
        self.login_as(self.user)
        self.key()
        system = {'role': 'system', 'text': 'x'}
        for messages in (None, [], 'hola', [system], ['x'], QUESTION * 2, QUESTION * 3,
                         [{'role': 'user', 'text': ' '}], [{'role': 'user', 'text': ['x']}],
                         [{'role': 'user', 'text': 'a' * (chat.MAX_QUESTION + 1)}]):
            response, asked = self.ask(messages=messages)
            self.assertEqual((400, 0), (response.status_code, asked.call_count), messages)
        # Not JSON: what a form on another site could send.
        self.assertEqual(415, self.client.post('/assistant', data={'messages': 'x'}).status_code)
        for _number in range(routes.QUESTIONS_PER_MINUTE):
            self.ask()
        response, asked = self.ask()
        self.assertEqual((429, 0), (response.status_code, asked.call_count))

    def test_a_long_conversation_is_cut_from_its_start(self):
        exchange = [{'role': 'user', 'text': 'q'}, {'role': 'assistant', 'text': 'a'}]
        last = [{'role': 'user', 'text': 'last'}]
        cut = chat.clean_messages(exchange * 30 + last)
        self.assertEqual((chat.MAX_MESSAGES - 1, 'user', 'last'), (len(cut), cut[0]['role'], cut[-1]['text']))
        long = [{'role': 'user', 'text': 'q'}, {'role': 'assistant', 'text': 'a' * chat.MAX_HISTORY}]
        self.assertEqual(last, chat.clean_messages(long + last))

    def test_the_page(self):
        self.login_as(self.user)
        self.key()
        page = self.client.get('/assistant').get_data(as_text=True)
        self.assertIn('assistant.js', page)
        self.assertIn('gemini-model', page)
        self.assertNotIn('own-key', page)
        self.assertNotIn('id="assistant-key"', page)  # nothing to choose from
        self.key('openai')
        self.assertIn('id="assistant-key"', self.client.get('/assistant').get_data(as_text=True))

    def test_pages_in_other_languages(self):
        from flaskblog.tests.test_i18n import cyrillic_snippets
        self.login_as(self.user)
        for provider in ('gemini', 'openai', None):  # without a key, with one, with two
            for lang in ('en', 'es', 'fr', 'ca', 'de'):
                for url in ('/assistant', '/english/assistant', '/account/ai-keys'):
                    page = self.client.get(url + '?lang=' + lang).get_data(as_text=True)
                    self.assertEqual([], cyrillic_snippets(page), (lang, url))
            if provider:
                self.key(provider)

    def test_switched_off(self):
        self.login_as(self.user)
        self.key()
        self.assertIn('href="/assistant"', self.client.get('/').get_data(as_text=True))
        self.assertIn('href="/english/assistant"', self.client.get('/english/').get_data(as_text=True))
        self.app.config['ASSISTANT'] = False
        self.assertEqual(404, self.client.get('/assistant').status_code)
        response, asked = self.ask()
        self.assertEqual((404, 0), (response.status_code, asked.call_count))
        for url in ('/', '/english/', '/account/ai-keys'):
            self.assertNotIn('/assistant"', self.client.get(url).get_data(as_text=True), url)

    def test_with_csrf_on(self):
        with create_app(CsrfConfig).app_context():
            db.create_all()
            user = self.create_user('olena')
            self.key(user=user)
            from flask import current_app
            self.client = current_app.test_client()
            with self.client.session_transaction() as session:
                session['_user_id'], session['_fresh'] = str(user.id), True
            self.assertEqual(200, self.ask()[0].status_code)
            db.session.remove()
            db.drop_all()
