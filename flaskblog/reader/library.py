"""The library of a language (/reading, /<section>/reading), the same for all.

It opens as an order to read in: steps from the first stories to the
classics. Which step a book belongs to follows from its level and length, so
a new book finds its place by itself. It is only advice: every book is there
to open, ``?level=B1`` says where to begin, ``?view=all`` is the plain list
(with ``level`` and ``sort``), ``?q=`` a search.
"""

import re
import unicodedata

from flask import request, url_for

from flaskblog import features, sites
from flaskblog.i18n import lazy_gettext as _l
from flaskblog.langsites import reading
from flaskblog.reader import progress
from flaskblog.reader import works as catalan

LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
SORTS = ('level', 'length', 'title')
WORDS_A_MINUTE = 100  # of someone who reads a language they are learning
SHORT, LONG = 10000, 50000  # words

# (name, why it stands here and how to read it), easiest first; see _step.
STEPS = (
    (_l('Перші кроки'), _l('Дуже короткі тексти простими словами. Дочитуйте їх до кінця, навіть якщо спершу доведеться натискати багато слів.')),
    (_l('Перша ціла книжка'), _l('Прості діалоги, слова повторюються. Після неї ви знатимете, що можете дочитати книжку чужою мовою.')),
    (_l('Цікаві історії'), _l('Жвавий сюжет і багатша мова. Не зупиняйтеся на кожному слові: багато що зрозуміло з розповіді.')),
    (_l('Короткі оповідання для дорослих'), _l('Мова складна, зато кожне оповідання можна прочитати за вечір.')),
    (_l('Великий роман'), _l('Мова легша, ніж у класиці, але книжка довга. Читайте по розділу на день.')),
    (_l('Класика'), _l('Давня або вишукана мова. Беріться, коли попередні кроки вже не втомлюють.')),
)
_FIRST_STEP = {'A1': 0, 'A2': 0, 'B1': 1, 'B2': 2, 'C1': 3, 'C2': 3}


def _step(work):
    level, words = _levels(work)[-1], work['words']
    if level in ('B2', 'C1', 'C2'):
        if level == 'B2':
            return 4 if words >= LONG else 2
        return 3 if words < SHORT else 5
    return 1 if level == 'B1' else 0


def _levels(work):
    """"A1–A2" is two levels; a book without one counts as B2."""
    return re.findall(r'[ABC][12]', work.get('level') or '') or ['B2']


def _order(work):
    return _step(work), LEVELS.index(_levels(work)[0]), work['words']


def _shown(code):
    if code == 'ca':
        return catalan.shown_works() if features.enabled('reading') else []
    return reading.shown_works(code)


def _plain(text):
    """For comparing: small letters without accents, apostrophes and "·"."""
    text = unicodedata.normalize('NFKD', text.casefold())
    return ' '.join(re.findall(r'\w+', re.sub(r"[\u0300-\u036f'’ʼ·]", '', text)))


def _search(query):
    """[(Site, [work])] by title or author. A book is found by its name in
    any language of the site, and by those in its work.json ("also"), for a
    book that is there in one language only."""
    wanted = _plain(query).split()
    libraries = [(site, _shown(site.code)) for site in sites.enabled_sites()]
    names = {}
    for _site, works in libraries:
        for work in works:
            names.setdefault(work['slug'], []).append(_plain(
                '{} {} {}'.format(work['title'], work['author'], work.get('also', ''))))
    return [(site, [work for work in works
                    if wanted and all(word in ' '.join(names[work['slug']]) for word in wanted)])
            for site, works in libraries]


def _card(site, work, states=None):
    minutes = work['words'] / WORDS_A_MINUTE
    return {'work': work, 'lang': site.code, 'state': (states or {}).get(work['slug']),
            'hours': round(minutes / 60) if minutes >= 90 else None, 'minutes': max(5, 5 * round(minutes / 5)),
            'url': url_for('reader.work', slug=work['slug']) if site.code == 'ca'
            else url_for('langsites.work_page', slug=site.slug, work_slug=work['slug'])}


def _next(cards, first):
    """(card, 'go_on', 'start' or 'next'): what to read now, or None when all
    is read. *cards* in the order of the steps, *first*: the step to begin at."""
    begun = [card for card in cards if card['state'] and not card['state'].done]
    if begun:
        return max(begun, key=lambda card: card['state'].date), 'go_on'
    read = [place for place, card in enumerate(cards) if card['state']]
    after = [card for place, card in enumerate(cards) if not card['state']
             and (_step(card['work']) >= first if first is not None else not read or place > read[-1])]
    left = after or [card for card in cards if not card['state']]
    return (left[0], 'next' if read else 'start') if left else None


def _url(**args):
    return url_for(request.endpoint, **request.view_args, **{name: value for name, value in args.items() if value})


def page(site):
    """What templates/partials/library.html shows, by the address."""
    shown = sorted(_shown(site.code), key=_order)
    states = progress.of_works(site.code, shown)
    cards = [_card(site, work, states) for work in shown]
    level = request.args.get('level')
    found = {'url': _url, 'query': ' '.join((request.args.get('q') or '').split())[:80], 'count': len(cards),
             'levels': [name for name in LEVELS if any(name in _levels(work) for work in shown)]}
    found['level'] = level = level if level in found['levels'] else None
    if found['query']:
        results = _search(found['query'])
        found['cards'] = [card for card in cards
                          if any(where == site and card['work'] in works for where, works in results)]
        # Not in this language: it may be in another.
        found['elsewhere'] = [] if found['cards'] else [
            (where, _card(where, work)) for where, works in results if where != site for work in works]
        return dict(found, view='search')
    if request.args.get('view') == 'all':
        sort = request.args.get('sort')
        found['sort'] = sort if sort in SORTS else SORTS[0]
        kept = [card for card in cards if not level or level in _levels(card['work'])]
        found['cards'] = sorted(kept, key={
            'level': lambda card: (_levels(card['work']), card['work']['words']),
            'length': lambda card: card['work']['words'],
            'title': lambda card: _plain(card['work']['title'])}[found['sort']])
        return dict(found, view='all')
    first = _FIRST_STEP[level] if level else None
    steps = []
    for number, (name, why) in enumerate(STEPS):
        inside = [card for card in cards if _step(card['work']) == number]
        if inside:
            steps.append({'name': name, 'why': why, 'cards': inside, 'easier': first is not None and number < first,
                          'done': all(card['state'] and card['state'].done for card in inside)})
    return dict(found, view='steps', steps=steps, next=_next(cards, first))
