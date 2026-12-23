"""What logging in with Telegram and with Google share: the provider's
published keys (JWKS) and a username for a new account."""

import gzip
import json
import re
import secrets
import time
import urllib.request

from flaskblog import bcrypt, db
from flaskblog.models import User
from flaskblog.permissions import is_admin, is_editor_name


class UnknownKey(Exception):
    """No published key has the token's kid."""


class Keys:
    """A provider's signing keys, read from its JWKS address again after an
    hour, or when a token names a kid not seen yet (at most once a minute)."""

    def __init__(self, url):
        self.url = url
        self.keys, self.until, self.read_at = None, 0, 0

    def fetch(self):
        """oauth.telegram.org may send the keys gzipped even when not asked,
        which PyJWT's own client cannot read."""
        import jwt
        request = urllib.request.Request(self.url, headers={'Accept-Encoding': 'gzip',
                                                            'User-Agent': 'LangWave'})
        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read()
        if body[:2] == b'\x1f\x8b':
            body = gzip.decompress(body)
        return jwt.PyJWKSet.from_dict(json.loads(body))

    def key_for(self, token):
        import jwt
        kid = jwt.get_unverified_header(token).get('kid')
        now = time.monotonic()
        for attempt in range(2):
            if self.keys is None or self.until < now or attempt:
                if self.keys is not None and attempt and self.read_at > now - 60:
                    break
                self.keys, self.until, self.read_at = self.fetch(), now + 3600, now
            for key in self.keys.keys:
                if key.key_id == kid:
                    return key.key
        raise UnknownKey(kid)


def free_username(names, fallback):
    """A username nobody has (and no editor's): the first of *names* with two
    letters or more, else *fallback*; a number added when it is taken."""
    base = ''
    for name in names:
        base = re.sub(r'[^\w]', '', name or '')[:20]
        if len(base) >= 2:
            break
    if len(base) < 2:
        base = fallback[:20]
    candidate, number = base, 1
    while is_editor_name(candidate) or User.query.filter(
            db.func.lower(User.username) == candidate.lower()).first():
        number += 1
        suffix = str(number)
        candidate = base[:20 - len(suffix)] + suffix
    return candidate


def unknown_password():
    """Nobody knows it: such an account logs in with Telegram or Google until
    its owner sets one ("Forgot password", once it has an email)."""
    return bcrypt.generate_password_hash(secrets.token_urlsafe(32)).decode('utf-8')


def has_own_data(user):
    """Whether anything on the site belongs to *user*: a row of any table
    that points at the account (words, notes, posts, suggestions...)."""
    for table in db.metadata.sorted_tables:
        for column in table.columns:
            if any(key.column.table.name == 'user' for key in column.foreign_keys):
                count = db.session.execute(
                    db.select(db.func.count()).select_from(table).where(column == user.id)).scalar()
                if count:
                    return True
    return False


def editor(user):
    """Editors log in only with their password: a stolen Telegram or Google
    account must not carry the editor's rights."""
    return bool(user is not None and is_admin(user))
