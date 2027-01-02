"""/suggest: anyone logged in proposes a book, a video, a lesson or anything
else for the site and sees what became of their proposals; /suggestions: the
editors accept or reject them. Lessons also take reports of a mistake
(templates/partials/report_box.html): the same thing of another kind.

The editors' list is a page of the site, not of the admin panel, because the
main site has no panel. Lessons and lists carry a small form of their own
(templates/partials/suggest_box.html), which posts here too. Accepting publishes nothing: it tells the person that
the idea was taken, the material itself is added as always.
"""

from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import SiteSuggestion, WordSuggestion
from flaskblog.permissions import is_admin
from flaskblog.suggestions.forms import KINDS, MISTAKE, MISTAKE_KIND, SuggestionForm
from flaskblog.vocabulary.forms import ActionForm

suggestions = Blueprint('suggestions', __name__)

PER_DAY = 20  # of one person: enough for anyone, too few for spam
MISTAKES_PER_DAY = 100  # a careful reader finds many in a day, and that is good
PER_PAGE = 50
ACTIONS = {'accept': SiteSuggestion.ACCEPTED, 'reject': SiteSuggestion.REJECTED,
           'reopen': SiteSuggestion.OPEN}


@suggestions.app_context_processor
def inject_suggestions():
    def open_suggestions():
        """How many wait for an editor (the number in their menu)."""
        return SiteSuggestion.query.filter_by(status=SiteSuggestion.OPEN).count()

    def open_words():
        return WordSuggestion.query.filter_by(status=WordSuggestion.OPEN).count()
    return {'open_suggestions': open_suggestions, 'open_words': open_words, 'suggestion_kinds': KINDS, 'suggestion_token': generate_csrf}


def _labels():
    return {
        'kinds': dict(KINDS + (MISTAKE_KIND,)),
        'languages': {site.code: site.name for site in sites.SITES},
        'statuses': {SiteSuggestion.OPEN: _('На розгляді'), SiteSuggestion.ACCEPTED: _('Прийнято'),
                     SiteSuggestion.REJECTED: _('Відхилено')},
        # What became of a reported mistake is said in other words.
        'mistake_statuses': {SiteSuggestion.OPEN: _('На розгляді'), SiteSuggestion.ACCEPTED: _('Виправлено'),
                             SiteSuggestion.REJECTED: _('Не помилка')},
    }


def _section():
    """The language section the visitor came from (?section=), or None."""
    site = sites.BY_SLUG.get(request.args.get('section'))
    if site is None or site is sites.DEFAULT or not (sites.shown(site) or is_admin()):
        return None
    return site


def _box_answer(form, message=None, saved=False):
    """What static/suggest-box.js shows in the lesson. A form open for over
    an hour gets a fresh token, and the script sends it once more."""
    if saved:
        return jsonify(ok=True, message=message)
    if form.errors.get('csrf_token'):
        return jsonify(ok=False, token=generate_csrf(), message=_(
            'Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.')), 400
    return jsonify(ok=False, message=message or next(iter(form.errors.values()))[0]), 400


@suggestions.route('/suggest', methods=['GET', 'POST'])
@login_required
def suggest():
    section = _section()
    form = SuggestionForm()
    mistake = request.form.get('kind') == MISTAKE
    if mistake:
        form.kind.choices = [MISTAKE_KIND]
    in_box = request.method == 'POST' and request.accept_mimetypes.best == 'application/json'
    form.lang.choices = [('', _('Для всього сайту'))] + [
        (site.code, site.name) for site in sites.SITES if sites.shown(site) or site is section]
    if request.method == 'GET':
        form.lang.data = (section or sites.DEFAULT).code
    if form.validate_on_submit():
        since = datetime.utcnow() - timedelta(days=1)
        sent = SiteSuggestion.query.filter(SiteSuggestion.user_id == current_user.id,
                                           (SiteSuggestion.kind == MISTAKE) == mistake,
                                           SiteSuggestion.created_at > since).count()
        if sent >= (MISTAKES_PER_DAY if mistake else PER_DAY):
            message = (_('Забагато повідомлень за день. Спробуйте завтра.') if mistake
                       else _('Забагато пропозицій за день. Спробуйте завтра.'))
            if in_box:
                return _box_answer(form, message)
            flash(message, 'warning')
        else:
            db.session.add(SiteSuggestion(
                user_id=current_user.id, kind=form.kind.data, lang=form.lang.data or None,
                title=form.title.data, link=form.link.data or None, page=form.page.data,
                details=form.details.data or None))
            db.session.commit()
            message = (_('Дякуємо! Ми перевіримо й виправимо.') if mistake
                       else _('Дякуємо! Ми розглянемо вашу пропозицію.'))
            if in_box:
                return _box_answer(form, message, saved=True)
            flash(message, 'success')
            return redirect(form.page.data or url_for('suggestions.suggest', section=section.slug if section else None))
    elif in_box:
        return _box_answer(form)
    elif form.errors.get('csrf_token'):
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
    context = {}
    if section:
        from flaskblog.langsites.routes import _common
        context = _common(section)
    own = (SiteSuggestion.query.filter_by(user_id=current_user.id)
           .order_by(SiteSuggestion.id.desc()).limit(PER_PAGE).all())
    return render_template('suggest.html', title=_('Запропонувати матеріал'), form=form, own=own,
                           **_labels(), **context)


@suggestions.route('/suggestions')
@login_required
def review():
    if not is_admin():
        abort(403)
    labels = _labels()
    status = request.args.get('status')
    if status not in labels['statuses']:
        status = SiteSuggestion.OPEN
    page = (SiteSuggestion.query.filter_by(status=status).order_by(SiteSuggestion.id.desc())
            .paginate(page=request.args.get('page', 1, type=int), per_page=PER_PAGE, error_out=False))
    return render_template('suggestions.html', title=_('Пропозиції та помилки'), page=page, status=status,
                           form=ActionForm(), **labels)


@suggestions.route('/suggestions/<int:suggestion_id>/<any(accept, reject, reopen):action>', methods=['POST'])
@login_required
def decide(suggestion_id, action):
    if not is_admin():
        abort(403)
    suggestion = db.session.get(SiteSuggestion, suggestion_id)
    if suggestion is None:
        abort(404)
    back = suggestion.status
    if ActionForm().validate_on_submit():
        suggestion.status = ACTIONS[action]
        db.session.commit()
    else:
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
    return redirect(url_for('suggestions.review', status=back))


from flaskblog.suggestions import words  # noqa: E402,F401  (its pages are of this blueprint)
