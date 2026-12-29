"""Audiobooks: the reading works read aloud, to listen to like a podcast.

The MP3s (one per chapter or scene, made with Piper by
scripts/make_audiobooks.py) are assets of the GitHub release
``audiobooks``; GitHub serves them, with seeking, so the site stores and
streams nothing. ``flaskblog/audiobooks.json`` lists them::

    {"base": "https://github.com/<owner>/<repo>/releases/download/audiobooks/",
     "voices": {"ca": "Piper voice ...", ...},
     "works": {"ca": {"martin-eden": [{"file": "ca-martin-eden-01.mp3",
                                       "seconds": 1690, "bytes": 8450000}, ...]}}}

Real audio files (not the browser's speech synthesis) keep playing with
the screen locked, and the page gives the phone's lock screen and the car
its controls (static/audiobook.js, Media Session API).

While listening the page shows the text and lights up the word being read:
``/…/listen/<n>.json`` gives the part's text (flaskblog/audiobook_text.py)
and when each sentence is read (``flaskblog/audiobook_timings/``, written
with the MP3s); the words of a sentence share its time by their length.

``/audio/<file>`` passes a part on from where it is published, a piece
(1 MB) per request, for browsers that cannot reach that host themselves
(an old Android tablet); the player falls back to it when the sound does
not load.
"""

import functools
import io
import json
import os
import re
import urllib.request

from flask import Blueprint, Response, abort, jsonify, redirect, request, session

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, 'audiobooks.json')
TIMINGS = os.path.join(HERE, 'audiobook_timings')
PIECE = 1024 * 1024  # bytes of audio passed on per request
# Listens (a part heard for a minute) a language needs before its most
# listened voice becomes the default; until then the default is Azure where
# a work has it (a better voice than Piper), else the work's own.
MIN_LISTENS = 20
PREFERRED_UNTIL_THEN = 'azure'
# For now (the owner's choice) Azure comes first in the voice picker and is
# what everyone hears first wherever a work has it, whatever is listened to
# most; listens are still counted. None lets the listens decide again.
ALWAYS_FIRST = 'azure'

audio_files = Blueprint('audiobooks', __name__)


@functools.lru_cache(maxsize=1)
def manifest():
    try:
        with io.open(MANIFEST, encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def clips_base():
    """Where static/speak.js finds the recorded words (scripts/voice_clips.py):
    next to the audiobooks in Cloudflare R2; GitHub has only the audiobooks."""
    base = manifest().get('base', '')
    if not base.endswith('/audio/') or 'github' in base:
        return ''
    return base[:-len('audio/')] + 'clips/'


def parts(lang, slug):
    """[{url, seconds, bytes, number}] of a work in a language, or []."""
    data = manifest()
    found = data.get('works', {}).get(lang, {}).get(slug, [])
    return [dict(part, number=number, url=data.get('base', '') + part['file'])
            for number, part in enumerate(found, 1)]


def editions(lang, slug):
    """The voices of a work: [{id, label, credit, parts: {number: part}}],
    its own audio ("default": Piper or LibriVox), then the other voices
    (scripts/azure_audiobooks.py) that have read all of it: a book is heard
    in one voice from beginning to end. ALWAYS_FIRST leads."""
    from flaskblog.i18n import gettext as _

    data = manifest()
    base = data.get('base', '')
    found = []
    own = parts(lang, slug)
    if own:
        human = bool(data.get('credits', {}).get(lang, {}).get(slug))
        found.append({'id': 'default', 'label': _('Жива людина (LibriVox)') if human else _('Синтезатор (Piper)'),
                      'credit': voice(lang, slug), 'parts': {part['number']: part for part in own}})
    for voice_id, edition in sorted(data.get('editions', {}).get(lang, {}).get(slug, {}).items()):
        numbered = {}
        for part in edition.get('parts', []):
            numbered[part['number']] = dict(part, url=base + part['file'])
        if numbered and all(part['number'] in numbered for part in own):
            found.append({'id': voice_id, 'label': edition.get('label', voice_id),
                          'credit': edition.get('credit', ''), 'parts': numbered})
    found.sort(key=lambda edition: edition['id'] != ALWAYS_FIRST)  # stable: the rest keep their order
    return found


def favourite_voice(lang):
    """The voice listened to most in a language, once there are enough
    listens to tell (MIN_LISTENS), else None."""
    from sqlalchemy import func

    from flaskblog import db
    from flaskblog.models import VoiceListen

    rows = (db.session.query(VoiceListen.voice, func.sum(VoiceListen.count))
            .filter(VoiceListen.lang == lang).group_by(VoiceListen.voice).all())
    if sum(total or 0 for _voice, total in rows) < MIN_LISTENS:
        return None
    return max(rows, key=lambda row: row[1] or 0)[0]


def preferred_voice(lang, slug):
    """The voice a new listener hears first: the language's favourite when
    the work has it, else Azure where there is one, else the work's own."""
    ids = [edition['id'] for edition in editions(lang, slug)]
    if ALWAYS_FIRST in ids:
        return ALWAYS_FIRST
    for wanted in (favourite_voice(lang), PREFERRED_UNTIL_THEN):
        if wanted and wanted in ids:
            return wanted
    return 'default'


@audio_files.route('/audio/listened', methods=['POST'])
def listened():
    """A part was heard for a minute in a voice: count it (once a session
    for each work, voice and part)."""
    from flaskblog import db
    from flaskblog.models import VoiceListen

    data = request.get_json(force=True, silent=True) or {}
    lang, slug, voice_id = str(data.get('lang', '')), str(data.get('slug', '')), str(data.get('voice', ''))
    part = data.get('part')
    if voice_id not in [edition['id'] for edition in editions(lang, slug)] or not isinstance(part, int):
        return jsonify(ok=False), 400
    key = '{}:{}:{}:{}'.format(lang, slug, voice_id, part)
    heard = session.get('voices_heard', [])
    if key in heard:
        return jsonify(ok=True)
    session['voices_heard'] = (heard + [key])[-200:]
    row = VoiceListen.query.filter_by(lang=lang, slug=slug, voice=voice_id).first()
    if row is None:
        row = VoiceListen(lang=lang, slug=slug, voice=voice_id, count=0)
        db.session.add(row)
    row.count = (row.count or 0) + 1
    db.session.commit()
    return jsonify(ok=True)


@functools.lru_cache(maxsize=16)
def timing(file_name):
    """The sentences' timings of a part ([[piece, start, end, from, to]]), or []."""
    name = os.path.basename(file_name)
    if name.endswith('.mp3'):
        name = name[:-len('.mp3')]
    try:
        with io.open(os.path.join(TIMINGS, name + '.json'), encoding='utf-8') as handle:
            return json.load(handle).get('sentences', [])
    except (OSError, ValueError):
        return []


def text(lang, slug, number, voice_id=None):
    """{pieces, sentences} of a part for the listening page, or None; the
    timings are those of *voice_id* when it has this part."""
    from flaskblog import audiobook_text

    found = parts(lang, slug)
    if not 1 <= number <= len(found):
        return None
    pieces = audiobook_text.pieces(lang, slug, number)
    if pieces is None:
        return None
    file_name = found[number - 1]['file']
    if voice_id and voice_id != 'default':
        for edition in editions(lang, slug):
            if edition['id'] == voice_id and number in edition['parts']:
                file_name = edition['parts'][number]['file']
    return {'pieces': pieces, 'sentences': timing(file_name)}


def _published(name):
    """The manifest's entry of a file, or None."""
    data = manifest()
    for works in data.get('works', {}).values():
        for found in works.values():
            for part in found:
                if part.get('file') == name:
                    return part
    for works in data.get('editions', {}).values():
        for voices in works.values():
            for edition in voices.values():
                for part in edition.get('parts', []):
                    if part.get('file') == name:
                        return part
    return None


@audio_files.route('/audio/<name>')
def audio(name):
    """A piece of a published part, for browsers that cannot reach its host."""
    part = _published(name)
    if part is None:
        abort(404)
    url = manifest().get('base', '') + name
    size = int(part.get('bytes') or 0)
    asked = re.match(r'bytes=(\d*)-(\d*)$', request.headers.get('Range', '').strip())
    if not asked or not size:
        return redirect(url)
    if asked.group(1):
        start = int(asked.group(1))
        end = int(asked.group(2)) if asked.group(2) else size - 1
    elif asked.group(2):
        start, end = max(0, size - int(asked.group(2))), size - 1
    else:
        return redirect(url)
    if start >= size:
        return Response(status=416, headers={'Content-Range': 'bytes */{}'.format(size)})
    end = min(end, size - 1, start + PIECE - 1)
    upstream = urllib.request.Request(url, headers={'Range': 'bytes={}-{}'.format(start, end),
                                                    'User-Agent': 'audiobook-relay'})
    try:
        with urllib.request.urlopen(upstream, timeout=20) as reply:
            body = reply.read()
            if reply.status == 200:  # the host sent all of it
                body = body[start:end + 1]
    except (OSError, ValueError):
        abort(502)
    end = start + len(body) - 1
    return Response(body, status=206, mimetype='audio/mpeg', headers={
        'Content-Range': 'bytes {}-{}/{}'.format(start, end, size),
        'Accept-Ranges': 'bytes',
        'Cache-Control': 'public, max-age=86400'})


def available(lang, slug):
    return bool(parts(lang, slug))


def voice(lang, slug=None):
    """Who reads: the work's own credit (a LibriVox reader), else the voice of the language."""
    data = manifest()
    credit = data.get('credits', {}).get(lang, {}).get(slug) if slug else None
    return credit or data.get('voices', {}).get(lang, '')


def duration(lang, slug):
    return sum(part.get('seconds', 0) for part in parts(lang, slug))


def clock(seconds):
    """1:02:03 or 12:34."""
    seconds = int(seconds or 0)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return '{}:{:02d}:{:02d}'.format(hours, minutes, seconds) if hours else '{}:{:02d}'.format(minutes, seconds)


def page(lang, slug, title, author, labels, read_urls, text_urls=()):
    """What templates/audiobook.html needs: (book, config for the player).
    *labels*, *read_urls* and *text_urls* go part by part ("Capítol 1", its
    reading page, its text while listening)."""
    from flask import url_for

    from flaskblog.i18n import gettext as _

    found = parts(lang, slug)
    items = []
    for index, part in enumerate(found):
        items.append({'title': labels[index] if index < len(labels) else str(index + 1),
                      'url': part['url'], 'seconds': part.get('seconds', 0),
                      'clock': clock(part.get('seconds', 0)),
                      'read_url': read_urls[index] if index < len(read_urls) else None,
                      'text_url': text_urls[index] if index < len(text_urls) else None,
                      'proxy': url_for('audiobooks.audio', name=part['file'])})
    book = {'lang': lang, 'title': title, 'author': author, 'parts': items,
            'duration': clock(sum(item['seconds'] for item in items)), 'voice': voice(lang, slug),
            'human': bool(manifest().get('credits', {}).get(lang, {}).get(slug))}
    # The voices: for each, the part at each place of the list.
    voices = []
    for edition in editions(lang, slug):
        voices.append({'id': edition['id'], 'label': edition['label'], 'credit': edition['credit'], 'parts': [
            {'url': edition['parts'][index + 1]['url'], 'seconds': edition['parts'][index + 1].get('seconds', 0),
             'proxy': url_for('audiobooks.audio', name=edition['parts'][index + 1]['file'])}
            for index in range(len(items))]})
    book['voices'] = voices
    config = {'title': title, 'author': author, 'store': 'audiobook:{}:{}'.format(lang, slug),
              'voices': voices, 'preferred': preferred_voice(lang, slug) if len(voices) > 1 else 'default',
              'listened': {'url': url_for('audiobooks.listened'), 'lang': lang, 'slug': slug},
              'artwork': url_for('static', filename='og-image.png', _external=True),
              'parts': [{'title': item['title'], 'url': item['url'], 'seconds': item['seconds'],
                         'text': item['text_url'], 'proxy': item['proxy']} for item in items],
              'strings': {'play': _('Слухати'), 'pause': _('Пауза'),
                          'resume': _('Ви зупинилися на «{part}», {time}. Натисніть ▶, щоб продовжити.'),
                          'error': _('Не вдалося завантажити звук. Перевірте інтернет і натисніть ▶ ще раз.'),
                          'loading': _('Завантаження тексту…'),
                          'no_text': _('Текст цієї частини не вдалося завантажити.')}}
    return book, config
