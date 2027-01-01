"""The list of lessons, the same for every language: the Catalan grammar and
phonetics and every part of the language sections show it with
templates/partials/lesson_list.html.

The address says what is shown: ``?level=B1`` only that level, and
``?sort=topic`` the lessons grouped by topic instead of by number. Each link
keeps the other choice. A lesson keeps its number whatever is shown.
"""

from flask import request, url_for

from flaskblog import features

LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
SORT_ORDERS = ('number', 'topic')
NO_TOPIC = 'Інше'


def row(number, url, title, summary='', topic=None, level=None, lang=None):
    """A lesson in the list; *topic* is its Ukrainian name, translated when
    shown, *lang* the language of the title and summary."""
    return {'number': number, 'url': url, 'title': title, 'summary': summary or '',
            'topic': topic or NO_TOPIC, 'level': level or '', 'lang': lang}


def _url(level, sort):
    """This page with another level and order; the plain address for the usual ones."""
    return url_for(request.endpoint, **request.view_args, level=level or None,
                   sort=sort if sort != SORT_ORDERS[0] else None)


def arrange(rows, topics=()):
    """What the page shows of *rows* (see ``row``), by the address.

    The topics come in the order of the course, the first lesson of each
    deciding; *topics* (names) go before them in their own order.
    """
    sort = request.args.get('sort')
    sort = sort if sort in SORT_ORDERS else SORT_ORDERS[0]
    present = {item['level'] for item in rows}
    levels = [level for level in LEVELS if level in present]
    level = request.args.get('level')
    level = level if level in levels else None
    shown = [item for item in rows if not level or item['level'] == level]

    order = [name for name in dict.fromkeys([*topics, *(item['topic'] for item in rows)]) if name != NO_TOPIC]
    groups = {name: [] for name in order + [NO_TOPIC]}
    for item in shown:
        groups[item['topic']].append(item)
    first = {}
    for item in rows:
        first.setdefault(item['level'], item['number'])
    return {
        'url': _url, 'sort': sort, 'level': level, 'levels': levels, 'rows': shown,
        'groups': [(name, items) for name, items in groups.items() if items],
        # Links to #B1 from before a level had an address of its own.
        'anchors': {number: name for name, number in first.items() if name},
    }


def pdf_choices(levels):
    """The books of the list to download (flaskblog/lesson_pdf), when
    switched on; *levels*: the level of each lesson."""
    if not levels or not features.enabled('lesson_pdf'):
        return []
    from flaskblog.lesson_pdf import book_choices
    return book_choices(levels)
