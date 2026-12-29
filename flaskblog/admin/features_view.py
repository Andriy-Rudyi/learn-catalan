"""/admin/features/: the editor switches parts of the site on and off
(flaskblog/features.py). A plain form per switch, with the site's CSRF token
(ActionForm); the switch acts on this site only."""

from flask import abort, current_app, flash, redirect, request, url_for
from flask_admin import BaseView, expose
from flask_login import current_user

from flaskblog import features
from flaskblog.i18n import gettext as _
from flaskblog.permissions import is_admin
from flaskblog.vocabulary.forms import ActionForm

STATES = {'on': True, 'off': False, 'setting': None}


class FeaturesView(BaseView):

    def is_accessible(self):
        return is_admin()

    def inaccessible_callback(self, name, **kwargs):
        abort(403)

    @expose('/', methods=['GET', 'POST'])
    def index(self):
        form = ActionForm()
        if request.method == 'POST':
            key = request.form.get('key')
            state = request.form.get('state')
            if key not in features.BY_KEY or state not in STATES:
                abort(400)
            if not form.validate_on_submit():
                flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
            else:
                features.set_override(key, STATES[state], current_user)
                label = _(features.BY_KEY[key].label)
                flash({'on': _('«{part}» увімкнено.', part=label), 'off': _('«{part}» вимкнено.', part=label),
                       'setting': _('«{part}»: знову як у налаштуваннях.', part=label)}[state], 'success')
            return redirect(url_for('.index'))
        return self.render('admin/features.html', rows=features.describe(), form=form,
                           test_site=current_app.config.get('TEST_SITE'))
