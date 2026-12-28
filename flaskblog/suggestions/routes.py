"""/suggest: anyone logged in proposes a book, a video, a lesson or anything
else for the site and sees what became of their proposals; /suggestions: the
editors accept or reject them.

The editors' list is a page of the site, not of the admin panel, because the
main site has no panel. Accepting publishes nothing: it tells the person that
the idea was taken, the material itself is added as always.
"""

from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from flaskblog import db, sites
from flaskblog.i18n import gettext as _
from flaskblog.models import SiteSuggestion
from flaskblog.permissions import is_admin
from flaskblog.suggestions.forms import KINDS, SuggestionForm
from flaskblog.vocabulary.forms import ActionForm

suggestions = Blueprint('suggestions', __name__)

PER_DAY = 20  # of one person: enough for anyone, too few for spam
PER_PAGE = 50
ACTIONS = {'accept': SiteSuggestion.ACCEPTED, 'reject': SiteSuggestion.REJECTED,
           'reopen': SiteSuggestion.OPEN}


@suggestions.app_context_processor
def inject_suggestions():
    def open_suggestions():
        """How many wait for an editor (the number in their menu)."""
        return SiteSuggestion.query.filter_by(status=SiteSuggestion.OPEN).count()
    return {'open_suggestions': open_suggestions}


def _labels():
    return {
        'kinds': dict(KINDS),
        'languages': {site.code: site.name for site in sites.SITES},
        'statuses': {SiteSuggestion.OPEN: _('На розгляді'), SiteSuggestion.ACCEPTED: _('Прийнято'),
                     SiteSuggestion.REJECTED: _('Відхилено')},
    }


def _section():
    """The language section the visitor came from (?section=), or None."""
    site = sites.BY_SLUG.get(request.args.get('section'))
    if site is None or site is sites.DEFAULT or not (sites.shown(site) or is_admin()):
        return None
    return site


@suggestions.route('/suggest', methods=['GET', 'POST'])
@login_required
def suggest():
    section = _section()
    form = SuggestionForm()
    form.lang.choices = [('', _('Для всього сайту'))] + [
        (site.code, site.name) for site in sites.SITES if sites.shown(site) or site is section]
    if request.method == 'GET':
        form.lang.data = (section or sites.DEFAULT).code
    if form.validate_on_submit():
        since = datetime.utcnow() - timedelta(days=1)
        sent = SiteSuggestion.query.filter(SiteSuggestion.user_id == current_user.id,
                                           SiteSuggestion.created_at > since).count()
        if sent >= PER_DAY:
            flash(_('Забагато пропозицій за день. Спробуйте завтра.'), 'warning')
        else:
            db.session.add(SiteSuggestion(
                user_id=current_user.id, kind=form.kind.data, lang=form.lang.data or None,
                title=form.title.data, link=form.link.data or None, details=form.details.data or None))
            db.session.commit()
            flash(_('Дякуємо! Ми розглянемо вашу пропозицію.'), 'success')
            return redirect(url_for('suggestions.suggest', section=section.slug if section else None))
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
    return render_template('suggestions.html', title=_('Пропозиції матеріалів'), page=page, status=status,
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
