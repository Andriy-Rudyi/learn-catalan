"""Everyone's own notes ("My notes"): private, in plain text.

``/my-notes`` holds the notes about Catalan; inside a language section,
``/<section>/my-notes`` those about its language (``UserNote.lang``).
A note can also be made from a photo (``.../my-notes/photo``): its text is
read by Gemini (notes/scan.py), and the vocabulary found in it can be added
to "My dictionary" in one go (notes/words.py).
"""

import json
from datetime import datetime, timedelta

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request,
                   url_for)
from flask_login import current_user, login_required

from flaskblog import db, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import UserNote
from flaskblog.notes import scan, words as note_words
from flaskblog.vocabulary.forms import ActionForm

notes = Blueprint('notes', __name__)

_SLUGS = ','.join(site.slug for site in sites.SECTIONS)
_SECTION = '/<any({}):slug>'.format(_SLUGS)
NOTES_PER_USER = 500


def _place(slug):
    """(language code or None, the section's template context)."""
    if slug is None:
        return None, {}
    from flaskblog.langsites.routes import _common, _section
    site = _section(slug)
    return site.code, _common(site)


def _url(endpoint, slug, **values):
    if slug is not None:
        values['slug'] = slug
        endpoint = 'notes.section_' + endpoint
    else:
        endpoint = 'notes.' + endpoint
    return url_for(endpoint, **values)


def _own(note_id, lang):
    note = db.session.get(UserNote, note_id)
    if note is None or note.lang != lang:
        abort(404)
    if note.user_id != current_user.id:
        abort(403)
    return note


def _read_form():
    title = (request.form.get('title') or '').strip()
    body = (request.form.get('body') or '').replace('\r\n', '\n').strip()
    errors = []
    if not title:
        errors.append(_('Напишіть заголовок.'))
    if len(title) > UserNote.TITLE_LENGTH:
        errors.append(_('Заголовок задовгий.'))
    if len(body) > UserNote.BODY_LENGTH:
        errors.append(_('Текст задовгий.'))
    return title, body, errors


def _list(slug=None):
    lang, context = _place(slug)
    query_text = (request.args.get('q') or '').strip()[:100]
    query = UserNote.query.filter_by(user_id=current_user.id, lang=lang)
    if query_text:
        pattern = '%{}%'.format(query_text.replace('%', r'\%').replace('_', r'\_'))
        query = query.filter(db.or_(UserNote.title.ilike(pattern, escape='\\'),
                                    UserNote.body.ilike(pattern, escape='\\')))
    items = query.order_by(UserNote.date_updated.desc()).all()
    return render_template('my_notes.html', title=_('Мої конспекти'), items=items, query=query_text,
                           new_url=_url('new_note', slug), list_url=_url('my_notes', slug),
                           photo_url=_url('photo_note', slug),
                           note_url=lambda note: _url('edit_note', slug, note_id=note.id),
                           **context)


def _edit(slug=None, note_id=None):
    lang, context = _place(slug)
    note = _own(note_id, lang) if note_id is not None else None
    form = ActionForm()
    if request.method == 'POST':
        title, body, errors = _read_form()
        if not form.validate_on_submit():
            # Open for too long (the form's token expired): the text stays in the form.
            errors = [_('Сторінка була відкрита задовго: текст лишився в полі, натисніть «Зберегти» ще раз.')]
        elif note is None and UserNote.query.filter_by(user_id=current_user.id).count() >= NOTES_PER_USER:
            errors.append(_('Забагато конспектів: вилучіть старі.'))
        if not errors:
            if note is None:
                note = UserNote(user_id=current_user.id, lang=lang, title=title, body=body)
                db.session.add(note)
            else:
                note.title, note.body = title, body
                note.date_updated = datetime.utcnow()
            db.session.commit()
            flash(_('Конспект збережено.'), 'success')
            return redirect(_url('edit_note', slug, note_id=note.id))
        for error in errors:
            flash(error, 'warning')
        draft = {'title': title, 'body': body}
    else:
        draft = {'title': note.title if note else '', 'body': note.body if note else ''}
    return render_template('note_edit.html', title=draft['title'] or _('Новий конспект'), note=note,
                           draft=draft, form=form, list_url=_url('my_notes', slug),
                           action=_url('edit_note', slug, note_id=note.id) if note else _url('new_note', slug),
                           delete_url=_url('delete_note', slug, note_id=note.id) if note else None,
                           found_words=note_words.describe(note.words()) if note else [],
                           words_url=_url('save_words', slug, note_id=note.id) if note else None,
                           title_length=UserNote.TITLE_LENGTH, body_length=UserNote.BODY_LENGTH,
                           **context)


def _delete(slug=None, note_id=None):
    lang, _context = _place(slug)
    note = _own(note_id, lang)
    if not ActionForm().validate_on_submit():
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        return redirect(_url('edit_note', slug, note_id=note.id))
    db.session.delete(note)
    db.session.commit()
    flash(_('Конспект вилучено.'), 'success')
    return redirect(_url('my_notes', slug))


def _photos_today(user_id):
    since = datetime.utcnow() - timedelta(days=1)
    return UserNote.query.filter(UserNote.user_id == user_id, UserNote.source == 'photo',
                                 UserNote.date_created >= since).count()


def _photo(slug=None):
    lang, context = _place(slug)
    form = ActionForm()
    config = current_app.config
    own_keys = list(current_user.ai_keys)
    site_limit = config.get('PHOTOS_PER_DAY', 20)
    limit = config.get('OWN_KEY_PHOTOS_PER_DAY', 200) if own_keys else site_limit
    offer_key = False
    if request.method == 'POST':
        valid = form.validate_on_submit()
        upload = request.files.get('photo')
        data = upload.read() if upload and valid else b''
        today = _photos_today(current_user.id) if data else 0
        if not valid:
            flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        elif not data:
            flash(_('Виберіть фото.'), 'warning')
        elif today >= limit:
            flash(_('На сьогодні досить фото: не більше {count} на добу.', count=limit), 'warning')
            offer_key = not own_keys
        elif UserNote.query.filter_by(user_id=current_user.id).count() >= NOTES_PER_USER:
            flash(_('Забагато конспектів: вилучіть старі.'), 'warning')
        else:
            try:
                found = scan.read(data, own_keys=own_keys, site_allowed=today < site_limit)
            except scan.ScanError as error:
                db.session.commit()  # what happened to the person's own keys
                flash(str(error), 'warning')
                offer_key = error.offer_key
            else:
                title = found['title'] or _('Фото {date}', date=datetime.utcnow().strftime('%d.%m.%Y'))
                note = UserNote(user_id=current_user.id, lang=lang, title=title[:UserNote.TITLE_LENGTH],
                                body=found['text'][:UserNote.BODY_LENGTH] or '', source='photo',
                                words_json=json.dumps(found['words'], ensure_ascii=False)
                                if found['words'] else None)
                db.session.add(note)
                note_words.suggest(found['words'])
                db.session.commit()
                for warning in found['warnings']:
                    flash(warning, 'warning')
                flash(_('Фото прочитано: перевірте текст і збережіть.'), 'success')
                return redirect(_url('edit_note', slug, note_id=note.id))
    return render_template('note_photo.html', title=_('Конспект з фото'), form=form,
                           available=scan.available() or bool(own_keys), own_keys=own_keys,
                           own_names=', '.join(scan.providers.PROVIDERS.get(key.provider, {}).get('name', key.provider)
                                               for key in own_keys), offer_key=offer_key,
                           keys_url=url_for('ai_keys.settings', next=request.path),
                           list_url=_url('my_notes', slug), action=_url('photo_note', slug),
                           limit=limit, **context)


def _save_words(slug=None, note_id=None):
    lang, _context = _place(slug)
    note = _own(note_id, lang)
    if not ActionForm().validate_on_submit():
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        return redirect(_url('edit_note', slug, note_id=note.id))
    chosen = set(request.form.getlist('word'))
    items = [item for index, item in enumerate(note.words()) if str(index) in chosen]
    added = note_words.save(current_user.id, items)
    db.session.commit()
    flash(_('Додано до «Мого словника»: {count}.', count=added), 'success')
    return redirect(_url('edit_note', slug, note_id=note.id))


# -- Catalan ----------------------------------------------------------------------------------

@notes.route('/my-notes')
@login_required
def my_notes():
    return _list()


@notes.route('/my-notes/new', methods=['GET', 'POST'])
@login_required
def new_note():
    return _edit()


@notes.route('/my-notes/<int:note_id>', methods=['GET', 'POST'])
@login_required
def edit_note(note_id):
    return _edit(note_id=note_id)


@notes.route('/my-notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_note(note_id):
    return _delete(note_id=note_id)


@notes.route('/my-notes/photo', methods=['GET', 'POST'])
@login_required
def photo_note():
    return _photo()


@notes.route('/my-notes/<int:note_id>/words', methods=['POST'])
@login_required
def save_words(note_id):
    return _save_words(note_id=note_id)


# -- a language section -----------------------------------------------------------------------

@notes.route(_SECTION + '/my-notes')
@login_required
def section_my_notes(slug):
    return _list(slug)


@notes.route(_SECTION + '/my-notes/new', methods=['GET', 'POST'])
@login_required
def section_new_note(slug):
    return _edit(slug)


@notes.route(_SECTION + '/my-notes/<int:note_id>', methods=['GET', 'POST'])
@login_required
def section_edit_note(slug, note_id):
    return _edit(slug, note_id)


@notes.route(_SECTION + '/my-notes/<int:note_id>/delete', methods=['POST'])
@login_required
def section_delete_note(slug, note_id):
    return _delete(slug, note_id)


@notes.route(_SECTION + '/my-notes/photo', methods=['GET', 'POST'])
@login_required
def section_photo_note(slug):
    return _photo(slug)


@notes.route(_SECTION + '/my-notes/<int:note_id>/words', methods=['POST'])
@login_required
def section_save_words(slug, note_id):
    return _save_words(slug, note_id)
