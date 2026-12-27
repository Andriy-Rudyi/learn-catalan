"""Tongue twisters (/tongue-twisters): each trains one sound and belongs to
the pronunciation lesson that explains it.

data/tongue_twisters.json is a list, in the order of the page::

    {"slug": "plou-poc", "text": "Plou poc...", "spelling": "o, ò", "ipa": "ɔ",
     "lesson": "<slug of a phonetics lesson>", "level": "easy|medium|hard",
     "origin": "folk|site", "uk": "...", "en": "...", "es": "...", "fr": "...",
     "de": "..."}

"folk" is a traditional one (public domain), "site" one written for this
site; texts from books or other sites do not belong here.

A language section has the same page (/<section>/tongue-twisters) when
langsites/data/<code>/tongue_twisters.json exists: the same fields, with the
translations in every interface language but its own ("ca" too, no "uk" in
the Ukrainian one). "lesson" is the "sound" of a phonetics lesson in its
content.json (or its "slug", which marks the lessons with trainer tasks),
left out when no lesson explains the sound.
"""

import functools
import json
import os

from flaskblog.i18n import get_locale
from flaskblog.langsites.dictionary import DATA_DIR as SECTIONS_DIR
from flaskblog.phonetics.service import DATA_DIR

FILE_NAME = 'tongue_twisters.json'
# The names of the levels are translated in the template.
LEVELS = {'easy': 'легка', 'medium': 'середня', 'hard': 'складна'}
# Speeds of the device's voice (data-rate in static/speak.js).
SLOW, NORMAL = 0.6, 1


@functools.lru_cache(maxsize=None)
def load(code='ca'):
    """The tongue twisters of a language, none when it has no file."""
    folder = DATA_DIR if code == 'ca' else os.path.join(SECTIONS_DIR, code)
    try:
        with open(os.path.join(folder, FILE_NAME), encoding='utf-8') as handle:
            return json.load(handle)
    except FileNotFoundError:
        return []


def of_lesson(slug, code='ca'):
    """The ones of a pronunciation lesson; a lesson without a slug has none."""
    return [item for item in load(code) if slug and item.get('lesson') == slug]


def lesson_key(lesson):
    """The name tongue twisters know a section's phonetics lesson by, if any."""
    return lesson.get('sound') or lesson.get('slug')


def page(code, lessons):
    """What the page's template needs; *lessons*: {slug: (title, address)}."""
    return {'twisters': load(code), 'lessons': lessons, 'levels': LEVELS, 'slow': SLOW, 'normal': NORMAL,
            'locale': get_locale()}
