"""/suggestions/words: the words that people's PDFs (reader/pdf.py) and notes
(notes/words.py) have and the site's dictionaries do not. The editors take or
refuse them, many at a time, and the bell in the header tells them of new ones.

A Catalan word taken is in the dictionary at once, with drafts of its
translations where Wiktionary has them (vocabulary/extra.py). The dictionaries
of the other languages are files of the project: their words wait under
"accepted" for whoever adds them there.
"""

from datetime import datetime

from flask import abort, flash, redirect, render_template, request, session, url_for
from flask_login import login_required

from flaskblog import db, sites
from flaskblog.i18n import gettext as _, plural
from flaskblog.models import Word, WordSuggestion
from flaskblog.permissions import is_admin
from flaskblog.suggestions.routes import suggestions
from flaskblog.vocabulary import extra
from flaskblog.vocabulary.forms import ActionForm

PER_PAGE = 100
ACTIONS = {'accept': WordSuggestion.ACCEPTED, 'reject': WordSuggestion.REJECTED, 'reopen': WordSuggestion.OPEN}
SEEN = 'words_seen'     # in the session: when the editor last opened the list


def _counts(*conditions):
    """{language code: how many words wait}."""
    return dict(db.session.query(WordSuggestion.lang, db.func.count(WordSuggestion.id))
                .filter(WordSuggestion.status == WordSuggestion.OPEN, *conditions).group_by(WordSuggestion.lang))


def news():
    """What the bell says to an editor (static/popups.js): a line for each
    language with words new since the list was last opened. It counts as one
    piece of news: a single book brings hundreds of words."""
    seen = session.get(SEEN)
    counts = _counts(*([WordSuggestion.first_seen > datetime.fromisoformat(seen)] if seen else []))
    return [{'name': str(site.name), 'code': site.code, 'count': 1,
             'text': plural(counts[site.code], ('слово', 'слова', 'слів'), ('word', 'words')),
             'url': url_for('suggestions.words', language=site.code)}
            for site in sites.SITES if counts.get(site.code)]


@suggestions.route('/suggestions/words')
@login_required
def words():
    if not is_admin():
        abort(403)
    statuses = {WordSuggestion.OPEN: _('На розгляді'), WordSuggestion.ACCEPTED: _('Прийнято'),
                WordSuggestion.REJECTED: _('Відхилено')}
    languages = {site.code: site.name for site in sites.SITES}
    status, lang = request.args.get('status'), request.args.get('language')
    status = status if status in statuses else WordSuggestion.OPEN
    lang = lang if lang in languages else None
    query = WordSuggestion.query.filter_by(status=status, **({'lang': lang} if lang else {}))
    page = (query.order_by(WordSuggestion.count.desc(), WordSuggestion.last_seen.desc(), WordSuggestion.id)
            .paginate(page=request.args.get('page', 1, type=int), per_page=PER_PAGE, error_out=False))
    catalan = [item.term for item in page.items if item.lang == 'ca']
    slugs = {word.term: word.slug for word in Word.query.filter(Word.term.in_(catalan))} if catalan else {}
    session[SEEN] = datetime.utcnow().isoformat()
    return render_template('suggested_words.html', title=_('Слова для словників'), page=page, status=status, lang=lang,
                           statuses=statuses, languages=languages, counts=_counts(), slugs=slugs, form=ActionForm())


@suggestions.route('/suggestions/words/<any(accept, reject, reopen):action>', methods=['POST'])
@login_required
def decide_words(action):
    if not is_admin():
        abort(403)
    back = redirect(url_for('suggestions.words', status=request.form.get('status'),
                            language=request.form.get('language') or None))
    if not ActionForm().validate_on_submit():
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        return back
    chosen = request.form.getlist('word', type=int)[:PER_PAGE]
    items = WordSuggestion.query.filter(WordSuggestion.id.in_(chosen)).all() if chosen else []
    if not items:
        flash(_('Позначте хоча б одне слово.'), 'warning')
        return back
    for item in items:
        item.status = ACTIONS[action]
    if action == 'accept':
        added = extra.import_words([item.term for item in items if item.lang == 'ca'])
        if added:
            flash(_('Додано до каталонського словника: {count}. Перевірте переклади.', count=added), 'success')
    db.session.commit()
    return back
