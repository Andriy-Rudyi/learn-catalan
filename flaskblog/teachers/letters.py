"""Letters about teachers' pages and lesson requests. They only say that
something is waiting on the site: what people write to each other stays
there."""

from contextlib import contextmanager

from flask import current_app, url_for
from flask_mail import Message

from flaskblog import mail
from flaskblog.i18n import get_locale, gettext as _, use_language
from flaskblog.models import User
from flaskblog.permissions import admin_usernames


@contextmanager
def _in(locale):
    """The receiver's language, not that of whoever pressed the button."""
    before = get_locale()
    use_language(locale)
    try:
        yield
    finally:
        use_language(before)


def _send(user, subject, body):
    """Mail *user*, if they have a confirmed address; a mailbox that is down
    must not fail the page."""
    if user is None or not user.has_email or user.email_confirmed_at is None:
        return
    try:
        mail.send(Message(subject, recipients=[user.email], body=body))
    except Exception as error:
        current_app.logger.warning('Teacher letter not sent: %s', type(error).__name__)


def new_profile():
    """To the editors: a page is waiting for them."""
    with _in('uk'):
        for editor in User.query.filter(User.username.in_(admin_usernames())):
            _send(editor, _('LearnCatalan: нова анкета викладача'),
                  _('Анкета викладача чекає перевірки:\n{link}\n',
                    link=url_for('teachers.review', _external=True)))


def decided(profile):
    with _in(profile.locale):
        if profile.approved:
            _send(profile.user, _('LearnCatalan: вашу анкету опубліковано'),
                  _('Вашу анкету викладача перевірено, тепер її бачать учні:\n{link}\n',
                    link=url_for('teachers.profile', number=profile.id, _external=True)))
        else:
            _send(profile.user, _('LearnCatalan: анкету треба виправити'),
                  _('Анкету викладача поки не опубліковано. Причину написано тут, там же її можна '
                    'виправити й надіслати ще раз:\n{link}\n',
                    link=url_for('teachers.me', _external=True)))


def requested(lesson):
    with _in(lesson.teacher.locale):
        _send(lesson.teacher.user, _('LearnCatalan: новий запит на урок'),
              _('Учень хоче займатися з вами. Прочитайте запит і дайте відповідь:\n{link}\n',
                link=url_for('teachers.requests_page', _external=True)))


def answered(lesson):
    with _in(lesson.locale):
        _send(lesson.student, _('LearnCatalan: відповідь викладача'),
              _('Викладач відповів на ваш запит на урок:\n{link}\n',
                link=url_for('teachers.requests_page', _external=True)))
