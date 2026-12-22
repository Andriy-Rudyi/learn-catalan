"""Log in with Telegram, two ways, both checked with Telegram's public keys
(the site holds no bot token or client secret):

* on the site: the Telegram Login library (oauth.telegram.org) opens
  Telegram's confirmation and hands the page an ID token, a JWT signed by
  Telegram (OpenID Connect); ``id_token_user`` checks it against Telegram's
  published keys, the bot as its audience and the nonce the page was given;
* inside the Mini App: Telegram gives the page ``initData`` signed with
  Ed25519; ``init_data_user`` checks the signature with Telegram's key for
  third parties and the bot's id.

Both give the Telegram user ({id, username, name}); ``account_for`` finds the
account connected to it, or makes one.
"""

import base64
import json
import secrets
import time
from urllib.parse import parse_qsl

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from flask import current_app

from flaskblog import db
from flaskblog.models import TELEGRAM_EMAIL_DOMAIN, User
from flaskblog.users import oidc

ISSUER = 'https://oauth.telegram.org'
JWKS_URL = 'https://oauth.telegram.org/.well-known/jwks.json'
# core.telegram.org/bots/webapps, "Validating data for Third-Party Use".
INIT_DATA_KEY = 'e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d'
# initData older than this is refused (it is the moment the Mini App opened).
INIT_DATA_MAX_AGE = 24 * 3600

_KEYS = None  # oidc.Keys, made at the first login


class LoginError(Exception):
    """The data did not come from Telegram, or is too old."""


def bot_id():
    return str(current_app.config.get('TELEGRAM_BOT_ID') or '').strip()


def enabled():
    return bool(bot_id())


def new_nonce():
    return secrets.token_urlsafe(16)


def _signing_key(token):
    global _KEYS
    if _KEYS is None:
        _KEYS = oidc.Keys(JWKS_URL)
    try:
        return _KEYS.key_for(token)
    except oidc.UnknownKey as error:
        raise LoginError('unknown key') from error


def id_token_user(token, nonce):
    """The Telegram user of an ID token from the Login library."""
    import jwt
    try:
        claims = jwt.decode(token, _signing_key(token), algorithms=['RS256', 'ES256'],
                            audience=bot_id(), issuer=ISSUER,
                            options={'require': ['exp', 'iat', 'aud', 'iss']})
    except (jwt.PyJWTError, ValueError) as error:
        raise LoginError(str(error)) from error
    if not nonce or not secrets.compare_digest(str(claims.get('nonce', '')), nonce):
        raise LoginError('nonce')
    telegram_id = _user_id(claims.get('id'))
    if telegram_id is None:
        # The claims' names only (never their values) tell what came instead.
        raise LoginError('no user id: ' + ','.join(sorted(claims)))
    return {'id': telegram_id, 'username': claims.get('preferred_username') or '',
            'name': claims.get('name') or claims.get('given_name') or ''}


def _user_id(value):
    """The Telegram user id, a number or a string of digits (large ids
    come as strings in JSON from some clients); None otherwise."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def init_data_user(init_data, now=None):
    """The Telegram user of a Mini App's initData."""
    fields = dict(parse_qsl(init_data or '', keep_blank_values=True))
    signature = fields.get('signature', '')
    check = '\n'.join(['{}:WebAppData'.format(bot_id())] + [
        '{}={}'.format(key, value) for key, value in sorted(fields.items())
        if key not in ('hash', 'signature')])
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(INIT_DATA_KEY)).verify(
            base64.urlsafe_b64decode(signature + '=' * (-len(signature) % 4)), check.encode('utf-8'))
    except (InvalidSignature, ValueError) as error:
        raise LoginError('signature') from error
    try:
        age = (now or time.time()) - int(fields.get('auth_date', ''))
        user = json.loads(fields.get('user', ''))
    except ValueError as error:
        raise LoginError('fields') from error
    if not 0 <= age <= INIT_DATA_MAX_AGE:
        raise LoginError('too old')
    telegram_id = _user_id(user.get('id')) if isinstance(user, dict) else None
    if telegram_id is None:
        raise LoginError('no user id')
    name = ' '.join(part for part in (user.get('first_name'), user.get('last_name')) if part)
    return {'id': telegram_id, 'username': user.get('username') or '', 'name': name}


def account_for(telegram_user, create):
    """The account connected to *telegram_user*; a new one when *create*."""
    user = User.query.filter_by(telegram_id=telegram_user['id']).first()
    if user is None and create:
        user = User(username=oidc.free_username(
                        (telegram_user['username'], telegram_user['name']), 'tg{}'.format(telegram_user['id'])),
                    email='tg{}@{}'.format(telegram_user['id'], TELEGRAM_EMAIL_DOMAIN),
                    password=oidc.unknown_password(),
                    telegram_id=telegram_user['id'])
        db.session.add(user)
        db.session.commit()
    return user
