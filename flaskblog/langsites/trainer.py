"""The pronunciation trainer of a language section
(/<section>/phonetics/trainer), the same page as the Catalan one
(flaskblog/phonetics/trainer.py, static/phonetics-trainer.js).

``langsites/data/<code>/trainer.json``::

    {"setup": {"keys": [[vowels], [consonants], [stress marks]],
               "shortcuts": {"@": "ə", ...}, "voice": "en-US",
               "nuclei": "a regular expression of one syllable's vowel",
               "same": [["eɪ", "e"], ...]},
     "units": {"<slug of a phonetics lesson>": [task, ...]}}

There is no transcription module for these languages, so every task carries
its transcription:

    transcribe  {"word": "cat", "answer": "kæt", "uk": "кіт", "ca": "gat", ...}
                (the meaning in each interface language; none is shown in
                the others; "Which word is [kæt]?" comes from it too)
    sound       {"word", "mark", "nth", "options", "answer", "ipa"}
    stress      {"word", "syllables", "answer", "ipa"}
    listen      {"options": [...]}

A lesson takes part with a "slug" in content.json.
"""

import functools
import io
import json
import os

from flaskblog.i18n import gettext as _
from flaskblog.langsites import content
from flaskblog.langsites.dictionary import DATA_DIR

QUESTIONS_PER_ROUND = 10


@functools.lru_cache(maxsize=8)
def data(code):
    try:
        with io.open(os.path.join(DATA_DIR, code, 'trainer.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def available(code):
    return bool(data(code).get('units'))


def setup(code):
    """The language settings of the page (partials/phonetics_trainer_body.html)."""
    return dict(data(code)['setup'], store='learn-catalan:{}-trainer:v1'.format(code),
                no_voice=_('На цьому пристрої немає голосу цієї мови, тому завдання на слух пропущено.'),
                help=_('Наголос ˈ ставиться перед наголошеним складом, другорядний наголос ˌ – перед складом із другорядним наголосом: [ˌjunəˈvɝsəti]. Межу між складами можна провести як завгодно: [ˈsʌˌspɛkt] і [ˈsʌsˌpɛkt] однаково правильні. [e] і [eɪ], [o] і [oʊ] зараховуються однаково; t і d між голосними пишіть [t] і [d], як у словнику: [ˈsɪti]. Дужки [ ] вводити не треба.'))


def _tasks(raw, lang):
    tasks = []
    spelled = {}
    for task in raw:
        if task['type'] == 'transcribe':
            spelled.setdefault(task['answer'], set()).add(task['word'].lower())
    for task in raw:
        if task['type'] != 'transcribe':
            tasks.append(task)
            continue
        meaning = task.get(lang, '')
        tasks.append({'type': 'transcribe', 'word': task['word'], 'meaning': meaning, 'answer': task['answer']})
        if len(spelled[task['answer']]) == 1:
            tasks.append({'type': 'spell', 'ipa': task['answer'], 'meaning': meaning, 'answer': task['word']})
    return tasks


def units(code, lang):
    """[{slug, number, title, level, lang, tasks}] for the section's
    phonetics lessons that have tasks, numbered as on the site."""
    raw = data(code).get('units', {})
    found = []
    for number, item in enumerate(content.load(code, lang).get('phonetics', ()), 1):
        if item.get('slug') in raw:
            found.append({'slug': item['slug'], 'number': number, 'title': item['title'],
                          'level': item.get('level'), 'lang': item.get('explained_in'),
                          'tasks': _tasks(raw[item['slug']], lang)})
    return found
