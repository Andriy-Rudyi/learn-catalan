"""The names in the admin panel's data files (places on the map, planned books,
topics of the shelf's books) in English and Catalan.

The files are written in Ukrainian; names.tsv has their translations, one text
a line: Ukrainian, English, Catalan. As with the courses, a language that is
not there is shown the English. A text without a line is shown as it is; the
tests check that none is missing.
"""

import csv
import functools
import io
import os

from flaskblog.i18n import SOURCE_LANGUAGE, get_locale

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'names.tsv')


@functools.lru_cache(maxsize=1)
def load():
    """{Ukrainian text: {'en': ..., 'ca': ...}}"""
    with io.open(FILE, encoding='utf-8', newline='') as handle:
        rows = csv.DictReader(handle, delimiter='\t', quoting=csv.QUOTE_NONE)
        return {row['uk']: {'en': row['en'], 'ca': row['ca']} for row in rows}


def name(text):
    """*text* of a data file in the language of the page."""
    locale = get_locale()
    found = load().get(text)
    if locale == SOURCE_LANGUAGE or not found:
        return text
    return found.get(locale) or found['en']
