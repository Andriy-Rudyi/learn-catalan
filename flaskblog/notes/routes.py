"""Everyone's own notes ("My notes"): private, with tables, colours and
highlights (notes/rich.py; written in the browser with the editor Jodit).

``/my-notes`` holds the notes about Catalan; inside a language section,
``/<section>/my-notes`` those about its language (``UserNote.lang``).
A note can also be made from a photo (``.../my-notes/photo``): its text is
read with the person's own AI key (notes/scan.py), and the vocabulary found in it can be added
to "My dictionary" in one go (notes/words.py).
"""

import json
from datetime import datetime, timedelta

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request,
                   url_for)
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import UserNote
from flaskblog.notes import rich, scan, words as note_words
from flaskblog.vocabulary.forms import ActionForm

notes = Blueprint('notes', __name__)

_SLUGS = ','.join(site.slug for site in sites.SECTIONS)
_SECTION = '/<any({}):slug>'.format(_SLUGS)
NOTES_PER_USER = 500
FIRST_LINE = 80  # letters of a note's first line that name it when it has no title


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
    """(title, the note's cleaned HTML, its plain text, errors). A form
    without "body_html" (a page open since before the editor) sends text.
    A note without a title is called by its first line."""
    title = (request.form.get('title') or '').strip()
    if 'body_html' in request.form:
        html = rich.clean(request.form.get('body_html'))
    else:
        html = rich.from_text(request.form.get('body'))
    body = rich.plain(html)
    errors = []
    if not title and body:
        title = body.split('\n')[0].replace(' | ', ', ')
        title = title if len(title) <= FIRST_LINE else title[:FIRST_LINE - 1].rstrip() + '…'
    if not title:
        errors.append(_('Напишіть заголовок або текст.'))
    if len(title) > UserNote.TITLE_LENGTH:
        errors.append(_('Заголовок задовгий.'))
    if len(body) > UserNote.BODY_LENGTH or len(html) > rich.HTML_LENGTH:
        errors.append(_('Текст задовгий.'))
    return title, html, body, errors


# Jodit's words (English, its keys) of the buttons and menus the editor shows.
EDITOR_STRINGS = {
    'Bold': 'Жирний',
    'Italic': 'Курсив',
    'Underline': 'Підкреслений',
    'Strike through': 'Закреслений',
    'Insert format block': 'Стиль абзацу',
    'Normal': 'Звичайний текст',
    'Heading 2': 'Великий заголовок',
    'Heading 3': 'Малий заголовок',
    'Quote': 'Цитата',
    'Insert Unordered List': 'Список',
    'Insert Ordered List': 'Нумерований список',
    'Insert table': 'Таблиця',
    'Align': 'Вирівнювання',
    'Align Left': 'Ліворуч',
    'Align Center': 'По центру',
    'Align Right': 'Праворуч',
    'Align Justify': 'По ширині',
    'Clear Formatting': 'Прибрати оформлення',
    'Undo': 'Крок назад',
    'Redo': 'Крок уперед',
}
# The words of the page's own script around it.
PAGE_STRINGS = {
    'colour': 'Колір тексту',
    'highlight': 'Виділення',
    'none': 'Без кольору',
    'save': 'Зберегти',
    'saving': 'Зберігаю…',
    'saved': 'Збережено',
    'savedAt': 'Збережено о {time}',
    'unsaved': 'Є незбережені зміни',
    'offline': 'Не вдалося зберегти: перевірте зв’язок. Текст лишився на сторінці, спробуємо ще раз.',
    'loggedOut': 'Не збережено: ви вийшли з акаунта. Увійдіть в іншій вкладці й натисніть «Зберегти».',
}


def _editor(lang):
    """The settings of the note's editor (static/notes-editor.js): its words
    in the interface's language, the tags and colours the server keeps."""
    from flaskblog.i18n import get_locale
    return {'language': get_locale(), 'strings': {key: _(text) for key, text in EDITOR_STRINGS.items()},
            'words': {key: _(text) for key, text in PAGE_STRINGS.items()},
            'placeholder': _('Пишіть тут. Таблиці, кольори й заголовки — на панелі вгорі.'),
            'tags': sorted(rich.TAGS),
            'colours': list(rich.COLOURS), 'highlights': list(rich.HIGHLIGHTS)}


def _html(note):
    """The note as HTML; a note written before it had any is its text."""
    return note.body_html if note.body_html is not None else rich.from_text(note.body)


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


def _keep_mistakes(note, dismissed, auto=False):
    """The suggested corrections still to look at: neither dismissed nor
    (corrected by the button or by hand) gone from the text. Saved by itself
    (*auto*), a word may be half-typed: only the dismissed ones go."""
    left = [item for item in note.mistakes()
            if item['written'] not in dismissed and (auto or scan.in_text(item['written'], note.body))]
    note.mistakes_json = json.dumps(left, ensure_ascii=False) if left else None


def _version(note):
    """What a page of the editor knows the note by: when it was last changed."""
    return note.date_updated.isoformat() if note else ''


def _edit(slug=None, note_id=None):
    """Writing a note. The editor's script saves without leaving the page
    ("X-Requested-With: fetch", answered with JSON), by itself ("auto") or
    on the button; without it the form is sent as any other."""
    lang, context = _place(slug)
    note = _own(note_id, lang) if note_id is not None else None
    form = ActionForm()
    script = request.headers.get('X-Requested-With') == 'fetch'
    auto = script and request.form.get('auto') == '1'
    if request.method == 'POST':
        title, html, body, errors = _read_form()
        status = 400
        if not form.validate_on_submit():
            # Open for too long (the form's token expired): the text stays in the form,
            # and the script tries again with the new token.
            errors = [_('Сторінка була відкрита задовго: текст лишився в полі, натисніть «Зберегти» ще раз.')]
            status = 419
        elif auto and note and request.form.get('version') != _version(note):
            errors = [_('Цей конспект змінили в іншому вікні чи на іншому пристрої. Натисніть «Зберегти», '
                        'щоб лишити цей варіант, або оновіть сторінку, щоб побачити той.')]
            status = 409
        elif note is None and UserNote.query.filter_by(user_id=current_user.id).count() >= NOTES_PER_USER:
            errors.append(_('Забагато конспектів: вилучіть старі.'))
        if not errors:
            if note is None:
                note = UserNote(user_id=current_user.id, lang=lang, title=title, body=body, body_html=html)
                db.session.add(note)
            else:
                if (title, html) != (note.title, note.body_html):
                    note.title, note.body, note.body_html = title, body, html
                    note.date_updated = datetime.utcnow()
                _keep_mistakes(note, set(request.form.getlist('dismissed')), auto)
            db.session.commit()
            if script:
                return jsonify(ok=True, title=title, version=_version(note),
                               url=_url('edit_note', slug, note_id=note.id),
                               delete_url=_url('delete_note', slug, note_id=note.id))
            flash(_('Конспект збережено.'), 'success')
            return redirect(_url('edit_note', slug, note_id=note.id))
        if script:
            return jsonify(ok=False, errors=errors, token=generate_csrf() if status == 419 else None), status
        for error in errors:
            flash(error, 'warning')
        draft = {'title': title, 'html': html}
    else:
        draft = {'title': note.title if note else '', 'html': _html(note) if note else ''}
    return render_template('note_edit.html', title=draft['title'] or _('Новий конспект'), note=note,
                           draft=draft, form=form, version=_version(note), list_url=_url('my_notes', slug),
                           action=_url('edit_note', slug, note_id=note.id) if note else _url('new_note', slug),
                           delete_url=_url('delete_note', slug, note_id=note.id) if note else None,
                           mistakes=[item for item in note.mistakes()
                                     if scan.in_text(item['written'], note.body)] if note else [],
                           found_words=note_words.describe(note.words()) if note else [],
                           words_url=_url('save_words', slug, note_id=note.id) if note else None,
                           title_length=UserNote.TITLE_LENGTH, editor=_editor(lang),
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
    own_keys = list(current_user.ai_keys)
    limit = current_app.config.get('OWN_KEY_PHOTOS_PER_DAY', 200)
    check_keys = False
    if request.method == 'POST':
        valid = form.validate_on_submit()
        upload = request.files.get('photo')
        data = upload.read() if upload and valid else b''
        today = _photos_today(current_user.id) if data else 0
        if not valid:
            flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        elif not own_keys:
            pass  # the page says where to add one
        elif not data:
            flash(_('Виберіть фото.'), 'warning')
        elif today >= limit:
            flash(_('На сьогодні досить фото: не більше {count} на добу.', count=limit), 'warning')
        elif UserNote.query.filter_by(user_id=current_user.id).count() >= NOTES_PER_USER:
            flash(_('Забагато конспектів: вилучіть старі.'), 'warning')
        else:
            try:
                found = scan.read(data, own_keys)
            except scan.ScanError as error:
                db.session.commit()  # what happened to the person's own keys
                flash(str(error), 'warning')
                check_keys = error.check_keys
            else:
                title = found['title'] or _('Фото {date}', date=datetime.utcnow().strftime('%d.%m.%Y'))
                note = UserNote(user_id=current_user.id, lang=lang, title=title[:UserNote.TITLE_LENGTH],
                                body=found['text'][:UserNote.BODY_LENGTH] or '',
                                body_html=found['html'] if len(found['html']) <= rich.HTML_LENGTH else None,
                                source='photo',
                                words_json=json.dumps(found['words'], ensure_ascii=False)
                                if found['words'] else None,
                                mistakes_json=json.dumps(found['mistakes'], ensure_ascii=False)
                                if found['mistakes'] else None)
                db.session.add(note)
                note_words.suggest(found['words'])
                db.session.commit()
                for warning in found['warnings']:
                    flash(warning, 'warning')
                flash(_('Фото прочитано: перевірте текст і збережіть.'), 'success')
                return redirect(_url('edit_note', slug, note_id=note.id))
    return render_template('note_photo.html', title=_('Конспект з фото'), form=form,
                           own_keys=own_keys, check_keys=check_keys,
                           own_names=', '.join(scan.providers.PROVIDERS.get(key.provider, {}).get('name', key.provider)
                                               for key in own_keys),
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
