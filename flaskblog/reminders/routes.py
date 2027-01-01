"""/reading-reminder: how often and when to remind, and where."""

import re
from datetime import datetime, timedelta
from urllib.parse import urlencode

from flask import (Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request,
                   url_for)
from flask_login import current_user, login_required
from flask_wtf.csrf import generate_csrf

from flaskblog import db, seo
from flaskblog.api.routes import RateLimiter
from flaskblog.i18n import get_locale
from flaskblog.i18n import gettext as _
from flaskblog.models import PushDevice, ReadingReminder
from flaskblog.notes import books
from flaskblog.reader import progress
from flaskblog.reminders import push, schedule, send

reminders = Blueprint('reminders', __name__)

DEVICES = 10  # of one person; the oldest give way
_tests = RateLimiter()


@reminders.before_app_request
def keep_the_clock():
    send.start(current_app._get_current_object())


def _mine():
    return ReadingReminder.query.filter_by(user_id=current_user.id).first()


def _form_expired():
    flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
    return redirect(url_for('reminders.page'))


def _book_choices(chosen):
    """[(value, title)]: the books begun and not finished, and *chosen*."""
    found = {'{}/{}'.format(book.lang, book.slug): book.title
             for book, state in progress.of_reader() if not state.done}
    if chosen and chosen not in found:
        book = progress.open_book(*chosen.split('/', 1)) if '/' in chosen else None
        if book:
            found[chosen] = book.title
    return sorted(found.items(), key=lambda item: item[1].casefold())


@reminders.route('/reading-reminder')
@login_required
def page():
    reminder = _mine()
    asked = request.args.get('book') or ''
    chosen = asked or ('{}/{}'.format(reminder.book_lang, reminder.book_work)
                       if reminder and reminder.book_work else '')
    choices = _book_choices(chosen)
    active = bool(reminder) and reminder.site == push.public_key()
    return render_template(
        'reading_reminder.html', title=_('Нагадування про читання'), reminder=reminder, active=active,
        next_at=schedule.local(reminder.next_at, reminder.timezone) if active else None,
        books=choices, chosen=chosen if chosen in dict(choices) else '',
        weekdays=(_('Пн'), _('Вт'), _('Ср'), _('Чт'), _('Пт'), _('Сб'), _('Нд')),
        reachable=active and send.reachable(reminder),
        telegram=send.telegram_ready(), telegram_on=bool(current_user.telegram_id),
        google_url=_google_calendar(reminder) if active else None, csrf=generate_csrf(),
        push_setup={'key': push.public_key(), 'token': generate_csrf(), 'url': url_for('reminders.device'),
                    'worker': url_for('reminders.worker', lang=get_locale()),
                    'strings': {
                        'on': _('Увімкнути сповіщення на цьому пристрої'),
                        'off': _('Вимкнути на цьому пристрої'),
                        'isOn': _('На цьому пристрої сповіщення ввімкнено.'),
                        'isOff': _('На цьому пристрої сповіщення ще не ввімкнено.'),
                        'denied': _('Браузер забороняє сповіщення від цього сайту. Дозвольте їх у налаштуваннях сайту в браузері й оновіть сторінку.'),
                        'unsupported': _('Цей браузер не вміє показувати сповіщення від сайтів. Додайте нагадування в календар або відкрийте сайт в іншому браузері.'),
                        'iphone': _('На iPhone та iPad спершу додайте сайт на головний екран: «Поділитися», «На початковий екран». Потім відкрийте його звідти й поверніться на цю сторінку.'),
                        'failed': _('Не вдалося ввімкнути сповіщення. Спробуйте ще раз або додайте нагадування в календар.')}})


def _read_form():
    """(values of the reminder, what is wrong with them)."""
    form = request.form
    frequency = form.get('frequency')
    days = sorted({int(day) for day in form.getlist('days') if day in '0123456' and len(day) == 1})
    clock = form.get('time') or ''
    zone = form.get('timezone') or ''
    if frequency not in schedule.FREQUENCIES:
        return None, _('Виберіть, як часто нагадувати.')
    if frequency in ('weekly', 'biweekly') and not days:
        return None, _('Виберіть хоча б один день тижня.')
    if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', clock):
        return None, _('Вкажіть час.')
    values = {'frequency': frequency, 'days': ''.join(map(str, days)) or None, 'time': clock,
              'month_day': min(28, max(1, form.get('month_day', type=int) or 1)),
              'timezone': zone if schedule.known_zone(zone) else 'Europe/Madrid',
              'telegram': bool(form.get('telegram')), 'lang': get_locale(), 'book_lang': None, 'book_work': None}
    book = form.get('book') or ''
    if '/' in book:
        found = progress.open_book(*book.split('/', 1))
        if found:
            values.update(book_lang=found.lang, book_work=found.slug)
    return values, None


@reminders.route('/reading-reminder', methods=['POST'])
@login_required
def save():
    if not books.token_ok():
        return _form_expired()
    values, error = _read_form()
    if error:
        flash(error, 'warning')
        return redirect(url_for('reminders.page'))
    now = datetime.utcnow()
    reminder = _mine()
    if reminder is None:
        reminder = ReadingReminder(user_id=current_user.id)
        db.session.add(reminder)
    moved = reminder.started is None or (reminder.frequency, reminder.days) != (values['frequency'], values['days'])
    for name, value in values.items():
        setattr(reminder, name, value)
    if moved:
        # "Every other week" counts from the week of the first of its days to come.
        reminder.started = schedule.first_day(reminder, now)
    reminder.site, reminder.base_url, reminder.failed = push.public_key(), seo.site_url(), False
    reminder.next_at = schedule.following(reminder, now)
    db.session.commit()
    flash(_('Нагадування збережено.'), 'success')
    return redirect(url_for('reminders.page'))


@reminders.route('/reading-reminder/off', methods=['POST'])
@login_required
def off():
    if not books.token_ok():
        return _form_expired()
    ReadingReminder.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash(_('Нагадування вимкнено.'), 'success')
    return redirect(url_for('reminders.page'))


@reminders.route('/reading-reminder/test', methods=['POST'])
@login_required
def test():
    """Send the reminder now, to see that it comes."""
    if not books.token_ok():
        return _form_expired()
    reminder = _mine()
    if reminder is None or reminder.site != push.public_key():
        flash(_('Спершу збережіть нагадування.'), 'warning')
    elif not _tests.allow(current_user.id, 5)[0]:
        flash(_('Забагато спроб. Зачекайте хвилину.'), 'warning')
    elif send.deliver(reminder):
        flash(_('Надіслано. Сповіщення має з’явитися за кілька секунд.'), 'success')
    elif reminder.failed:
        flash(_('Не вдалося надіслати. Спробуйте пізніше або ввімкніть сповіщення на пристрої ще раз.'), 'warning')
    else:
        flash(_('Поки немає куди надсилати: увімкніть сповіщення на пристрої.'), 'warning')
    return redirect(url_for('reminders.page'))


@reminders.route('/reading-reminder/device', methods=['POST'])
@login_required
def device():
    """A browser switched on (``endpoint``) or off (``off`` too)."""
    if not books.token_ok():
        return books.expired()
    endpoint = (request.form.get('endpoint') or '').strip()
    if len(endpoint) > PushDevice.ENDPOINT_LENGTH or not push.good_endpoint(endpoint):
        abort(400)
    user_id = current_user.id
    found = PushDevice.query.filter_by(endpoint=endpoint).first()
    if request.form.get('off'):
        if found and found.user_id == user_id:
            db.session.delete(found)
    else:
        if found is None:
            found = PushDevice(endpoint=endpoint)
            db.session.add(found)
        # Whoever is logged in there now: one browser, one reader.
        found.user_id, found.site, found.date_created = user_id, push.public_key(), datetime.utcnow()
        db.session.flush()
        for old in (PushDevice.query.filter_by(user_id=user_id)
                    .order_by(PushDevice.date_created.desc()).offset(DEVICES)):
            db.session.delete(old)
    db.session.commit()
    return jsonify(ok=True)


@reminders.route('/reading-reminder/message.json')
def message():
    """What the notification says: asked by the worker when it is woken."""
    reminder = _mine() if current_user.is_authenticated else None
    response = jsonify(send.message(reminder) if reminder else {})
    response.headers['Cache-Control'] = 'no-store'
    return response


@reminders.route('/push-worker.js')
def worker():
    """The service worker: at the root, as it may open any page of the site."""
    response = Response(render_template('push-worker.js', said={
        'title': _('Час читати'), 'body': _('Виберіть книжку: вистачить і кількох сторінок.'),
        'url': url_for('users.account'), 'message': url_for('reminders.message'),
        'icon': url_for('static', filename='app-icon-192.png')}), mimetype='text/javascript')
    response.headers['Cache-Control'] = 'no-cache'
    return response


@reminders.route('/app.webmanifest')
def manifest():
    """An iPhone shows notifications only of a site on its home screen."""
    from flaskblog import sites
    return Response(current_app.json.dumps({
        'name': sites.brand(), 'short_name': sites.brand(), 'start_url': url_for('main.home'), 'display': 'standalone',
        'background_color': '#ffffff', 'theme_color': '#3390ec',
        'icons': [{'src': url_for('static', filename='app-icon-{}.png'.format(size)), 'type': 'image/png',
                   'sizes': '{0}x{0}'.format(size)} for size in (192, 512)]}), mimetype='application/manifest+json')


# -- the reader's own calendar -----------------------------------------------------------

def _event(reminder):
    """(title, text, the first time) of the event."""
    begins = schedule.local(reminder.next_at, reminder.timezone)
    return _('Час читати'), reminder.base_url + url_for('users.account'), begins


def _google_calendar(reminder):
    title, text, begins = _event(reminder)
    form = '%Y%m%dT%H%M%S'
    return 'https://calendar.google.com/calendar/render?' + urlencode({
        'action': 'TEMPLATE', 'text': title, 'details': text, 'ctz': reminder.timezone,
        'dates': '{}/{}'.format(begins.strftime(form), (begins + timedelta(minutes=15)).strftime(form)),
        'recur': 'RRULE:' + schedule.rule(reminder)})


@reminders.route('/reading-reminder/calendar.ics')
@login_required
def calendar():
    """The reminder as a repeating event with an alarm. Its times have no
    zone: they are those of the phone that shows it."""
    reminder = _mine()
    if reminder is None or reminder.site != push.public_key():
        return redirect(url_for('reminders.page'))
    title, text, begins = _event(reminder)
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Reading reminder//', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
             'UID:reading-{}@{}'.format(current_user.id, request.host.split(':')[0]),
             'DTSTAMP:' + datetime.utcnow().strftime('%Y%m%dT%H%M%SZ'),
             'DTSTART:' + begins.strftime('%Y%m%dT%H%M%S'), 'DURATION:PT15M', 'RRULE:' + schedule.rule(reminder),
             'SUMMARY:' + title, 'DESCRIPTION:' + text, 'URL:' + text,
             'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + title, 'TRIGGER:PT0M', 'END:VALARM',
             'END:VEVENT', 'END:VCALENDAR', '']
    return Response('\r\n'.join(lines), mimetype='text/calendar',
                    headers={'Content-Disposition': 'attachment; filename=reading.ics'})
