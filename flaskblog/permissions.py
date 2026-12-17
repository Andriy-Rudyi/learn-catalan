"""Who may edit the site's content.

The editors are identified by username: ADMIN_USERNAME, a name or several
separated by commas ("Andriy,Marta"; the first is the site's owner). Their
names are reserved: nobody else can register or take one, in any letter
case, so add a new editor's name once they have registered with it.
"""

import os

from flask_login import current_user

DEFAULT_ADMIN_USERNAME = 'Andriy'


def admin_usernames():
    """The editors' usernames, the owner first."""
    names = [name.strip() for name in os.getenv('ADMIN_USERNAME', DEFAULT_ADMIN_USERNAME).split(',')]
    return [name for name in names if name] or [DEFAULT_ADMIN_USERNAME]


def admin_username():
    """The owner: the first editor."""
    return admin_usernames()[0]


def is_editor_name(name):
    """Whether *name* is, or looks like (letter case), an editor's username."""
    name = (name or '').strip().lower()
    return any(name == editor.lower() for editor in admin_usernames())


def is_admin(user=None):
    """True when *user* (by default the logged in one) may edit content."""
    user = current_user if user is None else user
    return bool(
        user is not None
        and getattr(user, 'is_authenticated', False)
        and user.username in admin_usernames()
    )
