"""/admin/books/: the books planned for /reading.

The list (book_list.json) comes from the owner's school reading lists. It is
shown only on the test site (TEST_SITE) and only to the editors. A book whose
copyright still runs is marked with a warning, worked out from the author's
death and the first publication, so that a warning goes by itself in the year
the book becomes free. Originals come before translations: "language" is the
language the author wrote in, "texts" where the original was found, "read" the
work's slug once it is in the English section. Russian literature is not on the list (the owner's
rule: it is not added to the site).
"""

import io
import json
import os
from collections import namedtuple
from datetime import date

from flask import abort, current_app
from flask_admin import BaseView, expose

from flaskblog.admin.names import name
from flaskblog.i18n import gettext as _
from flaskblog.permissions import is_admin

LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'book_list.json')

Row = namedtuple('Row', 'book state places')


def free_from(book):
    """[(place, the year on whose 1 January the book is free there)].

    Most of Europe: 70 years after the author's death. Spain: 80 years for
    authors who died before 7 December 1987, foreign ones too. The United
    States: 95 years after publication, or 70 after the death for books
    published since 1978. No "died": the author lived centuries ago.
    """
    died, published = book.get('died'), book.get('published')
    if not died:
        return []
    europe = died + 71
    return [('у більшості Європи', europe),
            ('в Іспанії', died + 81 if died < 1987 else europe),
            ('у США', published + 96 if published and published < 1978 else europe)]


def row(book, year):
    """The book with its state: 'free' everywhere, 'partly' (free in most of
    Europe, not everywhere) or 'closed', and the places still closed."""
    if book.get('living'):
        return Row(book, 'closed', [])
    places = free_from(book)
    closed = [(place, start) for place, start in places if start > year]
    if not closed:
        return Row(book, 'free', [])
    return Row(book, 'closed' if places[0] in closed else 'partly', closed)


def rows(year=None):
    with io.open(LIST, encoding='utf-8') as handle:
        books = json.load(handle)
    return [row(book, year or date.today().year) for book in books]


def _translated(item):
    """The row with its book in the language of the page."""
    return item._replace(book=dict(item.book, **{key: name(item.book[key]) for key in
                                                 ('title', 'author', 'language', 'note') if item.book.get(key)}))


class BooksView(BaseView):

    def is_accessible(self):
        return bool(current_app.config.get('TEST_SITE')) and is_admin()

    def inaccessible_callback(self, name, **kwargs):
        abort(403)

    @expose('/')
    def index(self):
        found = rows()
        return self.render('admin/books.html', groups=[
            (state, label, [_translated(item) for item in found if item.state == state])
            for state, label in (('free', _('Можна публікувати')),
                                 ('partly', _('Ще не можна публікувати скрізь')),
                                 ('closed', _('Публікувати не можна')))])
