"""Reading a photo of notes (handwritten or printed) with an AI model.

A photo is made smaller (at most 1800 pixels a side, JPEG: the server's
own connection is slow), sent to the model with a request for the text
exactly as written, as HTML that keeps its look (tables, coloured ink,
highlights, headings; cleaned by notes/rich.py), and for the vocabulary items
in it (word, its language, its translation where the notes give one), and the
answer, JSON, is checked. Nothing of the photo is kept.

The model copies, it does not correct: models are wrong now and then, and a
mistake of the notes quietly put right (or a right word "corrected") would
never be noticed. What looks like a mistake comes apart from the text
("mistakes"), and the person decides (notes/routes.py, note_edit.html).

A page photographed on its side is turned upright first (``upright``, one
or two more small requests): models guess most of the words of a page lying down.

Only the person's own keys (flaskblog/ai_keys) are used, in the order they
were added: the site has none for this, so that everyone's photos do not
live off one quota. A Gemini key with the default model also tries
FALLBACK_MODELS when that model is busy, over its limit or gone.
"""

import io
import re
import time
from datetime import datetime

from flask import current_app

from flaskblog.ai_keys import providers
from flaskblog.i18n import get_locale, gettext as _
from flaskblog.notes import rich

MAX_SIDE = 1800
MAX_WORDS = 300
LANGS = ('ca', 'uk', 'en', 'es', 'fr', 'de')

PROMPT = """This is a photo of someone's notes, handwritten or printed, possibly in several
languages (often Catalan, Ukrainian, English, Spanish, French or German). The
page may be turned sideways or upside down in the photo: read it the right way up.

1. "html": the notes as an HTML fragment that keeps how they look. Copy the text
   letter by letter, exactly as written: do not translate or complete it, and
   never guess: write [?] for what cannot be read. The writer is learning these
   languages and makes mistakes (wrong endings, missing accents, misspelt or
   mixed-up words): copy every mistake as it is, "ells canta" stays "ells canta".
   Correcting is not your task here; what looks wrong goes into "mistakes". Cyrillic words are mostly Ukrainian
   (і, ї, є, ґ), sometimes Russian: keep the letters on the page, do not turn one
   language into the other. Use only these tags: p, br, h2, h3, strong, em, u, s,
   span, mark, ul, ol, li, table, thead, tbody, tr, th, td (with colspan and
   rowspan for merged cells), hr.
   - Notes laid out in columns (a word, then its translations or examples side by
     side; a conjugation; any grid, ruled or not) are a <table>, one <tr> a row
     and one <td> a cell, header cells <th>; a cell that runs over several lines
     on paper keeps them with <br>.
   - Leave nothing out: numbers of exercises, words in the margins and corners,
     and small words written above or below a line, each where it belongs. A
     translation written over a word: the word, then the translation in brackets.
   - A title or underlined heading is <h2> or <h3>; bulleted lines are <ul>;
     numbered lines are <p>, each with its number as written ("✓ 2) is reading"),
     not <ol>, which would number them again; underlined words <u>; crossed-out
     words <s>; words written larger or in capitals for emphasis <strong>.
   - Ink: say nothing about the colour of most of the text (the pen the notes are
     written with). Words in another colour of ink (a red correction, a green
     example) are <span style="color: red"> (or green, blue, purple, orange,
     grey). Words marked with a highlighter are <mark style="background-color:
     yellow"> (or green, blue, pink, orange).
   - Ticks and crosses are written as the characters ✓ and ✗; arrows as → or ←.
   - No other tags, no attributes but style, colspan and rowspan, no CSS but
     color and background-color. Write the HTML compactly: no indentation and
     no line breaks between tags.
2. "words": if the notes hold vocabulary (words or short phrases being learnt),
   list each item once, in the order of the notes: "word" as written in the
   first column (or the language being learnt), "lang" its ISO 639-1 code, and
   "translations": every translation the notes give for it, each with "text"
   and "lang" (all the other columns of its row). A word written with the
   endings of its other forms ("gaitero, -a", "alt, -a", "el/la") is ONE item:
   "word" is its first form ("gaitero"), and "note" holds the rest ("-a").
   Only vocabulary items, not every word of a running text.
3. "mistakes": what looks like a language mistake of the writer in the text of
   "html" (spelling, accents, grammar, a wrong word), for them to check: "written",
   the wrong words exactly as they stand in "html", with a word around them when
   needed to find the place; "suggested", the same words corrected; "why", the
   reason, always written in {language}, at most 12 words. Not what the notes already correct or
   mark as wrong, not [?], not punctuation, capital letters or style. An empty
   list when nothing looks wrong.
4. "title": a short title for the notes (at most 8 words), in their language.
"""

MAX_MISTAKES = 40
# The interface's language, in which "why" is written.
_LANGUAGE_NAMES = {'uk': 'Ukrainian', 'en': 'English', 'es': 'Spanish', 'fr': 'French', 'ca': 'Catalan',
                   'de': 'German'}

# Models read a page lying on its side badly (they guess most words) and cannot
# say how it is turned, but they do see which of four copies is upright.
TURN_PROMPT = """The picture shows the same page of notes four times, turned four ways:
1 (top left), 2 (top right), 3 (bottom left), 4 (bottom right). In which one is the
text upright, so that it can be read normally, from left to right with the letters
standing up? Answer with a JSON object: "words": two words you read there, and
"upright": its number."""
TURN_SCHEMA = {
    'type': 'OBJECT',
    'properties': {'words': {'type': 'STRING'}, 'upright': {'type': 'INTEGER'}},
    'required': ['words', 'upright'],
}
# With a Gemini key. The second is asked when the first is busy or over its
# limit, and first for the second look: the two are seldom wrong together.
TURN_MODELS = ('gemini-3.5-flash-lite', 'gemini-3.1-flash-lite')
TURN_SIDE = 900  # of each copy
TURN_SECONDS = 12  # for one question
TURN_TOTAL_SECONDS = 30

SCHEMA = {
    'type': 'OBJECT',
    'properties': {
        'title': {'type': 'STRING'},
        'html': {'type': 'STRING'},
        'mistakes': {
            'type': 'ARRAY',
            'items': {
                'type': 'OBJECT',
                'properties': {name: {'type': 'STRING'} for name in ('written', 'suggested', 'why')},
                'required': ['written', 'suggested'],
            },
        },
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
    'required': ['html', 'words', 'mistakes'],
}
# The translation kept with a word in "My dictionary": in the first of
# these languages that the notes give.
TRANSLATION_ORDER = ('uk', 'en', 'ca', 'es', 'fr', 'de')
# "gaitero, -a", "alt, -a", "blanc, -a": the endings of the other forms.
_ENDINGS = re.compile(r'\s*,\s*(-\w{1,4}(\s*,\s*-\w{1,4})*)\s*$')


# Now and then a model draws the empty room of the page with spaces.
_SPACES = re.compile(r'(?:&nbsp;|\s){3,}')

# What the providers other than Gemini (which is given SCHEMA) are asked to answer.
JSON_SHAPE = """
Answer with one JSON object only, no other text:
{"title": "...", "html": "...", "words": [{"word": "...", "lang": "..", "note": "...",
 "translations": [{"text": "...", "lang": ".."}]}],
 "mistakes": [{"written": "...", "suggested": "...", "why": "..."}]}
"""


class ScanError(Exception):
    """A photo that could not be read; the message is for the user.
    ``check_keys``: the person's own keys are what failed."""

    def __init__(self, message, check_keys=False):
        super().__init__(message)
        self.check_keys = check_keys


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


def _four_ways(image):
    """A JPEG of the page turned by 0, 90, 180 and 270 degrees, numbered."""
    from PIL import Image, ImageDraw, ImageFont
    gap = 20
    sheet = Image.new('RGB', (2 * TURN_SIDE + gap, 2 * TURN_SIDE + gap), 'black')
    draw = ImageDraw.Draw(sheet)
    for index in range(4):
        copy = image.rotate(90 * index, expand=True)
        copy.thumbnail((TURN_SIDE, TURN_SIDE))
        left, top = index % 2 * (TURN_SIDE + gap), index // 2 * (TURN_SIDE + gap)
        sheet.paste(copy, (left, top))
        draw.rectangle((left, top, left + 70, top + 70), fill='red')
        draw.text((left + 18, top + 2), str(index + 1), fill='white', font=ImageFont.load_default(60))
    out = io.BytesIO()
    sheet.save(out, 'JPEG', quality=85)
    return out.getvalue()


def _ask_turn(key, model, sheet, seconds):
    """The JSON answer to TURN_PROMPT (separate, for the tests)."""
    api_key = providers.unseal(key.sealed_key)
    if api_key is None:
        raise providers.ProviderError('key', 'cannot be decrypted')
    return providers.ask_json(key.provider, api_key, model, TURN_PROMPT, sheet,
                              TURN_SCHEMA if key.provider == 'gemini' else None, seconds)


def _upright_copy(sheet, keys, deadline, models=TURN_MODELS):
    """The number of the upright copy on *sheet* (1 to 4), from the first key
    and model that say; None when none does."""
    for key in keys:
        for model in models if key.provider == 'gemini' else (key.model,):
            left = deadline - time.monotonic()
            if left < 3:
                return None
            try:
                number = int(_ask_turn(key, model, sheet, min(TURN_SECONDS, left))['upright'])
                if number in (1, 2, 3, 4):
                    return number
            except (KeyError, TypeError, ValueError):
                continue
            except providers.ProviderError as error:
                current_app.logger.warning('own key %s (%s): how the page is turned: %s %s',
                                           key.id, model, error.reason, error.detail)
                if error.reason == 'key':
                    break
    return None


def upright(jpeg, keys):
    """The photo turned so that its text can be read; as it is when that
    cannot be told (the reading itself then says what is wrong with a key).
    A turned page is asked about once more, the other model first (now and
    then one takes an upright page for a page on its side), and a last time
    when it was turned some third way."""
    from PIL import Image
    page = Image.open(io.BytesIO(jpeg))
    deadline = time.monotonic() + TURN_TOTAL_SECONDS
    turned = 0
    for models in (TURN_MODELS, TURN_MODELS[::-1], TURN_MODELS[::-1]):
        number = _upright_copy(_four_ways(page.rotate(turned, expand=True)), keys, deadline, models)
        if number in (None, 1):
            break
        turned = (turned + 90 * (number - 1)) % 360
        if not turned:
            break
    if not turned:
        return jpeg
    out = io.BytesIO()
    page.rotate(turned, expand=True).save(out, 'JPEG', quality=90)
    return out.getvalue()


# With a Gemini key and the default model: tried in turn when that one is
# busy (503), over its limit (429: each model has its own) or gone (404:
# Google retires models for new users). All the requests for a photo share
# about 100 seconds, so that the page ends before the server gives up (120).
# 3.1 Flash-Lite read handwriting a little better than 3.5 on the pages tried.
FALLBACK_MODELS = ('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite', 'gemini-3.5-flash',
                   'gemini-flash-lite-latest')
TOTAL_SECONDS = 100
OUTPUT_TOKENS = 16000
MODEL_SECONDS = 45


def _ask(key, model, jpeg, seconds):
    """The JSON answer of a model for a photo, with someone's own key
    (separate, for the tests). Raises providers.ProviderError."""
    api_key = providers.unseal(key.sealed_key)
    if api_key is None:
        raise providers.ProviderError('key', 'cannot be decrypted')
    kind = providers.PROVIDERS[key.provider]['kind']
    gemini = kind == providers.GEMINI
    prompt = PROMPT.replace('{language}', _LANGUAGE_NAMES.get(get_locale(), 'English'))
    # A page of tables as HTML is long: Claude gets more room than its usual
    # 8,000 tokens (the others answer up to their own limit).
    return providers.ask_json(key.provider, api_key, model, prompt if gemini else prompt + JSON_SHAPE,
                              jpeg, SCHEMA if gemini else None, seconds,
                              max_tokens=OUTPUT_TOKENS if kind == providers.ANTHROPIC else None)


def _answer(jpeg, keys):
    """(the JSON answer, the key that read it, warnings about the keys that
    failed). Every key is tried with its own model before any lighter one."""
    from flaskblog.ai_keys.routes import problem_text
    tries = [(key, key.model) for key in keys]
    tries += [(key, model) for key in keys for model in FALLBACK_MODELS
              if key.provider == 'gemini' and key.model == providers.PROVIDERS['gemini']['default_model']]
    deadline = time.monotonic() + TOTAL_SECONDS
    jpeg = upright(jpeg, keys)
    failed = {}  # key -> why its own model failed
    for key, model in tries:
        left = deadline - time.monotonic()
        if left < 10:
            break
        if failed.get(key) == 'key':  # refused: no other model will do
            continue
        try:
            found = _ask(key, model, jpeg, min(MODEL_SECONDS, left))
        except providers.ProviderError as error:
            current_app.logger.warning('own key %s (%s, %s): %s %s', key.id, key.provider, model,
                                       error.reason, error.detail)
            key.last_error = failed.setdefault(key, error.reason)
            continue
        key.last_used, key.last_error = datetime.utcnow(), None
        failed.pop(key, None)
        return found, key, [problem_text(reason, other) for other, reason in failed.items()]
    raise ScanError(' '.join(problem_text(reason, key) for key, reason in failed.items()), check_keys=True)


def _clean(text, limit):
    return ' '.join(str(text or '').split())[:limit]


def split_endings(word):
    """("gaitero", "-a") for "gaitero, -a"; (word, '') when there is none."""
    match = _ENDINGS.search(word)
    if not match:
        return word, ''
    return word[:match.start()].strip(), match.group(1).replace(' ', '')


def in_text(words, text):
    """Whether *words* stand in *text* as whole words."""
    return re.search(r'(?<!\w){}(?!\w)'.format(re.escape(words)), ' '.join(text.split())) is not None


def _mistakes(found, text):
    """The mistakes the model thinks it sees: only those that are in the
    text, so that the person can find them. When the text has the corrected
    words instead, the model has put them right itself (or read them twice in
    two ways): then the other way round, marked "corrected", to compare with
    the page."""
    kept = []
    for item in found or ():
        if not isinstance(item, dict):
            continue
        written, suggested = _clean(item.get('written'), 200), _clean(item.get('suggested'), 200)
        if not written or not suggested or written == suggested or '[?]' in written:
            continue
        mistake = {'written': written, 'suggested': suggested, 'why': _clean(item.get('why'), 200)}
        if not in_text(written, text) and in_text(suggested, text):
            mistake = {'written': suggested, 'suggested': written, 'why': '', 'corrected': True}
        if in_text(mistake['written'], text) and mistake['written'] not in [other['written'] for other in kept]:
            kept.append(mistake)
    return kept[:MAX_MISTAKES]


def read(data, keys):
    """{'title', 'html' (cleaned), 'text' (its plain text), 'mistakes':
    [{'written', 'suggested', 'why'}], 'words': [{'word', 'lang', 'note', 'translations':
    [{'text', 'lang'}], 'translation', 'translation_lang'}], 'key': the
    key that read it, 'warnings': [...]} read from a photo's bytes
    ('translation': the one kept in "My dictionary"). ``keys``: the
    person's UserAIKey rows, at least one (their last_used and last_error
    are updated: the caller commits)."""
    found, key, warnings = _answer(shrink(data), keys)
    if not isinstance(found, dict):
        raise ScanError(_('Не вдалося розпізнати фото. Спробуйте пізніше.'))
    # "text": the answer of a model asked before the notes kept their look.
    html = rich.clean(found.get('html')) or rich.from_text(found.get('text'))
    html = _SPACES.sub(' ', html)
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
    text = rich.plain(html)
    return {'title': _clean(found.get('title'), 120), 'html': html, 'text': text, 'words': words,
            'mistakes': _mistakes(found.get('mistakes'), text), 'key': key, 'warnings': warnings}
