"""Switches for parts of the site, set by the editor in the admin panel.

Each part (the translator, the C1 course...) has a setting in config.py
(TRANSLATOR=True...) read from the environment. The editor can override it
at /admin/features/ without a deploy: the override is a row of the table
``feature_flag``; no row means the setting applies. Every place that shows
or hides a part asks ``enabled(key)`` (``feature(key)`` in templates), so
that a part switched off goes from its pages, the menu and the sitemap at
once.

Each site has its own database (Render: Supabase; the test site on the
laptop: its own copy), so a switch acts on the site where it was set. The
main site has no admin panel (ADMIN_PANEL): there the setting decides, and
an override already in its table still counts.

Overrides are read in one query and kept for CACHE_SECONDS in each process;
a change made here clears this process's copy at once. When the table
cannot be read (before the migration, or the database is down), the
settings apply: a switch must never take the site down.
"""

import time
from collections import namedtuple
from datetime import datetime

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

Feature = namedtuple('Feature', 'key setting label description')

FEATURES = (
    Feature('translator', 'TRANSLATOR', 'Перекладач', 'Сторінка /translator і пункт меню.'),
    Feature('reader', 'READER', 'Текст', 'Сторінка /text: будь-який текст, кожне слово клікабельне.'),
    Feature('text_pdf', 'TEXT_PDF', 'Свій PDF', 'Завантаження PDF на сторінках «Текст» (/text і /<розділ>/text): увесь текст і слова, яких немає в словнику.'),
    Feature('reading', 'READING', 'Читання', 'Книжки й сцени (/reading) і пункт меню.'),
    Feature('course_c1', 'COURSE_C1', 'Курс C1/C2', 'Сторінки курсу (/c1) і пункт меню.'),
    Feature('phonetics_trainer', 'PHONETICS_TRAINER', 'Тренажер вимови', 'Сторінки /phonetics/trainer і /<розділ>/phonetics/trainer (англійська) і посилання на них.'),
    Feature('tongue_twisters', 'TONGUE_TWISTERS', 'Скоромовки', 'Сторінки /tongue-twisters і /<розділ>/tongue-twisters, пункт меню і посилання з уроків фонетики.'),
    Feature('speech_check', 'SPEECH_CHECK', 'Перевірка вимови', 'Кнопка «Що почула програма?» під записом голосу: скоромовки й уроки фонетики розділів (каталанської модель не знає).'),
    Feature('word_review', 'WORD_REVIEW', 'Картки', 'Повторення слів «Мого словника» картками (/my-dictionary/review і /<розділ>/my-dictionary/review) і кнопка на них.'),
    Feature('assistant', 'ASSISTANT', 'ШІ-помічник', 'Чат із ШІ на власному ключі користувача (/assistant і /<розділ>/assistant) і пункт меню.'),
    Feature('teachers', 'TEACHERS', 'Викладачі', 'Каталог викладачів, реєстрація викладача і запити на урок (/teachers), пункт меню.'),
    Feature('faq', 'SHOW_FAQ', 'FAQ', 'Сторінка /faq, пункт меню і посилання на неї.'),
    Feature('senses', 'SENSES', 'Значення слів', 'Кілька значень слова на його сторінці й в API; вимкнено — один переклад.'),
    Feature('transcription', 'TRANSCRIPTION', 'Транскрипція', 'Вимова словами (МФА і кирилиця) на сторінках слів і в панелі слова.'),
    Feature('dacco', 'DACCO', 'Словник DACCO', 'Статті DACCO на сторінках слів і слова з DACCO у словнику.'),
    Feature('apertium_words', 'APERTIUM_WORDS', 'Слова Apertium', 'Слова, взяті з Apertium, у словнику.'),
    Feature('sections', 'LANGUAGE_SECTIONS', 'Секції інших мов', 'Англійська, іспанська та інші секції (/english...): вимкнено — лише каталанська.'),
    Feature('lesson_pdf', 'LESSON_PDF', 'PDF уроків', 'Кнопки «PDF» на уроках граматики (каталанської й розділів) і книги PDF на сторінках їхніх списків.'),
    Feature('seo', 'SEO', 'Пошукові системи', 'sitemap.xml, robots.txt і мітки для пошуковиків.'),
)
BY_KEY = {feature.key: feature for feature in FEATURES}
CACHE_SECONDS = 30
_EXTENSION = 'features'


def _setting(feature):
    return bool(current_app.config.get(feature.setting, True))


def _read_overrides():
    """{key: True/False} from the table, through a connection of its own
    (a failure must not touch the request's session)."""
    from flaskblog import db
    from flaskblog.models import FeatureFlag
    query = db.select(FeatureFlag.key, FeatureFlag.enabled)
    try:
        if current_app.testing:
            # The in-memory test database has a single connection, the
            # session's: a connection of its own would roll it back.
            rows = db.session.execute(query).all()
        else:
            with db.engine.connect() as connection:
                rows = connection.execute(query).all()
    except SQLAlchemyError as error:
        current_app.logger.warning('feature switches unreadable, using the settings: %s', error)
        return {}
    return {key: bool(value) for key, value in rows if key in BY_KEY}


def overrides():
    """The editor's overrides, cached for CACHE_SECONDS (not in tests)."""
    if current_app.testing:
        return _read_overrides()
    state = current_app.extensions.setdefault(_EXTENSION, {})
    now = time.monotonic()
    if state.get('until', 0) < now:
        state['values'] = _read_overrides()
        state['until'] = now + CACHE_SECONDS
    return state['values']


def forget():
    """Read the overrides again at the next question (after a change)."""
    current_app.extensions.setdefault(_EXTENSION, {}).clear()


def enabled(key):
    """Whether a part of the site is on: the editor's switch, else the setting."""
    feature = BY_KEY[key]
    found = overrides()
    return found[key] if key in found else _setting(feature)


def set_override(key, value, user=None):
    """Switch a part on (True) or off (False), or back to its setting (None)."""
    from flaskblog import db
    from flaskblog.models import FeatureFlag
    if key not in BY_KEY:
        raise KeyError(key)
    row = FeatureFlag.query.filter_by(key=key).first()
    if value is None:
        if row is not None:
            db.session.delete(row)
    else:
        if row is None:
            row = FeatureFlag(key=key)
            db.session.add(row)
        row.enabled = bool(value)
        row.date_updated = datetime.utcnow()
        row.updated_by_id = getattr(user, 'id', None)
    db.session.commit()
    forget()


def describe():
    """Every switch with its state, for the admin page."""
    from flaskblog.models import FeatureFlag
    rows = {row.key: row for row in FeatureFlag.query.all()}
    result = []
    for feature in FEATURES:
        row = rows.get(feature.key)
        setting = _setting(feature)
        result.append({
            'feature': feature,
            'setting': setting,
            'override': row.enabled if row is not None else None,
            'enabled': row.enabled if row is not None else setting,
            'row': row,
        })
    return result


def init_app(app):
    """``feature(key)`` in every template. Nothing is read at start-up."""
    app.add_template_global(enabled, 'feature')
