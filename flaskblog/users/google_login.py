"""Log in with Google. Google's Sign-In button (Google Identity Services)
hands the page an ID token, a JWT signed by Google; ``id_token_user`` checks
it against Google's published keys, our OAuth client as its audience and the
nonce the page was given. The site holds no client secret.

``account_for`` finds the account connected to the Google account, else
makes one. An account that already has the same email is not connected on
its own: registration does not prove the address, so someone could have
registered it first with a password of their own. Its owner logs in with
the password (or "Forgot password", which mails the address) and connects
Google on the account page.
"""

import secrets
from datetime import datetime

from flask import current_app

from flaskblog import db
from flaskblog.models import User
from flaskblog.users import oidc

ISSUERS = ('accounts.google.com', 'https://accounts.google.com')
JWKS_URL = 'https://www.googleapis.com/oauth2/v3/certs'

_KEYS = None


class LoginError(Exception):
    """The token did not come from Google for this site, or is too old."""


def client_id():
    return str(current_app.config.get('GOOGLE_CLIENT_ID') or '').strip()


def enabled():
    return bool(client_id())


def _signing_key(token):
    global _KEYS
    if _KEYS is None:
        _KEYS = oidc.Keys(JWKS_URL)
    try:
        return _KEYS.key_for(token)
    except oidc.UnknownKey as error:
        raise LoginError('unknown key') from error


def id_token_user(token, nonce):
    """The Google account of an ID token: {sub, email, name}."""
    import jwt
    try:
        claims = jwt.decode(token, _signing_key(token), algorithms=['RS256'],
                            audience=client_id(),
                            options={'require': ['exp', 'iat', 'aud', 'iss', 'sub']})
    except (jwt.PyJWTError, ValueError) as error:
        raise LoginError(str(error)) from error
    if claims.get('iss') not in ISSUERS:
        raise LoginError('issuer')
    if not nonce or not secrets.compare_digest(str(claims.get('nonce', '')), nonce):
        raise LoginError('nonce')
    email = str(claims.get('email') or '').strip()
    if not email or claims.get('email_verified') is not True:
        raise LoginError('email not verified')
    return {'sub': str(claims['sub']), 'email': email, 'given_name': claims.get('given_name') or '',
            'name': claims.get('name') or ''}


class EmailTaken(Exception):
    """An account has this email but is not connected to this Google account."""


def account_for(person):
    """The account connected to this Google account, or a new one."""
    user = User.query.filter_by(google_id=person['sub']).first()
    if user is None:
        if User.query.filter(db.func.lower(User.email) == person['email'].lower()).first():
            raise EmailTaken(person['email'])
        # The first name only: the username is public (the profile page).
        user = User(username=oidc.free_username((person['given_name'], person['name'],
                                                 person['email'].split('@')[0]),
                                                'user{}'.format(person['sub'][-6:])),
                    email=person['email'], password=oidc.unknown_password(),
                    google_id=person['sub'], email_confirmed_at=datetime.utcnow())  # Google checked it
        db.session.add(user)
        db.session.commit()
    return user
