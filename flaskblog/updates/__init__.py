"""The news feed (/updates): what changed on the site, newest first.

Visitors see the important news; the editors see those and every single
change. The feed starts on FIRST_DAY, when the page appeared; what is older
stays in the files but is shown to nobody. Three sources:

* data/news.json: the important ones, written for visitors in every
  interface language. ``feature`` (a key of flaskblog/features.py) hides
  the news of a part that is switched off on this site.
* data/log.tsv: every change, one line in Ukrainian: date, commit (only for
  the changes made before the log existed), text. Editors only.
* the site's own git history, for changes nobody wrote a line about: a
  commit that is neither in the log nor changes the log is shown to the
  editors by its own subject. Where there is no git, these are left out.

News posted in the admin panel (the table ``update``) is shown to everyone.
"""

import json
import os
import subprocess
from collections import namedtuple
from datetime import date
from functools import lru_cache

from flask import current_app

from flaskblog import features
from flaskblog.i18n import FALLBACK_LANGUAGE, get_locale

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
NEWS_FILE = os.path.join(_DATA, 'news.json')
LOG_FILE = os.path.join(_DATA, 'log.tsv')
FIRST_DAY = date(2026, 12, 28)
PER_PAGE = 30
_HASH = 7  # characters of a commit's hash kept in the log

# important: shown to visitors too; html: written in the admin panel's editor;
# lang: the language of the text when it is not the page's.
Entry = namedtuple('Entry', 'date title text path important html lang')


@lru_cache(maxsize=1)
def load_news():
    with open(NEWS_FILE, encoding='utf-8') as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def load_log():
    """[(date, commit or '', text)] in the order of the file, oldest first."""
    with open(LOG_FILE, encoding='utf-8') as handle:
        return [tuple(line.rstrip('\n').split('\t')) for line in handle if line.strip()]


def _git(*args):
    return subprocess.run(('git', '-C', _ROOT) + args, capture_output=True, text=True,
                          encoding='utf-8', timeout=10, check=True).stdout.splitlines()


@lru_cache(maxsize=1)
def unlogged_commits():
    """[(date, commit, subject)], oldest first: commits without a line in the
    log. Read once: a deploy starts the site anew."""
    known = {commit for _date, commit, _text in load_log() if commit}
    try:
        with_a_line = set(_git('log', '--format=%H', '--', os.path.relpath(LOG_FILE, _ROOT)))
        lines = _git('log', '--no-merges', '--reverse', '--date=short', '--format=%ad%x09%H%x09%s')
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in lines:
        day, commit, subject = line.split('\t', 2)
        if commit[:_HASH] not in known and commit not in with_a_line:
            found.append((day, commit[:_HASH], subject))
    return found


def _news():
    locale = get_locale()
    for item in load_news():
        if 'feature' in item and not features.enabled(item['feature']):
            continue
        yield Entry(date.fromisoformat(item['date']),
                    item['title'].get(locale) or item['title'][FALLBACK_LANGUAGE],
                    item['text'].get(locale) or item['text'][FALLBACK_LANGUAGE],
                    item.get('path'), True, False, None)


def _posted():
    from flaskblog.models import Update
    for row in Update.query.order_by(Update.date_posted):
        yield Entry(row.date_posted.date(), row.title, row.content, None, True, True, None)


def _every_change():
    for day, _commit, text in load_log():
        yield Entry(date.fromisoformat(day), None, text, None, False, False, 'uk')
    if not current_app.testing:
        for day, _commit, subject in unlogged_commits():
            yield Entry(date.fromisoformat(day), None, subject, None, False, False, 'en')


def feed(everything=False):
    """The entries, newest first; *everything* adds the editors' log. Within
    a day the important news come first."""
    entries = list(_every_change()) if everything else []
    entries += list(_news()) + list(_posted())
    entries = [entry for entry in entries if entry.date >= FIRST_DAY]
    return sorted(reversed(entries), key=lambda entry: entry.date, reverse=True)
