"""/admin/shelf/: the editors' private shelf of study materials.

Textbooks and recordings under copyright cannot be part of the site or of its
public repository. The editors keep their own copies here: only on the test
site (TEST_SITE), only for the editors, in a folder outside the code
(PRIVATE_FILES_DIR), so neither git nor a deploy ever touches them.

A big file arrives in pieces (shelf.html), each a request of its own, since
the site takes no request over MAX_CONTENT_LENGTH; a broken upload goes on
from where it stopped. A zip archive is unpacked on arrival.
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

from flaskblog.permissions import is_admin
from flaskblog.vocabulary.forms import ActionForm

AUDIO = ('.mp3', '.wav', '.m4a', '.ogg')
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


def _check_room(size):
    os.makedirs(os.path.join(root(), _PARTS), exist_ok=True)
    disk = shutil.disk_usage(root())
    if disk.free - size < max(KEEP_FREE, disk.total * KEEP_FREE_SHARE):
        raise ShelfError('На диску сервера замало місця для цього файлу.')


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
                raise ShelfError('В архіві немає PDF, аудіо чи зображень.')
            size = sum(info.file_size for info, _parts in entries)
            if len(entries) > MAX_ENTRIES or size > MAX_UNPACKED:
                raise ShelfError('Архів завеликий.')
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
        raise ShelfError('Архів не відкривається: він пошкоджений або з паролем.')
    for _info, parts in entries:
        _put(os.path.join(work, *parts), [folder] + parts)
    return len(entries)


def _put(source, parts):
    target = os.path.join(root(), *parts)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.replace(source, target)
    except OSError:
        raise ShelfError('Не вдалося зберегти «{}»: папка з такою назвою вже є.'.format(parts[-1]))


def receive(name, folder, total, modified, offset, chunk):
    """Add a piece to an upload. Returns {'received', 'done', 'files'}; a
    piece from the wrong place is not added, and 'received' says where to go
    on from."""
    name, kind = clean_name(name), _kind(clean_name(name))
    folder = clean_name(folder) or os.path.splitext(name)[0]
    if kind not in KINDS + ('.zip',) or not folder:
        raise ShelfError('Можна додавати PDF, аудіо, зображення та zip-архіви.')
    if not 0 < total <= MAX_SIZE:
        raise ShelfError('Файл порожній або більший за 1 ГБ.')
    _check_room(total if offset == 0 else 0)
    _forget_unfinished()
    key = hashlib.sha256('|'.join(map(str, (current_user.id, folder, name, total, modified))).encode()).hexdigest()
    part = os.path.join(root(), _PARTS, key[:32])
    received = os.path.getsize(part) if os.path.exists(part) else 0
    if offset == received:
        data = chunk.read()
        if received + len(data) > total:
            raise ShelfError('Файл змінився під час завантаження. Почніть спочатку.')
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


class ShelfView(BaseView):

    def is_accessible(self):
        return bool(current_app.config.get('TEST_SITE')) and is_admin()

    def inaccessible_callback(self, name, **kwargs):
        abort(403)

    @expose('/')
    def index(self):
        return self.render('admin/shelf.html', folders=listing(), form=ActionForm(),
                           accept=','.join(KINDS + ('.zip',)))

    @expose('/upload', methods=['POST'])
    def upload(self):
        if not ActionForm().validate_on_submit():
            return jsonify(error='Сторінка застаріла. Оновіть її і виберіть файли ще раз: '
                                 'завантаження продовжиться.'), 400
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
            flash('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.', 'warning')
            return redirect(url_for('.index'))
        full = locate(request.form.get('path') or '')
        if full is None:
            abort(404)
        shutil.rmtree(full) if os.path.isdir(full) else os.remove(full)
        flash('Видалено.', 'success')
        return redirect(url_for('.index'))

    @expose('/file/<path:path>')
    def file(self, path):
        full = locate(path)
        if full is None or not os.path.isfile(full) or _kind(full) not in KINDS:
            abort(404)
        response = send_file(full, conditional=True, download_name=os.path.basename(full))
        response.headers['Cache-Control'] = 'private, no-cache'
        return response
