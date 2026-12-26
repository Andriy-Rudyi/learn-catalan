"""Tongue twisters (/tongue-twisters): each trains one sound and belongs to
the pronunciation lesson that explains it.

data/tongue_twisters.json is a list, in the order of the page::

    {"slug": "plou-poc", "text": "Plou poc...", "spelling": "o, ò", "ipa": "ɔ",
     "lesson": "<slug of a phonetics lesson>", "level": "easy|medium|hard",
     "origin": "folk|site", "uk": "...", "en": "...", "es": "...", "fr": "..."}

"folk" is a traditional one (public domain), "site" one written for this
site; texts from books or other sites do not belong here. A language section
can keep a file of the same shape in langsites/data/<code>/ and pass its
path to load().
"""

import functools
import json
import os

from flaskblog.phonetics.service import DATA_DIR

TWISTERS_FILE = os.path.join(DATA_DIR, 'tongue_twisters.json')
# The names of the levels are translated in the template.
LEVELS = {'easy': 'легка', 'medium': 'середня', 'hard': 'складна'}
# Speeds of the device's voice (data-rate in static/speak.js).
SLOW, NORMAL = 0.6, 1


@functools.lru_cache(maxsize=None)
def load(path=TWISTERS_FILE):
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def of_lesson(slug):
    return [item for item in load() if item['lesson'] == slug]
