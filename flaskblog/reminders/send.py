"""Sending the reading reminders that are due.

Every process of the site looks at the clock in a thread of its own, started
by its first request (/healthz too: the main site may get no other for
hours). A reminder is taken by moving it to its next time, which only one
process can do, and only then sent. One that is hours late (the site was
down or asleep) is left out, and so is one of a day on which its reader has
already read.
"""

import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from flask import current_app, url_for

from flaskblog import db
from flaskblog.i18n import gettext as _
from flaskblog.i18n import use_language
from flaskblog.models import PushDevice, ReadingProgress, ReadingReminder, User
from flaskblog.reminders import push, schedule

EVERY = 120  # seconds between two looks
LATE = timedelta(hours=3)

_started = threading.Event()


def start(app):
    """Once in a process, when it serves its first request."""
    if _started.is_set() or app.testing:
        return
    _started.set()

    def work():
        broken = False
        while True:
            time.sleep(EVERY)
            try:
                with app.app_context():
                    tick()
                broken = False
            except Exception:  # the database is away: try again, say so once
                if not broken:
                    app.logger.exception('reading reminders failed')
                broken = True

    threading.Thread(target=work, name='reading-reminders', daemon=True).start()


def tick(now=None):
    """Send what is due; how many were sent."""
    now = now or datetime.utcnow()
    due = (db.session.query(ReadingReminder.id, ReadingReminder.next_at)
           .filter(ReadingReminder.site == push.public_key(), ReadingReminder.next_at <= now).all())
    sent = 0
    for number, planned in due:
        reminder = db.session.get(ReadingReminder, number)
        if reminder is None:
            continue
        taken = (ReadingReminder.query.filter_by(id=number, next_at=planned)
                 .update({'next_at': schedule.following(reminder, now)}, synchronize_session=False))
        db.session.commit()
        if taken and now - planned <= LATE and not _read_today(reminder, now):
            sent += bool(deliver(reminder))
    return sent


def _read_today(reminder, now):
    last = (db.session.query(db.func.max(ReadingProgress.date_updated))
            .filter_by(user_id=reminder.user_id).scalar())
    return bool(last) and (schedule.local(last, reminder.timezone).date()
                           == schedule.local(now, reminder.timezone).date())


def reachable(reminder):
    """Whether there is anywhere to send *reminder* to."""
    return bool(PushDevice.query.filter_by(user_id=reminder.user_id, site=reminder.site).first()
                or (reminder.telegram and telegram_ready()
                    and db.session.get(User, reminder.user_id).telegram_id))


def deliver(reminder):
    """Send *reminder* to everywhere its reader has chosen; True when it
    went to at least one place."""
    results = []
    for device in PushDevice.query.filter_by(user_id=reminder.user_id, site=reminder.site):
        result = push.send(device.endpoint, reminder.base_url)
        if result == 'gone':
            db.session.delete(device)
        else:
            results.append(result == 'sent')
    if reminder.telegram and telegram_ready():
        user = db.session.get(User, reminder.user_id)
        if user.telegram_id:
            results.append(_telegram(user.telegram_id, reminder))
    reminder.failed = bool(results) and not any(results)
    db.session.commit()
    return any(results)


def message(reminder):
    """{title, body, url} in the language the reminder was set in. Inside a
    request."""
    use_language(reminder.lang)
    from flaskblog.reader import progress
    title = _('Час читати')
    found = progress.to_go_on(reminder.user_id, reminder.book_lang, reminder.book_work)
    if found is None:
        return {'title': title, 'body': _('Виберіть книжку: вистачить і кількох сторінок.'),
                'url': url_for('users.account')}
    book, state = found
    if state is None:
        return {'title': title, 'body': _('{title}: почніть з першої сторінки.', title=book.title),
                'url': book.parts[0].url}
    return {'title': title, 'url': progress.continue_url(book, state),
            'body': _('{title}: прочитано {percent}%. Продовжити: {part}.', title=book.title, percent=state.percent,
                      part=book.parts[state.next - 1].label)}


def telegram_ready():
    """Whether the site can write as its bot (flaskblog/telegram.py)."""
    return bool(current_app.config.get('LANGS_BOT_TOKEN'))


def _telegram(chat, reminder):
    with current_app.test_request_context('/', base_url=reminder.base_url):
        said = message(reminder)
        button = _('Читати')
    body = {'chat_id': chat, 'text': '{}\n{}'.format(said['title'], said['body']),
            'reply_markup': {'inline_keyboard': [[{'text': button,
                                                   'web_app': {'url': reminder.base_url + said['url']}}]]}}
    request = urllib.request.Request(
        'https://api.telegram.org/bot{}/sendMessage'.format(current_app.config['LANGS_BOT_TOKEN']),
        data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=push.TIMEOUT):
            return True
    except (urllib.error.URLError, OSError) as error:  # never the address: the token is in it
        current_app.logger.warning('Telegram reminder not sent: %s', getattr(error, 'code', type(error).__name__))
        return False
