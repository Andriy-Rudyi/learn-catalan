"""/admin/map/: the map of the world with what is ready for every place where
one of the site's languages is spoken.

The places and the varieties spoken there are in language_regions.json, their
outlines in static/language-map.json (scripts/make_language_map.py). Nothing
about readiness is written by hand: the parts of each language, its words with
a regional mark and the lessons about a variety are counted when the page
opens. Only which lessons are about a variety is listed in the file, by title
(the numbers move when lessons are added), the Catalan ones by slug.
"""

import functools
import io
import json
import os
from collections import Counter

from flask import abort, url_for
from flask_admin import BaseView, expose

from flaskblog import db, features, sites
from flaskblog.admin.names import name as translated
from flaskblog.i18n import get_locale, gettext as _, lazy_gettext as _l
from flaskblog.permissions import is_admin

REGIONS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'language_regions.json')

# What there is for a variety, from nothing to everything.
NOTHING, GENERAL, SOME, FULL = range(4)
LEVELS = (
    (FULL, _l('Опрацьовано'), _l('цей різновид і вчить сайт, або про нього є і слова, і уроки')),
    (SOME, _l('Частково'), _l('є лише місцеві слова або лише уроки про цей різновид')),
    (GENERAL, _l('Лише загальний курс'), _l('мову вивчати можна, а про місцевий різновид нічого немає')),
    (NOTHING, _l('Нічого'), _l('матеріалу цієї мови ще немає')),
)


@functools.lru_cache(maxsize=1)
def regions():
    with io.open(REGIONS_FILE, encoding='utf-8') as handle:
        return json.load(handle)


def _part(name, url, ready, count=None, on=True):
    return {'name': _(name), 'url': url if on else None, 'count': count,
            'state': 'off' if not on else 'ready' if ready else 'none'}


def _catalan_parts():
    from flaskblog.models import GrammarUnit, Word
    from flaskblog.phonetics import service as phonetics_service, twisters
    from flaskblog.reader import works
    from flaskblog.vocabulary import service as vocabulary_service
    units = GrammarUnit.query.count()
    words = vocabulary_service.shown(Word.query).count()
    lessons, twisted, books = len(phonetics_service.load_lessons()), len(twisters.load()), len(works.shown_works())
    return [
        _part('Граматика', url_for('grammar.index'), units, units),
        _part('Словник', url_for('vocabulary.dictionary'), words, words),
        _part('Дієвідміна', url_for('main.conjugator'), True),
        _part('Фонетика', url_for('phonetics.index'), lessons, lessons),
        _part('Скоромовки', url_for('phonetics.tongue_twisters'), twisted, twisted, features.enabled('tongue_twisters')),
        _part('Курс C1/C2', url_for('course.index'), True, on=features.enabled('course_c1')),
        _part('Текст', url_for('reader.index'), True, on=features.enabled('reader')),
        _part('Читання', url_for('reader.library'), books, books, features.enabled('reading')),
        _part('Перекладач', url_for('translator.index'), True, on=features.enabled('translator')),
    ]


def _section_parts(site):
    from flaskblog.langsites import content, dictionary, reading, routes
    from flaskblog.phonetics import twisters
    lessons = content.load(site.code)
    counts = {'dictionary': dictionary.size(site.code) if dictionary.available(site.code) else 0,
              'reading': len(reading.shown_works(site.code)),
              'tongue-twisters': len(twisters.load(site.code))}
    pages = {page['key']: page for page in routes._common(site)['section_pages']}
    parts = []
    for key, name, _icon in routes.PAGES:
        page = pages.get(key)
        count = counts.get(key, len(lessons.get(key, ())) or None)
        on = key != 'tongue-twisters' or features.enabled('tongue_twisters')
        parts.append(_part(name, page and page['url'], page and page['ready'], count, on))
    return parts


def _catalan_words(codes):
    from flaskblog.models import Word
    from flaskblog.vocabulary import service
    from flaskblog.vocabulary.varieties import parse_codes, variety_label
    marks = service.shown(db.session.query(Word.variety)).filter(Word.variety.isnot(None))
    found = Counter(code for value, in marks for code in parse_codes(value))
    url = url_for('vocabulary.dictionary', variety='regional')
    return {code: {'name': variety_label(code), 'count': found[code], 'url': url} for code in codes}


def _section_words(site, codes):
    from flaskblog.langsites import catalog, routes
    listed = catalog.load(site.code)
    return {code: {'name': routes.dialect_label(code),
                   'count': listed.page(0, 0, dialect=code)[1] if listed else 0,
                   'url': url_for('langsites.dictionary_page', slug=site.slug, dialect=code)} for code in codes}


def _lesson(site, page, name):
    """The title and address of a lesson about a variety, None if it is gone."""
    if site is sites.DEFAULT:
        from flaskblog.phonetics.service import load_lessons
        title = next((item['title'] for item in load_lessons() if item['slug'] == name), None)
        return title and {'name': title, 'url': url_for('phonetics.lesson', slug=name)}
    from flaskblog.langsites import content
    for number, item in enumerate(content.load(site.code).get(page, ()), 1):
        if item.get('title') == name:
            shown = content.load(site.code, get_locale())[page][number - 1]
            # Explained in Ukrainian only: at least its title.
            title = translated(name) if shown['title'] == name else shown['title']
            return {'name': title, 'url': url_for('langsites.lesson', slug=site.slug, page=page, number=number)}
    return None


def languages():
    """Every language with its parts and varieties, in the order of the sites."""
    result = []
    for site in sites.SITES:
        described = regions()['varieties'].get(site.code)
        if not described:
            continue
        catalan = site is sites.DEFAULT
        parts = _catalan_parts() if catalan else _section_parts(site)
        codes = {code for variety in described.values() for code in variety.get('words', ())}
        words = _catalan_words(codes) if catalan else _section_words(site, codes)
        started = any(part['state'] == 'ready' for part in parts)
        varieties = []
        for key, variety in described.items():
            own = [words[code] for code in variety.get('words', ()) if words[code]['count']]
            lessons = [item for item in (_lesson(site, *lesson) for lesson in variety.get('lessons', ())) if item]
            level = (NOTHING if not started else FULL if variety.get('base') or (own and lessons)
                     else SOME if own or lessons else GENERAL)
            varieties.append({'key': '{}:{}'.format(site.code, key), 'name': translated(variety['name']), 'level': level,
                              'note': translated(variety.get('note', '')), 'base': bool(variety.get('base')),
                              'words': own, 'lessons': lessons})
        result.append({'code': site.code, 'name': str(site.name), 'native': site.native, 'shown': sites.shown(site),
                       'ready': sum(part['state'] == 'ready' for part in parts), 'parts': parts,
                       'varieties': varieties})
    return result


def _map_words():
    """What static/language-map.js says."""
    return {
        'course': _('Загальний курс мови'), 'off': _('вимкнено'), 'notYet': _('ще немає'), 'none': _('Ще немає'),
        'colours': _('Що означають кольори'),
        'help': _('Натисніть місце на карті, щоб побачити його слова, уроки й частини курсу. '
                  'Рухайте карту мишкою або пальцем, наближайте кнопками чи Ctrl і коліщатком.'),
        'varieties': _('Різновиди'), 'wholeLanguage': _('Уся мова'), 'allLanguages': _('Усі мови'),
        'base': _('Основний різновид сайту'), 'words': _('Місцеві слова у словнику'),
        'lessons': _('Уроки про цей різновид'),
        'failed': _('Карта не завантажилася. Оновіть сторінку; усе, що на ній, є в таблиці нижче.'),
    }


class MapView(BaseView):

    def is_accessible(self):
        return is_admin()

    def inaccessible_callback(self, name, **kwargs):
        abort(403)

    @expose('/')
    def index(self):
        places = regions()['places']
        spoken = {}
        for name, place in places.items():
            for key in place['speaks']:
                spoken.setdefault(key, []).append({'id': name, 'name': translated(place['name'])})
        found = languages()
        levels = [(level, str(name), str(text)) for level, name, text in LEVELS]
        level_names = {level: name for level, name, _text in levels}
        return self.render('admin/map.html', languages=found, spoken=spoken, levels=levels, level_names=level_names,
                           data={'languages': found, 'levels': level_names,
                                 'legend': [{'level': level, 'name': name, 'text': text}
                                            for level, name, text in levels],
                                 'places': {name: {'name': translated(place['name']), 'speaks': place['speaks']}
                                            for name, place in places.items()},
                                 'words': _map_words()})
