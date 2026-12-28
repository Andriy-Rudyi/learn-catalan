"""/account/ai-keys: someone's own API keys, for reading photos of notes,
translating selections (reader/ai.py) and the assistant (flaskblog/assistant).

A key is tried with a tiny request before it is kept, so that a mistyped one
is caught at once. The number of tries is limited (CHECKS_PER_HOUR), so that
the site cannot be used to test many keys.
"""

import time
from collections import defaultdict, deque

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from flaskblog import db, sites
from flaskblog.ai_keys import providers
from flaskblog.i18n import gettext as _
from flaskblog.models import UserAIKey
from flaskblog.permissions import is_admin
from flaskblog.vocabulary.forms import ActionForm

ai_keys = Blueprint('ai_keys', __name__)
CHECKS_PER_HOUR = 10
_checks = defaultdict(deque)  # user id -> times of their key checks (this process)


def _checked_too_often(user_id):
    now = time.monotonic()
    times = _checks[user_id]
    while times and now - times[0] > 3600:
        times.popleft()
    if len(times) >= CHECKS_PER_HOUR:
        return True
    times.append(now)
    return False


def _next_url():
    """Where to go back to: a page of this site only."""
    target = request.values.get('next') or ''
    if target.startswith('/') and not target.startswith('//') and '\\' not in target:
        return target
    return ''


def _section_context(back):
    """The header of the language section the visitor came from (the page
    is the same for every language), or none: the main site's."""
    first = back.split('/')[1] if back.startswith('/') else ''
    if not any(section.slug == first for section in sites.SECTIONS):
        return {}
    site = sites.BY_SLUG[first]
    if not sites.shown(site) and not is_admin():
        return {}
    from flaskblog.langsites.routes import _common
    return _common(site)


def problem_text(reason, key):
    """What went wrong with a key, for its owner."""
    name = providers.PROVIDERS.get(key.provider, {}).get('name', key.provider)
    if reason == 'key':
        return _('{name} не прийняв ваш ключ. Перевірте його або додайте новий.', name=name)
    if reason == 'credit':
        return _('На вашому ключі {name} закінчився ліміт або кошти.', name=name)
    if reason == 'long':
        return _('Сторінка вийшла задовгою для однієї відповіді {name}: сфотографуйте її частинами.', name=name)
    if reason == 'model':
        return _('Модель {model} ({name}) не впоралася: перевірте її назву і чи приймає вона зображення (для фото).',
                 model=key.model, name=name)
    return _('{name} зараз не відповідає.', name=name)


@ai_keys.route('/account/ai-keys', methods=['GET', 'POST'])
@login_required
def settings():
    form = ActionForm()
    back = _next_url()
    draft = {'provider': 'gemini', 'model': ''}
    if request.method == 'POST' and not form.validate_on_submit():
        # Open for too long (the form's token expired): a fresh form, the key pasted again.
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
    elif request.method == 'POST':
        provider = request.form.get('provider') or ''
        if provider not in providers.PROVIDERS:
            abort(400)
        api_key = providers.clean_key(request.form.get('api_key'))
        model = providers.clean_model(provider, request.form.get('model'))
        draft = {'provider': provider, 'model': request.form.get('model') or ''}
        name = providers.PROVIDERS[provider]['name']
        if not api_key:
            flash(_('Вставте ключ повністю, без пробілів.'), 'warning')
        elif not model:
            flash(_('Назва моделі може мати лише латинські літери, цифри і знаки . _ - : / @'), 'warning')
        elif _checked_too_often(current_user.id):
            flash(_('Забагато перевірок ключів. Спробуйте за годину.'), 'warning')
        else:
            saved = True
            try:
                providers.check(provider, api_key, model)
            except providers.ProviderError as error:
                if error.reason == 'key':
                    saved = False
                    flash(_('{name} не прийняв цей ключ. Перевірте, що скопіювали його повністю.', name=name)
                          + (' ({})'.format(error.detail) if error.detail else ''), 'danger')
                elif error.reason == 'model':
                    saved = False
                    flash(_('{name}: модель «{model}» не підходить ({detail}).', name=name, model=model,
                            detail=error.detail or '?'), 'danger')
                elif error.reason == 'credit':
                    flash(_('Ключ збережено, але на ньому зараз закінчився ліміт або кошти.'), 'warning')
                else:
                    flash(_('Ключ збережено, але перевірити його зараз не вдалося: {name} не відповідає.',
                            name=name), 'warning')
            else:
                flash(_('Ключ {name} працює і збережений.', name=name), 'success')
            if saved:
                key = UserAIKey.query.filter_by(user_id=current_user.id, provider=provider).first()
                if key is None:
                    key = UserAIKey(user_id=current_user.id, provider=provider)
                    db.session.add(key)
                key.model = model
                key.sealed_key = providers.seal(api_key)
                key.key_end = api_key[-4:]
                key.last_error = None
                db.session.commit()
                return redirect(back or url_for('ai_keys.settings'))
    keys = UserAIKey.query.filter_by(user_id=current_user.id).order_by(UserAIKey.id).all()
    return render_template('ai_keys.html', title=_('Мої ключі ШІ'), form=form, keys=keys,
                           providers=providers.PROVIDERS, draft=draft, back=back,
                           problem_text=problem_text, **_section_context(back))


@ai_keys.route('/account/ai-keys/<int:key_id>/delete', methods=['POST'])
@login_required
def delete(key_id):
    key = db.session.get(UserAIKey, key_id)
    if key is None:
        abort(404)
    if key.user_id != current_user.id:
        abort(403)
    settings_url = url_for('ai_keys.settings', next=_next_url() or None)
    if not ActionForm().validate_on_submit():
        flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        return redirect(settings_url)
    db.session.delete(key)
    db.session.commit()
    flash(_('Ключ вилучено.'), 'success')
    return redirect(settings_url)
