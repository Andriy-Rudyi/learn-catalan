"""The shared dictionary and everyone's personal word list."""

from datetime import date, datetime

from flask import (Blueprint, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from flask_login import current_user, login_required

from flaskblog import db, features
from flaskblog.i18n import get_locale, gettext as _, plural
from flaskblog.conjugation import get_service as get_conjugation_service
from flaskblog.models import UserWord, Word
from flaskblog.permissions import is_admin
from flaskblog.vocabulary import dacco, review, saving, senses, service, transcription, varieties
from flaskblog.vocabulary.constants import (
    gender_label,
    level_label,
    part_of_speech_label,
    topic_label,
)
from flaskblog.vocabulary.forms import (
    ActionForm,
    ReviewForm,
    UserWordForm,
    UserWordNoteForm,
    WordForm,
    WordImportForm,
    WordSearchForm,
)

vocabulary = Blueprint('vocabulary', __name__)

WORDS_PER_PAGE = 24


@vocabulary.app_context_processor
def inject_labels():
    """Helpers used by the dictionary templates."""
    return {
        'is_admin': is_admin,
        'topic_label': topic_label,
        'level_label': level_label,
        'part_of_speech_label': part_of_speech_label,
        'gender_label': gender_label,
        'variety_label': varieties.variety_label,
        'dacco_pos': dacco.site_pos,
        'dacco_gender': dacco.gender_text,
    }


def _admin_only():
    if not is_admin():
        abort(403)


def _saved_word_ids():
    """Ids of the shared words the current user already saved."""
    if not current_user.is_authenticated:
        return set()
    rows = (
        db.session.query(UserWord.word_id)
        .filter(UserWord.user_id == current_user.id, UserWord.word_id.isnot(None))
        .all()
    )
    return {row[0] for row in rows}


@vocabulary.route('/dictionary')
def dictionary():
    form = WordSearchForm(request.args, meta={'csrf': False})
    page = request.args.get('page', 1, type=int)
    query, similar = service.search_with_fallback(
        query_text=form.q.data,
        topic=form.topic.data,
        level=form.level.data,
        part_of_speech=form.part_of_speech.data,
        variety=form.variety.data,
    )
    words = query.paginate(page=page, per_page=WORDS_PER_PAGE)
    # A typo, maybe: nothing found, or only through the word's first
    # letters ("pomma" -> "pom..."), not through its dictionary form.
    text = (form.q.data or '').strip()
    typo = page == 1 and text and (
        not words.total or (similar and text.lower().startswith(similar.lower())))

    return render_template(
        'dictionary.html',
        title=_('Словник'),
        form=form,
        words=words,
        similar=similar,
        close_words=service.close_words(text) if typo else [],
        base_words=service.base_words(form.q.data) if page == 1 else [],
        total=Word.query.count(),
        saved_word_ids=_saved_word_ids(),
        action_form=ActionForm(),
    )


@vocabulary.route('/api/words')
def api_words():
    """Up to 8 dictionary words for ?q=, for search suggestions: Catalan
    words starting with it, then words translated by a word starting with it."""
    query = (request.args.get('q') or '').strip()
    if len(query) < 2:
        return jsonify(words=[])
    words = service.suggestions(query)
    return jsonify(words=[
        {'term': w.term, 'translation': w.t_translation(),
         'url': url_for('vocabulary.word', slug=w.slug)}
        for w in words
    ])


@vocabulary.route('/dictionary/<string:slug>')
def word(slug):
    word = service.shown(Word.query).filter_by(slug=slug).first_or_404()
    conjugable = bool(word.is_verb and get_conjugation_service().is_known_verb(word.term))
    meanings = None
    if features.enabled('senses') and len(word.senses) > 1:
        meanings = senses.meanings(word, get_locale())
    return render_template(
        'word.html',
        title=word.term,
        word=word,
        meanings=meanings,
        transcription=transcription.for_word(word),
        draft_meaning=any(entry is not None and not entry.reviewed for entry, _hint in meanings or ()),
        conjugable=conjugable,
        dacco=dacco.lookup(word.term) if features.enabled('dacco') else [],
        saved_word_ids=_saved_word_ids(),
        action_form=ActionForm(),
    )


def _form_translations(form):
    """The Ukrainian and English fields of the editor's form."""
    return {
        'uk': {'translation': form.translation.data, 'example': form.example_uk.data,
               'notes': form.notes.data},
        'en': {'translation': form.translation_en.data, 'example': form.example_en.data,
               'notes': form.notes_en.data},
    }


@vocabulary.route('/dictionary/new', methods=['GET', 'POST'])
@login_required
def new_word():
    _admin_only()
    form = WordForm()
    if form.validate_on_submit():
        word = Word(
            term=form.term.data.strip(),
            part_of_speech=form.part_of_speech.data or None,
            gender=form.gender.data or None,
            pronunciation=form.pronunciation.data or None,
            topic=form.topic.data or None,
            level=form.level.data or None,
            example_ca=form.example_ca.data or None,
            user_id=current_user.id,
        )
        word.slug = service.unique_slug(word.term)
        service.save_translations(word, _form_translations(form))
        db.session.add(word)
        db.session.commit()
        flash(_('Слово додано до словника.'), 'success')
        return redirect(url_for('vocabulary.word', slug=word.slug))
    return render_template(
        'word_form.html', title=_('Нове слово'), form=form, legend=_('Нове слово')
    )


@vocabulary.route('/dictionary/<string:slug>/edit', methods=['GET', 'POST'])
@login_required
def edit_word(slug):
    _admin_only()
    word = Word.query.filter_by(slug=slug).first_or_404()
    form = WordForm(obj=word)
    if form.validate_on_submit():
        word.term = form.term.data.strip()
        word.part_of_speech = form.part_of_speech.data or None
        word.gender = form.gender.data or None
        word.pronunciation = form.pronunciation.data or None
        word.topic = form.topic.data or None
        word.level = form.level.data or None
        word.example_ca = form.example_ca.data or None
        service.save_translations(word, _form_translations(form))
        db.session.commit()
        flash(_('Слово оновлено.'), 'success')
        return redirect(url_for('vocabulary.word', slug=word.slug))
    return render_template(
        'word_form.html',
        title=_('Редагувати слово'),
        form=form,
        legend=_('Редагувати слово'),
        word=word,
    )


@vocabulary.route('/dictionary/<string:slug>/delete', methods=['POST'])
@login_required
def delete_word(slug):
    _admin_only()
    word = Word.query.filter_by(slug=slug).first_or_404()
    db.session.delete(word)
    db.session.commit()
    flash(_('Слово видалено.'), 'success')
    return redirect(url_for('vocabulary.dictionary'))


@vocabulary.route('/dictionary/import', methods=['GET', 'POST'])
@login_required
def import_words():
    """Upload a CSV, or load the dictionary bundled with the project."""
    _admin_only()
    form = WordImportForm()
    update_existing = request.form.get('update_existing') == 'on'

    if form.validate_on_submit():
        rows = service.read_rows(form.file.data.read())
        report = service.import_rows(
            rows, author=current_user, update_existing=update_existing
        )
        db.session.commit()
        _flash_report(report)
        return redirect(url_for('vocabulary.dictionary'))

    return render_template(
        'word_import.html',
        title=_('Імпорт словника'),
        form=form,
        seed_form=ActionForm(),
        total=Word.query.count(),
    )


@vocabulary.route('/dictionary/import/seed', methods=['POST'])
@login_required
def import_seed_words():
    _admin_only()
    form = ActionForm()
    if form.validate_on_submit():
        report = service.import_seed(author=current_user)
        db.session.commit()
        _flash_report(report)
    return redirect(url_for('vocabulary.dictionary'))


def _flash_report(report):
    flash(
        _('Імпорт завершено: додано {created}, оновлено {updated}, пропущено {skipped}.',
          created=report.created, updated=report.updated, skipped=report.skipped),
        'success',
    )
    for error in report.errors[:10]:
        flash(error, 'warning')


@vocabulary.route('/dictionary/export.csv')
def export_dictionary():
    csv_text = service.export_csv()
    return Response(
        csv_text,
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=learn-catalan-dictionary.csv'},
    )


# --- personal dictionary --------------------------------------------------


@vocabulary.route('/my-dictionary')
@login_required
def my_dictionary():
    status = request.args.get('status') or ''
    query = UserWord.query.filter_by(user_id=current_user.id, lang=None)
    if status in (UserWord.STATUS_LEARNING, UserWord.STATUS_KNOWN):
        query = query.filter(UserWord.status == status)
    items = query.order_by(UserWord.date_added.desc()).all()

    counts = service.user_word_counts(current_user.id)

    return render_template(
        'my_dictionary.html',
        title=_('Мій словник'),
        items=items,
        counts=counts,
        due=review.due_count(current_user.id, None, datetime.utcnow()),
        review_url=url_for('vocabulary.review_page'),
        status=status,
        form=UserWordForm(),
        note_form=UserWordNoteForm(),
        action_form=ActionForm(),
    )


@vocabulary.route('/dictionary/<string:slug>/save', methods=['POST'])
@saving.needs_login
def save_word(slug):
    """Add a shared dictionary word to the current user's list."""
    word = Word.query.filter_by(slug=slug).first_or_404()
    if not ActionForm().validate_on_submit():
        return saving.expired()

    existing = UserWord.query.filter_by(
        user_id=current_user.id, word_id=word.id
    ).first()
    if existing is None:
        db.session.add(UserWord(user_id=current_user.id, word_id=word.id, example=saving.example()))
        db.session.commit()
    return saving.answer(word.term, existing is None,
                         request.referrer or url_for('vocabulary.word', slug=slug))


@vocabulary.route('/my-dictionary/add', methods=['POST'])
@saving.needs_login
def add_my_word():
    """Add a word or a sentence of your own, which need not be in the shared
    dictionary; also from the word panel of a text."""
    back = url_for('vocabulary.my_dictionary')
    form = UserWordForm()
    if not form.validate_on_submit():
        return saving.form_refused(form, back)
    term = ' '.join(form.term.data.split())
    shared = Word.query.filter(db.func.lower(Word.term) == term.lower()).first()
    known = saving.has(term) or (shared is not None and UserWord.query.filter_by(
        user_id=current_user.id, word_id=shared.id).first() is not None)
    if not known:
        db.session.add(
            UserWord(
                user_id=current_user.id,
                word_id=shared.id if shared is not None else None,
                term=term,
                translation=form.translation.data.strip(),
                example=saving.example(),
                note=form.note.data or None,
            )
        )
        db.session.commit()
    return saving.answer(term, not known, back)


def _my_dictionary_of(item):
    """The "My dictionary" page an entry belongs to: the Catalan one, or
    that of its language section."""
    if item.lang:
        from flaskblog import sites
        site = next((site for site in sites.SECTIONS if site.code == item.lang), None)
        if site is not None:
            return url_for('langsites.my_dictionary', slug=site.slug)
    return url_for('vocabulary.my_dictionary')


def _own_word_or_404(item_id):
    item = UserWord.query.get_or_404(item_id)
    if item.user_id != current_user.id:
        abort(403)
    return item


@vocabulary.route('/my-dictionary/<int:item_id>/remove', methods=['POST'])
@login_required
def remove_my_word(item_id):
    item = _own_word_or_404(item_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    db.session.delete(item)
    db.session.commit()
    flash(_('Слово вилучено з вашого словника.'), 'success')
    return redirect(_my_dictionary_of(item))


@vocabulary.route('/my-dictionary/<int:item_id>/status', methods=['POST'])
@login_required
def toggle_my_word(item_id):
    """Switch a word between 'learning' and 'known'."""
    item = _own_word_or_404(item_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    if item.is_known:
        item.status = UserWord.STATUS_LEARNING
        review.reset(item)
    else:
        item.status = UserWord.STATUS_KNOWN
    db.session.commit()
    return redirect(request.referrer or _my_dictionary_of(item))


@vocabulary.route('/my-dictionary/<int:item_id>/note', methods=['POST'])
@login_required
def edit_my_note(item_id):
    item = _own_word_or_404(item_id)
    form = UserWordNoteForm()
    if form.validate_on_submit():
        item.note = form.note.data or None
        db.session.commit()
        flash(_('Нотатку збережено.'), 'success')
    return redirect(_my_dictionary_of(item))


# --- cards -------------------------------------------------------------------


def _cards_done(lang):
    """How many cards the person answered today in a row (since the last
    break), kept in the session: {lang: [date, count]}."""
    entry = session.get('cards', {}).get(lang or 'ca')
    return entry[1] if entry and entry[0] == date.today().isoformat() else 0


def _set_cards_done(lang, count):
    cards = dict(session.get('cards', {}))
    cards[lang or 'ca'] = [date.today().isoformat(), count]
    session['cards'] = cards


def render_cards(lang, **context):
    """The cards of the words of *lang* (None: Catalan): the next card, a
    break every review.SESSION_SIZE cards, or "all done". The caller passes
    ``links`` (``back``, ``review``), ``speak_lang`` and its page's context."""
    if not features.enabled('word_review'):
        abort(404)
    now = datetime.utcnow()
    if request.args.get('more'):
        _set_cards_done(lang, 0)
    done = _cards_done(lang)
    card = review.next_card(current_user.id, lang, now)
    pause = card is not None and done >= review.SESSION_SIZE
    next_due = review.next_due_at(current_user.id, lang) if card is None else None
    return render_template(
        'word_review.html', title=_('Картки'),
        card=None if pause else card, pause=pause, done=done,
        due=review.due_count(current_user.id, lang, now),
        learning_count=service.user_word_counts(current_user.id, lang=lang)['learning'],
        next_in_days=(next_due.date() - now.date()).days if next_due else None,
        intervals=review.intervals(card.box) if card is not None else None,
        form=ReviewForm(), **context)


@vocabulary.route('/my-dictionary/review')
@login_required
def review_page():
    return render_cards(
        None, speak_lang='ca',
        links={'back': url_for('vocabulary.my_dictionary'),
               'review': url_for('vocabulary.review_page')},
        item_url=lambda item: url_for('vocabulary.word', slug=item.word.slug) if item.word else None)


def _review_page(lang):
    """The cards of the words of *lang* (None: Catalan)."""
    if lang:
        from flaskblog import sites
        site = next((site for site in sites.SECTIONS if site.code == lang), None)
        if site is not None:
            return url_for('langsites.review', slug=site.slug)
    return url_for('vocabulary.review_page')


@vocabulary.route('/my-dictionary/reminder')
def review_reminder():
    """What the bell in the header says (static/popups.js):
    the languages with words to repeat, and in how many seconds to ask again;
    the new messages of those one reads a book with (reader/messages.py); for
    the editors, the new words people's texts have and the dictionaries do not.
    Empty for a visitor whose session is over: no redirect, the page asks by itself."""
    from flaskblog import sites
    from flaskblog.reader import messages
    from flaskblog.suggestions.words import news
    items, ask_in = [], None
    if features.enabled('word_review') and current_user.is_authenticated:
        now = datetime.utcnow()
        waiting, following = review.reminder(current_user.id, now)
        for site in sites.SITES:
            count = waiting.get(None if site.code == 'ca' else site.code)
            if count and (sites.shown(site) or is_admin()):
                items.append({
                    'name': str(site.name),
                    'code': site.code,
                    'count': count,
                    'text': plural(count, ('слово', 'слова', 'слів'), ('word', 'words')),
                    'url': _review_page(None if site.code == 'ca' else site.code),
                })
        if following is not None:
            ask_in = int((following - now).total_seconds()) + 1
    response = jsonify(items=items, ask_in=ask_in,
                       messages=messages.news() if current_user.is_authenticated else [],
                       **({'suggested': news()} if is_admin() else {}))
    response.headers['Cache-Control'] = 'no-store'
    return response


@vocabulary.route('/my-dictionary/<int:item_id>/review', methods=['POST'])
@login_required
def review_my_word(item_id):
    """The answer about one card; then the next card."""
    if not features.enabled('word_review'):
        abort(404)
    item = _own_word_or_404(item_id)
    form = ReviewForm()
    if not form.validate_on_submit():
        abort(400)
    review.answer(item, form.grade.data, datetime.utcnow())
    db.session.commit()
    _set_cards_done(item.lang, _cards_done(item.lang) + 1)
    return redirect(_review_page(item.lang))


@vocabulary.route('/my-dictionary/export.csv')
@login_required
def export_my_dictionary():
    items = (
        UserWord.query.filter_by(user_id=current_user.id, lang=None)
        .order_by(UserWord.date_added.desc())
        .all()
    )
    return Response(
        service.export_user_words_csv(items),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=my-dictionary.csv'},
    )
