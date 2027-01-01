"""Lessons to download as PDF, for teachers and learners: one lesson, or a
book of them (render.py lays it out like a grammar workbook).

/grammar/<slug>/pdf             a Catalan grammar unit
/grammar/pdf?level=A1           the Catalan grammar as a book (all of it without level)
/phonetics/<slug>/pdf, /phonetics/pdf   the same of the Catalan phonetics
/<section>/<page>/<n>/pdf       a lesson of a language section
/<section>/<page>/pdf?level=B2&volume=2   a section's part as a book, a level at a time
?hand=plain                     the other model of handwriting (writing lessons, langsites/hands.py)

A book is at most BOOK_SIZE lessons; a level with more comes in volumes.
Each PDF is in the interface language and is kept in a cache folder under
the content's hash, so that it is made once until the lessons change.
Behind the switch lesson_pdf (flaskblog/features.py).
"""

import hashlib
import json
import os
import re
import tempfile

from flask import Blueprint, Response, abort, request

from flaskblog import features, sites
from flaskblog.i18n import get_locale
from flaskblog.i18n import gettext as _
from flaskblog.lesson_pdf import render, source
from flaskblog.phonetics import service as phonetics_service

lesson_pdf = Blueprint('lesson_pdf', __name__)

BOOK_SIZE = 100  # about 8 s for the heaviest lessons; the main site has one worker
LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
_VERSION = '4'  # change to make every cached PDF again
_CACHE = os.path.join(tempfile.gettempdir(), 'lesson-pdf')
_CACHE_FILES = 300
_SLUGS = ','.join(site.slug for site in sites.SECTIONS)
_PAGES = 'grammar,vocabulary,phonetics,writing,course'


def _on():
    if not features.enabled('lesson_pdf'):
        abort(404)


def _cached(key_parts, make):
    """The bytes of a PDF, from the cache folder or made by *make*."""
    key = hashlib.sha1(json.dumps([_VERSION] + key_parts, ensure_ascii=False, sort_keys=True,
                                  default=str).encode()).hexdigest()
    path = os.path.join(_CACHE, key + '.pdf')
    try:
        with open(path, 'rb') as stored:
            return stored.read()
    except OSError:
        pass
    data = make()
    try:
        os.makedirs(_CACHE, exist_ok=True)
        temporary = path + '.part{}'.format(os.getpid())
        with open(temporary, 'wb') as out:
            out.write(data)
        os.replace(temporary, path)
        files = sorted((os.path.join(_CACHE, name) for name in os.listdir(_CACHE) if name.endswith('.pdf')),
                       key=os.path.getmtime)
        for old in files[:-_CACHE_FILES]:
            os.remove(old)
    except OSError:
        pass  # a full or read-only disk: the PDF is still sent
    return data


def _send(data, name):
    safe = re.sub(r'[^A-Za-z0-9._-]+', '-', name).strip('-') or 'lesson'
    response = Response(data, mimetype='application/pdf')
    response.headers['Content-Disposition'] = 'inline; filename="{}.pdf"'.format(safe)
    response.headers['Cache-Control'] = 'public, max-age=3600'
    return response


def volumes(count):
    """How many books *count* lessons make."""
    return max(1, -(-count // BOOK_SIZE))


def book_choices(levels):
    """What the book menu of a list offers (*levels*: the level of each
    lesson): {'whole': count or None, 'levels': [{label, level, volume,
    count}]}, the whole list when it fits in one book, each level when there
    are several, in volumes where a level is long."""
    whole = len(levels) if len(levels) <= BOOK_SIZE else None
    by_level = []
    present = [level for level in LEVELS if level in levels]
    if len(present) > 1 or whole is None:
        for level in present:
            count = levels.count(level)
            total = volumes(count)
            for volume in range(1, total + 1):
                size = min(BOOK_SIZE, count - (volume - 1) * BOOK_SIZE)
                by_level.append({'label': level, 'part': '{}/{}'.format(volume, total) if total > 1 else '',
                                 'level': level, 'volume': volume if total > 1 else None, 'count': size})
    if whole is None and not by_level:
        return None
    return {'whole': whole, 'levels': by_level}


def _chosen(lessons_with_levels):
    """The lessons of the level and volume asked for, and a name for them."""
    level = request.args.get('level') or ''
    if level and level not in LEVELS:
        abort(404)
    chosen = [pair for pair in lessons_with_levels if not level or pair[0] == level]
    if not chosen:
        abort(404)
    try:
        volume = int(request.args.get('volume') or 1)
    except ValueError:
        abort(404)
    total = volumes(len(chosen))
    if not 1 <= volume <= total:
        abort(404)
    chosen = chosen[(volume - 1) * BOOK_SIZE:volume * BOOK_SIZE]
    suffix = level + ('-{}'.format(volume) if total > 1 else '')
    return [lesson for _level, lesson in chosen], level, volume, total, suffix


# -- the Catalan grammar ---------------------------------------------------------------------------

def _catalan_labels():
    return source.labels('Learn Catalan', _('Юніт'))


@lesson_pdf.route('/grammar/<string:slug>/pdf')
def grammar_unit(slug):
    _on()
    from flaskblog.models import GrammarUnit
    unit = GrammarUnit.query.filter_by(slug=slug).first_or_404()
    lesson = source.from_unit(unit)
    labels = _catalan_labels()
    data = _cached(['ca-unit', get_locale(), lesson, labels], lambda: render.lesson_pdf(lesson, labels))
    return _send(data, 'catala-{}-{}'.format(unit.number, unit.slug))


@lesson_pdf.route('/grammar/pdf')
def grammar_book():
    _on()
    from flaskblog.models import GrammarUnit
    units = GrammarUnit.query.order_by(GrammarUnit.number).all()
    lessons, level, volume, total, suffix = _chosen([(unit.level, source.from_unit(unit)) for unit in units])
    labels = _catalan_labels()
    title = _('Каталанська граматика')
    subtitle = _book_subtitle(lessons, level, volume, total)
    data = _cached(['ca-book', get_locale(), title, subtitle, lessons, labels],
                   lambda: render.book_pdf(title, subtitle, lessons, labels))
    return _send(data, 'catala-gramatica' + ('-' + suffix if suffix else ''))


@lesson_pdf.route('/phonetics/<string:slug>/pdf')
def phonetics_lesson(slug):
    _on()
    found = phonetics_service.get_lesson(slug)
    if found is None:
        abort(404)
    lesson = source.from_phonetics(found)
    labels = source.labels('Learn Catalan', _('Урок'))
    data = _cached(['ca-phonetics', get_locale(), lesson, labels], lambda: render.lesson_pdf(lesson, labels))
    return _send(data, 'catala-fonetica-{}-{}'.format(lesson['number'], slug))


@lesson_pdf.route('/phonetics/pdf')
def phonetics_book():
    _on()
    lessons, level, volume, total, suffix = _chosen(
        [(lesson['level'], source.from_phonetics(lesson)) for lesson in phonetics_service.load_lessons()])
    labels = source.labels('Learn Catalan', _('Урок'))
    title = '{}: {}'.format(sites.DEFAULT.native, _('Фонетика'))
    subtitle = _book_subtitle(lessons, level, volume, total)
    data = _cached(['ca-phonetics-book', get_locale(), title, subtitle, lessons, labels],
                   lambda: render.book_pdf(title, subtitle, lessons, labels))
    return _send(data, 'catala-fonetica' + ('-' + suffix if suffix else ''))


def _book_subtitle(lessons, level, volume, total):
    levels = sorted({lesson['level'] for lesson in lessons if lesson['level']}, key=LEVELS.index)
    if level:
        text = _('Пояснення і вправи, рівень {level}', level=level)
    elif levels:
        text = _('Пояснення і вправи, рівні {first}–{last}', first=levels[0], last=levels[-1])
    else:
        text = _('Пояснення і вправи')
    if total > 1:
        text += ', ' + _('частина {volume} з {total}', volume=volume, total=total)
    return text


# -- a language section ------------------------------------------------------------------------------

def _section_lessons(slug, page):
    from flaskblog.langsites import content as sections_content
    from flaskblog.langsites.routes import PAGES, _section
    site = _section(slug)
    content = sections_content.load(site.code, get_locale())
    name = next(_(label) for key, label, _icon in PAGES if key == page)
    return site, name, content.get(page, ())


def _hand():
    from flaskblog.langsites import hands
    hand = request.args.get('hand') or hands.DEFAULT
    if hand not in hands.FILES:
        abort(404)
    return hand


def _section_labels(site):
    return source.labels('LangWave', _('Урок'))


@lesson_pdf.route('/<any({}):slug>/<any({}):page>/<int:number>/pdf'.format(_SLUGS, _PAGES))
def section_lesson(slug, page, number):
    _on()
    site, name, items = _section_lessons(slug, page)
    if not 1 <= number <= len(items):
        abort(404)
    lesson = source.from_section_lesson(items[number - 1], number, name, _hand())
    labels = _section_labels(site)
    data = _cached([site.code, page, get_locale(), lesson, labels], lambda: render.lesson_pdf(lesson, labels))
    return _send(data, '{}-{}-{}'.format(site.slug, page, number))


@lesson_pdf.route('/<any({}):slug>/<any({}):page>/pdf'.format(_SLUGS, _PAGES))
def section_book(slug, page):
    _on()
    site, name, items = _section_lessons(slug, page)
    hand = _hand()
    every = [(item.get('level'), source.from_section_lesson(item, index, name, hand))
             for index, item in enumerate(items, 1)]
    if not request.args.get('level') and len(every) > BOOK_SIZE:
        abort(404)  # a long part is downloaded a level at a time
    lessons, level, volume, total, suffix = _chosen(every)
    labels = _section_labels(site)
    title = '{}: {}'.format(site.native, name)
    subtitle = _book_subtitle(lessons, level, volume, total)
    data = _cached([site.code, page, 'book', get_locale(), title, subtitle, lessons, labels],
                   lambda: render.book_pdf(title, subtitle, lessons, labels))
    return _send(data, '{}-{}'.format(site.slug, page) + ('-' + suffix if suffix else ''))
