"""Languages the Catalan dictionary is translated into.

The dictionary keeps one Catalan entry per word (``Word``) and one row per
language for its translation, example and notes (``WordTranslation``). A new
language needs no database change: add it here and put its translations in
``vocabulary/data/translations/<code>.csv`` (or the admin panel), then run
``flask vocabulary seed --update``.

The interface itself is translated separately (flaskblog/i18n); a language
can have dictionary translations before it has an interface.
"""

from collections import namedtuple

Language = namedtuple('Language', 'code name native rtl')

# The language being learnt.
SOURCE = 'ca'

# ISO 639-1 codes. Order is the order of the lists shown to people.
_ALL = (
    Language('uk', 'Ukrainian', 'Українська', False),
    Language('en', 'English', 'English', False),
    Language('fr', 'French', 'Français', False),
    Language('it', 'Italian', 'Italiano', False),
    Language('es', 'Spanish', 'Español', False),
    Language('pt', 'Portuguese', 'Português', False),
    Language('pl', 'Polish', 'Polski', False),
    Language('cs', 'Czech', 'Čeština', False),
    Language('de', 'German', 'Deutsch', False),
    Language('ar', 'Arabic', 'العربية', True),
    Language('zh', 'Chinese', '中文', False),
)

LANGUAGES = {language.code: language for language in _ALL}
CODES = tuple(language.code for language in _ALL)

# Catalan itself: the dictionary is not translated into it, the interface is.
CATALAN = Language(SOURCE, 'Catalan', 'Català', False)

# Where a missing translation is taken from, after the language asked for.
# Spanish before Ukrainian: a word from Apertium has no English, and its
# Ukrainian is an unchecked draft most other readers cannot read.
FALLBACK = ('en', 'es', 'uk')


def is_known(code):
    return code in LANGUAGES


def fallback_chain(code):
    """``code`` first, then the fallbacks, without repeats."""
    chain = [code] if code else []
    return chain + [lang for lang in FALLBACK if lang not in chain]
