"""Adding to "My dictionary": from its own pages and the dictionaries (a form,
answered with a redirect), and from the word panel of the texts
(static/reader.js), which posts by itself and is answered in JSON."""

from functools import wraps

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db
from flaskblog.i18n import gettext as _
from flaskblog.models import UserWord


def by_script():
    return request.headers.get('X-Requested-With') == 'fetch'


def needs_login(view):
    """login_required; a script would take the login page it leads to for a
    success, so it gets an error instead."""
    guarded = login_required(view)

    @wraps(view)
    def inner(*args, **kwargs):
        if by_script() and not current_user.is_authenticated:
            return refused(_('Увійдіть, щоб додавати слова до свого словника.'), 401)
        return guarded(*args, **kwargs)
    return inner


def refused(error, status=400):
    return jsonify(ok=False, error=error), status


def expired():
    """The page was open for too long: a script tries again with a new token."""
    if not by_script():
        abort(400)
    return jsonify(ok=False, token=generate_csrf()), 419


def answer(term, added, back):
    """*term* was added, or (*added* False) was there already."""
    there = _('«{term}» вже є у вашому словнику.', term=term)
    if by_script():
        return jsonify(ok=True, added=True) if added else jsonify(ok=True, added=False, error=there)
    if added:
        flash(_('«{term}» додано до вашого словника.', term=term), 'success')
    else:
        flash(there, 'info')
    return redirect(back)


def form_refused(form, back):
    """What is wrong with the form of a word of one's own."""
    if by_script():
        if 'csrf_token' in form.errors:
            return expired()
        return refused(' '.join(error for errors in form.errors.values() for error in errors))
    for errors in form.errors.values():
        for error in errors:
            flash(error, 'warning')
    return redirect(back)


def example():
    """The sentence of the text the word was in, which the word panel sends."""
    return ' '.join(request.form.get('example', '').split())[:UserWord.EXAMPLE_LENGTH].strip() or None


def has(term, lang=None):
    """Whether *term* is among the user's own words of *lang* (None: Catalan)."""
    return db.session.query(UserWord.query.filter(
        UserWord.user_id == current_user.id, UserWord.lang == lang,
        db.or_(UserWord.term == term, db.func.lower(UserWord.term) == term.lower())).exists()).scalar()


def panel(url):
    """What the word panel needs to add a word or a passage with a
    translation of the reader's own (posted to *url*)."""
    if not current_user.is_authenticated:
        return {'link': url_for('users.login', next=request.path),
                'linkText': _('Увійдіть, щоб додавати слова до свого словника')}
    return {
        'url': url, 'token': generate_csrf(),
        'maxTerm': UserWord.TERM_LENGTH, 'maxTranslation': UserWord.TRANSLATION_LENGTH,
        'maxExample': UserWord.EXAMPLE_LENGTH,
        'strings': {
            'term': _('Слово чи вислів'), 'translation': _('Переклад'),
            'add': _('Додати'), 'cancel': _('Скасувати'),
            'failed': _('Не вдалося додати. Перевірте зв’язок і спробуйте ще раз.'),
            'tooLong': _('Щоб додати до словника, виділіть до {count} знаків.', count=UserWord.TERM_LENGTH),
        }}
