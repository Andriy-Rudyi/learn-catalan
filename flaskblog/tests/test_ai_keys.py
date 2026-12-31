# flaskblog/tests/test_ai_keys.py
"""People's own AI keys: kept encrypted, checked before they are kept, and
used for their photos of notes: the site has no key for them."""

import io
import json
import time
import urllib.error
from unittest import mock

from flaskblog import db
from flaskblog.ai_keys import providers, routes as key_routes
from flaskblog.models import UserAIKey, UserNote
from flaskblog.notes import scan
from flaskblog.tests.helpers import AppTestCase
from flaskblog.tests.test_notes import _photo_bytes

ANSWER = {'title': 'Mots', 'text': 'gos - собака', 'words': [{'word': 'gos', 'lang': 'ca'}]}


def _http_error(code, message='nope'):
    return urllib.error.HTTPError('u', code, 'x', {}, io.BytesIO(
        json.dumps({'error': {'message': message}}).encode('utf-8')))


class ProviderTests(AppTestCase):

    def test_seal_and_unseal(self):
        sealed = providers.seal('sk-secret-1234')
        self.assertNotIn('secret', sealed)
        self.assertEqual('sk-secret-1234', providers.unseal(sealed))
        self.app.config['AI_KEYS_SECRET'] = 'another secret'
        self.assertIsNone(providers.unseal(sealed))  # the secret changed: unreadable

    def test_clean_key_and_model(self):
        self.assertEqual('abcdefgh123', providers.clean_key('  abcdefgh\n123 '))
        self.assertEqual('', providers.clean_key('short'))
        self.assertEqual('', providers.clean_key('ключ-не-ascii-123'))
        self.assertEqual('gemini-flash-latest', providers.clean_model('gemini', ''))
        self.assertEqual('openai/gpt-4o:free', providers.clean_model('openrouter', 'openai/gpt-4o:free'))
        self.assertEqual('', providers.clean_model('openrouter', 'bad model; rm'))

    def test_json_in_an_answer(self):
        self.assertEqual({'a': 1}, providers.json_in('```json\n{"a": 1}\n```'))
        self.assertEqual({'a': 1}, providers.json_in('Here it is: {"a": 1} Hope it helps.'))
        with self.assertRaises(ValueError):
            providers.json_in('no json here')

    def test_errors_are_sorted(self):
        cases = {401: 'key', 403: 'key', 402: 'credit', 429: 'credit', 404: 'model', 400: 'model',
                 500: 'busy', 529: 'busy'}
        for code, reason in cases.items():
            with mock.patch('urllib.request.urlopen', side_effect=_http_error(code)):
                with self.assertRaises(providers.ProviderError) as caught:
                    providers.check('openai', 'sk-test-12345678', 'gpt-4.1-mini')
            self.assertEqual(reason, caught.exception.reason, code)
        # A page that is not the API's (a firewall in front of it) is not a refused key.
        page = urllib.error.HTTPError('u', 403, 'x', {}, io.BytesIO(b'<html>error code: 1010</html>'))
        with mock.patch('urllib.request.urlopen', side_effect=page) as opened:
            with self.assertRaises(providers.ProviderError) as caught:
                providers.check('groq', 'gsk-test-12345678', 'm')
        self.assertEqual('busy', caught.exception.reason)
        self.assertEqual('LangWave/1.0', opened.call_args.args[0].get_header('User-agent'))
        # Gemini says a key is invalid with a 400.
        with mock.patch('urllib.request.urlopen', side_effect=_http_error(400, 'API key not valid.')):
            with self.assertRaises(providers.ProviderError) as caught:
                providers.check('gemini', 'AIza-test-1234', 'gemini-flash-latest')
        self.assertEqual('key', caught.exception.reason)

    def test_requests_of_each_kind(self):
        """The image and the key go where each provider expects them."""
        sent = []

        def post(url, headers, body, timeout):
            sent.append((url, headers, body))
            text = json.dumps(ANSWER)
            if 'anthropic' in url:
                return {'content': [{'type': 'text', 'text': text}]}
            if 'googleapis' in url:
                return {'candidates': [{'content': {'parts': [{'text': text}]}}]}
            return {'choices': [{'message': {'content': '```json\n' + text + '\n```'}}]}
        with mock.patch.object(providers, '_post', side_effect=post):
            for provider in providers.PROVIDERS:
                found = providers.ask_json(provider, 'key-12345678', providers.PROVIDERS[provider]['default_model'],
                                           'read', b'jpeg', None, 30)
                self.assertEqual('Mots', found['title'], provider)
        by_url = {url: (headers, body) for url, headers, body in sent}
        headers, body = by_url['https://api.anthropic.com/v1/messages']
        self.assertEqual('key-12345678', headers['x-api-key'])
        self.assertEqual('image', body['messages'][0]['content'][0]['type'])
        headers, body = by_url['https://api.groq.com/openai/v1/chat/completions']
        self.assertEqual('Bearer key-12345678', headers['Authorization'])
        self.assertTrue(body['messages'][0]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,'))
        gemini = [item for item in sent if 'googleapis' in item[0]][0]
        self.assertEqual('key-12345678', gemini[1]['x-goog-api-key'])
        self.assertIn('inline_data', gemini[2]['contents'][0]['parts'][0])

    def test_answer_cut_at_the_limit(self):
        """A long page whose answer stopped halfway says so, not "busy"."""
        half = json.dumps(ANSWER)[:20]
        cut = {'gemini': {'candidates': [{'content': {'parts': [{'text': half}]}, 'finishReason': 'MAX_TOKENS'}]},
               'anthropic': {'content': [{'type': 'text', 'text': half}], 'stop_reason': 'max_tokens'},
               'groq': {'choices': [{'message': {'content': half}, 'finish_reason': 'length'}]}}
        for provider, answer in cut.items():
            with mock.patch.object(providers, '_post', return_value=answer) as posted:
                with self.assertRaises(providers.ProviderError) as caught:
                    providers.ask_json(provider, 'key-12345678', 'm', 'read', b'jpeg', None, 30, max_tokens=16000)
            self.assertEqual('long', caught.exception.reason, provider)
            if provider == 'anthropic':
                self.assertEqual(16000, posted.call_args.args[2]['max_tokens'])
        answer = {'choices': [{'message': {'content': half}, 'finish_reason': 'stop'}]}
        with mock.patch.object(providers, '_post', return_value=answer):
            with self.assertRaises(providers.ProviderError) as caught:
                providers.ask_json('groq', 'key-12345678', 'm', 'read', b'jpeg', None, 30)
        self.assertEqual('busy', caught.exception.reason)


class KeySettingsTests(AppTestCase):

    def setUp(self):
        super().setUp()
        key_routes._checks.clear()
        self.user = self.create_user()
        self.login_as(self.user)

    def _add(self, provider='gemini', key='AIza-own-key-9876', model='', error=None, **extra):
        with mock.patch.object(providers, 'check', side_effect=error) as checked:
            response = self.client.post('/account/ai-keys', data=dict(
                provider=provider, api_key=key, model=model, **extra))
        return response, checked

    def test_needs_login(self):
        self.client.get('/logout')
        self.assertEqual(302, self.client.get('/account/ai-keys').status_code)

    def test_add_a_key(self):
        response, checked = self._add()
        self.assertEqual(302, response.status_code)
        checked.assert_called_once_with('gemini', 'AIza-own-key-9876', 'gemini-flash-latest')
        key = UserAIKey.query.one()
        self.assertEqual(('gemini', 'gemini-flash-latest', '9876'), (key.provider, key.model, key.key_end))
        self.assertNotIn('own-key', key.sealed_key)  # encrypted
        page = self.client.get('/account/ai-keys').get_data(as_text=True)
        self.assertIn('…9876', page)
        self.assertIn('href="https://aistudio.google.com/apikey"', page)
        self.assertIn('data-keys="https://console.groq.com/keys"', page)
        self.assertNotIn('built-in method', page)
        self.assertNotIn('AIza-own-key', page)

    def test_same_provider_replaces_the_key(self):
        self._add()
        self._add(key='AIza-new-key-5555', model='gemini-3.5-flash')
        key = UserAIKey.query.one()
        self.assertEqual(('5555', 'gemini-3.5-flash'), (key.key_end, key.model))

    def test_a_refused_key_is_not_kept(self):
        response, _checked = self._add(error=providers.ProviderError('key', 'API key not valid'))
        self.assertEqual(200, response.status_code)
        self.assertIn('не прийняв цей ключ', response.get_data(as_text=True))
        self.assertEqual(0, UserAIKey.query.count())
        self._add(error=providers.ProviderError('model', 'model not found'))
        self.assertEqual(0, UserAIKey.query.count())

    def test_a_key_out_of_credit_is_kept(self):
        self._add(provider='openrouter', key='sk-or-1234567890',
                  error=providers.ProviderError('credit', 'insufficient credits'))
        self.assertEqual('openrouter', UserAIKey.query.one().provider)

    def test_bad_input(self):
        self._add(key='abc')
        self._add(model='a model; drop')
        self.assertEqual(0, UserAIKey.query.count())
        response, _checked = self._add(provider='somewhere-else')
        self.assertEqual(400, response.status_code)

    def test_checks_are_limited(self):
        for _ in range(key_routes.CHECKS_PER_HOUR + 2):
            _response, checked = self._add()
        self.assertFalse(checked.called)

    def test_back_to_a_page_of_this_site_only(self):
        response, _checked = self._add(next='/english/my-notes/photo')
        self.assertTrue(response.headers['Location'].endswith('/english/my-notes/photo'))
        response, _checked = self._add(next='//evil.example/x')
        self.assertTrue(response.headers['Location'].endswith('/account/ai-keys'))

    def test_the_header_of_the_section_the_visitor_came_from(self):
        # The page is one for every language: from the German section it has German's header.
        page = self.client.get('/account/ai-keys?next=/german/my-notes/photo').get_data(as_text=True)
        self.assertIn('lc-logo-lang', page)
        self.assertIn('Deutsch', page.split('lc-logo-lang', 1)[1][:80])
        self.assertIn('action="/german/', page)  # the section's own search
        # From the main site, or from nowhere: the main site's header.
        for url in ('/account/ai-keys', '/account/ai-keys?next=/reading/martin-eden/1',
                    '/account/ai-keys?next=/nowhere/x'):
            self.assertNotIn('lc-logo-lang', self.client.get(url).get_data(as_text=True), url)
        # After deleting a key the page keeps the section.
        self._add()
        key = UserAIKey.query.one()
        response = self.client.post('/account/ai-keys/{}/delete'.format(key.id),
                                    data={'next': '/german/my-notes/photo'})
        self.assertIn('next=/german/my-notes/photo', response.headers['Location'].replace('%2F', '/'))

    def test_delete_own_key_only(self):
        self._add()
        key = UserAIKey.query.one()
        other = self.create_user('other')
        db.session.add(UserAIKey(user_id=other.id, provider='groq', model='m', sealed_key='x', key_end='0000'))
        db.session.commit()
        foreign = UserAIKey.query.filter_by(user_id=other.id).one()
        self.assertEqual(403, self.client.post('/account/ai-keys/{}/delete'.format(foreign.id)).status_code)
        self.client.post('/account/ai-keys/{}/delete'.format(key.id))
        self.assertEqual([foreign.id], [item.id for item in UserAIKey.query.all()])

    def test_english_page(self):
        from flaskblog.tests.test_i18n import cyrillic_snippets
        self.client.get('/catalan/?lang=en')
        self._add()
        self.client.get('/account/ai-keys')  # the message about the added key
        body = self.client.get('/account/ai-keys?lang=en').get_data(as_text=True)
        self.assertIn('My AI keys', body)
        self.assertEqual([], cyrillic_snippets(body))


class OwnKeyPhotoTests(AppTestCase):
    """A photo is read only with the person's own keys."""

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)

    def _key(self, provider='openrouter', model='openrouter/auto'):
        key = UserAIKey(user_id=self.user.id, provider=provider, model=model,
                        sealed_key=providers.seal('sk-own-12345678'), key_end='5678')
        db.session.add(key)
        db.session.commit()
        return key

    def _upload(self, *answers, url='/my-notes/photo'):
        """The page after a photo, and [(provider, key, model)] that were asked."""
        with mock.patch.object(scan, 'upright', side_effect=lambda jpeg, keys: jpeg), \
                mock.patch.object(providers, 'ask_json', side_effect=list(answers)) as asked:
            response = self.client.post(url, data={'photo': (io.BytesIO(_photo_bytes()), 'n.jpg')},
                                        content_type='multipart/form-data')
        return response, [call[0][:3] for call in asked.call_args_list]

    def test_own_key(self):
        key = self._key()
        response, asked = self._upload(ANSWER)
        self.assertEqual(302, response.status_code)
        self.assertEqual([('openrouter', 'sk-own-12345678', 'openrouter/auto')], asked)
        self.assertIsNotNone(key.last_used)
        self.assertIsNone(key.last_error)
        self.assertEqual('Mots', UserNote.query.one().title)

    def test_without_a_key_nothing_is_asked(self):
        # A key of the site left in the environment is not used either.
        with mock.patch.dict('os.environ', GEMINI_API_KEY='site-key'):
            self.app.config['GEMINI_API_KEY'] = 'site-key'
            response, asked = self._upload(ANSWER)
        self.assertEqual((200, []), (response.status_code, asked))
        self.assertEqual(0, UserNote.query.count())
        for url in ('/my-notes/photo', '/english/my-notes/photo'):
            page = self.client.get(url).get_data(as_text=True)
            self.assertIn('у вас його ще немає', page)
            self.assertIn('/account/ai-keys?next=' + url, page)
            self.assertNotIn('type="file"', page)

    def test_next_key_when_one_fails(self):
        first, second = self._key(), self._key('openai', 'gpt')
        response, asked = self._upload(providers.ProviderError('credit', 'no money'), ANSWER)
        self.assertEqual(['openrouter', 'openai'], [provider for provider, _key, _model in asked])
        self.assertEqual(('credit', None), (first.last_error, second.last_error))
        page = self.client.get(response.headers['Location']).get_data(as_text=True)
        self.assertIn('На вашому ключі OpenRouter закінчився ліміт або кошти', page)

    def test_all_keys_failing(self):
        key = self._key()
        response, asked = self._upload(providers.ProviderError('key', 'bad'))
        page = response.get_data(as_text=True)
        self.assertEqual((200, 1), (response.status_code, len(asked)))
        self.assertIn('не прийняв ваш ключ', page)
        self.assertIn('Ваші ключі ШІ зараз не спрацювали', page)
        self.assertEqual('key', key.last_error)
        self.assertEqual(0, UserNote.query.count())

    def test_lighter_gemini_models_after_every_key(self):
        """A busy default model: the other keys first, then the lighter ones."""
        gemini, _other = self._key('gemini', 'gemini-flash-latest'), self._key()
        busy = providers.ProviderError('busy', '503')
        response, asked = self._upload(busy, busy, providers.ProviderError('model', '404'), ANSWER)
        self.assertEqual(302, response.status_code)
        self.assertEqual(['gemini-flash-latest', 'openrouter/auto', *scan.FALLBACK_MODELS[:2]],
                         [model for _provider, _key, model in asked])
        self.assertIsNone(gemini.last_error)
        self.assertIsNotNone(gemini.last_used)

    def test_no_lighter_models_for_a_chosen_model_or_a_refused_key(self):
        key = self._key('gemini', 'gemini-pro-latest')
        _response, asked = self._upload(providers.ProviderError('busy', '503'))
        self.assertEqual(1, len(asked))
        key.model = 'gemini-flash-latest'
        db.session.commit()
        _response, asked = self._upload(providers.ProviderError('key', 'bad'))
        self.assertEqual(1, len(asked))

    def test_how_the_page_is_turned_is_asked_first(self):
        self._key('gemini', 'gemini-flash-latest')
        with mock.patch.object(providers, 'ask_json', side_effect=[{'words': 'el gos', 'upright': 1}, ANSWER]) as asked:
            self.client.post('/my-notes/photo', data={'photo': (io.BytesIO(_photo_bytes()), 'n.jpg')},
                             content_type='multipart/form-data')
        turn, reading = [call[0][2:4] for call in asked.call_args_list]
        self.assertEqual((scan.TURN_MODELS[0], scan.TURN_PROMPT), turn)
        self.assertEqual(('gemini-flash-latest', scan.PROMPT[:200]), (reading[0], reading[1][:200]))
        self.assertEqual('Mots', UserNote.query.one().title)

    def test_the_other_model_takes_the_second_look(self):
        key = self._key('gemini', 'gemini-flash-latest')
        with mock.patch.object(providers, 'ask_json', side_effect=[{'upright': 2}, {'upright': 1}]) as asked:
            scan.upright(_photo_bytes(), [key])
        self.assertEqual(scan.TURN_MODELS, tuple(call[0][2] for call in asked.call_args_list))

    def test_a_third_look(self):
        """Turned some third way by the second look: asked a last time; put
        back as it was: that is the end."""
        from PIL import Image
        key = self._key('gemini', 'gemini-flash-latest')
        photo = _photo_bytes()
        size = Image.open(io.BytesIO(photo)).size
        for numbers, asked_times, wanted in (((2, 2, 4), 3, size[::-1]), ((2, 4), 2, size), ((2, 2, 1), 3, size)):
            with mock.patch.object(providers, 'ask_json', side_effect=[{'upright': n} for n in numbers]) as asked:
                turned = scan.upright(photo, [key])
            self.assertEqual((asked_times, wanted), (asked.call_count, Image.open(io.BytesIO(turned)).size), numbers)

    def test_who_says_how_the_page_is_turned(self):
        """A busy model: the next one; a refused key: the next key."""
        gemini, other = self._key('gemini', 'gemini-flash-latest'), self._key()
        first, second = scan.TURN_MODELS
        busy, refused = providers.ProviderError('busy', '503'), providers.ProviderError('key', '401')
        for answers, models, number in (
                ([busy, {'upright': 3}], [first, second], 3),
                ([{'words': '?'}, {'upright': 7}, {'upright': 2}], [first, second, 'openrouter/auto'], 2),
                ([refused, {'upright': 1}], [first, 'openrouter/auto'], 1),
                ([busy, busy, busy], [first, second, 'openrouter/auto'], None)):
            with mock.patch.object(providers, 'ask_json', side_effect=answers) as asked:
                self.assertEqual(number, scan._upright_copy(b'', [gemini, other], time.monotonic() + 30))
            self.assertEqual(models, [call[0][2] for call in asked.call_args_list])
        with mock.patch.object(providers, 'ask_json') as asked:  # no time left
            self.assertIsNone(scan._upright_copy(b'', [gemini, other], time.monotonic()))
        self.assertFalse(asked.called)

    def test_unreadable_key(self):
        key = self._key()
        key.sealed_key = 'not-a-fernet-token'
        db.session.commit()
        _response, asked = self._upload()
        self.assertEqual([], asked)
        self.assertEqual('key', key.last_error)
        self.assertEqual(0, UserNote.query.count())

    def test_scripts_of_the_forms_are_whole(self):
        """tojson writes double quotes: inside onsubmit="..." they cut the
        script, and a key or a note went without the question."""
        from html.parser import HTMLParser
        found = []

        class Forms(HTMLParser):
            def handle_starttag(self, tag, attrs):
                found.extend(value for name, value in attrs if name == 'onsubmit')

        self._key()
        self._upload(ANSWER)
        note = UserNote.query.one()
        for url in ('/account/ai-keys', '/my-notes/{}'.format(note.id), '/my-notes/photo'):
            Forms().feed(self.client.get(url).get_data(as_text=True))
        self.assertEqual(3, len(found))
        for script in found:
            self.assertTrue(script.endswith((');', '";')), script)

    def test_photo_page_names_the_key(self):
        self._key()
        page = self.client.get('/english/my-notes/photo').get_data(as_text=True)
        self.assertIn('Фото читає ваш ключ: OpenRouter', page)

    def test_keys_go_with_the_account(self):
        self._key()
        db.session.delete(db.session.get(type(self.user), self.user.id))
        db.session.commit()
        self.assertEqual(0, UserAIKey.query.count())


class ExpiredFormTests(AppTestCase):
    """A form left open too long (its token expired) says so, instead of a
    bare "Bad Request", and keeps what can be kept."""

    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login_as(self.user)
        self.app.config['WTF_CSRF_ENABLED'] = True  # the posts below carry no token, as if it expired

    def tearDown(self):
        self.app.config['WTF_CSRF_ENABLED'] = False
        super().tearDown()

    def test_key_form(self):
        with mock.patch.object(providers, 'check') as checked:
            response = self.client.post('/account/ai-keys', data={'provider': 'gemini', 'api_key': 'AIza-12345678'})
        self.assertEqual(200, response.status_code)
        self.assertIn('форма застаріла', response.get_data(as_text=True))
        self.assertFalse(checked.called)
        self.assertEqual(0, UserAIKey.query.count())

    def test_note_text_is_kept(self):
        response = self.client.post('/my-notes/new', data={'title': 'Verbs', 'body': 'ser i estar'})
        page = response.get_data(as_text=True)
        self.assertEqual(200, response.status_code)
        self.assertIn('текст лишився в полі', page)
        self.assertIn('ser i estar', page)
        self.assertEqual(0, UserNote.query.count())

    def test_photo_form(self):
        db.session.add(UserAIKey(user_id=self.user.id, provider='gemini', model='m',
                                 sealed_key=providers.seal('own-key-12345678'), key_end='5678'))
        db.session.commit()
        with mock.patch.object(scan, '_ask') as asked:
            response = self.client.post('/my-notes/photo', data={'photo': (io.BytesIO(_photo_bytes()), 'n.jpg')},
                                        content_type='multipart/form-data')
        self.assertEqual(200, response.status_code)
        self.assertIn('форма застаріла', response.get_data(as_text=True))
        self.assertFalse(asked.called)
