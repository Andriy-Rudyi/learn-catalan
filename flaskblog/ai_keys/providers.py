"""Calling an AI model with someone's own API key.

Photos of notes (notes/scan.py), passages selected while reading
(reader/ai.py) and questions to the assistant (assistant/chat.py) are sent to a model only with a key the person has added, for
one of PROVIDERS: the site has none of its own for them. Only the
providers listed here, at their own addresses: a user cannot point
the server at an address of their choosing.

Keys are kept encrypted (``seal``/``unseal``, Fernet): with AI_KEYS_SECRET
when set, otherwise with a key made from SECRET_KEY. Changing that secret
makes the stored keys unreadable: their owners are asked to add them again.
"""

import base64
import hashlib
import json
import re
import urllib.error
import urllib.request

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

GEMINI = 'gemini'
OPENAI = 'openai'          # the OpenAI chat completions API, which most providers also speak
ANTHROPIC = 'anthropic'

# id: name, how to call it, its address, the model used when none is given,
# where a key is made. Every default model reads images.
PROVIDERS = {
    'gemini': {'name': 'Google Gemini', 'kind': GEMINI, 'default_model': 'gemini-flash-latest',
               'url': 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
               'keys_url': 'https://aistudio.google.com/apikey', 'free': True},
    'openrouter': {'name': 'OpenRouter', 'kind': OPENAI, 'default_model': 'openrouter/auto',
                   'url': 'https://openrouter.ai/api/v1/chat/completions',
                   'keys_url': 'https://openrouter.ai/settings/keys', 'free': True},
    'groq': {'name': 'Groq', 'kind': OPENAI,
             'default_model': 'meta-llama/llama-4-scout-17b-16e-instruct',
             'url': 'https://api.groq.com/openai/v1/chat/completions',
             'keys_url': 'https://console.groq.com/keys', 'free': True, 'json_mode': True},
    'mistral': {'name': 'Mistral', 'kind': OPENAI, 'default_model': 'mistral-small-latest',
                'url': 'https://api.mistral.ai/v1/chat/completions',
                'keys_url': 'https://console.mistral.ai/api-keys', 'free': True, 'json_mode': True},
    'openai': {'name': 'OpenAI (ChatGPT)', 'kind': OPENAI, 'default_model': 'gpt-4.1-mini',
               'url': 'https://api.openai.com/v1/chat/completions',
               'keys_url': 'https://platform.openai.com/api-keys', 'free': False, 'json_mode': True},
    'anthropic': {'name': 'Anthropic (Claude)', 'kind': ANTHROPIC, 'default_model': 'claude-haiku-5-5',
                  'url': 'https://api.anthropic.com/v1/messages',
                  'keys_url': 'https://console.anthropic.com/settings/keys', 'free': False},
}
MODEL_PATTERN = re.compile(r'^[A-Za-z0-9._:/@-]{1,100}$')


class ProviderError(Exception):
    """A call that failed. ``reason``: "key" (the key was refused), "credit"
    (its quota or money ran out), "model" (no such model, or it cannot read
    images), "busy" (overloaded, down, too slow), "long" (the answer was cut
    at the length limit). ``detail``: the provider's
    own words, short."""

    def __init__(self, reason, detail=''):
        super().__init__('{}: {}'.format(reason, detail))
        self.reason = reason
        self.detail = detail


# -- keeping keys --------------------------------------------------------------

def _fernet():
    secret = current_app.config.get('AI_KEYS_SECRET') or current_app.config['SECRET_KEY']
    digest = hashlib.sha256(b'ai-keys:' + str(secret).encode('utf-8')).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(api_key):
    return _fernet().encrypt(api_key.encode('utf-8')).decode('ascii')


def unseal(sealed):
    """The key, or None when it cannot be read (the secret has changed)."""
    try:
        return _fernet().decrypt(sealed.encode('ascii')).decode('utf-8')
    except (InvalidToken, ValueError):
        return None


def clean_key(text):
    """A pasted key without spaces and line breaks; '' when it cannot be one."""
    key = ''.join((text or '').split())
    if not 8 <= len(key) <= 300 or not key.isascii():
        return ''
    return key


def clean_model(provider, text):
    model = (text or '').strip()
    if not model:
        return PROVIDERS[provider]['default_model']
    return model if MODEL_PATTERN.match(model) else ''


# -- calling -------------------------------------------------------------------

def _post(url, headers, body, timeout):
    """The JSON answer of a POST (separate, for the tests). Raises
    ProviderError."""
    # Not urllib's own "Python-urllib/3.x": some providers behind Cloudflare
    # (Groq) refuse it with a 403 that looks like a refused key.
    request = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'),
                                     headers=dict(headers, **{'Content-Type': 'application/json',
                                                              'User-Agent': 'LangWave/1.0'}))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return json.loads(reply.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        raise _failure(error.code, error.read()[:2000])
    except (urllib.error.URLError, OSError) as error:  # a timeout among them
        raise ProviderError('busy', str(error)[:200])
    except ValueError:
        raise ProviderError('busy', 'not JSON')


def _failure(code, raw):
    try:
        answer = json.loads(raw.decode('utf-8', 'replace'))
        error = answer.get('error', answer) if isinstance(answer, dict) else answer
        detail = error.get('message') if isinstance(error, dict) else str(error)
    except ValueError:
        # Not the provider's API answering: a firewall or a proxy page in front of it.
        return ProviderError('busy', 'HTTP {} (not the API: blocked on the way)'.format(code))
    detail = ' '.join(str(detail or '').split())[:200]
    if code in (401, 403) or 'API_KEY_INVALID' in detail or 'API key not valid' in detail:
        return ProviderError('key', detail)
    if code in (402, 429):
        return ProviderError('credit', detail)
    if code in (400, 404, 422):
        return ProviderError('model', detail)
    return ProviderError('busy', 'HTTP {} {}'.format(code, detail))


def _request(provider, api_key, model, prompt, image=None, schema=None, max_tokens=None):
    """(url, headers, body) of a request with an optional JPEG image."""
    info = PROVIDERS[provider]
    kind = info['kind']
    if kind == GEMINI:
        parts = [{'text': prompt}]
        if image is not None:
            parts.insert(0, {'inline_data': {'mime_type': 'image/jpeg',
                                             'data': base64.b64encode(image).decode('ascii')}})
        config = {'temperature': 0}
        if schema is not None:
            config.update(responseMimeType='application/json', responseSchema=schema)
        if max_tokens:
            config['maxOutputTokens'] = max_tokens
        return (info['url'].format(model=model), {'x-goog-api-key': api_key},
                {'contents': [{'parts': parts}], 'generationConfig': config})
    if kind == ANTHROPIC:
        content = [{'type': 'text', 'text': prompt}]
        if image is not None:
            content.insert(0, {'type': 'image', 'source': {
                'type': 'base64', 'media_type': 'image/jpeg',
                'data': base64.b64encode(image).decode('ascii')}})
        return (info['url'], {'x-api-key': api_key, 'anthropic-version': '2023-06-01'},
                {'model': model, 'max_tokens': max_tokens or 8000,
                 'messages': [{'role': 'user', 'content': content}]})
    content = [{'type': 'text', 'text': prompt}]
    if image is not None:
        content.append({'type': 'image_url', 'image_url': {
            'url': 'data:image/jpeg;base64,' + base64.b64encode(image).decode('ascii')}})
    body = {'model': model, 'messages': [{'role': 'user', 'content': content}], 'temperature': 0}
    if schema is not None and info.get('json_mode'):
        body['response_format'] = {'type': 'json_object'}
    headers = {'Authorization': 'Bearer ' + api_key}
    if provider == 'openrouter':
        headers['X-Title'] = 'LangWave'
    return info['url'], headers, body


def _text(provider, answer):
    """The text of a model's answer."""
    kind = PROVIDERS[provider]['kind']
    try:
        if kind == GEMINI:
            return ''.join(part.get('text', '') for part in answer['candidates'][0]['content']['parts'])
        if kind == ANTHROPIC:
            return ''.join(block.get('text', '') for block in answer['content']
                           if block.get('type') == 'text')
        return answer['choices'][0]['message']['content'] or ''
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ProviderError('busy', 'unexpected answer: ' + str(answer)[:150])


def json_in(text):
    """The JSON object in a model's answer, which may be wrapped in ```json
    fences or in a sentence. Raises ValueError."""
    text = (text or '').strip()
    fenced = re.search(r'```(?:json)?\s*(.*?)```', text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find('{'), text.rfind('}')
        if start == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def _cut(provider, answer):
    """Whether a model stopped because its answer reached the length limit."""
    kind = PROVIDERS[provider]['kind']
    try:
        if kind == GEMINI:
            return answer['candidates'][0].get('finishReason') == 'MAX_TOKENS'
        if kind == ANTHROPIC:
            return answer.get('stop_reason') == 'max_tokens'
        return answer['choices'][0].get('finish_reason') == 'length'
    except (KeyError, IndexError, TypeError, AttributeError):
        return False


def ask_json(provider, api_key, model, prompt, image, schema, timeout, max_tokens=None):
    """The JSON object a model answers about an image. Raises ProviderError
    ("long" when the answer was cut at the length limit)."""
    url, headers, body = _request(provider, api_key, model, prompt, image=image, schema=schema,
                                  max_tokens=max_tokens)
    answer = _post(url, headers, body, timeout)
    text = _text(provider, answer)
    try:
        found = json_in(text)
    except ValueError:
        if _cut(provider, answer):
            raise ProviderError('long', 'the answer reached the length limit')
        raise ProviderError('busy', 'no JSON in the answer: ' + text[:150])
    if not isinstance(found, dict):
        raise ProviderError('busy', 'not a JSON object')
    return found


def _chat_request(provider, api_key, model, system, messages, max_tokens):
    """(url, headers, body) of the next turn of a conversation. No
    temperature: some models refuse any but their own."""
    kind = PROVIDERS[provider]['kind']
    url, headers, body = _request(provider, api_key, model, '', max_tokens=max_tokens)
    if kind == GEMINI:
        body = {'systemInstruction': {'parts': [{'text': system}]},
                'contents': [{'role': 'model' if item['role'] == 'assistant' else 'user',
                              'parts': [{'text': item['text']}]} for item in messages],
                'generationConfig': {'maxOutputTokens': max_tokens}}
        return url, headers, body
    turns = [{'role': item['role'], 'content': item['text']} for item in messages]
    if kind == ANTHROPIC:
        return url, headers, {'model': model, 'max_tokens': max_tokens, 'system': system, 'messages': turns}
    return url, headers, {'model': model, 'messages': [{'role': 'system', 'content': system}] + turns}


def ask_chat(provider, api_key, model, system, messages, timeout, max_tokens=8000):
    """What a model answers to a conversation, [{'role': 'user' or
    'assistant', 'text'}] ending with the person's turn. An answer cut at the
    length limit ends with "…". Raises ProviderError."""
    url, headers, body = _chat_request(provider, api_key, model, system, messages, max_tokens)
    answer = _post(url, headers, body, timeout)
    text = _text(provider, answer)
    if not isinstance(text, str) or not text.strip():
        raise ProviderError('busy', 'no text in the answer')
    return text.strip() + (' …' if _cut(provider, answer) else '')


def check(provider, api_key, model, timeout=20):
    """Try a key with a tiny request: any answer means it works (a model
    that thinks may spend the few tokens before saying anything). Raises
    ProviderError."""
    url, headers, body = _request(provider, api_key, model, 'Reply with the single word OK.',
                                  max_tokens=16)
    _post(url, headers, body, timeout)
