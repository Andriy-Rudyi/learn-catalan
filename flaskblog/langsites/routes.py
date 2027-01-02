"""Pages of the language sections (see flaskblog/langsites/__init__.py)."""

import os
import re
from datetime import datetime

from flask import (Blueprint, Response, abort, flash, jsonify, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required
from flask_sqlalchemy.pagination import Pagination

from flaskblog import audiobooks, db, features, language_home, lesson_list, sites
from flaskblog.i18n import get_locale, gettext as _, plural
from flaskblog.langsites import trainer as section_trainer
from flaskblog.langsites import (catalog, content as sections_content, conjugator, dictionary,
                                 hands, phrases, reading, strokes)
from flaskblog.models import UserWord
from flaskblog.reader.phrases import around
from flaskblog.vocabulary import review as vocabulary_review, saving, service as vocabulary_service
from flaskblog.vocabulary.constants import part_of_speech_label, topic_label
from flaskblog.vocabulary.forms import ActionForm, UserWordForm, UserWordNoteForm
from flaskblog.vocabulary.routes import render_cards
from flaskblog.permissions import is_admin
from flaskblog.phonetics import twisters
from flaskblog.phonetics.service import SECTION_ORDER

langsites = Blueprint('langsites', __name__)

_SLUGS = ','.join(site.slug for site in sites.SECTIONS)
_PREFIX = '/<any({}):slug>'.format(_SLUGS)

# Languages a section's entries may be translated into (the English one
# also holds the explanations of their meanings), in the default order.
_TRANSLATIONS = dictionary.LANGS

# The parts of a section, the same as the Catalan site's: (address, name,
# icon). The dictionary has its own pages; the others show that their
# material is being prepared until it is written.
PAGES = (
    ('grammar', 'Граматика', 'grammar'),
    ('vocabulary', 'Лексика', 'vocabulary'),
    ('dictionary', 'Словник', 'dictionary'),
    ('conjugator', 'Дієвідміна', 'conjugator'),
    ('phonetics', 'Фонетика', 'phonetics'),
    ('writing', 'Письмо', 'writing'),
    ('tongue-twisters', 'Скоромовки', 'tongue-twisters'),
    ('course', 'Курс та іспити', 'course'),
    ('text', 'Текст', 'text'),
    ('reading', 'Читання', 'book'),
    ('translator', 'Перекладач', 'translator'),
)
# Parts that still show "being prepared" (the others have their own pages).
_EMPTY = ('translator',)
# Parts that only the sections with material for them have.
_OPTIONAL = ('vocabulary', 'tongue-twisters', 'writing')

_GENDERS = {'m': 'чоловічий рід', 'f': 'жіночий рід', 'n': 'середній рід'}
_ASPECTS = {'pf': 'доконаний вид', 'ipf': 'недоконаний вид'}


@langsites.app_context_processor
def inject_sections():
    """The languages for the "learning" picker in the header: every
    switched-on site (and for the editor also the hidden ones), sorted by
    the language's own name, so that none of them comes first."""
    def visible():
        editor = is_admin()
        return [site for site in sites.SECTIONS if sites.shown(site) or editor]

    def learning(current=None):
        editor = is_admin()
        current = current or sites.DEFAULT.slug
        items = []
        every = [sites.BY_SLUG[site.slug] for site in sites.SITES]
        for site in sorted(every, key=lambda site: site.native.casefold()):
            if not (sites.shown(site) or editor):
                continue
            url = (sites.catalan_home() if site.slug == sites.DEFAULT.slug
                   else url_for('langsites.home', slug=site.slug))
            items.append({'site': site, 'url': url, 'active': site.slug == current,
                          'hidden': not sites.shown(site)})
        return items
    return {'language_sections': visible, 'learning_languages': learning}


# Pages that belong to no language (the account, its AI keys, logging in,
# the teachers, the news...): they wear the header of the section the visitor
# was last in, or that of the first page when they have not opened any
# language yet, and do not change which one it was.
_NEUTRAL = ('users.', 'reminders.', 'ai_keys.', 'suggestions.', 'teachers.', 'translate.', 'api_docs.')
_NEUTRAL_PAGES = ('main.home', 'main.privacy', 'main.terms', 'main.updates')
# The pages of Catalan, which have no section in their address. Listed, so that
# a new page of no language does not turn the visitor into a learner of Catalan.
_CATALAN = ('grammar.', 'phonetics.', 'vocabulary.', 'course.', 'reader.', 'translator.', 'assistant.',
            'notes.', 'book_notes.', 'posts.', 'main.catalan', 'main.conjugator', 'main.faq',
            'main.lessons', 'main.announcements')
_SECTION_SLUGS = {site.slug for site in sites.SECTIONS}


@langsites.after_app_request
def remember_section(response):
    """Note the section of every page seen ("catalan" for the Catalan ones), so
    that the pages of no language, logging in and the first page can follow
    it. Only whole pages count: the requests a page's own scripts make leave
    it as it is."""
    endpoint = request.endpoint or ''
    if request.method != 'GET' or response.status_code != 200 or response.mimetype != 'text/html':
        return response
    slug = (request.view_args or {}).get('slug')
    if slug not in _SECTION_SLUGS:
        if not endpoint.startswith(_CATALAN) and (endpoint != 'main.home' or sites.many_languages()):
            return response
        slug = sites.DEFAULT.slug
    if session.get('section') != slug:
        session['section'] = slug
    return response


@langsites.app_context_processor
def account_pages_in_section():
    """The header of the visitor's section on the pages of no language."""
    endpoint = request.endpoint or ''
    if sites.many_languages() and endpoint == 'main.home':
        return {'no_language': True}
    if endpoint and not endpoint.startswith(_NEUTRAL) and endpoint not in _NEUTRAL_PAGES:
        return {}  # (no endpoint: a page not found)
    slug = session.get('section')
    if slug not in _SECTION_SLUGS:
        return {'no_language': slug is None and sites.many_languages()}
    site = sites.BY_SLUG[slug]
    if not sites.shown(site) and not is_admin():
        return {}
    return _common(site)


def _section(slug):
    """The site of *slug*; a hidden one only for the editor."""
    site = sites.BY_SLUG[slug]
    if not sites.shown(site) and not is_admin():
        abort(404)
    return site


def _languages(site):
    """Translation languages in the order to show them: the interface
    language first, never the language being learnt."""
    preferred = [get_locale()] + list(_TRANSLATIONS)
    order = []
    for lang in preferred:
        if lang in _TRANSLATIONS and lang != site.code and lang not in order:
            order.append(lang)
    return order


def _ready(site, page):
    """True when a part of the section has material."""
    if page == 'dictionary':
        return dictionary.available(site.code)
    if page == 'reading':
        return bool(reading.shown_works(site.code))
    if page == 'text':
        return dictionary.available(site.code)
    if page == 'tongue-twisters':
        return features.enabled('tongue_twisters') and bool(twisters.load(site.code))
    return bool(sections_content.load(site.code, get_locale()).get(page))


def _alphabet(site):
    """The number of the phonetics lesson with the alphabet ("alphabet":
    true in content.json), None where there is none."""
    lessons = sections_content.load(site.code, get_locale()).get('phonetics', ())
    return next((number for number, item in enumerate(lessons, 1) if item.get('alphabet')), None)


def _hand():
    """The model of handwriting the visitor chose (?hand=, remembered)."""
    if request.args.get('hand') in hands.FILES:
        session['hand'] = request.args['hand']
    return session.get('hand') if session.get('hand') in hands.FILES else hands.DEFAULT


def _common(site):
    def url(key):
        if key == 'dictionary':
            return url_for('langsites.dictionary_page', slug=site.slug)
        if key == 'reading':
            return url_for('langsites.library', slug=site.slug)
        if key == 'text':
            return url_for('langsites.text_page', slug=site.slug)
        if key == 'tongue-twisters':
            return url_for('langsites.tongue_twisters', slug=site.slug)
        if key in _EMPTY:
            return url_for('langsites.page', slug=site.slug, page=key)
        if key == 'conjugator':
            return url_for('langsites.conjugator_page', slug=site.slug)
        return url_for('langsites.content_page', slug=site.slug, page=key)

    pages = [{'key': key, 'name': _(name), 'icon': icon, 'ready': _ready(site, key), 'url': url(key)}
             for key, name, icon in PAGES if key not in _OPTIONAL or _ready(site, key)]
    alphabet = _alphabet(site)
    if alphabet:  # where a beginner starts, one click away
        pages.insert(0, {'key': 'alphabet', 'name': _('Абетка'), 'icon': 'alphabet', 'ready': True,
                         'url': url_for('langsites.lesson', slug=site.slug, page='phonetics', number=alphabet)})
    sections = {s.code: s.slug for s in sites.SECTIONS if sites.shown(s) or is_admin()}

    def word_url(lang, word):
        """Where a translation leads: its word in the Catalan dictionary or
        in another section's."""
        word = dictionary.item_word(word).replace('\u0301', '')
        if lang == 'ca':
            return url_for('vocabulary.dictionary', q=word)
        if lang in sections and dictionary.available(lang):
            return url_for('langsites.dictionary_page', slug=sections[lang], q=word)
        return None

    return {'lang_site': site, 'hidden': not sites.shown(site), 'section_pages': pages,
            'word_url': word_url, 'item_word': dictionary.item_word,
            'sources': dictionary.meta(site.code).get('sources', ()),
            'gender_text': lambda value: _(_GENDERS[value]) if value in _GENDERS else '',
            'aspect_text': lambda value: _(_ASPECTS[value]) if value in _ASPECTS else ''}


@langsites.route(_PREFIX + '/')
def home(slug):
    site = _section(slug)
    common, content = _common(site), sections_content.load(site.code, get_locale())
    cards = []
    for part in common['section_pages']:
        count, lessons = '', content.get(part['key'], ())
        if part['key'] == 'dictionary' and part['ready']:
            count = plural(dictionary.size(site.code), ('слово', 'слова', 'слів'), ('word', 'words'))
        elif part['key'] in _LESSON_PAGES.split(',') and lessons:
            count = plural(len(lessons), ('урок', 'уроки', 'уроків'), ('lesson', 'lessons'))
        about = None
        if part['key'] == 'grammar':
            about = language_home.about_grammar({item.get('level') for item in lessons})
        elif part['key'] == 'conjugator' and not conjugator.available(site.code):
            about = _('Основні дієслова')  # tables of the commonest ones only
        cards.append(language_home.card(part['key'], part['name'], part['icon'], part['url'], count,
                                        about=about, ready=part['ready']))
    return render_template('language_home.html', title=site.native,
                           **language_home.page(site.code, site.native, cards), **common)


@langsites.route(_PREFIX + '/<any({}):page>'.format(','.join(_EMPTY)))
def page(slug, page):
    site = _section(slug)
    name = next(_(label) for key, label, _icon in PAGES if key == page)
    return render_template('langsite_page.html', title=name, page_key=page, page_name=name,
                           **_common(site))


WORDS_PER_PAGE = 24

# Varieties of each language in the dictionary filter (catalog.DIALECTS).
_DIALECT_LABELS = {
    'uk': 'британська', 'us': 'американська', 'au': 'австралійська', 'ca': 'канадська',
    'ie': 'ірландська', 'scotland': 'шотландська',
    'spain': 'Іспанія', 'latam': 'Латинська Америка', 'mexico': 'Мексика', 'argentina': 'Аргентина',
    'caribbean': 'Карибський басейн', 'andes': 'Анди',
    'france': 'Франція', 'quebec': 'Квебек', 'belgium': 'Бельгія', 'switzerland': 'Швейцарія',
    'africa': 'Африка',
    'germany': 'Німеччина', 'austria': 'Австрія', 'south': 'південь', 'north': 'північ',
    'dialectal': 'діалектне', 'southwestern': 'південно-західне', 'western': 'західне',
    'eastern': 'східне',
}
# An example word for the "add your own word" form.
_EXAMPLE_WORD = {'uk': ('дім', 'house'), 'en': ('house', 'дім'), 'es': ('casa', 'дім'),
                 'fr': ('maison', 'дім'), 'de': ('Haus', 'дім')}


def dialect_label(code):
    return _(_DIALECT_LABELS[code]) if code in _DIALECT_LABELS else code


class _ListPage(Pagination):
    """A page of a list that is not a database query, with the interface of
    Flask-SQLAlchemy's (``items``, ``total``, ``iter_pages``...)."""

    def __init__(self, fetch, page, per_page):
        self._fetch = fetch
        self._found = None
        super().__init__(page=page, per_page=per_page, max_per_page=per_page, error_out=False)

    def _query_items(self):
        items, self._found = self._fetch(self._query_offset, self.per_page)
        return items

    def _query_count(self):
        return self._found


def _filters(site):
    """The filters of the dictionary page from the address, checked."""
    args = request.args
    return {
        'pos': args.get('pos') if args.get('pos') in catalog.PARTS_OF_SPEECH else None,
        'level': args.get('level') if args.get('level') in catalog.LEVELS else None,
        'topic': args.get('topic') if args.get('topic') in catalog.TOPICS else None,
        'dialect': args.get('dialect') if args.get('dialect') in catalog.DIALECTS.get(site.code, ()) else None,
    }


def _card_translation(entries, languages):
    """A short translation of a word for its card: in the first language of
    *languages* that has one."""
    for lang in languages:
        texts = []
        for entry in entries:
            for text in dictionary.translations(entry, lang):
                text = dictionary.item_word(text).replace('\u0301', '')
                if len(text) > 70:  # a long English explanation: its beginning
                    text = text[:67].rsplit(' ', 1)[0] + '…'
                if text not in texts:
                    texts.append(text)
        if texts:
            return lang, ', '.join(texts[:4])
    return None, ''


def _shown_entry(entries):
    """The entry whose spelling stands for the word on its card: the one in
    lower case where there is one (French "le", not the abbreviation "LE")."""
    for entry in entries:
        if catalog.plain(entry):
            return entry
    return entries[0]


def _saved_terms(site):
    """Keys of the words of this section the user saved."""
    if not current_user.is_authenticated:
        return set()
    rows = db.session.query(UserWord.term).filter(
        UserWord.user_id == current_user.id, UserWord.lang == site.code).all()
    return {dictionary.key(term) for (term,) in rows}


def _card(site, entries, languages, info, pos=None):
    entries = catalog.ordered(entries, pos)
    shown = entries[0]
    lang, translation = _card_translation(entries, languages)
    parts = catalog.main_parts(entries)
    if pos in parts:
        parts = [pos] + [part for part in parts if part != pos]
    return {'k': shown['k'], 'w': shown['w'], 'pos': parts, 'g': shown.get('g'),
            'save_pos': shown['pos'], 'translation': translation, 'translation_lang': lang,
            'level': info['level'], 'topics': info['topics'], 'dialects': info['dialects']}


@langsites.route(_PREFIX + '/dictionary')
def dictionary_page(slug):
    """The section's dictionary, like the Catalan one: every word, the
    commonest first, with filters; or the results of a search."""
    site = _section(slug)
    query = (request.args.get('q') or '').strip()[:100]
    filters = _filters(site)
    page = max(request.args.get('page', 1, type=int), 1)
    languages = _languages(site)
    listing = catalog.load(site.code)
    entries, how = dictionary.search(site.code, query, languages) if query else ([], None)
    if query and listing is not None and any(filters.values()):
        entries = [entry for entry in entries if listing.passes(entry['_n'], entry, **filters)]
    words = None
    if not query and listing is not None:
        idx = dictionary.index(site.code)

        def fetch(offset, limit):
            positions, total = listing.page(offset, limit, **filters)
            cards = []
            for first in positions:
                row = listing.row_of(first)
                group = [idx.read(n) for n in range(first, first + listing.counts[row])]
                cards.append(_card(site, group, languages, listing.info(first), filters['pos']))
            return cards, total

        words = _ListPage(fetch, page, WORDS_PER_PAGE)
    present = listing.present() if listing is not None else {}
    return render_template('langsite_dictionary.html', title=_('Словник'), query=query,
                           entries=entries, how=how, languages=languages, words=words,
                           filters=filters, present=present, total=dictionary.size(site.code),
                           listed=len(listing) if listing is not None else 0,
                           saved=_saved_terms(site), action_form=ActionForm(),
                           info=listing.info if listing is not None else None,
                           dialect_label=dialect_label, topic_label=topic_label,
                           level_source=catalog.FREQUENCY_SOURCE, **_common(site))


def _translation_snapshot(site, entries):
    lang, translation = _card_translation(entries, _languages(site))
    return translation[:255]


@langsites.route(_PREFIX + '/my-dictionary/save', methods=['POST'])
@saving.needs_login
def save_word(slug):
    """Add a word of the section's dictionary to "My dictionary"."""
    site = _section(slug)
    if not ActionForm().validate_on_submit():
        return saving.expired()
    word_key = dictionary.key(request.form.get('word', ''))
    entries = dictionary.lookup(site.code, word_key)
    if not entries:
        abort(404)
    pos = request.form.get('pos')
    entry = next((entry for entry in entries if entry['pos'] == pos), _shown_entry(entries))
    term = entry['w'].replace('\u0301', '')[:100]
    existing = UserWord.query.filter_by(user_id=current_user.id, lang=site.code, term=term,
                                        part_of_speech=entry['pos']).first()
    if existing is None:
        db.session.add(UserWord(user_id=current_user.id, lang=site.code, term=term,
                                part_of_speech=entry['pos'],
                                translation=_translation_snapshot(site, [entry]) or None,
                                example=saving.example()))
        db.session.commit()
    return saving.answer(term, existing is None,
                         request.referrer or url_for('langsites.dictionary_page', slug=site.slug))


@langsites.route(_PREFIX + '/my-dictionary')
@login_required
def my_dictionary(slug):
    """The user's own words of this language."""
    site = _section(slug)
    status = request.args.get('status') or ''
    query = UserWord.query.filter_by(user_id=current_user.id, lang=site.code)
    if status in (UserWord.STATUS_LEARNING, UserWord.STATUS_KNOWN):
        query = query.filter(UserWord.status == status)
    items = query.order_by(UserWord.date_added.desc()).all()
    example = _EXAMPLE_WORD.get(site.code, ('', ''))
    return render_template(
        'my_dictionary.html', title=_('Мій словник'), items=items,
        counts=vocabulary_service.user_word_counts(current_user.id, lang=site.code),
        due=vocabulary_review.due_count(current_user.id, site.code, datetime.utcnow()),
        review_url=url_for('langsites.review', slug=site.slug),
        status=status, form=UserWordForm(), note_form=UserWordNoteForm(), action_form=ActionForm(),
        links={
            'dictionary': url_for('langsites.dictionary_page', slug=site.slug),
            'all': url_for('langsites.my_dictionary', slug=site.slug),
            'learning': url_for('langsites.my_dictionary', slug=site.slug, status='learning'),
            'known': url_for('langsites.my_dictionary', slug=site.slug, status='known'),
            'add': url_for('langsites.add_my_word', slug=site.slug),
            'export': url_for('langsites.export_my_dictionary', slug=site.slug),
        },
        item_url=lambda item: url_for('langsites.word', slug=site.slug, word=dictionary.key(item.term))
        if item.part_of_speech else None,
        term_label=site.native, term_example=example[0], translation_example=example[1],
        **_common(site))


@langsites.route(_PREFIX + '/my-dictionary/review')
@login_required
def review(slug):
    """Cards of the user's own words of this language."""
    site = _section(slug)
    return render_cards(
        site.code, speak_lang=site.code,
        links={'back': url_for('langsites.my_dictionary', slug=site.slug),
               'review': url_for('langsites.review', slug=site.slug)},
        item_url=lambda item: url_for('langsites.word', slug=site.slug, word=dictionary.key(item.term))
        if item.part_of_speech else None,
        **_common(site))


@langsites.route(_PREFIX + '/my-dictionary/add', methods=['POST'])
@saving.needs_login
def add_my_word(slug):
    """Add a word or a sentence of your own in this language; also from the
    word panel of a text."""
    site = _section(slug)
    back = url_for('langsites.my_dictionary', slug=site.slug)
    form = UserWordForm()
    if not form.validate_on_submit():
        return saving.form_refused(form, back)
    term = ' '.join(form.term.data.split())
    entries = dictionary.lookup(site.code, term)
    known = saving.has(term, site.code)
    if not known:
        db.session.add(UserWord(user_id=current_user.id, lang=site.code, term=term,
                                part_of_speech=entries[0]['pos'] if entries else None,
                                translation=form.translation.data.strip(), example=saving.example(),
                                note=form.note.data or None))
        db.session.commit()
    return saving.answer(term, not known, back)


@langsites.route(_PREFIX + '/my-dictionary/export.csv')
@login_required
def export_my_dictionary(slug):
    site = _section(slug)
    items = (UserWord.query.filter_by(user_id=current_user.id, lang=site.code)
             .order_by(UserWord.date_added.desc()).all())
    return Response(vocabulary_service.export_user_words_csv(items),
                    mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename=my-dictionary-{}.csv'.format(site.code)})


@langsites.route(_PREFIX + '/dictionary/<path:word>')
def word(slug, word):
    site = _section(slug)
    entries = dictionary.lookup(site.code, word)
    if not entries:
        abort(404)
    listing = catalog.load(site.code)
    return render_template('langsite_word.html', title=entries[0]['w'].replace('́', ''),
                           entries=entries, languages=_languages(site), saved=_saved_terms(site),
                           action_form=ActionForm(), info=listing.info if listing is not None else None,
                           conjugable=(any(entry['pos'] == 'verb' for entry in entries)
                                       and conjugator.knows(site.code, entries[0]['k'])),
                           dialect_label=dialect_label, topic_label=topic_label, **_common(site))


def _names():
    return {'uk': _('Українська'), 'en': _('Англійська'), 'es': _('Іспанська'),
            'ca': _('Каталанська'), 'fr': _('Французька'), 'de': _('Німецька')}


def _panel_card(site, entry, saved=()):
    """An entry in the word panel: its translations into every language.
    *saved*: the reader's own words (_saved_terms)."""
    names, parts = _names(), []
    for lang in _languages(site):
        texts = dictionary.translations(entry, lang)
        if texts:
            parts.append('{}: {}'.format(names[lang], '; '.join(texts[:5])))
    return {'lemma': entry['w'], 'form': '', 'part_of_speech': part_of_speech_label(entry['pos']),
            'translation': ' · '.join(parts),
            'url': url_for('langsites.word', slug=site.slug, word=entry['k']),
            'save_url': (url_for('langsites.save_word', slug=site.slug)
                         if current_user.is_authenticated else None),
            'save_data': {'word': entry['k'], 'pos': entry['pos']},
            'saved': dictionary.key(entry['w']) in saved}


def _phrase_cards(site, found):
    """The panel's cards for the expressions *found* [(start, end, key)]:
    of the entries of one, that with a translation into the first language."""
    def entry(key):
        entries = dictionary.lookup(site.code, key)
        for lang in _languages(site):
            for item in entries:
                if dictionary.translations(item, lang):
                    return item
        return entries[0]

    saved = _saved_terms(site) if found else ()
    return [dict(_panel_card(site, entry(key), saved), start=start, length=end - start) for start, end, key in found]


@langsites.route(_PREFIX + '/word')
def word_panel(slug):
    """A word as it stands in a text, for the word panel of the reading and
    text pages (static/reader.js, the same format as the Catalan one)."""
    site = _section(slug)
    surface = (request.args.get('w') or '')[:80]
    clean = (reading.WORD.search(surface) or None)
    clean = clean.group() if clean else ''
    entries, form = dictionary.find(site.code, clean)
    readings = []
    saved = _saved_terms(site)
    for entry in entries:
        readings.append(dict(_panel_card(site, entry, saved), form=_('від «{lemma}»', lemma=entry['w'])
                             if form and form != clean.lower() and form != clean else ''))
    chunks, focus = around(request.args)
    return jsonify({'word': clean, 'transcription': None, 'readings': readings, 'groups': [],
                    'focus': focus, 'phrases': _phrase_cards(site, phrases.find(site.code, chunks, focus))})


@langsites.route(_PREFIX + '/phrase')
def phrase_panel(slug):
    """A few words selected in a text, as reader.phrase for the Catalan ones."""
    from flaskblog.reader import routes as reader

    site = _section(slug)
    text = reader.selected_text()
    chunks = text.split()
    cards = _phrase_cards(site, phrases.find(site.code, chunks))
    if len(cards) == 1 and cards[0]['length'] == len(chunks):
        return jsonify({'text': text, 'translation': None, 'method': 'dictionary', 'phrases': cards})
    lang, line = phrases.gloss(site.code, chunks, _languages(site))
    if lang not in (None, _languages(site)[0]):
        line = '{}: {}'.format(_names()[lang], line)
    return jsonify({'text': text, 'translation': line, 'method': 'words', 'phrases': cards})


def _panel_config(site, mode=None):
    from flaskblog.reader.routes import ai_translation, panel_strings
    from flaskblog.translator.models import reader_config
    strings = panel_strings()
    strings['nothing'] = _('Цього слова в словнику поки немає.')
    config = {'wordUrl': url_for('langsites.word_panel', slug=site.slug),
              'phraseUrl': url_for('langsites.phrase_panel', slug=site.slug),
              'ai': ai_translation(site.code), 'model': reader_config(site.code),
              'saving': saving.panel(url_for('langsites.add_my_word', slug=site.slug)),
              'strings': strings, 'synonyms': False, 'speechLang': site.code,
              'store': 'langwave:{}:text:v1'.format(site.code)}
    if mode:
        config['mode'] = mode
    return config


@langsites.route(_PREFIX + '/reading')
def library(slug):
    from flaskblog.reader import library as books

    site = _section(slug)
    return render_template('langsite_library.html', title=_('Читання'), page_key='reading',
                           library=books.page(site), **_common(site))


@langsites.route(_PREFIX + '/reading/<work_slug>')
def work_page(slug, work_slug):
    from flaskblog.notes import books
    from flaskblog.reader import analysis, progress

    site = _section(slug)
    work = reading.shown_work(site.code, work_slug)
    if work is None:
        abort(404)
    book = books.section_book(site, work)
    return render_template('langsite_work.html', title=work.get('short_title') or work['title'],
                           page_key='reading', work=work,
                           notes_url=books.notes_url(book),
                           explanations=analysis.count(os.path.dirname(work['files'][0])),
                           exam=bool(analysis.load(os.path.dirname(work['files'][0]), 'exam.json')),
                           audiobook=audiobooks.available(site.code, work_slug), **progress.page(book), **_common(site))


@langsites.route(_PREFIX + '/reading/<work_slug>/exam')
def exam_page(slug, work_slug):
    """A work with an exam.json: its themes with their quotations, devices,
    characters, critics and essay questions."""
    from flaskblog.reader import analysis

    site = _section(slug)
    work = reading.shown_work(site.code, work_slug)
    exam = work and analysis.exam(os.path.dirname(work['files'][0]), get_locale(),
                                  lambda number: reading.part(work, number)['paragraphs'])
    if not exam:
        abort(404)
    return render_template('langsite_exam.html', title=_('Підготовка до іспиту') + ' · ' + work['title'],
                           page_key='reading', work=work, exam=exam, **_common(site))


@langsites.route(_PREFIX + '/reading/<work_slug>/listen')
def listen(slug, work_slug):
    site = _section(slug)
    work = reading.shown_work(site.code, work_slug)
    if work is None or not audiobooks.available(site.code, work_slug):
        abort(404)
    labels = []
    for part in work['parts']:
        if work['kind'] == 'novel':
            labels.append('{} {}'.format(_('Розділ'), part['chapter']))
        else:
            labels.append('{} {}, {} {}'.format(_('Дія'), part['act'], _('сцена'), part['scene']))
    read_urls = [url_for('langsites.read', slug=site.slug, work_slug=work_slug, number=part['number'])
                 for part in work['parts']]
    text_urls = [url_for('langsites.listen_text', slug=site.slug, work_slug=work_slug, number=part['number'])
                 for part in work['parts']]
    book, player = audiobooks.page(site.code, work_slug, work['title'], work.get('author'), labels, read_urls,
                                   text_urls)
    return render_template('audiobook.html', title=_('Аудіокнига') + ' · ' + (work.get('short_title') or work['title']),
                           page_key='reading', book=book, player=player,
                           back_url=url_for('langsites.work_page', slug=site.slug, work_slug=work_slug),
                           **_common(site))


@langsites.route(_PREFIX + '/reading/<work_slug>/listen/<int:number>.json')
def listen_text(slug, work_slug, number):
    site = _section(slug)
    found = audiobooks.text(site.code, work_slug, number, request.args.get('voice'))
    if found is None:
        abort(404)
    return jsonify(found)


@langsites.route(_PREFIX + '/reading/<work_slug>/<int:number>')
def read(slug, work_slug, number):
    from flaskblog.notes import books
    from flaskblog.reader import analysis, progress
    from flaskblog.reader.routes import book_config

    site = _section(slug)
    work = reading.shown_work(site.code, work_slug)
    if work is None:
        abort(404)
    text = reading.part(work, number)
    if text is None:
        abort(404)
    book = book_config(site.code, work_slug, text['chapter']) if work['kind'] == 'novel' else None
    explained = analysis.chapter(os.path.dirname(work['files'][number - 1]), number, text['paragraphs'],
                                 get_locale()) if work['kind'] == 'novel' else []
    own = books.section_book(site, work)
    return render_template('langsite_read.html', title=work.get('short_title') or work['title'],
                           page_key='reading', work=work, number=number, text=text,
                           total=len(work['files']), parts=work['parts'],
                           modes=books.modes(own, number, explained), place=progress.place(own, number),
                           exam_url=url_for('langsites.exam_page', slug=slug, work_slug=work_slug) if explained else None,
                           audiobook=audiobooks.available(site.code, work_slug),
                           panel_config=dict(_panel_config(site, 'read'), book=book), **_common(site))


@langsites.route(_PREFIX + '/text/pdf', methods=['POST'])
@saving.needs_login
def own_pdf(slug):
    from flaskblog.reader.routes import read_pdf

    return read_pdf(_section(slug).code)


@langsites.route(_PREFIX + '/text')
def text_page(slug):
    from flaskblog.reader.routes import pdf_config

    site = _section(slug)
    content = sections_content.load(site.code, get_locale())
    pdf = pdf_config(url_for('langsites.own_pdf', slug=site.slug))
    return render_template('langsite_text.html', title=_('Робота з текстом'), page_key='text',
                           example=content.get('text_example', ''), pdf=pdf,
                           panel_config=dict(_panel_config(site), example=content.get('text_example', ''), pdf=pdf),
                           **_common(site))


_EXAMPLE_VERBS = {
    'uk': ('бути', 'мати', 'читати', 'написати', 'говорити', 'іти'),
    'en': ('be', 'have', 'go', 'take', 'write', 'think'),
    'es': ('ser', 'estar', 'tener', 'ir', 'hablar', 'comer', 'vivir'),
    'fr': ('être', 'avoir', 'aller', 'faire', 'parler', 'finir', 'prendre'),
    'de': ('sein', 'haben', 'werden', 'gehen', 'machen', 'sprechen', 'fahren'),
}


def _similar_verbs(site, query):
    """Verbs that begin like a word that is not one: with all its letters, or
    with the most of them."""
    for length in range(len(query), 1, -1):
        found = conjugator.suggestions(site.code, query[:length], 5)
        if found:
            return found
    return []


@langsites.route(_PREFIX + '/conjugator/verbs')
def conjugator_verbs(slug):
    """Infinitives starting with ``?q=``, like main.api_verbs."""
    return jsonify(verbs=conjugator.suggestions(_section(slug).code, (request.args.get('q') or '')[:60]))


@langsites.route(_PREFIX + '/conjugator')
def conjugator_page(slug):
    site = _section(slug)
    query = (request.args.get('verb') or '').strip()[:60]
    result = conjugator.conjugate(site.code, query) if query else None
    moods = []
    if result:
        for table in result['tables']:
            mood, _sep, tense = table['title'].partition(' · ')
            if not tense:
                mood, tense = '', table['title']
            if not moods or moods[-1][0] != mood:
                moods.append((mood, []))
            moods[-1][1].append(dict(table, title=tense))
    entries = dictionary.lookup(site.code, result['k']) if result else []
    content = sections_content.load(site.code, get_locale())
    return render_template('langsite_conjugator.html', title=_('Дієвідміна'), page_key='conjugator',
                           query=query, result=result, moods=moods, languages=_languages(site),
                           entries=[entry for entry in entries if entry['pos'] == 'verb'][:1],
                           examples=_EXAMPLE_VERBS.get(site.code, ()), available=conjugator.available(site.code),
                           suggestions=_similar_verbs(site, query) if query and not result else (),
                           saved=_saved_terms(site), action_form=ActionForm(),
                           items=content.get('conjugator', ()), explained_in=content.get('explained_in', 'uk'),
                           **_common(site))


_LESSON_PAGES = 'grammar,vocabulary,phonetics,writing,course'
# Topics with an order of their own; the others come in the order of the course.
_TOPICS = {'phonetics': SECTION_ORDER}


def _summary(item):
    """A lesson's line in the list: its own summary, or the first sentence
    of its explanation."""
    if item.get('summary'):
        return item['summary']
    text = (item.get('paragraphs') or [''])[0]
    sentence = re.split(r'(?<=[.!?])\s', text, maxsplit=1)[0]
    return sentence if len(sentence) <= 160 else sentence[:157].rsplit(' ', 1)[0] + '…'


def _trainer_url(site, page, slug=None):
    """The section's pronunciation trainer, from its phonetics pages, when it has one."""
    if page != 'phonetics' or not features.enabled('phonetics_trainer') or not section_trainer.available(site.code):
        return None
    if slug is not None and slug not in section_trainer.data(site.code)['units']:
        return None
    return url_for('langsites.trainer_page', slug=site.slug, _anchor=slug)


@langsites.route(_PREFIX + '/phonetics/trainer')
def trainer_page(slug):
    site = _section(slug)
    if not features.enabled('phonetics_trainer') or not section_trainer.available(site.code):
        abort(404)
    units = section_trainer.units(site.code, get_locale())
    return render_template('langsite_trainer.html', title=_('Тренажер вимови'), page_key='phonetics',
                           page_name=_('Фонетика'), units=units,
                           lesson_urls={unit['slug']: url_for('langsites.lesson', slug=site.slug, page='phonetics',
                                                              number=unit['number']) for unit in units},
                           per_round=section_trainer.QUESTIONS_PER_ROUND, setup=section_trainer.setup(site.code),
                           **_common(site))


@langsites.route(_PREFIX + '/tongue-twisters')
def tongue_twisters(slug):
    site = _section(slug)
    if not _ready(site, 'tongue-twisters'):
        abort(404)
    items = sections_content.load(site.code, get_locale()).get('phonetics', ())
    lessons = {}
    for number, item in enumerate(items, 1):
        # A lesson only in Ukrainian goes by its number on the other pages.
        foreign = item['explained_in'] == 'uk' and get_locale() != 'uk'
        lessons[twisters.lesson_key(item)] = (
            number if foreign else item['title'],
            url_for('langsites.lesson', slug=site.slug, page='phonetics', number=number))
    return render_template('langsite_twisters.html', title=_('Скоромовки'), page_key='tongue-twisters',
                           **twisters.page(site.code, lessons), **_common(site))


@langsites.route(_PREFIX + '/<any({}):page>'.format(_LESSON_PAGES))
def content_page(slug, page):
    site = _section(slug)
    if page in _OPTIONAL and not _ready(site, page):
        abort(404)
    content = sections_content.load(site.code, get_locale())
    name = next(_(label) for key, label, _icon in PAGES if key == page)
    items = content.get(page, ())
    explained_in = content.get('explained_in', 'uk')
    rows = [lesson_list.row(number, url_for('langsites.lesson', slug=site.slug, page=page, number=number),
                            item['title'], _summary(item), item.get('section'), item.get('level'),
                            item.get('explained_in') or explained_in)
            for number, item in enumerate(items, 1)]
    return render_template('langsite_content.html', title=name, page_key=page, page_name=name,
                           total=len(items), lessons=lesson_list.arrange(rows, _TOPICS.get(page, ())),
                           trainer_url=_trainer_url(site, page), 
                           pdf_choices=lesson_list.pdf_choices([item.get('level') for item in items]),
                           hand=_hand() if page == 'writing' else None, **_common(site))


@langsites.route(_PREFIX + '/<any({}):page>/<int:number>'.format(_LESSON_PAGES))
def lesson(slug, page, number):
    """One lesson of the grammar, vocabulary, phonetics or course of a section."""
    site = _section(slug)
    content = sections_content.load(site.code, get_locale())
    items = content.get(page, ())
    if not 1 <= number <= len(items):
        abort(404)
    name = next(_(label) for key, label, _icon in PAGES if key == page)
    item = items[number - 1]
    return render_template('langsite_lesson.html', title='{} · {}'.format(item['title'], name),
                           page_key=page, page_name=name, item=item, items=items, number=number,
                           icons=sections_content.icons(), strokes=strokes, hands=hands,
                           hand=_hand() if (item.get('sheet') or {}).get('style') == 'hand' else None,
                           explained_in=item['explained_in'], show_answers=request.args.get('answers') == '1',
                           trainer_url=_trainer_url(site, page, item.get('slug', '')),
                           twisters=(twisters.of_lesson(twisters.lesson_key(item), site.code)
                                     if page == 'phonetics' and features.enabled('tongue_twisters') else []),
                           **_common(site))
