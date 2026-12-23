"""Email confirmation (EMAIL_CONFIRMATION): a new account opens only once
the link in a letter to its address is opened, and an address typed on the
account page replaces the old one only then (it waits in email_pending).

Without it anyone could register, or type on the account page, someone
else's address: their account would hold it, and the letters for it
(password reset) would go to whoever owns the address only by chance.
"""

from datetime import datetime

from flask import current_app, url_for
from flask_mail import Message
from itsdangerous import BadSignature, SignatureExpired
from itsdangerous.url_safe import URLSafeTimedSerializer

from flaskblog import db, mail
from flaskblog.i18n import gettext as _
from flaskblog.models import User

SALT = 'email-confirm'
MAX_AGE = 3 * 24 * 3600  # the link works for three days


def enabled():
    return bool(current_app.config.get('EMAIL_CONFIRMATION'))


def needed(user):
    """Whether *user* may not log in with the password yet."""
    return enabled() and user.has_email and user.email_confirmed_at is None


def _serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=SALT)


def send(user, email):
    """Mail the link that confirms *email* for *user*; False if it failed."""
    token = _serializer().dumps({'id': user.id, 'email': email})
    message = Message(_('Learn Catalan: підтвердіть email'), recipients=[email])
    message.body = _(
        'Щоб підтвердити адресу, перейдіть за посиланням:\n{link}\n\n'
        'Посилання діє три дні. Якщо ви не реєструвалися на сайті і не змінювали адресу, '
        'просто проігноруйте лист.\n',
        link=url_for('users.confirm_email', token=token, _external=True))
    try:
        mail.send(message)
    except Exception as error:  # the mailbox is down or refuses: say so, do not fail the page
        current_app.logger.warning('Confirmation letter not sent: %s', type(error).__name__)
        return False
    return True


def read(token):
    """(user, email) of a link, or None when it is wrong or too old."""
    try:
        data = _serializer().loads(token, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    user = db.session.get(User, data.get('id')) if isinstance(data, dict) else None
    if user is None or not isinstance(data.get('email'), str):
        return None
    return user, data['email']


def holder(email, but=None):
    """The other account that has *email*, if any (letter case ignored)."""
    query = User.query.filter(db.func.lower(User.email) == (email or '').lower())
    if but is not None:
        query = query.filter(User.id != but.id)
    return query.first()


def stale(user):
    """An account that never confirmed its address and holds nothing: it
    gives the address up to whoever confirms it."""
    from flaskblog.users import oidc
    return (user.email_confirmed_at is None and user.has_email
            and not oidc.editor(user) and not oidc.has_own_data(user))


def confirm(user, email):
    """Confirm *email* for *user*; False when another account holds it."""
    other = holder(email, but=user)
    if other is not None:
        if not stale(other):
            return False
        db.session.delete(other)
        db.session.flush()
    if (user.email_pending or '').lower() == email.lower():
        user.email, user.email_pending = email, None
    elif (user.email or '').lower() != email.lower():
        return False
    user.email_confirmed_at = datetime.utcnow()
    db.session.commit()
    return True
