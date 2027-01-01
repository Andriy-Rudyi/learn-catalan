"""Notes to a book, written beside its text (the notes mode of the reading).

Every work of /reading and of the language sections has them. The page of a
chapter or a scene has a switch over the text: in "My notes" the words
clicked or selected are not translated but become the quotation of a note
(static/book-notes.js). ``/reading/<work>/notes`` and
``/<section>/reading/<work>/notes`` show all the reader's notes to the book.
They are private, like "My notes" (notes/routes.py).

The same switch turns on the numbered analysis of a work that has one, which
everybody sees (reader/analysis.py).
"""

from collections import namedtuple
from datetime import datetime

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import BookNote
from flaskblog.vocabulary.forms import ActionForm

book_notes = Blueprint('book_notes', __name__)

# The addresses of a work; its notes, and its progress (reader/progress.py), follow.
CATALAN_WORK = '/reading/<work_slug>'
SECTION_WORK = '/<any({}):slug>/reading/<work_slug>'.format(','.join(site.slug for site in sites.SECTIONS))
_CATALAN = CATALAN_WORK + '/notes'
_SECTION = SECTION_WORK + '/notes'
NOTES_PER_BOOK = 1000
QUOTE_WORDS = 300  # the longest passage a note may quote

# section: its slug, None for the Catalan works; parts: [Part], text(number): its lines.
Book = namedtuple('Book', 'section lang slug title author url parts text')
Part = namedtuple('Part', 'number label lang url words')


def lines(blocks):
    """The lines of a scene in the order the page shows them."""
    found = []
    for block in blocks:
        found.extend([block['stage']] if block.get('stage') else block['lines'])
    return found


def section_book(site, work):
    """A work of a language section (langsites/reading.py)."""
    from flaskblog.langsites import reading

    def label(part):
        if work['kind'] == 'novel':
            return part['title'] or '{} {}'.format(_('Розділ'), part['chapter'])
        return '{} {}, {} {}'.format(_('Дія'), part['act'], _('сцена'), part['scene'])

    def text(number):
        found = reading.part(work, number)
        return found and (found['paragraphs'] if work['kind'] == 'novel' else lines(found['blocks']))
    values = {'slug': site.slug, 'work_slug': work['slug']}
    return Book(site.slug, site.code, work['slug'], work.get('short_title') or work['title'], work.get('author'),
                url_for('langsites.work_page', **values),
                [Part(part['number'], label(part), site.code if part['title'] else None,
                      url_for('langsites.read', number=part['number'], **values), part['words'])
                 for part in work['parts']], text)


def catalan_book(work):
    """A work of /reading (reader/works.py); its parts are counted from 1."""
    from flaskblog.reader import works
    slug = work['slug']
    if work['chapters']:
        parts = [Part(number, works.chapter_label(item), 'ca',
                      url_for('reader.chapter', slug=slug, number=item.number), item.words)
                 for number, item in enumerate(work['chapters'], 1)]
    else:
        parts = [Part(number, works.scene_label(item), 'ca',
                      url_for('reader.scene', slug=slug, act=item.act, scene=item.scene), item.words)
                 for number, item in enumerate(work['scenes'], 1)]

    def text(number):
        if not 1 <= number <= len(work['parts']):
            return None
        part = work['parts'][number - 1]
        return part.paragraphs if work['chapters'] else lines(part.blocks)
    return Book(None, 'ca', slug, work['short_title'], work['author'], url_for('reader.work', slug=slug), parts, text)


def find(slug, work_slug):
    """The book of an address, or 404."""
    if slug is None:
        from flaskblog.reader import works
        from flaskblog.reader.routes import _reading_on
        _reading_on()
        work = works.shown(work_slug)
        if not work or not work['parts']:
            abort(404)
        return catalan_book(work)
    from flaskblog.langsites import reading
    from flaskblog.langsites.routes import _section
    site = _section(slug)
    work = reading.shown_work(site.code, work_slug)
    if work is None:
        abort(404)
    return section_book(site, work)


def url(endpoint, book, **values):
    """The address of something of a book: its notes, its progress."""
    return url_for(endpoint, slug=book.section, work_slug=book.slug, **values)


def _url(endpoint, book, **values):
    return url('book_notes.' + endpoint, book, **values)


def notes_url(book):
    return _url('page', book)


def words_of(book, number):
    """The words of a part as static/reader.js counts them."""
    return [word for line in book.text(number) or () for word in line.split()]


def _of(book):
    return BookNote.query.filter_by(user_id=current_user.id, lang=book.lang, work=book.slug)


def _own(book, note_id):
    note = db.session.get(BookNote, note_id)
    if note is None or (note.lang, note.work) != (book.lang, book.slug):
        abort(404)
    if note.user_id != current_user.id:
        abort(403)
    return note


def _in_order(notes):
    """By their place in the book; a note to the whole chapter comes first."""
    return sorted(notes, key=lambda note: (note.part, -1 if note.first_word is None else note.first_word, note.id))


def _json(book, note, words):
    """A note for the chapter's page. If the text was corrected since and the
    passage is no longer there, the note keeps its quotation without a place."""
    first, last = note.first_word, note.last_word
    if first is not None and ' '.join(words[first:last + 1]) != note.quote:
        first = last = None
    return {'id': note.id, 'first': first, 'last': last, 'quote': note.quote, 'text': note.text,
            'url': _url('change', book, note_id=note.id), 'deleteUrl': _url('delete', book, note_id=note.id)}


def modes(book, number, analysis=()):
    """What the switch over the text (partials/reading_modes.html) and
    static/book-notes.js need: the analysis of the part, and the reader's
    own notes to it ("notes": None when nobody is logged in)."""
    notes = None
    if current_user.is_authenticated:
        words = words_of(book, number)
        notes = {'items': [_json(book, note, words) for note in _in_order(_of(book).filter_by(part=number))],
                 'url': _url('add', book), 'allUrl': notes_url(book), 'part': number, 'token': generate_csrf(),
                 'maxLength': BookNote.TEXT_LENGTH, 'maxWords': QUOTE_WORDS}
    return {
        'analysis': list(analysis), 'notes': notes, 'lang': book.lang,
        'store': 'langwave:reading:{}:{}'.format(book.lang, book.slug),
        'strings': {
            'analysisHint': _('Цифри в тексті — це пояснення до нього. Натисніть цифру, щоб прочитати, або слово, '
                              'щоб побачити переклад.'),
            'explanation': _('Пояснення {number}'),
            'english': _('Англійською'), 'essay': _('Для есе (може розкрити сюжет)'),
            'previous': _('Попереднє'), 'next': _('Наступне'),
            'hint': _('Натисніть слово, щоб зробити нотатку до його речення, або виділіть потрібні слова.'),
            'whole': _('Нотатка до всього розділу'),
            'list': _('Нотатки до розділу'),
            'all': _('Усі нотатки до книги'),
            'placeholder': _('Ваша нотатка'),
            'save': _('Зберегти'), 'saving': _('Зберігаю…'), 'saved': _('Нотатку збережено.'),
            'cancel': _('Скасувати'), 'remove': _('Вилучити'), 'confirm': _('Вилучити цю нотатку?'),
            'failed': _('Не вдалося зберегти: перевірте зв’язок і чи ви досі в акаунті. Текст лишився тут.'),
            'notRemoved': _('Не вдалося вилучити. Спробуйте ще раз.'),
            'unsaved': _('Спершу збережіть або скасуйте цю нотатку.'),
            'tooLong': _('Задовга цитата: виділіть менше.'),
        }}


def _script():
    return request.headers.get('X-Requested-With') == 'fetch'


def token_ok():
    return ActionForm().validate_on_submit()


def expired():
    """The page was open for too long: the script tries again with a new token."""
    return jsonify(ok=False, token=generate_csrf()), 419


def _error(text):
    return jsonify(ok=False, error=text), 400


def _read_text():
    """(the note's text, what is wrong with it)."""
    text = (request.form.get('text') or '').replace('\r\n', '\n').strip()
    if not text:
        return text, _('Напишіть текст нотатки.')
    if len(text) > BookNote.TEXT_LENGTH:
        return text, _('Текст задовгий.')
    return text, None


@book_notes.route(_CATALAN, defaults={'slug': None})
@book_notes.route(_SECTION)
@login_required
def page(slug, work_slug):
    """All the reader's notes to the book."""
    book = find(slug, work_slug)
    context = {}
    if slug is not None:
        from flaskblog.langsites.routes import _common
        context = dict(_common(sites.BY_SLUG[slug]), page_key='reading')
    chapters = {}
    for note in _in_order(_of(book)):
        chapters.setdefault(note.part, []).append(note)
    return render_template('book_notes.html', title=_('Мої нотатки до книги'), book=book,
                           chapters=[(part, chapters[part.number]) for part in book.parts if part.number in chapters],
                           delete_url=lambda note: _url('delete', book, note_id=note.id),
                           token=generate_csrf(), **context)


@book_notes.route(_CATALAN, methods=['POST'], defaults={'slug': None})
@book_notes.route(_SECTION, methods=['POST'])
@login_required
def add(slug, work_slug):
    book = find(slug, work_slug)
    if not token_ok():
        return expired()
    number = request.form.get('part', type=int) or 0
    words = words_of(book, number)
    if not words:
        abort(404)
    text, error = _read_text()
    if error:
        return _error(error)
    first, last = request.form.get('first', type=int), request.form.get('last', type=int)
    if first is None or last is None:
        first = last = None
    elif not 0 <= first <= last < len(words):
        abort(400)
    elif last - first >= QUOTE_WORDS:
        return _error(_('Задовга цитата: виділіть менше.'))
    if _of(book).count() >= NOTES_PER_BOOK:
        return _error(_('Забагато нотаток до цієї книги: вилучіть старі.'))
    note = BookNote(user_id=current_user.id, lang=book.lang, work=book.slug, part=number, first_word=first,
                    last_word=last, quote=None if first is None else ' '.join(words[first:last + 1]), text=text)
    db.session.add(note)
    db.session.commit()
    return jsonify(ok=True, note=_json(book, note, words))


@book_notes.route(_CATALAN + '/<int:note_id>', methods=['POST'], defaults={'slug': None})
@book_notes.route(_SECTION + '/<int:note_id>', methods=['POST'])
@login_required
def change(slug, work_slug, note_id):
    book = find(slug, work_slug)
    note = _own(book, note_id)
    if not token_ok():
        return expired()
    text, error = _read_text()
    if error:
        return _error(error)
    if text != note.text:
        note.text = text
        note.date_updated = datetime.utcnow()
        db.session.commit()
    return jsonify(ok=True, note=_json(book, note, words_of(book, note.part)))


@book_notes.route(_CATALAN + '/<int:note_id>/delete', methods=['POST'], defaults={'slug': None})
@book_notes.route(_SECTION + '/<int:note_id>/delete', methods=['POST'])
@login_required
def delete(slug, work_slug, note_id):
    """From the chapter's page (a script) or the page of all notes (a form)."""
    book = find(slug, work_slug)
    note = _own(book, note_id)
    back = redirect(notes_url(book))
    if not token_ok():
        if _script():
            return expired()
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        return back
    db.session.delete(note)
    db.session.commit()
    if _script():
        return jsonify(ok=True)
    flash(_('Нотатку вилучено.'), 'success')
    return back
