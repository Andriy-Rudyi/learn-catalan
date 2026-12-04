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
"""

import base64
import io
import json
import urllib.error
import urllib.request

from flask import current_app

from flaskblog.i18n import gettext as _

API = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
DEFAULT_MODEL = 'gemini-flash-latest'
MAX_SIDE = 1800
MAX_WORDS = 300
LANGS = ('ca', 'uk', 'en', 'es', 'fr', 'de')

PROMPT = """This is a photo of someone's notes, handwritten or printed, possibly in several
languages (often Catalan, Ukrainian, English, Spanish, French or German).

1. "text": transcribe all the text exactly as written, keeping the line breaks.
   Do not translate, correct or complete it; write [?] for what cannot be read.
2. "words": if the notes hold vocabulary (words or short phrases being learnt,
   often with a translation next to them), list each item: "word" as written,
   "lang" its ISO 639-1 code, and "translation" with "translation_lang" when the
   notes give one. Only vocabulary items, not every word of a running text.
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
                    'translation': {'type': 'STRING'},
                    'translation_lang': {'type': 'STRING'},
                },
                'required': ['word', 'lang'],
            },
        },
    },
    'required': ['text', 'words'],
}


class ScanError(Exception):
    """A photo that could not be read; the message is for the user."""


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


def _ask(jpeg):
    """The JSON answer of Gemini for a photo: from the first model that
    answers (separate, for the tests)."""
    import time
    first = current_app.config.get('GEMINI_MODEL') or DEFAULT_MODEL
    models = [first] + [model for model in FALLBACK_MODELS if model != first]
    deadline = time.monotonic() + TOTAL_SECONDS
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
        raise ScanError(_('Сервіс розпізнавання зараз перевантажений. Спробуйте за кілька хвилин.'))
    raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))


def _clean(text, limit):
    return ' '.join(str(text or '').split())[:limit]


def read(data):
    """{'title', 'text', 'words': [{'word', 'lang', 'translation',
    'translation_lang'}]} read from a photo's bytes."""
    if not available():
        raise ScanError(_('Розпізнавання фото ще не налаштоване.'))
    found = _ask(shrink(data))
    if not isinstance(found, dict):
        raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))
    text = str(found.get('text') or '').replace('\r\n', '\n').strip()
    words, seen = [], set()
    for item in found.get('words') or ():
        if not isinstance(item, dict):
            continue
        word = _clean(item.get('word'), 100)
        lang = _clean(item.get('lang'), 5).lower()
        name = (word.lower(), lang)
        if not word or name in seen:
            continue
        seen.add(name)
        words.append({'word': word, 'lang': lang,
                      'translation': _clean(item.get('translation'), 255),
                      'translation_lang': _clean(item.get('translation_lang'), 5).lower()})
        if len(words) >= MAX_WORDS:
            break
    return {'title': _clean(found.get('title'), 120), 'text': text, 'words': words}
