from flask import (Blueprint, abort, jsonify, redirect, render_template,
                   request, session, url_for)
from flask_login import current_user
from flask_sqlalchemy.pagination import Pagination

from flaskblog import db, features, language_home, sites
from flaskblog import updates as news
from flaskblog.i18n import gettext as _, plural
from flaskblog.conjugation import get_service
from flaskblog.conjugation.labels import (
    error_message,
    ordered_moods,
    person_labels,
    tense_label,
)
from flaskblog.main import faq as faq_content
from flaskblog.main import privacy as privacy_content
from flaskblog.main import terms as terms_content
from flaskblog.phonetics.service import load_lessons
from flaskblog.models import (Announcement, GrammarUnit, Post, UserWord, Word)
from flaskblog.permissions import is_admin
from flaskblog.vocabulary import varieties
from flaskblog.vocabulary.constants import part_of_speech_label
from flaskblog.vocabulary.forms import ActionForm

main = Blueprint('main', __name__)

# Verbs offered as examples under the conjugator's search box.
SUGGESTED_VERBS = ('ser', 'tenir', 'fer', 'anar', 'parlar', 'saber', 'viure', 'voler')


@main.route("/")
@main.route("/home")
def home():
    """The page for every language; the Catalan home where there is only Catalan."""
    if sites.many_languages():
        languages = sorted(sites.enabled_sites(), key=lambda site: site.native.casefold())
        return render_template('start.html', languages=languages,
                               last=next((site for site in languages if site.slug == session.get('section')), None),
                               seo_title='LangWave – ' + _('Оберіть мову, яку хочете вивчати'))
    return _catalan_home()


@main.route("/catalan/")
def catalan():
    if not sites.many_languages():
        return redirect(url_for('main.home'))
    return _catalan_home()


def _catalan_home():
    card = language_home.card
    units, words = GrammarUnit.query.count(), Word.query.count()
    levels = {level for level, in db.session.query(GrammarUnit.level).distinct()}
    cards = [
        card('grammar', _('Граматика'), 'grammar', url_for('grammar.index'),
             plural(units, ('юніт', 'юніти', 'юнітів'), ('unit', 'units')) if units else '',
             about=language_home.about_grammar(levels)),
        card('dictionary', _('Словник'), 'dictionary', url_for('vocabulary.dictionary'),
             plural(words, ('слово', 'слова', 'слів'), ('word', 'words')) if words else ''),
        card('conjugator', _('Дієвідміна'), 'conjugator', url_for('main.conjugator'), _('понад 8 000 дієслів')),
        card('phonetics', _('Фонетика'), 'phonetics', url_for('phonetics.index'),
             plural(len(load_lessons()), ('урок', 'уроки', 'уроків'), ('lesson', 'lessons'))),
    ]
    # The parts that can be switched off, as in the menu (layout.html).
    for feature, key, name, icon, endpoint in (
            ('tongue_twisters', 'tongue-twisters', _('Скоромовки'), 'tongue-twisters', 'phonetics.tongue_twisters'),
            ('course_c1', 'course', _('Курс C1/C2'), 'course', 'course.index'),
            ('reader', 'text', _('Текст'), 'text', 'reader.index'),
            ('reading', 'reading', _('Читання'), 'book', 'reader.library'),
            ('translator', 'translator', _('Перекладач'), 'translator', 'translator.index')):
        if features.enabled(feature):
            about = _('Рівні C1 і C2: теми програми, сталі вислови, стаття й монолог.') if key == 'course' else None
            cards.append(card(key, name, icon, url_for(endpoint), about=about))
    return render_template('language_home.html', **language_home.page('ca', sites.DEFAULT.native, cards))


@main.route("/lessons")
def lessons():
    page = request.args.get('page', 1, type=int)
    posts = Post.query.order_by(Post.date_posted).paginate(page=page, per_page=6)
    return render_template('lessons.html', title=_('Уроки'), posts=posts)


@main.route('/privacy')
def privacy():
    return render_template('privacy.html', title=_('Політика приватності'),
                           sections=privacy_content.sections(),
                           updated='.'.join(reversed(privacy_content.UPDATED.split('-'))))


@main.route('/terms')
def terms():
    return render_template('terms.html', title=_('Умови користування'),
                           sections=terms_content.sections(),
                           updated='.'.join(reversed(terms_content.UPDATED.split('-'))))


@main.route("/faq")
def faq():
    if not features.enabled('faq'):
        abort(404)
    sections = faq_content.sections()
    return render_template(
        'faq.html',
        title=_('Часті запитання'),
        sections=sections,
        support_email=faq_content.SUPPORT_EMAIL,
        structured_data=[faq_content.structured_data(sections)],
    )


@main.route("/announcements")
def announcements():
    announcements = Announcement.query.order_by(Announcement.date_posted.desc())
    return render_template(
        'announcements.html', announcements=announcements, title='Announcements'
    )


class _FeedPage(Pagination):
    """One page of a list that is already in memory."""

    def __init__(self, entries, **kwargs):
        super().__init__(entries=entries, **kwargs)

    def _query_items(self):
        return self._query_args['entries'][self._query_offset:self._query_offset + self.per_page]

    def _query_count(self):
        return len(self._query_args['entries'])


@main.route("/updates")
def updates():
    """The news feed: the important news, and for the editors every change
    (``?view=news`` shows them what visitors see)."""
    editor = is_admin()
    everything = editor and request.args.get('view') != 'news'
    entries = news.feed(everything)
    page = request.args.get('page', 1, type=int)
    pages = _FeedPage(entries, page=page, per_page=news.PER_PAGE)
    return render_template('updates.html', title=_('Новини'), pages=pages,
                           editor=editor, everything=everything)


def _dictionary_entry(infinitive):
    """The dictionary entry for a verb, so its translation can be shown."""
    if not infinitive:
        return None
    return Word.query.filter(db.func.lower(Word.term) == infinitive.lower()).first()


def _is_saved(word):
    """Whether the current user already has *word* in their own dictionary."""
    if word is None or not current_user.is_authenticated:
        return False
    return (
        UserWord.query.filter_by(user_id=current_user.id, word_id=word.id).first()
        is not None
    )


@main.route('/conjugator', methods=['GET', 'POST'])
def conjugator():
    """Conjugate a Catalan verb.

    Accepts the verb from the form or from the query string, so a
    conjugation can be linked to (``/conjugator?verb=parlar``).
    """
    query = (request.values.get('verb') or '').strip()
    result = get_service().conjugate(query) if query else None
    message = error_message(result.error) if result and not result.ok else None

    word = _dictionary_entry(result.infinitive) if result and result.ok else None
    verb_variety, verb_central, verb_source = _variety(word, result)

    return render_template(
        'conjugator.html',
        title=_('Дієвідміна'),
        query=query,
        result=result,
        error_message=message,
        word=word,
        word_is_saved=_is_saved(word),
        verb_variety=verb_variety,
        verb_central=verb_central,
        verb_variety_source=verb_source,
        action_form=ActionForm(),
        suggested_verbs=SUGGESTED_VERBS,
        ordered_moods=ordered_moods,
        tense_label=tense_label,
        person_labels=person_labels,
        part_of_speech_label=part_of_speech_label,
    )


def _variety(word, result):
    """(codes, central alternative, source) when the verb is not Central Catalan."""
    if word is not None and word.variety_codes:
        return word.variety_codes, word.central_alternative, word.variety_source
    if result is None or not result.ok:
        return (), None, None
    entry = varieties.load().get(result.infinitive) or {}
    return varieties.parse_codes(entry.get('variety')), entry.get('central'), entry.get('source')


@main.route('/api/verbs')
def api_verbs():
    """Infinitives starting with ``?q=``, for the conjugator's suggestions."""
    prefix = (request.args.get('q') or '').strip()
    limit = min(request.args.get('limit', 8, type=int) or 8, 20)
    verbs = get_service().autocomplete(prefix, limit=limit) if prefix else []
    return jsonify(verbs=verbs)
