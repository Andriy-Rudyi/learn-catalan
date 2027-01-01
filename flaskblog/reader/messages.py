"""What two people who read a book together (reader/pairs.py) write to each
other under its chapters and scenes.

A message opens to the other one only when they have finished that chapter,
so that nobody is told what comes next: until then the page says that there
is one, and its text does not leave the server. Once seen it stays open.
The talk under the text is a fragment that static/reading-messages.js asks
for when it comes near the screen: asked for is seen (``read_at``).

Messages end with the pair, or with the account of either (not null on both
sides: users/accounts.py deletes such rows).
"""

from datetime import datetime

from flask import Blueprint, abort, jsonify, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db
from flaskblog.api.routes import RateLimiter
from flaskblog.i18n import gettext as _
from flaskblog.i18n import plural
from flaskblog.models import ReadingMessage
from flaskblog.notes import books
from flaskblog.reader import pairs, progress

reading_messages = Blueprint('reading_messages', __name__)

LENGTH = 1000
IN_A_BOOK = 1000  # of one person to another
A_MINUTE = 15
_limiter = RateLimiter()


def _between(one, other, **only):
    """The messages of two people to each other."""
    return ReadingMessage.query.filter_by(**only).filter(db.or_(
        db.and_(ReadingMessage.user_id == one, ReadingMessage.partner_id == other),
        db.and_(ReadingMessage.user_id == other, ReadingMessage.partner_id == one)))


def forget(pair):
    """Delete what the two of a *pair* wrote in its book."""
    _between(pair.user_id, pair.partner_id, lang=pair.lang, work=pair.work).delete(synchronize_session=False)


def url_of(book, number):
    """Where the talk under a part comes from; None when there is nobody to talk to."""
    return books.url('reading_messages.talk', book, number=number) if pairs.of_book(book) else None


def _waiting(only=None):
    """The messages to the reader not seen yet, that may be: [ReadingMessage]."""
    rows = ReadingMessage.query.filter_by(partner_id=current_user.id, read_at=None, **(only or {}))
    finished = {}
    found = []
    for message in rows.order_by(ReadingMessage.id):
        place = message.lang, message.work, message.part
        if place not in finished:
            finished[place] = progress.finished(*place)
        if finished[place]:
            found.append(message)
    return found


def of_book(book, partner):
    """[(Part, how many new ones, address)]: the parts the reader and *partner*
    write under. Of a part not finished the address is its text, not the talk
    after it, where it would look read."""
    parts = {number for number, in _between(current_user.id, partner.id, lang=book.lang, work=book.slug)
             .with_entities(ReadingMessage.part).distinct()}
    new = [message.part for message in _waiting({'lang': book.lang, 'work': book.slug, 'user_id': partner.id})]
    return [(part, new.count(part.number),
             part.url + ('#messages' if progress.finished(book.lang, book.slug, part.number) else '#continue'))
            for part in book.parts if part.number in parts]


def news():
    """What the bell says (static/popups.js): one item for each person and book."""
    found = {}
    for message in _waiting():
        found.setdefault((message.user_id, message.lang, message.work), []).append(message)
    items = []
    for (_sender, lang, work), messages in found.items():
        book = progress.open_book(lang, work)
        if book is None or messages[0].part > len(book.parts):
            continue
        name = pairs.name_of(messages[0].author)
        items.append({'name': name, 'code': name[:1].upper(), 'count': len(messages),
                      'text': '{}: {}'.format(book.title, plural(
                          len(messages), ('повідомлення', 'повідомлення', 'повідомлень'), ('message', 'messages'))),
                      'url': book.parts[messages[0].part - 1].url + '#messages'})
    return items


def _fragment(book, number):
    """The talks under a part, one with each partner; what is shown is seen."""
    me = current_user.id
    open_now = progress.finished(book.lang, book.slug, number)
    talks = []
    for pair, partner in pairs.of_book(book):
        shown, closed = [], 0
        for message in _between(me, partner.id, lang=book.lang, work=book.slug, part=number).order_by(
                ReadingMessage.id):
            if message.user_id != me and not message.read_at:
                if not open_now:
                    closed += 1
                    continue
                message.read_at = datetime.utcnow()
            shown.append(message)
        talks.append({'pair': pair, 'user': partner, 'name': pairs.name_of(partner), 'messages': shown,
                      'closed': closed, 'behind': not progress.finished(book.lang, book.slug, number, partner.id)})
    html = render_template('partials/reading_messages.html', talks=talks, length=LENGTH, token=generate_csrf(),
                           url=books.url('reading_messages.talk', book, number=number))
    db.session.commit()
    return jsonify(ok=True, html=html)


def _part(slug, work_slug, number):
    book = books.find(slug, work_slug)
    if not 1 <= number <= len(book.parts):
        abort(404)
    return book


@reading_messages.route(books.CATALAN_WORK + '/messages/<int:number>', defaults={'slug': None})
@reading_messages.route(books.SECTION_WORK + '/messages/<int:number>')
@login_required
def talk(slug, work_slug, number):
    response = _fragment(_part(slug, work_slug, number), number)
    response.headers['Cache-Control'] = 'no-store'
    return response


@reading_messages.route(books.CATALAN_WORK + '/messages/<int:number>', methods=['POST'], defaults={'slug': None})
@reading_messages.route(books.SECTION_WORK + '/messages/<int:number>', methods=['POST'])
@login_required
def write(slug, work_slug, number):
    """``text`` to the partner of ``pair``."""
    book = _part(slug, work_slug, number)
    if not books.token_ok():
        return books.expired()
    asked = request.form.get('pair', type=int)
    partner = next((partner for pair, partner in pairs.of_book(book) if pair.id == asked), None)
    if partner is None:
        return jsonify(ok=False, error=_('Ви більше не читаєте цю книжку разом.')), 400
    text = (request.form.get('text') or '').replace('\r\n', '\n').strip()
    if not text:
        return jsonify(ok=False, error=_('Напишіть повідомлення.')), 400
    if len(text) > LENGTH:
        return jsonify(ok=False, error=_('Текст задовгий.')), 400
    mine = ReadingMessage.query.filter_by(user_id=current_user.id, partner_id=partner.id, lang=book.lang,
                                          work=book.slug).count()
    if mine >= IN_A_BOOK or not _limiter.allow(current_user.id, A_MINUTE)[0]:
        return jsonify(ok=False, error=_('Забагато повідомлень. Спробуйте трохи згодом.')), 429
    db.session.add(ReadingMessage(user_id=current_user.id, partner_id=partner.id, lang=book.lang, work=book.slug,
                                  part=number, text=text))
    db.session.commit()
    return _fragment(book, number)


@reading_messages.route('/read-together/messages/<int:message_id>/delete', methods=['POST'])
@login_required
def delete(message_id):
    """One's own message, for both."""
    message = db.session.get(ReadingMessage, message_id)
    if message is None or message.user_id != current_user.id:
        abort(404)
    if not books.token_ok():
        return books.expired()
    book = progress.open_book(message.lang, message.work)
    number = message.part
    db.session.delete(message)
    db.session.commit()
    if book is None or number > len(book.parts):
        abort(404)
    return _fragment(book, number)
