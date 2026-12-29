"""/admin/shelf/: the editors' private shelf of study materials.

Textbooks and recordings under copyright cannot be part of the site or of its
public repository. The editors keep their own copies here: only on the test
site (TEST_SITE), only for the editors, in a folder outside the code
(PRIVATE_FILES_DIR), so neither git nor a deploy ever touches them.

A big file arrives in pieces (shelf.html), each a request of its own, since
the site takes no request over MAX_CONTENT_LENGTH; a broken upload goes on
from where it stopped. A zip archive is unpacked on arrival. A PDF opens in
the shelf's own reader (shelf_books.py).
"""

import hashlib
import os
import re
import shutil
import time
import unicodedata
import zipfile

from flask import abort, current_app, flash, jsonify, redirect, request, send_file, url_for
from flask_admin import BaseView, expose
from flask_login import current_user
from flask_wtf.csrf import generate_csrf

from flaskblog.admin import shelf_books
from flaskblog.admin.names import name as translated
from flaskblog.i18n import get_locale, gettext as _
from flaskblog.langsites import content
from flaskblog.permissions import is_admin
from flaskblog.vocabulary.forms import ActionForm

AUDIO = shelf_books.AUDIO
IMAGES = ('.jpg', '.jpeg', '.png')
KINDS = ('.pdf',) + AUDIO + IMAGES
MAX_SIZE = 1024 ** 3          # one uploaded file
MAX_UNPACKED = 2 * 1024 ** 3  # all the files of one archive
MAX_ENTRIES = 2000
KEEP_FREE = 2 * 1024 ** 3     # left on the disk, and at least 20% of it:
KEEP_FREE_SHARE = 0.2         # langsite-watch sounds the alarm at 85% used
UNFINISHED_DAYS = 3
_PARTS = '.uploads'


class ShelfError(Exception):
    """What went wrong, in words for the editor."""


def root():
    return current_app.config['PRIVATE_FILES_DIR']


def clean_name(name):
    """One file or folder name without anything that could lead elsewhere."""
    name = unicodedata.normalize('NFC', name or '')
    name = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip(' .')
    stem, extension = os.path.splitext(name)
    return stem.encode('utf-8')[:180].decode('utf-8', 'ignore').strip() + extension[:10] if stem else ''


def _kind(name):
    return os.path.splitext(name)[1].lower()


def locate(path):
    """The full path of something on the shelf, or None: never outside it,
    never a hidden name (the unfinished uploads)."""
    parts = path.split('/')
    if any(not part or part.startswith('.') or '\\' in part or '\0' in part for part in parts):
        return None
    base = os.path.realpath(root())
    full = os.path.realpath(os.path.join(base, *parts))
    return full if full.startswith(base + os.sep) and os.path.exists(full) else None


def _natural(text):
    """Track 2 before Track 10."""
    return [int(piece) if piece.isdigit() else piece.lower() for piece in re.split(r'(\d+)', text)]


def listing():
    """[{'path', 'files': [{'name', 'path', 'size', 'audio'}]}] by folder."""
    base = root()
    folders = []
    for current, names, files in os.walk(base):
        names[:] = [name for name in names if not name.startswith('.')]
        path = os.path.relpath(current, base).replace(os.sep, '/')
        found = [{'name': name, 'path': name if path == '.' else path + '/' + name,
                  'size': os.path.getsize(os.path.join(current, name)), 'audio': _kind(name) in AUDIO}
                 for name in sorted(files, key=_natural) if not name.startswith('.')]
        if found:
            folders.append({'path': '' if path == '.' else path, 'files': found})
    return sorted(folders, key=lambda folder: _natural(folder['path']))


def books(folders):
    """The PDFs of the shelf to read: [{'path', 'title', 'folder'}], without
    the answer keys, which open beside their books; the known ones first, by level."""
    found = []
    for folder in folders:
        names = [file['name'] for file in folder['files']]
        keys = {shelf_books.key_of(name, names) for name in names}
        for file in folder['files']:
            if _kind(file['name']) == '.pdf' and file['name'] not in keys:
                book = shelf_books.recognise(file['name'])
                found.append({'path': file['path'], 'folder': folder['path'],
                              'title': translated(book['title']) if book else os.path.splitext(file['name'])[0],
                              'order': shelf_books.known().index(book) if book else len(shelf_books.known())})
    return sorted(found, key=lambda each: each['order'])


def _check_room(size):
    os.makedirs(os.path.join(root(), _PARTS), exist_ok=True)
    disk = shutil.disk_usage(root())
    if disk.free - size < max(KEEP_FREE, disk.total * KEEP_FREE_SHARE):
        raise ShelfError(_('На диску сервера замало місця для цього файлу.'))


def _forget_unfinished():
    """Uploads nobody went on with."""
    folder = os.path.join(root(), _PARTS)
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.getmtime(path) < time.time() - UNFINISHED_DAYS * 86400:
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)


def _unpack(archive, folder, work):
    """The files of a zip archive, in its own subfolders; other kinds of
    files are left out. All or nothing: they are unpacked aside first."""
    try:
        with zipfile.ZipFile(archive) as bundle:
            entries = []
            for info in bundle.infolist():
                parts = [clean_name(part) for part in info.filename.replace('\\', '/').split('/')]
                if info.is_dir() or '__MACOSX' in parts or not all(parts) or _kind(parts[-1]) not in KINDS:
                    continue
                entries.append((info, parts))
            if not entries:
                raise ShelfError(_('В архіві немає PDF, аудіо чи зображень.'))
            size = sum(info.file_size for info, _parts in entries)
            if len(entries) > MAX_ENTRIES or size > MAX_UNPACKED:
                raise ShelfError(_('Архів завеликий.'))
            _check_room(size)
            # A folder that holds everything only repeats the archive's name.
            while len({parts[0] for _info, parts in entries}) == 1 and all(len(p) > 1 for _i, p in entries):
                entries = [(info, parts[1:]) for info, parts in entries]
            for info, parts in entries:
                target = os.path.join(work, *parts)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with bundle.open(info) as source, open(target, 'wb') as out:
                    shutil.copyfileobj(source, out, 1024 * 1024)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError):
        raise ShelfError(_('Архів не відкривається: він пошкоджений або з паролем.'))
    for _info, parts in entries:
        _put(os.path.join(work, *parts), [folder] + parts)
    return len(entries)


def _put(source, parts):
    target = os.path.join(root(), *parts)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.replace(source, target)
    except OSError:
        raise ShelfError(_('Не вдалося зберегти «{name}»: папка з такою назвою вже є.', name=parts[-1]))


def receive(name, folder, total, modified, offset, chunk):
    """Add a piece to an upload. Returns {'received', 'done', 'files'}; a
    piece from the wrong place is not added, and 'received' says where to go
    on from."""
    name, kind = clean_name(name), _kind(clean_name(name))
    folder = clean_name(folder) or os.path.splitext(name)[0]
    if kind not in KINDS + ('.zip',) or not folder:
        raise ShelfError(_('Можна додавати PDF, аудіо, зображення та zip-архіви.'))
    if not 0 < total <= MAX_SIZE:
        raise ShelfError(_('Файл порожній або більший за 1 ГБ.'))
    _check_room(total if offset == 0 else 0)
    _forget_unfinished()
    key = hashlib.sha256('|'.join(map(str, (current_user.id, folder, name, total, modified))).encode()).hexdigest()
    part = os.path.join(root(), _PARTS, key[:32])
    received = os.path.getsize(part) if os.path.exists(part) else 0
    if offset == received:
        data = chunk.read()
        if received + len(data) > total:
            raise ShelfError(_('Файл змінився під час завантаження. Почніть спочатку.'))
        with open(part, 'ab') as out:
            out.write(data)
        received += len(data)
    if received < total:
        return {'received': received, 'done': False, 'files': 0}
    if kind != '.zip':
        _put(part, [folder, name])
        return {'received': received, 'done': True, 'files': 1}
    work = part + '.unpacked'
    shutil.rmtree(work, ignore_errors=True)
    try:
        return {'received': received, 'done': True, 'files': _unpack(part, folder, work)}
    finally:
        shutil.rmtree(work, ignore_errors=True)
        os.remove(part)


def _pdf(path):
    full = locate(path)
    if full is None or not os.path.isfile(full) or _kind(full) != '.pdf':
        abort(404)
    return full


def _reader(path, full, count):
    """What shelf_book.html needs to know of the book at *path*."""
    folder, name = path.rpartition('/')[::2]
    names = sorted(os.listdir(os.path.dirname(full)))
    book = shelf_books.recognise(name)
    if book and book['pages'] != count:   # another edition: its pages are elsewhere
        book = None
    key = shelf_books.key_of(name, names)
    key_path = '/'.join(filter(None, (folder, key))) if key else None
    data = {'path': path, 'count': count, 'offset': 0, 'contents': [], 'tracks': [], 'answers': [],
            'page_url': url_for('.page', path=path, number=0),
            'key_url': url_for('.page', path=key_path, number=0) if key else None,
            'key_count': shelf_books.page_count(locate(key_path)) if key else 0,
            'words': {'page': _('Сторінка {number}'), 'failed': _('Сторінка не завантажилася. Оновіть сторінку.'),
                      'lessons': _('Наші уроки з вправами:'), 'answers': _('Відповіді, {number} з {count}')}}
    if not book:
        return data
    files = [file['path'] for each in listing()
             if each['path'] == folder or not folder or each['path'].startswith(folder + '/')
             for file in each['files']]
    recordings = shelf_books.recordings(book, files)
    lessons = content.load('fr', get_locale()).get('grammar', ())
    data.update(
        offset=book['offset'],
        contents=[{'title': translated(title), 'page': page + book['offset'],
                   'lessons': [{'title': lessons[number - 1]['title'],
                                'url': url_for('langsites.lesson', slug='french', page='grammar', number=number)}
                               for number in numbers]}
                  for title, page, numbers in book['contents']],
        tracks=[{'number': number, 'page': page + book['offset'], 'url': url_for('.file', path=recordings[number])}
                for number, page in enumerate(book['tracks'], 1) if number in recordings],
        answers=[[page + book['offset'], answers] for page, answers in book['answers']] if key else [])
    return data


class ShelfView(BaseView):

    def is_accessible(self):
        return bool(current_app.config.get('TEST_SITE')) and is_admin()

    def inaccessible_callback(self, name, **kwargs):
        abort(403)

    @expose('/')
    def index(self):
        folders = listing()
        return self.render('admin/shelf.html', folders=folders, books=books(folders), form=ActionForm(),
                           accept=','.join(KINDS + ('.zip',)))

    @expose('/read/<path:path>')
    def read(self, path):
        full = _pdf(path)
        count = shelf_books.page_count(full)
        if not count:
            flash(_('Цей PDF не відкривається: можливо, файл пошкоджений або з паролем.'), 'warning')
            return redirect(url_for('.index'))
        book = shelf_books.recognise(os.path.basename(full))
        return self.render('admin/shelf_book.html', reader=_reader(path, full, count),
                           title=translated(book['title']) if book else os.path.splitext(os.path.basename(full))[0])

    @expose('/page/<int:number>/<path:path>')
    def page(self, number, path):
        size = 'cover' if request.args.get('size') == 'cover' else 'page'
        picture = shelf_books.draw(_pdf(path), number, size, root())
        if picture is None:
            abort(404)
        response = send_file(picture, mimetype='image/webp', conditional=True)
        response.headers['Cache-Control'] = 'private, max-age=86400'
        return response

    @expose('/upload', methods=['POST'])
    def upload(self):
        if not ActionForm().validate_on_submit():
            return jsonify(error=_('Сторінка застаріла. Оновіть її і виберіть файли ще раз: '
                                   'завантаження продовжиться.')), 400
        chunk = request.files.get('chunk')
        try:
            total, offset = int(request.form['total']), int(request.form['offset'])
        except (KeyError, ValueError):
            abort(400)
        if chunk is None or offset < 0:
            abort(400)
        try:
            state = receive(request.form.get('name'), request.form.get('folder'), total,
                            request.form.get('modified'), offset, chunk)
        except ShelfError as error:
            return jsonify(error=str(error)), 400
        # A fresh token: a long upload outlives the page's own.
        return jsonify(csrf_token=generate_csrf(), **state)

    @expose('/delete', methods=['POST'])
    def delete(self):
        if not ActionForm().validate_on_submit():
            flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
            return redirect(url_for('.index'))
        full = locate(request.form.get('path') or '')
        if full is None:
            abort(404)
        shutil.rmtree(full) if os.path.isdir(full) else os.remove(full)
        shelf_books.forget_pages(root())
        flash(_('Видалено.'), 'success')
        return redirect(url_for('.index'))

    @expose('/file/<path:path>')
    def file(self, path):
        full = locate(path)
        if full is None or not os.path.isfile(full) or _kind(full) not in KINDS:
            abort(404)
        response = send_file(full, conditional=True, download_name=os.path.basename(full))
        response.headers['Cache-Control'] = 'private, no-cache'
        return response
