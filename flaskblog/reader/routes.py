"""/text: paste a Catalan text, click any word (flaskblog/reader/morphology.py)."""

import threading
import time

from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for
from flask_login import current_user

from flaskblog import db, features
from flaskblog.conjugation.labels import mood_label, person_labels, tense_label
from flaskblog.i18n import get_locale, gettext as _
from flaskblog.models import UserWord, Word
from flaskblog.reader import morphology, works
from flaskblog.vocabulary import apertium, transcription
from flaskblog.vocabulary.constants import part_of_speech_label
from flaskblog.vocabulary.forms import ActionForm

reader = Blueprint('reader', __name__)

MAX_TEXT = 20000      # characters the page accepts
TERMS_SECONDS = 300   # how long the list of dictionary words is reused


@reader.app_template_global('work_published')
def work_published(work):
    """For the editor's view of the libraries: not yet shown to visitors."""
    return works.published(work)


# The word panel's answers serve the /text page, the reading section and the translator.
_PANEL_ENDPOINTS = ('reader.word',)


@reader.before_request
def switched_on():
    """/text with READER, the reading section with READING (on its own: the
    main site has reading without the /text page), the word panel with any
    page that shows it."""
    if request.endpoint == 'reader.index':
        on = features.enabled('reader')
    elif request.endpoint in _PANEL_ENDPOINTS:
        on = (features.enabled('reader') or features.enabled('reading')
              or features.enabled('translator'))
    else:
        on = features.enabled('reading')
    if not on:
        abort(404)


_warming = threading.Event()


@reader.before_app_request
def warm_up():
    """The first click on a word used to wait for the reader's indexes (the
    forms of every verb, the thesaurus, the list of dictionary words): a few
    seconds, much longer on a small server. They are built in the background
    as soon as the process serves its first page, whichever page it is."""
    if (_warming.is_set() or current_app.testing
            or not (features.enabled('reader') or features.enabled('reading'))):
        return
    _warming.set()
    app = current_app._get_current_object()

    def work():
        try:
            morphology.thesaurus()
            morphology.verbs().analyse('anava')
            apertium.has('casa')
            with app.app_context():
                _dictionary_terms()
                db.session.remove()
        except Exception:  # the click builds whatever is missing
            app.logger.exception('reader warm-up failed')

    threading.Thread(target=work, name='reader-warm-up', daemon=True).start()


def _dictionary_terms():
    """Lower-case dictionary words, so a word only our dictionary knows is
    still recognised."""
    cache = current_app.extensions.setdefault('reader_terms', {})
    now = time.monotonic()
    if cache.get('until', 0) < now:
        cache['terms'] = {term.lower() for (term,) in db.session.query(Word.term)}
        cache['until'] = now + TERMS_SECONDS
    return cache['terms']


# How a word is built from the one shown (morphology.derived_readings).
DERIVATIONS = {
    'quality': 'іменник від прикметника',
    'adverb': 'прислівник від прикметника',
    'superlative': 'найвищий ступінь',
    'diminutive': 'зменшувальна форма',
    'augmentative': 'збільшувальна форма',
    'action': 'іменник від дієслова',
    'agent': 'виконавець дії, від дієслова',
    'able': 'прикметник від дієслова',
    'ism': 'похідне слово',
}


def _form_label(reading):
    """"Minulий простий, 3 ос. мн." or "множина, жіночий рід"."""
    if reading['kind'] == 'derived':
        kind = reading['derivation']
        if kind.startswith('prefix:'):
            label = _('з префіксом {prefix}-', prefix=kind[7:])
        else:
            label = _(DERIVATIONS[kind])
        parts = [_('похідне') + ': ' + label]
        if reading['plural']:
            parts.append(_('множина'))
        return ', '.join(parts)
    if reading['kind'] == 'verb':
        mood, tense, person = reading['slot']
        parts = [mood_label(mood)]
        if tense not in ('gerundi', 'particip', 'infinitiu-present'):
            parts.append(tense_label(tense))
        persons = person_labels(mood, person + 1)
        if persons and persons[person]:
            parts.append(persons[person])
        return ', '.join(parts)
    parts = []
    if reading['plural']:
        parts.append(_('множина'))
    if reading['feminine']:
        parts.append(_('жіночий рід'))
    return ', '.join(parts)


@reader.route('/text')
def index():
    return render_template(
        'reader.html',
        title=_('Робота з текстом'),
        max_text=MAX_TEXT,
        panel_strings=panel_strings(),
        action_form=ActionForm(),
    )


def panel_strings():
    """The word panel's texts, shared by /text and the reading pages."""
    return {
        'loading': _('Шукаю…'),
        'error': _('Не вдалося розібрати слово. Спробуйте ще раз.'),
        'nothing': _('Цього слова немає ні в словнику, ні в тезаурусі.'),
        'synonyms': _('Синоніми в тій самій формі'),
        'noSynonyms': _('Синонімів не знайдено.'),
        'replace': _('Замінити на «{text}»'),
        'dictionary': _('У словнику'),
        'conjugation': _('Дієвідміна'),
        'save': _('Додати до мого словника'),
        'saved': _('У вашому словнику'),
        'listen': _('Прослухати'),
        'approximate': _('Приблизна вимова: правила не знають, відкрите чи закрите e/o, і чи вимовляється кінцеве -r.'),
        'verb': _('дієслово'),
        'restore': _('Повернутися сюди'),
        'original': _('Початковий текст'),
        'copied': _('Скопійовано'),
        'tooLong': _('Текст задовгий: до {count} знаків.', count=MAX_TEXT),
    }


# -- reading: whole works, every word clickable ------------------------------------------

def _reading_on():
    if not features.enabled('reading'):
        abort(404)


@reader.route('/reading')
def library():
    _reading_on()
    return render_template('reading_index.html', title=_('Читання'), works=works.shown_works())


@reader.route('/reading/<slug>')
def work(slug):
    _reading_on()
    found = works.shown(slug)
    if not found or not found['parts']:
        abort(404)
    from flaskblog import audiobooks
    return render_template('reading_work.html', title=found['short_title'], work=found,
                           act_title=works.act_title, scene_label=works.scene_label,
                           chapter_label=works.chapter_label,
                           audiobook=audiobooks.available('ca', slug))


def _listen_part(slug, position):
    """The address of a part in the work's audiobook, or None."""
    from flaskblog import audiobooks
    if not audiobooks.available('ca', slug):
        return None
    return url_for('reader.listen', slug=slug, part=position)


@reader.route('/reading/<slug>/listen')
def listen(slug):
    """The work as an audiobook (flaskblog/audiobooks.py)."""
    from flaskblog import audiobooks

    _reading_on()
    found = works.shown(slug)
    if not found or not audiobooks.available('ca', slug):
        abort(404)
    if found.get('chapters'):
        labels = [works.chapter_label(chapter) for chapter in found['chapters']]
        read_urls = [url_for('reader.chapter', slug=slug, number=chapter.number) for chapter in found['chapters']]
    else:
        labels = [works.scene_label(scene) for scene in found['scenes']]
        read_urls = [url_for('reader.scene', slug=slug, act=scene.act, scene=scene.scene) for scene in found['scenes']]
    text_urls = [url_for('reader.listen_text', slug=slug, number=number) for number in range(1, len(read_urls) + 1)]
    book, player = audiobooks.page('ca', slug, found['title'], found['author'], labels, read_urls, text_urls)
    return render_template('audiobook.html', title=_('Аудіокнига') + ' · ' + found['short_title'],
                           book=book, player=player, back_url=url_for('reader.work', slug=slug))


@reader.route('/reading/<slug>/listen/<int:number>.json')
def listen_text(slug, number):
    """The text of a part and when each sentence is read (the listening page)."""
    from flaskblog import audiobooks

    _reading_on()
    found = audiobooks.text('ca', slug, number, request.args.get('voice'))
    if found is None:
        abort(404)
    return jsonify(found)


@reader.route('/reading/<slug>/<int:act>/<int:scene>')
def scene(slug, act, scene):
    _reading_on()
    found = works.shown(slug)
    place = works.find_scene(found, act, scene) if found else None
    if not place:
        abort(404)
    previous, current, following = place
    return render_template(
        'reading_scene.html',
        title='%s · %s' % (found['short_title'], works.scene_label(current)),
        work=found, scene=current, previous=previous, following=following,
        act_title=works.act_title, scene_label=works.scene_label,
        panel_strings=panel_strings(), action_form=ActionForm(),
        listen_part=_listen_part(slug, found['scenes'].index(current) + 1),
    )


@reader.route('/reading/<slug>/<int:number>')
def chapter(slug, number):
    _reading_on()
    found = works.shown(slug)
    place = works.find_chapter(found, number) if found else None
    if not place:
        abort(404)
    previous, current, following = place
    return render_template(
        'reading_chapter.html',
        title='%s · %s' % (found['short_title'], works.chapter_label(current)),
        work=found, chapter=current, previous=previous, following=following,
        chapter_label=works.chapter_label,
        panel_strings=panel_strings(), action_form=ActionForm(),
        listen_part=_listen_part(slug, found['chapters'].index(current) + 1),
    )


@reader.route('/text/word')
def word():
    surface = (request.args.get('w') or '')[:80]
    previous = (request.args.get('prev') or '')[:80]
    terms = _dictionary_terms()

    def known(lemma):
        return lemma.lower() in terms or apertium.has(lemma)

    result = morphology.analyse(surface, previous, known=known)
    # A word only the thesaurus or Apertium knows has no translation of ours:
    # show the word it is built from as well (maldestrament: maldestre).
    if result['word'] and not any(r['lemma'].lower() in terms for r in result['readings']):
        seen_lemmas = {r['lemma'].lower() for r in result['readings']}
        for base, kind, is_plural in morphology.derived_readings(result['word'], known):
            if base.lower() not in seen_lemmas and base.lower() in terms:
                result['readings'].append({'lemma': base, 'kind': 'derived', 'slot': None,
                                           'plural': is_plural, 'feminine': False,
                                           'derivation': kind})

    lemmas = {reading['lemma'].lower() for reading in result['readings']}
    for group in result['groups']:
        lemmas.update(item['lemma'].lower() for item in group['items'])
    found = {}
    if lemmas:
        for entry in Word.query.filter(db.func.lower(Word.term).in_(lemmas)):
            found.setdefault(entry.term.lower(), entry)
    saved = set()
    if current_user.is_authenticated and found:
        saved = {
            word_id for (word_id,) in db.session.query(UserWord.word_id).filter(
                UserWord.user_id == current_user.id,
                UserWord.word_id.in_([entry.id for entry in found.values()]))
        }

    readings, seen = [], set()
    for reading in result['readings']:
        key = (reading['lemma'], reading['kind'], tuple(reading['slot'] or ()),
               reading.get('derivation'))
        if key in seen:
            continue
        seen.add(key)
        entry = found.get(reading['lemma'].lower())
        translation = entry.t_translation() if entry is not None else None
        if translation is None and reading['kind'] != 'verb':
            # Not in the dictionary: Apertium's Spanish is better than nothing.
            spanish = apertium.spanish(reading['lemma'])[:3]
            if spanish:
                translation = ', '.join(spanish)
                if get_locale() != 'es':
                    translation += ' ' + _('(іспанською)')
        readings.append({
            'lemma': reading['lemma'],
            'kind': reading['kind'],
            'form': _form_label(reading),
            'part_of_speech': (part_of_speech_label(entry.part_of_speech)
                               if entry is not None and entry.part_of_speech else
                               (part_of_speech_label('verb') if reading['kind'] == 'verb' else None)),
            'translation': translation,
            'url': url_for('vocabulary.word', slug=entry.slug) if entry is not None else None,
            'save_url': (url_for('vocabulary.save_word', slug=entry.slug)
                         if entry is not None and current_user.is_authenticated else None),
            'saved': entry is not None and entry.id in saved,
            'conjugation_url': (url_for('main.conjugator', verb=reading['lemma'])
                                if reading['kind'] == 'verb' else None),
        })

    groups = []
    for group in result['groups']:
        items = []
        for item in group['items']:
            entry = found.get(item['lemma'].lower())
            items.append({
                'text': item['text'],
                'lemma': item['lemma'],
                'register': item['register'],
                'translation': entry.t_translation() if entry is not None else None,
            })
        groups.append({'lemma': group['lemma'], 'gloss': group['gloss'], 'kind': group['kind'],
                       'items': items})

    sound = None
    if result['word'] and features.enabled('transcription'):
        # The word as it stands in the text; an infinitive drops its -r.
        infinitive = any(r['kind'] == 'verb' and r['lemma'].lower() == result['word'].lower()
                         for r in result['readings'])
        sound = transcription.as_json(
            transcription.transcribe(result['word'], 'verb' if infinitive else None))
        if sound and get_locale() != 'uk':
            sound['cyrillic'] = None                   # Ukrainian letters for Ukrainian readers
    return jsonify({'word': result['word'], 'transcription': sound,
                    'readings': readings, 'groups': groups})
