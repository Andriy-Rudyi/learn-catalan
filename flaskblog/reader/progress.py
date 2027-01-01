"""How far a reader has got in each work of /reading and of the language
sections ("lang" "ca", "en"...).

static/reading-progress.js counts a place of the text as read once it has
stayed on the screen for a while, and sends the furthest word; "Прочитано"
at the end of a chapter does it by hand, both ways. What is kept (table
reading_progress) has one row a chapter or scene. Only its reader sees it, and
whoever they have agreed to read that book with (reader/pairs.py).

The address is that of the book's notes with "progress" at the end, and the
books are found the same way (notes/books.py).
"""

from collections import namedtuple
from datetime import datetime

from flask import Blueprint, abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf
from sqlalchemy.exc import IntegrityError

from flaskblog import db, features, sites
from flaskblog.i18n import get_locale
from flaskblog.i18n import gettext as _
from flaskblog.models import ReadingProgress
from flaskblog.notes import books

reading_progress = Blueprint('reading_progress', __name__)

_CATALAN = books.CATALAN_WORK + '/progress'
_SECTION = books.SECTION_WORK + '/progress'

# percent: of the whole work; parts: {number: percent} of those begun;
# next: the number of the part to go on with (None: all read);
# date: when something was last read.
State = namedtuple('State', 'percent parts next done date')


def _percent(share):
    """A share as a percentage: 0 and 100 only when it is nothing and all."""
    return 0 if share <= 0 else 100 if share >= 1 else min(99, max(1, round(share * 100)))


def _share(row):
    return 1 if row.finished else min(1, row.word / row.words) if row.words else 0


def _state(rows, sizes):
    """The State of a work from its *rows*; *sizes*: the words of its parts."""
    rows = [row for row in rows if 1 <= row.part <= len(sizes)]
    if not rows:
        return None
    shares = {row.part: _share(row) for row in rows}
    read = sum(size * shares.get(number, 0) for number, size in enumerate(sizes, 1))
    done = sum(share >= 1 for share in shares.values()) == len(sizes)
    last = max(rows, key=lambda row: (row.date_updated, row.part))
    left = [number for number in range(1, len(sizes) + 1) if shares.get(number, 0) < 1]
    after = [number for number in left if number >= last.part] or left
    return State(100 if done else min(99, _percent(read / max(1, sum(sizes)))),
                 {number: _percent(share) for number, share in shares.items()},
                 after[0] if after else None, done, last.date_updated)


def _rows(user_id=None, **only):
    return ReadingProgress.query.filter_by(user_id=user_id or current_user.id, **only)


def of_book(book, user_id=None):
    """The reader's State of a book (notes.books.Book), or None; *user_id*:
    of someone they read it with."""
    if not current_user.is_authenticated:
        return None
    return _state(_rows(user_id, lang=book.lang, work=book.slug).all(), [part.words for part in book.parts])


def finished(lang, slug, number, user_id=None):
    """Whether the reader (or *user_id*) has read a part to the end."""
    row = _rows(user_id, lang=lang, work=slug, part=number).first()
    return bool(row) and _share(row) >= 1


def of_works(lang, works):
    """{slug: State} of the *works* of a library the reader has begun."""
    if not current_user.is_authenticated:
        return {}
    rows = {}
    for row in _rows(lang=lang):
        rows.setdefault(row.work, []).append(row)
    found = {work['slug']: _state(rows[work['slug']], [_words(part) for part in work['parts']])
             for work in works if work['slug'] in rows}
    return {slug: state for slug, state in found.items() if state}


def _words(part):
    return part['words'] if isinstance(part, dict) else part.words


def continue_url(book, state):
    """Where to go on: reading-progress.js scrolls to the place at #continue."""
    return book.parts[(state.next or 1) - 1].url + '#continue'


def page(book):
    """What the page of a book needs (templates/reading_work.html, langsite_work.html)."""
    from flaskblog.reader import pairs
    state = of_book(book)
    going_on = {'start_url': book.parts[0].url, 'continue_url': None, 'continue_label': None, 'lang': None}
    if state and not state.done:
        part = book.parts[state.next - 1]
        going_on.update(continue_url=continue_url(book, state), continue_label=part.label, lang=part.lang or get_locale())
    return {'progress': state, 'going_on': going_on, 'reset_url': books.url('reading_progress.reset', book),
            'csrf': generate_csrf() if state else None, 'together': pairs.panel(book),
            'remind_url': url_for('reminders.page', book='{}/{}'.format(book.lang, book.slug))}


def open_book(lang, slug):
    """A work of any language, or None when visitors may not open it."""
    from flaskblog.langsites import reading
    from flaskblog.reader import works as catalan
    site = next((site for site in sites.SITES if site.code == lang), None)
    if site is None or not sites.shown(site) or (lang == 'ca' and not features.enabled('reading')):
        return None
    work = catalan.shown(slug) if lang == 'ca' else reading.shown_work(lang, slug)
    if not work or not work['parts']:
        return None
    return books.catalan_book(work) if lang == 'ca' else books.section_book(site, work)


def languages():
    """The languages (sites.Site) that have something to read."""
    from flaskblog.langsites import reading
    from flaskblog.reader import works as catalan
    return [site for site in sites.enabled_sites()
            if (features.enabled('reading') and catalan.shown_works() if site.code == 'ca'
                else reading.shown_works(site.code))]


def library_url(lang):
    if lang == 'ca':
        return url_for('reader.library')
    return url_for('langsites.library', slug=next(site.slug for site in sites.SITES if site.code == lang))


def to_go_on(user_id, lang=None, slug=None, only=None):
    """(book, State) to remind a reader of: the book *lang*, *slug* (its
    State None when not begun) unless it is finished, else the last one read
    and not finished (in the language *only*); None when there is none."""
    begun = of_reader(user_id)
    if slug:
        for book, state in begun:
            if (book.lang, book.slug) == (lang, slug):
                if not state.done:
                    return book, state
                break
        else:
            book = open_book(lang, slug)
            if book:
                return book, None
    return next(((book, state) for book, state in begun if not state.done and only in (None, book.lang)), None)


def of_reader(user_id=None):
    """[(book, State)] of every work the reader has begun, in all languages,
    the last read first; without what they may not open now."""
    rows = {}
    for row in ReadingProgress.query.filter_by(user_id=user_id or current_user.id):
        rows.setdefault((row.lang, row.work), []).append(row)
    found = []
    for (lang, slug), items in rows.items():
        book = open_book(lang, slug)
        state = book and _state(items, [part.words for part in book.parts])
        if state:
            found.append((book, state))
    return sorted(found, key=lambda item: item[1].date, reverse=True)


def setup(book, number):
    """What the page of a part needs (partials/reading_place.html,
    static/reading-progress.js)."""
    if not current_user.is_authenticated:
        return None
    row = _rows(lang=book.lang, work=book.slug, part=number).first()
    state = of_book(book)
    share = _share(row) if row else 0
    return {'url': books.url('reading_progress.save', book), 'token': generate_csrf(), 'part': number,
            'word': row.word if row else 0, 'finished': share >= 1, 'percent': _percent(share),
            'book': state.percent if state else 0}


def place(book, number):
    """setup(), and who the reader may talk to under the part (reader/messages.py)."""
    from flaskblog.reader import messages
    if not current_user.is_authenticated:
        return None
    return dict(setup(book, number), messages=messages.url_of(book, number))


@reading_progress.route(_CATALAN, methods=['POST'], defaults={'slug': None})
@reading_progress.route(_SECTION, methods=['POST'])
@login_required
def save(slug, work_slug):
    """``word``: how many words of the ``part`` have been read, never fewer
    than before; ``finished`` 1 or 0: marked by hand; ``place``: the word to go
    on after, set by hand, back too (0: the part is not begun)."""
    book = books.find(slug, work_slug)
    if not books.token_ok():
        return books.expired()
    number = request.form.get('part', type=int) or 0
    if not 1 <= number <= len(book.parts):
        abort(404)
    words, word = len(books.words_of(book, number)), request.form.get('word', type=int)
    finished = request.form.get('finished')
    if 'place' in request.form:
        place = request.form.get('place', type=int)
        if place is None or not 0 <= place <= words:
            abort(400)
    elif finished not in (None, '0', '1') or (finished is None and not (word and 1 <= word <= words)):
        abort(400)
    else:
        place = None
    for _attempt in range(2):
        _write(book, number, words, word, finished, place)
        try:
            db.session.commit()
            break
        except IntegrityError:  # the same chapter in another tab made the row first
            db.session.rollback()
    now = setup(book, number)
    return jsonify(ok=True, percent=now['percent'], finished=now['finished'], book=now['book'])


def _write(book, number, words, word, finished, place):
    row = _rows(lang=book.lang, work=book.slug, part=number).first()
    if place == 0:
        if row:
            db.session.delete(row)
        return
    if row is None:
        if finished == '0':
            return
        row = ReadingProgress(user_id=current_user.id, lang=book.lang, work=book.slug, part=number, word=0,
                              finished=False)
        db.session.add(row)
    row.words = words
    if place:
        row.word, row.finished = place, place >= words
    elif finished == '1':
        row.finished = True
    elif finished == '0':
        # Back to the place reached by reading, if it was not the end itself.
        row.finished = False
        if row.word == 0 or row.word >= words:
            db.session.delete(row)
            return
    elif word > row.word and not row.finished:
        row.word, row.finished = word, word >= words
    else:
        return
    row.date_updated = datetime.utcnow()


@reading_progress.route(_CATALAN + '/reset', methods=['POST'], defaults={'slug': None})
@reading_progress.route(_SECTION + '/reset', methods=['POST'])
@login_required
def reset(slug, work_slug):
    """Forget the progress in a book: to read it again from the beginning."""
    book = books.find(slug, work_slug)
    if books.token_ok():
        _rows(lang=book.lang, work=book.slug).delete()
        db.session.commit()
        flash(_('Прогрес скинуто: книга знову непрочитана.'), 'success')
    else:
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
    return redirect(book.url)
