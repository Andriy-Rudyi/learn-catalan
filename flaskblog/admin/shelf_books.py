"""The books of the private shelf as something to read, not files to download.

A PDF's pages are drawn on the server and shown one by one (shelf_book.html):
that opens at once and on a phone too, where a scanned book of hundreds of
megabytes would not. shelf_books.json knows some books: their topics in our
own words with the page and our own lessons for each, the page of each
recording and where the answer key has the answers. It holds page numbers
only, nothing of the books themselves. Any other PDF is read without them.
"""

import hashlib
import json
import os
import re
import shutil
import threading
import unicodedata
from functools import lru_cache

AUDIO = ('.mp3', '.wav', '.m4a', '.ogg')
PAGES = '.pages'      # the drawn pages, hidden like the unfinished uploads
WIDTHS = {'page': 1500, 'cover': 320}
_KEY = re.compile(r'corrig|answer key|solution|solucion|відповід')
_DATA = os.path.join(os.path.dirname(__file__), 'shelf_books.json')
_drawing = threading.Lock()   # PDFium draws one page at a time


def _plain(text):
    text = unicodedata.normalize('NFD', text.lower())
    return ''.join(char for char in text if not unicodedata.combining(char))


@lru_cache(maxsize=1)
def known():
    with open(_DATA, encoding='utf-8') as handle:
        return json.load(handle)


def recognise(path):
    """What shelf_books.json knows of the book at *path*, by its name, or None."""
    name = _plain(path)
    return next((book for book in known() if all(word in name for word in book['words'])), None)


def _stem(name):
    return os.path.splitext(name)[0]


def is_key(name):
    return bool(_KEY.search(_plain(name)))


def key_of(name, names):
    """The answer key among the *names* of a folder: "Book Corrigés.pdf" for "Book.pdf"."""
    if is_key(name):
        return None
    return next((other for other in names if other != name and other.lower().endswith('.pdf')
                 and is_key(other) and other.startswith(_stem(name))), None)


def recordings(book, paths):
    """{number of the track: path} of the *paths* that belong to *book*."""
    found = {}
    for path in paths:
        digits = re.findall(r'\d+', _stem(path.rsplit('/', 1)[-1]))
        if digits and path.lower().endswith(AUDIO) and recognise(path) in (None, book):
            found.setdefault(int(digits[-1]), path)
    return found


def _version(full):
    state = os.stat(full)
    return hashlib.sha256('|'.join((full, str(state.st_size), str(state.st_mtime_ns))).encode()).hexdigest()[:24]


def page_count(full):
    """The number of pages, or 0 when the file cannot be opened as a PDF."""
    import pypdfium2
    try:
        with _drawing:
            document = pypdfium2.PdfDocument(full)
            try:
                return len(document)
            finally:
                document.close()
    except pypdfium2.PdfiumError:
        return 0


def draw(full, number, size, base):
    """The path of page *number* (from 1) as a picture, drawn once and kept
    in the shelf at *base*; None when there is no such page."""
    target = os.path.join(base, PAGES, _version(full), '{}-{}.webp'.format(size, number))
    if os.path.exists(target):
        return target
    import pypdfium2
    try:
        with _drawing:
            document = pypdfium2.PdfDocument(full)
            try:
                if not 1 <= number <= len(document):
                    return None
                page = document[number - 1]
                scale = min(WIDTHS[size] / page.get_width(), 8)
                picture = page.render(scale=scale).to_pil().convert('RGB')
            finally:
                document.close()
    except pypdfium2.PdfiumError:
        return None
    os.makedirs(os.path.dirname(target), exist_ok=True)
    unfinished = '{}.{}.{}'.format(target, os.getpid(), threading.get_ident())
    picture.save(unfinished, 'WEBP', quality=72, method=2)
    os.replace(unfinished, target)
    return target


def forget_pages(base):
    """Drop the pictures of the books that are no longer on the shelf."""
    folder = os.path.join(base, PAGES)
    if not os.path.isdir(folder):
        return
    kept = {_version(os.path.join(current, name)) for current, _names, files in os.walk(base)
            for name in files if name.lower().endswith('.pdf')}
    for name in set(os.listdir(folder)) - kept:
        shutil.rmtree(os.path.join(folder, name), ignore_errors=True)
