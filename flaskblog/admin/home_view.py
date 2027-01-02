"""/admin/: what waits for an editor, and every page of the panel with the
number of its records, in the groups of the menu (routes.GROUPS)."""

from flask import url_for
from flask_admin import AdminIndexView, expose

from flaskblog import db, features
from flaskblog.admin.panel import PanelView
from flaskblog.i18n import gettext as _
from flaskblog.permissions import is_admin


def _waiting():
    """What people sent and an editor has to look at; the pages themselves
    are on the site, not in the panel."""
    from flaskblog.models import SiteSuggestion, TeacherProfile, TranslationSuggestion, WordSuggestion

    def count(model, status):
        return db.session.query(db.func.count(model.id)).filter(model.status == status).scalar()

    found = [
        {'name': _('Пропозиції та помилки'), 'url': url_for('suggestions.review'),
         'count': count(SiteSuggestion, SiteSuggestion.OPEN)},
        {'name': _('Слова для словників'), 'url': url_for('suggestions.words'),
         'count': count(WordSuggestion, WordSuggestion.OPEN)},
        {'name': _('Пропозиції перекладів'), 'url': url_for('translate.index'),
         'count': count(TranslationSuggestion, TranslationSuggestion.OPEN)},
    ]
    if features.enabled('teachers'):
        found.append({'name': _('Перевірка анкет'), 'url': url_for('teachers.review'),
                      'count': count(TeacherProfile, TeacherProfile.PENDING)})
    return found


class HomeView(AdminIndexView):

    def is_accessible(self):
        return is_admin()

    @expose('/')
    def index(self):
        counts = {view.endpoint: view.get_count_query().scalar()
                  for view in self.admin._views if isinstance(view, PanelView)}
        return self.render('admin/index.html', waiting=_waiting(), counts=counts)
