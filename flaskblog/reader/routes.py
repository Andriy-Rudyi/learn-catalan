"""/text: paste a Catalan text, click any word (flaskblog/reader/morphology.py)
or select a few (flaskblog/reader/phrases.py)."""

import threading
import time

from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for
from flask_login import current_user
from flask_wtf.csrf import generate_csrf

from flaskblog import db, features
from flaskblog.api.routes import RateLimiter, client_ip
from flaskblog.conjugation.labels import mood_label, person_labels, tense_label
from flaskblog.i18n import get_locale, gettext as _, plural
from flaskblog.models import TranslationMemory, UserWord, Word
from flaskblog.reader import ai, morphology, parallel, pdf, phrases, works
from flaskblog.translator import engine, models
from flaskblog.vocabulary import apertium, saving, service as vocabulary, transcription
from flaskblog.vocabulary.constants import part_of_speech_label
from flaskblog.vocabulary.forms import ActionForm

reader = Blueprint('reader', __name__)

MAX_TEXT = 20000      # characters the page accepts
MAX_PHRASE = 300      # characters of a selection to translate
PHRASES_PER_MINUTE = 60
AI_PER_MINUTE = 10
PDFS_PER_MINUTE = 4
_AI_SOURCES = ('ca', 'uk', 'en', 'es', 'fr', 'de')
TERMS_SECONDS = 300   # how long the list of dictionary words is reused

_limiter = RateLimiter()
_ai_limiter = RateLimiter()
_pdf_limiter = RateLimiter()


@reader.app_template_global('work_published')
def work_published(work):
    """For the editor's view of the libraries: not yet shown to visitors."""
    return works.published(work)


# The word panel's answers serve the /text page, the reading section and the translator.
_PANEL_ENDPOINTS = ('reader.word', 'reader.phrase', 'reader.phrase_ai')


@reader.before_request
def switched_on():
    """/text with READER, the reading section with READING (on its own: the
    main site has reading without the /text page), the word panel with any
    page that shows it."""
    if request.endpoint in ('reader.index', 'reader.own_pdf'):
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
                _expressions()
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


def _expressions():
    """The dictionary's multi-word terms, ready to be found in a text."""
    cache = current_app.extensions.setdefault('reader_expressions', {})
    now = time.monotonic()
    if cache.get('until', 0) < now:
        terms = sorted(term for (term,) in vocabulary.shown(
            db.session.query(Word.term).filter(Word.term.contains(' '))))
        if cache.get('terms') != terms:
            cache['found'], cache['terms'] = phrases.Catalan(terms), terms
        cache['until'] = now + TERMS_SECONDS
    return cache['found']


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
        pdf=pdf_config(url_for('reader.own_pdf')),
    )


def pdf_config(url):
    """What the page needs to take a PDF of the visitor's own (sent to *url*),
    or None when that is switched off."""
    if not features.enabled('text_pdf'):
        return None
    if not current_user.is_authenticated:
        return {'link': url_for('users.login', next=request.path)}
    return {'url': url, 'token': generate_csrf(), 'maxBytes': pdf.MAX_BYTES, 'strings': {
        'reading': _('Читаю PDF і шукаю слова в словнику… Велика книжка може зайняти до хвилини.'),
        'tooBig': _('Файл завеликий: до {count} МБ.', count=pdf.MAX_BYTES // 1024 // 1024),
        'failed': _('Не вдалося завантажити файл. Перевірте зв’язок і спробуйте ще раз.'),
        'goTo': _('Показати «{word}» у тексті'),
    }}


@reader.route('/text/pdf', methods=['POST'])
@saving.needs_login
def own_pdf():
    return read_pdf('ca')


def read_pdf(code):
    """The visitor's PDF in the language *code*: its pages and the words the
    dictionary lacks (reader/pdf.py), in JSON; also for the language sections."""
    if not features.enabled('text_pdf'):
        abort(404)
    if not ActionForm().validate_on_submit():
        return jsonify(token=generate_csrf()), 419
    allowed, _wait = _pdf_limiter.allow(current_user.id, PDFS_PER_MINUTE)
    if not allowed:
        return jsonify(error=_('Забагато запитів. Зачекайте хвилину.')), 429
    upload = request.files.get('pdf')
    data = upload.read(pdf.MAX_BYTES + 1) if upload else b''
    if not data:
        return jsonify(error=_('Виберіть файл PDF.')), 400
    if len(data) > pdf.MAX_BYTES:
        return jsonify(error=_('Файл завеликий: до {count} МБ.', count=pdf.MAX_BYTES // 1024 // 1024)), 400
    try:
        pages, total = pdf.read(data)
    except pdf.PdfError as error:
        return jsonify(error=str(error)), 400
    has = pdf.of_language(code).has
    pages = [pdf.flow(page, has) for page in pages]
    found, lemmas = pdf.analyse(pages, code)
    pdf.suggest(lemmas, code)
    return jsonify(name=(upload.filename or '')[:120], pages=pages, missing=found['missing'],
                   notes=_pdf_notes(found, len(pages), total))


def _pdf_notes(found, read, total):
    """What the page says about the whole file, a sentence each."""
    notes = ['{}, {} ({}).'.format(
        plural(read, ('сторінка', 'сторінки', 'сторінок'), ('page', 'pages')),
        plural(found['words'], ('слово', 'слова', 'слів'), ('word', 'words')),
        _('різних: {count}', count=found['different']))]
    if read < total:
        notes.append(_('Файл дуже довгий: показано перші сторінки, {read} з {total}.', read=read, total=total))
    if not found['own']:
        notes.append(_('Схоже, цей текст іншою мовою: надто багатьох його слів немає в словнику цього розділу, '
                       'тому вони не підкреслені. Відкрийте «Текст» у розділі потрібної мови.'))
    elif found['missing']:
        notes.append(_('Підкреслені слова, яких ще немає в нашому словнику. Ми вже передали їх редакторам '
                       'сайту: лише самі слова, без вашого імені й тексту.'))
    else:
        notes.append(_('Усі слова цього тексту є в нашому словнику.'))
    return notes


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
        'phrase': _('Вираз у тексті'),
        'phrases': _('Вирази у виділеному'),
        'memory': _('Переклад людини'),
        'words': _('Слово за словом – приблизно'),
        'wordByWord': _('Слово за словом'),
        'phraseNothing': _('Не вдалося перекласти цей уривок.'),
        'aiAsk': _('Точніший переклад (ШІ)'),
        'aiWait': _('Перекладаю…'),
        'aiBy': _('Переклад ШІ: {name}. Можливі помилки.'),
        'aiError': _('Не вдалося отримати переклад. Спробуйте ще раз.'),
        'phraseMax': MAX_PHRASE,
        'phraseTooLong': _('Виділіть коротший уривок: до {count} знаків.', count=MAX_PHRASE),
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
    from flaskblog import sites
    from flaskblog.reader import library as books
    return render_template('reading_index.html', title=_('Читання'), library=books.page(sites.DEFAULT))


@reader.route('/reading/<slug>')
def work(slug):
    _reading_on()
    found = works.shown(slug)
    if not found or not found['parts']:
        abort(404)
    from flaskblog import audiobooks
    from flaskblog.notes import books
    from flaskblog.reader import progress
    book = books.catalan_book(found)
    return render_template('reading_work.html', title=found['short_title'], work=found,
                           act_title=works.act_title, scene_label=works.scene_label,
                           chapter_label=works.chapter_label,
                           audiobook=audiobooks.available('ca', slug),
                           notes_url=books.notes_url(book), **progress.page(book))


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
    from flaskblog.notes import books
    from flaskblog.reader import progress
    _reading_on()
    found = works.shown(slug)
    place = works.find_scene(found, act, scene) if found else None
    if not place:
        abort(404)
    previous, current, following = place
    book, part = books.catalan_book(found), found['scenes'].index(current) + 1
    return render_template(
        'reading_scene.html',
        title='%s · %s' % (found['short_title'], works.scene_label(current)),
        work=found, scene=current, previous=previous, following=following,
        act_title=works.act_title, scene_label=works.scene_label,
        panel_strings=panel_strings(), action_form=ActionForm(),
        listen_part=_listen_part(slug, part),
        modes=books.modes(book, part),
        place=progress.place(book, part),
    )


@reader.route('/reading/<slug>/<int:number>')
def chapter(slug, number):
    from flaskblog.notes import books
    from flaskblog.reader import progress
    _reading_on()
    found = works.shown(slug)
    place = works.find_chapter(found, number) if found else None
    if not place:
        abort(404)
    previous, current, following = place
    book, part = books.catalan_book(found), found['chapters'].index(current) + 1
    return render_template(
        'reading_chapter.html',
        title='%s · %s' % (found['short_title'], works.chapter_label(current)),
        work=found, chapter=current, previous=previous, following=following,
        chapter_label=works.chapter_label,
        panel_strings=panel_strings(), action_form=ActionForm(),
        listen_part=_listen_part(slug, part),
        modes=books.modes(book, part),
        place=progress.place(book, part),
        book=book_config('ca', slug, number),
    )


def book_config(code, slug, number):
    """What the panel needs to show a selection in the book's own translation
    (parallel.py), or None."""
    target = models.target_language(code)
    other = parallel.beside(code, slug, number, target)
    if other is None or (other != target and not models.reader_config(code)):
        return None
    return {'url': url_for('reader.beside', code=code, slug=slug, number=number, other=other),
            'original': other != target,
            'label': _('Машинний переклад з англійського оригіналу') if other != target
            else _('Оригінал книжки') if other == 'en' else _('Переклад цієї книжки'),
            'around': _('Усе речення')}


@reader.route('/reading/beside/<code>/<slug>/<int:number>/<other>.json')
def beside(code, slug, number, other):
    """The sentences of a chapter in another language."""
    from flaskblog import sites

    _reading_on()
    site = next((site for site in sites.SITES if site.code == code), None)
    if code != 'ca' and not (site and sites.shown(site)):
        abort(404)
    found = parallel.chapter(code, slug, number, other)
    if found is None:
        abort(404)
    return jsonify(found)


def _saved(entries):
    """Ids of the words of *entries* the visitor has in "My dictionary"."""
    if not current_user.is_authenticated or not entries:
        return set()
    return {word_id for (word_id,) in db.session.query(UserWord.word_id).filter(
        UserWord.user_id == current_user.id, UserWord.word_id.in_([entry.id for entry in entries]))}


def _phrase_cards(found):
    """The panel's cards for the expressions *found* [(start, end, term)] in
    a text, in the format of the readings, with their place in it."""
    if not found:
        return []
    entries = {entry.term: entry for entry in Word.query.filter(Word.term.in_({term for _s, _e, term in found}))}
    saved = _saved(entries.values())
    return [{
        'lemma': term,
        'form': '',
        'part_of_speech': part_of_speech_label(entries[term].part_of_speech or 'phrase'),
        'translation': entries[term].t_translation(),
        'url': url_for('vocabulary.word', slug=entries[term].slug),
        'save_url': (url_for('vocabulary.save_word', slug=entries[term].slug)
                     if current_user.is_authenticated else None),
        'saved': entries[term].id in saved,
        'start': start,
        'length': end - start,
    } for start, end, term in found if term in entries]


def _remembered(text, target):
    """How people translated exactly this text on /translator, or the set
    phrase it is ("Bon profit!"), or None."""
    row = TranslationMemory.query.filter_by(
        source_lang='ca', target_lang=target, source_key=engine.key_of(text),
        status=TranslationMemory.APPROVED).order_by(TranslationMemory.id.desc()).first()
    return row.target_text if row is not None else engine.set_phrase(text, 'ca', target)


def _gloss(text, target, chunks, found):
    """*text* word by word in *target*, or None when no word is known."""
    terms = _dictionary_terms()
    lemmas = engine.gloss_lemmas(text, lambda lemma: lemma.lower() in terms) & terms
    lemmas.update(term.lower() for _start, _end, term in found)
    translations = {}
    if lemmas:
        for entry in vocabulary.shown(Word.query.filter(db.func.lower(Word.term).in_(lemmas))):
            # An expression in another language still says more than its words apart.
            translation = entry.translation_in(target, fallback=' ' in entry.term)
            if translation is not None:
                translations.setdefault(entry.term.lower(), translation.translation)
    line, done = engine.gloss(text, target, translations,
                              [(phrases.cut(chunks, *place)[1], place[2]) for place in found])
    return line if done else None


def selected_text():
    """The words selected on the page (?q=), on one line; also for the
    language sections."""
    text = ' '.join((request.args.get('q') or '').split())
    if not text or len(text) > MAX_PHRASE:
        abort(400)
    allowed, _wait = _limiter.allow(client_ip(), PHRASES_PER_MINUTE)
    if not allowed:
        abort(429)
    return text


@reader.route('/text/phrase')
def phrase():
    """A few words selected in a text: the whole of it translated, and the
    dictionary's expressions in it."""
    text = selected_text()
    chunks = text.split()
    found = _expressions().find(chunks)
    cards = _phrase_cards(found)
    # The selection is an expression of the dictionary: its card says it all.
    if len(cards) == 1 and cards[0]['length'] == len(chunks) and cards[0]['translation']:
        return jsonify({'text': text, 'translation': None, 'method': 'dictionary', 'phrases': cards})
    target = get_locale() if get_locale() in engine.GLOSS_LANGUAGES else 'en'
    translation, method = _remembered(text, target), 'memory'
    if translation is None:
        translation, method = _gloss(text, target, chunks, found), 'words'
    return jsonify({'text': text, 'translation': translation, 'method': method, 'phrases': cards})


reader.add_app_template_global(models.reader_config, 'neural_model')


@reader.app_template_global('word_saving')
def word_saving():
    return saving.panel(url_for('vocabulary.add_my_word'))


@reader.app_template_global('ai_translation')
def ai_translation(source='ca'):
    """What the panel needs to offer a selection's translation by AI: the
    address to ask, or where to get what is missing (a login, a key)."""
    if not current_user.is_authenticated:
        return {'link': url_for('users.login', next=request.path),
                'linkText': _('Увійдіть, щоб перекладати точніше за допомогою ШІ')}
    if not current_user.ai_keys:
        return {'link': url_for('ai_keys.settings', next=request.path),
                'linkText': _('Додайте свій ключ ШІ, щоб перекладати точніше')}
    return {'url': url_for('reader.phrase_ai'), 'source': source,
            'note': _('Виділене і слова поруч надсилаються вашим ключем: {names}.',
                      names=', '.join(ai.providers.PROVIDERS.get(key.provider, {}).get('name', key.provider)
                                      for key in current_user.ai_keys))}


@reader.route('/text/phrase/ai', methods=['POST'])
def phrase_ai():
    """A selection translated with the visitor's own AI key (reader/ai.py),
    for every language's texts.

    JSON only: another site cannot send it with the visitor's cookie, and a
    page left open for a chapter has no form token to grow old."""
    from flaskblog.ai_keys.routes import problem_text

    if not request.is_json:
        abort(415)
    if not current_user.is_authenticated:
        abort(401)
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    text, before, after = (' '.join(str(data.get(name) or '').split()) for name in ('text', 'before', 'after'))
    source = data.get('source')
    if not text or len(text) > MAX_PHRASE or source not in _AI_SOURCES:
        abort(400)
    keys = list(current_user.ai_keys)
    if not keys:
        return jsonify({'error': _('Додайте свій ключ ШІ, щоб перекладати точніше')}), 403
    allowed, _wait = _ai_limiter.allow(current_user.id, AI_PER_MINUTE)
    if not allowed:
        return jsonify({'error': _('Забагато запитів. Зачекайте хвилину.')}), 429
    target = models.target_language(source)
    translation, key, failures = ai.translate(text, before, after, source, target, keys)
    # Before the commit: it would read the keys anew for their names.
    problems = ' '.join(problem_text(reason, failed) for failed, reason in failures)
    name = ai.providers.PROVIDERS[key.provider]['name'] if key is not None else None
    db.session.commit()
    if translation is None:
        return jsonify({'error': problems or _('Не вдалося отримати переклад. Спробуйте ще раз.')}), 502
    return jsonify({'translation': translation, 'name': name})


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
    saved = _saved(found.values())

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
    chunks, focus = phrases.around(request.args)
    return jsonify({'word': result['word'], 'transcription': sound, 'focus': focus,
                    'phrases': _phrase_cards(_expressions().find(chunks, focus)),
                    'readings': readings, 'groups': groups})
