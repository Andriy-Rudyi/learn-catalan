"""Reading a book together: two people see how far each has got in it.

One makes a link on the page of the book and sends it to a friend, who opens
it, logs in and agrees. From then on each sees the other's percentage and
chapter in that book and nothing else, until either of them stops, and they
can write to each other under its chapters (reader/messages.py). A reader
may have several partners for a book; they do not see one another.

A row of ``reading_pair`` with a token is an invitation, with a partner a
pair. One with neither is over (the partner deleted the account).
"""

import secrets
from datetime import datetime, timedelta
from urllib.parse import urlencode

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db, seo, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import ReadingPair, User
from flaskblog.notes import books
from flaskblog.reader import progress

reading_pairs = Blueprint('reading_pairs', __name__)

LASTS = timedelta(days=14)  # an invitation
PARTNERS = 20  # in one book


def name_of(user):
    """What a partner sees. Old accounts may have their email for a name."""
    return user.username.split('@')[0] or user.username


def _pairs(**only):
    """The pairs of the reader, whoever of the two made the invitation."""
    mine = db.or_(ReadingPair.user_id == current_user.id, ReadingPair.partner_id == current_user.id)
    return (ReadingPair.query.filter_by(**only).filter(mine, ReadingPair.partner_id.isnot(None))
            .order_by(ReadingPair.date_joined, ReadingPair.id).all())


def _other(pair):
    return db.session.get(User, pair.partner_id if pair.user_id == current_user.id else pair.user_id)


def of_book(book):
    """[(ReadingPair, the other User)] of those the reader reads *book* with."""
    return [(pair, _other(pair)) for pair in _pairs(lang=book.lang, work=book.slug)]


def _invitation(book):
    """The reader's own open invitation to the book."""
    return ReadingPair.query.filter(
        ReadingPair.user_id == current_user.id, ReadingPair.lang == book.lang, ReadingPair.work == book.slug,
        ReadingPair.token.isnot(None), ReadingPair.date_created > datetime.utcnow() - LASTS).first()


def _place(book, user):
    """Of one reader: {name, user, percent, done, part}."""
    state = progress.of_book(book, user.id)
    return {'user': user, 'name': name_of(user), 'percent': state.percent if state else 0,
            'done': bool(state and state.done),
            'part': book.parts[state.next - 1] if state and not state.done else None}


def panel(book):
    """What partials/reading_together.html shows on the page of a book."""
    if not current_user.is_authenticated:
        return {'login_url': url_for('users.login', next=book.url)}
    from flaskblog.reader import messages
    invitation = _invitation(book)
    link = invitation and seo.site_url() + url_for('reading_pairs.invited', token=invitation.token)
    return {'token': generate_csrf(), 'me': _place(book, current_user),
            'partners': [dict(_place(book, partner), id=pair.id, talks=messages.of_book(book, partner))
                         for pair, partner in of_book(book)],
            'invite_url': books.url('reading_pairs.invite', book), 'invitation': invitation, 'link': link,
            'telegram': link and 'https://t.me/share/url?' + urlencode(
                {'url': link, 'text': _('Читаймо разом: {title}', title=book.title)})}


def of_reader():
    """[(book, partner)] of all the pairs of the reader, for "My page"."""
    found = []
    for pair in _pairs():
        book = progress.open_book(pair.lang, pair.work)
        if book:
            found.append((book, _place(book, _other(pair))))
    return found


def _back(book):
    return redirect(book.url + '#together')


def _form_expired():
    flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')


@reading_pairs.route(books.CATALAN_WORK + '/together', methods=['POST'], defaults={'slug': None})
@reading_pairs.route(books.SECTION_WORK + '/together', methods=['POST'])
@login_required
def invite(slug, work_slug):
    """Make the link to send; the one that waits already stays."""
    book = books.find(slug, work_slug)
    if not books.token_ok():
        _form_expired()
    elif len(_pairs(lang=book.lang, work=book.slug)) >= PARTNERS:
        flash(_('Цю книжку з вами вже читає забагато людей.'), 'warning')
    elif not _invitation(book):
        # An invitation too old gives way.
        ReadingPair.query.filter(ReadingPair.user_id == current_user.id, ReadingPair.lang == book.lang,
                                 ReadingPair.work == book.slug, ReadingPair.token.isnot(None)).delete()
        db.session.add(ReadingPair(user_id=current_user.id, lang=book.lang, work=book.slug,
                                   token=secrets.token_urlsafe(24)))
        db.session.commit()
    return _back(book)


@reading_pairs.route('/read-together/<int:pair_id>/end', methods=['POST'])
@login_required
def end(pair_id):
    """Cancel an invitation, or stop reading together: either of the two may."""
    from flaskblog.reader import messages
    pair = db.session.get(ReadingPair, pair_id)
    if pair is None or current_user.id not in (pair.user_id, pair.partner_id):
        abort(404)
    book = progress.open_book(pair.lang, pair.work)
    if books.token_ok():
        text = _('Запрошення скасовано: посилання більше не діє.') if pair.token else _(
            'Готово: ви більше не бачите прогрес одне одного в цій книжці.')
        if pair.partner_id:
            messages.forget(pair)
        db.session.delete(pair)
        db.session.commit()
        flash(text, 'success')
    else:
        _form_expired()
    return _back(book) if book else redirect(url_for('users.account'))


def _found(token):
    """(pair, book) of a link that still works, or (None, None)."""
    pair = ReadingPair.query.filter(ReadingPair.token == token,
                                    ReadingPair.date_created > datetime.utcnow() - LASTS).first()
    book = pair and progress.open_book(pair.lang, pair.work)
    return (pair, book) if book else (None, None)


@reading_pairs.route('/read-together/<token>')
def invited(token):
    """The page of a link: it only asks (messengers open links by themselves)."""
    pair, book = _found(token)
    if pair is None:
        return render_template('reading_invitation.html', title=_('Читати разом'), book=None), 404
    context = {}
    if book.section:
        from flaskblog.langsites.routes import _common
        context = dict(_common(sites.BY_SLUG[book.section]), page_key='reading')
    here = url_for('reading_pairs.invited', token=token)
    return render_template(
        'reading_invitation.html', title=_('Читаймо разом: {title}', title=book.title), book=book,
        host=name_of(db.session.get(User, pair.user_id)), host_user=db.session.get(User, pair.user_id),
        own=current_user.is_authenticated and current_user.id == pair.user_id,
        join_url=here, login_url=url_for('users.login', next=here),
        register_url=url_for('users.register', next=here), token=generate_csrf(), **context)


@reading_pairs.route('/read-together/<token>', methods=['POST'])
@login_required
def join(token):
    pair, book = _found(token)
    if pair is None or pair.user_id == current_user.id:
        return redirect(url_for('reading_pairs.invited', token=token))
    if not books.token_ok():
        _form_expired()
        return redirect(url_for('reading_pairs.invited', token=token))
    host = db.session.get(User, pair.user_id)
    if host.id in [_other(item).id for item in _pairs(lang=pair.lang, work=pair.work)]:
        flash(_('Ви вже читаєте цю книжку разом.'), 'info')
        return _back(book)
    # Of two people with the same link only one gets in.
    taken = ReadingPair.query.filter_by(id=pair.id, token=token, partner_id=None).update(
        {'partner_id': current_user.id, 'token': None, 'date_joined': datetime.utcnow()}, synchronize_session=False)
    db.session.commit()
    if not taken:
        return redirect(url_for('reading_pairs.invited', token=token))
    flash(_('Тепер ви читаєте разом: {name}.', name=name_of(host)), 'success')
    return _back(book)
