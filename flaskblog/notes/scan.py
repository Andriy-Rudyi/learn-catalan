"""Reading a photo of notes (handwritten or printed) with Gemini.

A photo is made smaller (at most 1800 pixels a side, JPEG: the server's
own connection is slow), sent to the Gemini API with a request for the text
exactly as written and for the vocabulary items in it (word, its language,
its translation where the notes give one), and the answer, JSON, is
checked. Nothing of the photo is kept.

Settings: GEMINI_API_KEY (Google AI Studio), GEMINI_MODEL (default
"gemini-flash-latest"); when that model is busy, gone or slow,
FALLBACK_MODELS are tried in turn. On Google's free tier the photos may be used to
improve Google's products: the upload page says so.

Someone who has added keys of their own (flaskblog/ai_keys) has their photos
read with those first, in the order they were added; the site's key is the
fallback. When the site's key is over its quota, the error offers them to
add one (ScanError.offer_key).
"""

import base64
import io
import json
import re
import urllib.error
import urllib.request
from datetime import datetime

from flask import current_app

from flaskblog.ai_keys import providers

from flaskblog.i18n import gettext as _

API = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
DEFAULT_MODEL = 'gemini-flash-latest'
MAX_SIDE = 1800
MAX_WORDS = 300
LANGS = ('ca', 'uk', 'en', 'es', 'fr', 'de')

PROMPT = """This is a photo of someone's notes, handwritten or printed, possibly in several
languages (often Catalan, Ukrainian, English, Spanish, French or German).

1. "text": transcribe the text exactly as written. Do not translate, correct or
   complete it; write [?] for what cannot be read. Notes laid out in columns (a
   table: a word, then its translations or examples side by side) are written
   one row per line, the cells in their order separated by " | "; a cell that
   runs over several lines on paper is joined into one, with "; " between its
   lines. Other notes keep their line breaks.
2. "words": if the notes hold vocabulary (words or short phrases being learnt),
   list each item once, in the order of the notes: "word" as written in the
   first column (or the language being learnt), "lang" its ISO 639-1 code, and
   "translations": every translation the notes give for it, each with "text"
   and "lang" (all the other columns of its row). A word written with the
   endings of its other forms ("gaitero, -a", "alt, -a", "el/la") is ONE item:
   "word" is its first form ("gaitero"), and "note" holds the rest ("-a").
   Only vocabulary items, not every word of a running text.
3. "title": a short title for the notes (at most 8 words), in their language.
"""

SCHEMA = {
    'type': 'OBJECT',
    'properties': {
        'title': {'type': 'STRING'},
        'text': {'type': 'STRING'},
        'words': {
            'type': 'ARRAY',
            'items': {
                'type': 'OBJECT',
                'properties': {
                    'word': {'type': 'STRING'},
                    'lang': {'type': 'STRING'},
                    'note': {'type': 'STRING'},
                    'translations': {
                        'type': 'ARRAY',
                        'items': {
                            'type': 'OBJECT',
                            'properties': {'text': {'type': 'STRING'}, 'lang': {'type': 'STRING'}},
                            'required': ['text'],
                        },
                    },
                },
                'required': ['word', 'lang'],
            },
        },
    },
    'required': ['text', 'words'],
}
# The translation kept with a word in "My dictionary": in the first of
# these languages that the notes give.
TRANSLATION_ORDER = ('uk', 'en', 'ca', 'es', 'fr', 'de')
# "gaitero, -a", "alt, -a", "blanc, -a": the endings of the other forms.
_ENDINGS = re.compile(r'\s*,\s*(-\w{1,4}(\s*,\s*-\w{1,4})*)\s*$')


# What the providers other than Gemini (which is given SCHEMA) are asked to answer.
JSON_SHAPE = """
Answer with one JSON object only, no other text:
{"title": "...", "text": "...", "words": [{"word": "...", "lang": "..", "note": "...",
 "translations": [{"text": "...", "lang": ".."}]}]}
"""


class ScanError(Exception):
    """A photo that could not be read; the message is for the user.
    ``offer_key``: having a key of their own would help (the site's quota
    has run out, or it is overloaded)."""

    def __init__(self, message, offer_key=False):
        super().__init__(message)
        self.offer_key = offer_key


def available():
    return bool(current_app.config.get('GEMINI_API_KEY'))


def shrink(data):
    """The photo as a JPEG of at most MAX_SIDE pixels a side, turned the way
    the camera held it. Raises ScanError when it is not an image."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        image = Image.open(io.BytesIO(data))
        image = ImageOps.exif_transpose(image)
        image = image.convert('RGB')
    except (UnidentifiedImageError, OSError, ValueError):
        raise ScanError(_('Це не схоже на фото. Підходять JPG, PNG або WEBP.'))
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=85)
    return out.getvalue()


# Tried in turn when a model is busy (503), over its limit (429), gone
# (404: Google retires models for new users) or slow: the one set in
# GEMINI_MODEL first. All of them share about 100 seconds, so that the
# request ends before the server gives up (120).
FALLBACK_MODELS = ('gemini-3.5-flash-lite', 'gemini-3.5-flash', 'gemini-flash-lite-latest',
                   'gemini-3.1-flash-lite')
TOTAL_SECONDS = 100
MODEL_SECONDS = 45


class _Busy(Exception):
    """This model cannot answer now: try the next one. ``overloaded`` when
    Google said it was busy or over its limit."""

    def __init__(self, reason, overloaded=False):
        super().__init__(reason)
        self.overloaded = overloaded


def _ask_model(model, jpeg, timeout):
    config = current_app.config
    body = {
        'contents': [{'parts': [
            {'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(jpeg).decode('ascii')}},
            {'text': PROMPT},
        ]}],
        'generationConfig': {'responseMimeType': 'application/json', 'responseSchema': SCHEMA,
                             'temperature': 0},
    }
    request = urllib.request.Request(
        API.format(model), data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'x-goog-api-key': config['GEMINI_API_KEY']})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            answer = json.loads(reply.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        current_app.logger.warning('Gemini %s: HTTP %s %s', model, error.code, error.read()[:300])
        raise _Busy(error.code, overloaded=error.code in (429, 500, 503, 504))
    except (urllib.error.URLError, OSError) as error:  # a timeout among them
        current_app.logger.warning('Gemini %s: %s', model, error)
        raise _Busy(str(error), overloaded=True)
    except ValueError:
        raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))
    try:
        return json.loads(answer['candidates'][0]['content']['parts'][0]['text'])
    except (KeyError, IndexError, TypeError, ValueError):
        current_app.logger.warning('Gemini %s: unexpected answer %s', model, str(answer)[:300])
        raise _Busy('no text')


def _ask(jpeg, seconds=TOTAL_SECONDS):
    """The JSON answer of Gemini for a photo, with the site's key: from the
    first model that answers (separate, for the tests)."""
    import time
    first = current_app.config.get('GEMINI_MODEL') or DEFAULT_MODEL
    models = [first] + [model for model in FALLBACK_MODELS if model != first]
    deadline = time.monotonic() + seconds
    overloaded = False
    for model in models:
        left = deadline - time.monotonic()
        if left < 5:
            break
        try:
            return _ask_model(model, jpeg, min(MODEL_SECONDS, left))
        except _Busy as busy:
            overloaded = overloaded or busy.overloaded
    if overloaded:
        raise ScanError(_('Безкоштовний ліміт сайту на розпізнавання фото зараз вичерпано або сервіс перевантажений. '
                          'Спробуйте пізніше або додайте свій ключ ШІ.'), offer_key=True)
    raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))


def _ask_own(key, jpeg, seconds):
    """The JSON answer for a photo with someone's own key (separate, for
    the tests). Raises providers.ProviderError."""
    api_key = providers.unseal(key.sealed_key)
    if api_key is None:
        raise providers.ProviderError('key', 'cannot be decrypted')
    gemini = providers.PROVIDERS[key.provider]['kind'] == providers.GEMINI
    return providers.ask_json(key.provider, api_key, key.model,
                              PROMPT if gemini else PROMPT + JSON_SHAPE, jpeg,
                              SCHEMA if gemini else None, seconds)


def _answer(jpeg, own_keys, site_allowed):
    """(the JSON answer, the key that read it or None for the site's,
    warnings about own keys that failed)."""
    import time
    from flaskblog.ai_keys.routes import problem_text
    deadline = time.monotonic() + TOTAL_SECONDS
    warnings = []
    for key in own_keys:
        left = deadline - time.monotonic()
        if left < 10:
            break
        try:
            found = _ask_own(key, jpeg, min(MODEL_SECONDS, left))
        except providers.ProviderError as error:
            current_app.logger.warning('own key %s (%s): %s %s', key.id, key.provider,
                                       error.reason, error.detail)
            key.last_error = error.reason
            warnings.append(problem_text(error.reason, key))
            continue
        key.last_used, key.last_error = datetime.utcnow(), None
        return found, key, warnings
    if not site_allowed or not available():
        raise ScanError(' '.join(warnings) or _('Не вдалося розпізнати фото. Спробуйте пізніше.'),
                        offer_key=True)
    left = deadline - time.monotonic()
    if left < 15:
        raise ScanError(' '.join(warnings + [_('Спробуйте ще раз.')]), offer_key=True)
    try:
        found = _ask(jpeg, left) if own_keys else _ask(jpeg)
    except ScanError as error:
        raise ScanError(' '.join(warnings + [str(error)]), offer_key=error.offer_key or bool(warnings))
    return found, None, warnings + ([_('Фото прочитав ключ сайту.')] if warnings else [])


def _clean(text, limit):
    return ' '.join(str(text or '').split())[:limit]


def split_endings(word):
    """("gaitero", "-a") for "gaitero, -a"; (word, '') when there is none."""
    match = _ENDINGS.search(word)
    if not match:
        return word, ''
    return word[:match.start()].strip(), match.group(1).replace(' ', '')


def read(data, own_keys=(), site_allowed=True):
    """{'title', 'text', 'words': [{'word', 'lang', 'note', 'translations':
    [{'text', 'lang'}], 'translation', 'translation_lang'}], 'key': the
    own key that read it or None, 'warnings': [...]} read from a photo's
    bytes ('translation': the one kept in "My dictionary"). ``own_keys``:
    the person's UserAIKey rows, tried first (their last_used and
    last_error are updated: the caller commits); ``site_allowed``: whether
    the site's own key may be used."""
    own_keys = list(own_keys)
    if not own_keys and not available():
        raise ScanError(_('Розпізнавання фото ще не налаштоване.'))
    found, key, warnings = _answer(shrink(data), own_keys, site_allowed)
    if not isinstance(found, dict):
        raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))
    text = str(found.get('text') or '').replace('\r\n', '\n').strip()
    words, seen = [], set()
    for item in found.get('words') or ():
        if not isinstance(item, dict):
            continue
        word, endings = split_endings(_clean(item.get('word'), 100))
        lang = _clean(item.get('lang'), 5).lower()
        name = (word.lower(), lang)
        if not word or name in seen:
            continue
        seen.add(name)
        translations = []
        for other in item.get('translations') or ():
            if isinstance(other, dict) and _clean(other.get('text'), 255):
                translations.append({'text': _clean(other.get('text'), 255),
                                     'lang': _clean(other.get('lang'), 5).lower()})
        if not translations and item.get('translation'):  # the earlier form of the answer
            translations.append({'text': _clean(item['translation'], 255),
                                 'lang': _clean(item.get('translation_lang'), 5).lower()})
        kept = sorted(translations, key=lambda other: TRANSLATION_ORDER.index(other['lang'])
                      if other['lang'] in TRANSLATION_ORDER else len(TRANSLATION_ORDER))
        note = ' '.join(part for part in (endings, _clean(item.get('note'), 100)) if part)
        words.append({'word': word, 'lang': lang, 'note': note[:100], 'translations': translations[:8],
                      'translation': kept[0]['text'] if kept else '',
                      'translation_lang': kept[0]['lang'] if kept else ''})
        if len(words) >= MAX_WORDS:
            break
    return {'title': _clean(found.get('title'), 120), 'text': text, 'words': words,
            'key': key, 'warnings': warnings}
