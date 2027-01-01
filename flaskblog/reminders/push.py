"""Notifications of the browser (Web Push), sent by the site itself.

The browser gives an address at its maker's service (Google, Mozilla, Apple,
Microsoft); the site posts there an empty message signed with its own key
(VAPID, RFC 8292). Nothing about the reader goes through that service: the
page's worker (templates/push-worker.js) asks the site what to say.

The key is made from SECRET_KEY, so there is nothing to set up. When that
changes, browsers have to be switched on again: a device keeps the key it was
switched on with (PushDevice.site).
"""

import base64
import functools
import hashlib
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from flask import current_app

TIMEOUT = 15
KEEP = 6 * 3600  # seconds the service holds it for a device that is off
_ORDER = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551  # of P-256

# The site posts to an address the browser named: only to these services.
_HOSTS = ('fcm.googleapis.com', 'android.googleapis.com', 'push.services.mozilla.com', 'push.apple.com',
          'notify.windows.com')


@functools.lru_cache(maxsize=4)
def _key(secret):
    number = int.from_bytes(hashlib.sha256(b'web-push:' + secret.encode('utf-8')).digest(), 'big')
    return ec.derive_private_key(number % (_ORDER - 1) + 1, ec.SECP256R1())


def _private_key():
    return _key(str(current_app.config['SECRET_KEY']))


def public_key():
    """What the browser is given (applicationServerKey, base64url)."""
    point = _private_key().public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(point).decode('ascii').rstrip('=')


def good_endpoint(address):
    """Whether *address* is that of a browser's push service."""
    try:
        parts = urlsplit(address)
        host, port = (parts.hostname or '').lower(), parts.port
    except ValueError:
        return False
    return (parts.scheme == 'https' and port in (None, 443) and not parts.username
            and any(host == name or host.endswith('.' + name) for name in _HOSTS))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def send(endpoint, contact):
    """Wake the browser at *endpoint*: 'sent', 'gone' (it no longer wants
    notifications) or 'failed'. *contact*: who sends, a URL."""
    if not good_endpoint(endpoint):
        return 'gone'
    parts = urlsplit(endpoint)
    token = jwt.encode({'aud': '{}://{}'.format(parts.scheme, parts.netloc), 'exp': int(time.time()) + 12 * 3600,
                        'sub': contact}, _private_key(), algorithm='ES256')
    request = urllib.request.Request(endpoint, data=b'', method='POST', headers={
        'Authorization': 'vapid t={}, k={}'.format(token, public_key()), 'TTL': str(KEEP), 'Urgency': 'normal',
        'Content-Length': '0', 'User-Agent': 'LangWave'})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT):
            return 'sent'
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            return 'gone'
        current_app.logger.warning('Push refused by %s: %s', parts.hostname, error.code)
    except (urllib.error.URLError, OSError) as error:
        current_app.logger.warning('Push not sent to %s: %s', parts.hostname, type(error).__name__)
    return 'failed'
