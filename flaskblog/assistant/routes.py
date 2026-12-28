"""/assistant: a language tutor to talk to, on the visitor's own AI key
(assistant/chat.py). ``/assistant`` teaches Catalan, ``/<section>/assistant``
the language of its section; the same chat opens in a panel over the site's
other pages (``.../assistant/panel``)."""

from flask import Blueprint, abort, jsonify, make_response, render_template, request, url_for
from flask_login import current_user

from flaskblog import db, features, sites
from flaskblog.ai_keys import providers
from flaskblog.api.routes import RateLimiter
from flaskblog.assistant import chat
from flaskblog.i18n import get_locale, gettext as _
from flaskblog.security import safe_next

assistant = Blueprint('assistant', __name__)

_SECTION = '/<any({}):slug>'.format(','.join(site.slug for site in sites.SECTIONS))
QUESTIONS_PER_MINUTE = 10
_limiter = RateLimiter()


@assistant.before_request
def switched_on():
    if not features.enabled('assistant'):
        abort(404)


def _site(slug):
    if slug is None:
        return sites.DEFAULT
    from flaskblog.langsites.routes import _section
    return _section(slug)


def _provider_name(key):
    return providers.PROVIDERS.get(key.provider, {}).get('name', key.provider)


def _chat_context(site, address, back, panel):
    """What the chat (partials/assistant_chat.html) needs. *address* takes
    its questions; *back* is where to return with a login or a key."""
    keys = list(current_user.ai_keys) if current_user.is_authenticated else []
    return {
        'site': site, 'keys': keys, 'provider_name': _provider_name, 'panel': panel,
        'login_url': url_for('users.login', next=back),
        'keys_url': url_for('ai_keys.settings', next=back),
        'starters': (_('Поговорімо простими реченнями, а ти виправляй мої помилки.'),
                     _('Перевір мій текст і поясни помилки:') + ' ',
                     _('Дай мені п’ять вправ на тему:') + ' ',
                     _('Поясни слово і дай три приклади:') + ' '),
        # One conversation a person and a language, on the page and in the panel.
        'settings': {'url': address,
                     'store': 'assistant:{}:{}'.format(current_user.get_id() if keys else '', site.code),
                     'maxMessages': chat.MAX_MESSAGES,
                     'you': _('Ви'), 'assistant': _('Помічник'), 'wait': _('Думаю…'),
                     'error': _('Не вдалося отримати відповідь. Спробуйте ще раз.'),
                     'clear': _('Почати нову розмову? Ця зникне.')},
        'max_question': chat.MAX_QUESTION}


@assistant.route('/assistant')
@assistant.route(_SECTION + '/assistant')
def page(slug=None):
    site = _site(slug)
    context = {}
    if slug is not None:
        from flaskblog.langsites.routes import _common
        context = _common(site)
    return render_template('assistant.html', title=_('ШІ-помічник'),
                           **_chat_context(site, request.path, request.path, False), **context)


@assistant.route('/assistant/panel')
@assistant.route(_SECTION + '/assistant/panel')
def panel(slug=None):
    """The chat alone, for the panel over another page: fetched when it is
    first opened, so that the other pages cost nothing more."""
    site = _site(slug)
    address = url_for('assistant.ask', slug=slug)
    response = make_response(render_template(
        'partials/assistant_chat.html',
        **_chat_context(site, address, safe_next(request.args.get('next')) or address, True)))
    response.headers['X-Robots-Tag'] = 'noindex'
    response.headers['Cache-Control'] = 'no-store'  # the person's keys may change
    return response


@assistant.route('/assistant', methods=['POST'])
@assistant.route(_SECTION + '/assistant', methods=['POST'])
def ask(slug=None):
    """An answer to the conversation so far.

    JSON only: another site cannot send it with the visitor's cookie, and a
    page left open for long has no form token to grow old."""
    from flaskblog.ai_keys.routes import problem_text

    site = _site(slug)
    if not request.is_json:
        abort(415)
    if not current_user.is_authenticated:
        return jsonify({'error': _('Увійдіть, щоб говорити з помічником.')}), 401
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    messages = chat.clean_messages(data.get('messages'))
    if messages is None:
        return jsonify({'error': _('Напишіть повідомлення до {count} знаків.', count=chat.MAX_QUESTION)}), 400
    keys = list(current_user.ai_keys)
    if data.get('key') is not None:  # the one they picked, and no other: each is charged apart
        keys = [key for key in keys if key.id == data['key']]
    if not keys:
        return jsonify({'error': _('Цього ключа ШІ немає. Оновіть сторінку або додайте ключ.')}), 403
    allowed, _wait = _limiter.allow(current_user.id, QUESTIONS_PER_MINUTE)
    if not allowed:
        return jsonify({'error': _('Забагато запитів. Зачекайте хвилину.')}), 429
    text, key, failures = chat.answer(messages, site.code, get_locale(), keys, data.get('page'))
    # Before the commit: it would read the keys anew for their names.
    problems = ' '.join(problem_text(reason, failed) for failed, reason in failures)
    by = '{} · {}'.format(_provider_name(key), key.model) if key is not None else None
    db.session.commit()
    if text is None:
        return jsonify({'error': problems or _('Не вдалося отримати відповідь. Спробуйте ще раз.')}), 502
    return jsonify({'answer': text, 'by': by})
