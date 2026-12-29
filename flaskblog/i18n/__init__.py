"""Site languages: English (the main one), Ukrainian, Spanish, French, Catalan and German.

Strings in the code and templates are written in Ukrainian and wrapped in
``_()``; other languages look them up in their catalogue (en.MESSAGES,
es.MESSAGES, fr.MESSAGES, ca.MESSAGES, de.MESSAGES). English is the default and the fallback for everything:
visitors whose browser asks for none of the site's languages get English,
a string missing from the French or German catalogue is shown in English, and so is
course content that has no version in that language yet (grammar, pronunciation,
FAQ). The dictionary shows French translations where they exist.

The test suite checks that English, French, Catalan and German pages contain no
Cyrillic, so gaps in the catalogues are caught.

The language comes from ``?lang=`` (remembered in a cookie), then the cookie,
then the browser's Accept-Language header. Catalan is chosen only by hand:
on a site that teaches Catalan, a browser in Catalonia that lists Catalan
first should still get the visitor's own language and its course.
"""

import hashlib
import time

from flask import current_app, has_app_context, has_request_context, request

from flaskblog.i18n.ca import MESSAGES as CA_MESSAGES
from flaskblog.i18n.de import MESSAGES as DE_MESSAGES
from flaskblog.i18n.en import MESSAGES as EN_MESSAGES
from flaskblog.i18n.es import MESSAGES as ES_MESSAGES
from flaskblog.i18n.fr import MESSAGES as FR_MESSAGES

LANGUAGES = ('en', 'uk', 'es', 'fr', 'ca', 'de')
# Languages the browser's Accept-Language header may pick (see above).
_BROWSER_LANGUAGES = ('en', 'uk', 'es', 'fr', 'de')
SOURCE_LANGUAGE = 'uk'   # the language the strings are written in
FALLBACK_LANGUAGE = 'en'  # used for anything missing in the chosen language
DEFAULT_LANGUAGE = 'en'   # when nothing tells us what the visitor reads
COOKIE_NAME = 'lang'
COOKIE_MAX_AGE = 365 * 24 * 3600
_ENVIRON_KEY = 'learn_catalan.locale'

LANGUAGE_NAMES = {'en': 'English', 'uk': 'Українська', 'es': 'Español', 'fr': 'Français', 'ca': 'Català',
                  'de': 'Deutsch'}
LANGUAGE_SHORT = {'en': 'EN', 'uk': 'UA', 'es': 'ES', 'fr': 'FR', 'ca': 'CA', 'de': 'DE'}

_CATALOGS = {'en': EN_MESSAGES, 'es': ES_MESSAGES, 'fr': FR_MESSAGES, 'ca': CA_MESSAGES,
             'de': DE_MESSAGES}
# Languages the courses (grammar, pronunciation, FAQ) are written for; the
# others are shown the English course.
COURSE_LANGUAGES = ('uk', 'en')

# Shown by static/speak.js when the device has no Catalan voice.
SPEAK_HINT = (
    'На цьому пристрої немає каталонського голосу для озвучення. '
    'Додайте його в налаштуваннях: <strong>Android</strong>: «Синтез мовлення» Google → мова «Català»; '
    '<strong>iPhone</strong>: Універсальний доступ → Озвучений вміст → Голоси → Català; '
    '<strong>Windows</strong>: Час і мова → Мовлення → додати каталонську, або відкрийте сайт у браузері Edge.'
)


def _default_language():
    if has_request_context():
        return current_app.config.get('DEFAULT_LANGUAGE', DEFAULT_LANGUAGE)
    return DEFAULT_LANGUAGE


def _from_browser():
    header = request.headers.get('Accept-Language')
    if not header:
        return _default_language()
    # Russian-speaking Ukrainians usually prefer the Ukrainian interface;
    # anyone else gets their language if the site has it, English if not.
    best = request.accept_languages.best_match(('uk', 'ru') + _BROWSER_LANGUAGES)
    if best in ('uk', 'ru'):
        return 'uk'
    return best if best in _BROWSER_LANGUAGES else FALLBACK_LANGUAGE


def use_language(locale):
    """Answer the rest of this request in *locale* (the Telegram bot, which
    knows its user's language from the message, not from the browser)."""
    request.environ[_ENVIRON_KEY] = locale if locale in LANGUAGES else FALLBACK_LANGUAGE


def get_locale():
    """Language of the current request."""
    if not has_request_context():
        return SOURCE_LANGUAGE
    locale = request.environ.get(_ENVIRON_KEY)
    if locale is None:
        chosen = request.args.get('lang') or request.cookies.get(COOKIE_NAME)
        locale = chosen if chosen in LANGUAGES else _from_browser()
        request.environ[_ENVIRON_KEY] = locale
    return locale


def content_language(locale=None):
    """The language of the courses (grammar, pronunciation, FAQ): the chosen
    one when there is a course for it, English otherwise."""
    locale = locale or get_locale()
    return locale if locale in COURSE_LANGUAGES else FALLBACK_LANGUAGE


def source_key(text):
    """Key of an interface string in the ui_translation table."""
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


# Strings translated on /translate (ui_translation) are read at most this
# often per process; a save on /translate clears the cache at once.
OVERRIDES_SECONDS = 60


def overrides(locale):
    """{source: text} translated on the site for *locale*."""
    if not has_app_context():
        return {}
    cache = current_app.extensions.setdefault('ui_translations', {})
    now = time.monotonic()
    hit = cache.get(locale)
    if hit is not None and hit[0] > now:
        return hit[1]
    from sqlalchemy import text as sql
    from sqlalchemy.exc import SQLAlchemyError

    from flaskblog import db
    try:
        # A connection of its own: a failure (no table before the
        # migration) must not spoil the request's session.
        with db.engine.connect() as connection:
            rows = connection.execute(
                sql('SELECT source, text FROM ui_translation WHERE lang = :lang'), {'lang': locale}
            ).fetchall()
        found = {source: value for source, value in rows if value}
    except SQLAlchemyError:
        found = {}
    cache[locale] = (now + OVERRIDES_SECONDS, found)
    return found


def forget_overrides():
    if has_app_context():
        current_app.extensions.pop('ui_translations', None)


def catalog_entry(locale, text):
    """The translation of *text* into *locale*: from the site, else the
    catalogue file; None when there is none."""
    found = overrides(locale).get(text)
    if found is None:
        found = _CATALOGS.get(locale, {}).get(text)
    return found


def gettext(text, /, **kwargs):
    """Translate a Ukrainian source string into the current language,
    falling back to English."""
    locale = get_locale()
    source = text
    if locale != SOURCE_LANGUAGE:
        translated = catalog_entry(locale, text)
        if translated is None:
            translated = catalog_entry(FALLBACK_LANGUAGE, text) or text
        text = translated
    if not kwargs:
        return text
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        # Should not happen (/translate checks the placeholders), but a
        # broken translation must not break the page: use the file's.
        fallback = (_CATALOGS.get(locale, {}).get(source)
                    or _CATALOGS[FALLBACK_LANGUAGE].get(source) or source)
        return fallback.format(**kwargs)


_ = gettext


def plural(count, uk_forms, en_forms=None):
    """``"5 юнітів"`` / ``"5 units"`` / ``"5 unités"``.

    ``uk_forms`` is (one, few, many): юніт, юніти, юнітів;
    ``en_forms`` is (one, other). Other languages translate the Ukrainian
    forms through their catalogue, falling back to ``en_forms``.
    """
    locale = get_locale()
    if locale != SOURCE_LANGUAGE:
        forms = None
        one, many = catalog_entry(locale, uk_forms[0]), catalog_entry(locale, uk_forms[2])
        if locale != FALLBACK_LANGUAGE and one is not None and many is not None:
            forms = (one, many)
        if forms is None:
            forms = en_forms or (gettext(uk_forms[0]), gettext(uk_forms[2]))
        # French counts 0 and 1 as singular; English only 1.
        singular = abs(count) < 2 if locale == 'fr' else count == 1
        word = forms[0] if singular else forms[1]
    else:
        n = abs(count)
        if n % 10 == 1 and n % 100 != 11:
            word = uk_forms[0]
        elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            word = uk_forms[1]
        else:
            word = uk_forms[2]
    return '{} {}'.format(count, word)


class LazyString:
    """A string translated when it is used, for module-level labels."""

    def __init__(self, text):
        self.text = text

    def __str__(self):
        return gettext(self.text)

    def __html__(self):
        from markupsafe import escape
        return str(escape(str(self)))

    def __len__(self):
        return len(str(self))

    def __eq__(self, other):
        return str(self) == str(other)

    def __hash__(self):
        return hash(self.text)

    def __add__(self, other):
        return str(self) + str(other)

    def __radd__(self, other):
        return str(other) + str(self)

    def __mod__(self, other):
        return str(self) % other

    def format(self, *args, **kwargs):
        return str(self).format(*args, **kwargs)

    def __repr__(self):
        return 'LazyString({!r})'.format(self.text)


def lazy_gettext(text):
    return LazyString(text)


def url_with_lang(lang):
    """The current page in another language."""
    args = request.args.to_dict(flat=False)
    args['lang'] = [lang]
    from urllib.parse import urlencode
    return request.path + '?' + urlencode(args, doseq=True)


def _localize_forms(app):
    """Built-in WTForms messages ("This field is required.") follow the
    interface language, using the translations bundled with WTForms."""
    from flask_wtf import FlaskForm

    app.config['WTF_I18N_ENABLED'] = False  # Flask-WTF's own hook needs Flask-Babel
    FlaskForm.Meta.locales = property(lambda meta: [get_locale()])


def language_chosen():
    """Whether the visitor chose the language themselves (?lang= or the
    cookie it leaves), rather than the browser's header picking it."""
    if not has_request_context():
        return False
    return (request.args.get('lang') or request.cookies.get(COOKIE_NAME)) in LANGUAGES


def init_app(app):
    _localize_forms(app)

    from flaskblog.audiobooks import clips_base

    @app.context_processor
    def inject_i18n():
        locale = get_locale()
        return {
            '_': gettext,
            'plural': plural,
            'current_lang': locale,
            'lang_chosen': language_chosen(),
            'content_lang': content_language(locale),
            'site_languages': LANGUAGES,
            'language_names': LANGUAGE_NAMES,
            'language_short': LANGUAGE_SHORT,
            'url_with_lang': url_with_lang,
            'speak_hint': gettext(SPEAK_HINT),
            'voice_clips': clips_base(),
        }

    @app.after_request
    def remember_language(response):
        if request.blueprint == 'api':
            return response  # ?lang= there picks translations, not the interface
        chosen = request.args.get('lang')
        if chosen in LANGUAGES and request.cookies.get(COOKIE_NAME) != chosen:
            from flaskblog.sites import cookie_domain
            response.set_cookie(COOKIE_NAME, chosen, max_age=COOKIE_MAX_AGE,
                                samesite='Lax', domain=cookie_domain())
        response.vary.add('Cookie')
        response.vary.add('Accept-Language')
        return response
