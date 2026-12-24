"""The same book in two languages, sentence beside sentence.

A novel translated for the site keeps the paragraphs of its original
(reader/data/works/<slug>/original/<code>/, langsites/data/<code>/works/
<slug>/), so a sentence selected while reading has its translation in the
book itself: better than any machine's. Where the page's language has no
translation of the chapter, the browser's model is given the English
original instead of its own English (static/reader.js).

Within a paragraph the sentences are matched by their length and the way
they end (Gale and Church, 1993): one with one, or two or three with one.
"""

import functools
import math
import re

from flaskblog.reader import works

_END = re.compile(r'[.!?…][.!?…"»”’\')\]]*$')
_TITLE = re.compile(r'^\W*(?:Mr|Mrs|Ms|Dr|St|Sr|Sra|Srta|Dra|M|Mme|Mlle|Hr|Fr|\w)\.$')

# (sentences here, sentences there): what it costs to match them so.
SHAPES = {(1, 1): 0.0, (1, 2): 2.0, (2, 1): 2.0, (1, 3): 4.5, (3, 1): 4.5, (2, 2): 4.0, (2, 3): 5.5, (3, 2): 5.5,
          (3, 3): 7.0, (1, 0): 9.0, (0, 1): 9.0}


def sentences(text):
    """The sentences of a paragraph, cut only between words, so that the words
    of all of them are the words of the paragraph: "«Qui és?», va dir." is one."""
    found, now = [], []
    words = text.split()
    for word, following in zip(words, words[1:] + ['']):
        now.append(word)
        first = re.search(r'[^\W\d_]', following)
        if not following or (_END.search(word) and not _TITLE.match(word) and not (first and first.group().islower())):
            found.append(' '.join(now))
            now = []
    return found


def _cost(here, there, ratio):
    """How unlikely it is that these say the same."""
    if not here or not there:
        return 0.0
    left, right = len(' '.join(here)) * ratio, len(' '.join(there))
    cost = abs(left - right) / math.sqrt((left + right) * 1.7 + 8)
    for mark in '?!':
        cost += 0.8 * abs(sum(mark in s for s in here) - sum(mark in s for s in there))
    return cost + 0.7 * (bool(re.match(r'["«“]', here[0])) != bool(re.match(r'["«“]', there[0])))


def align(here, there):
    """[(sentences here, sentences there)] of a paragraph and its translation."""
    a, b = sentences(here), sentences(there)
    ratio = max(len(there), 1) / max(len(here), 1)
    best = {(0, 0): (0.0, None)}
    for i in range(len(a) + 1):
        for j in range(len(b) + 1):
            if (i, j) not in best:
                continue
            for (di, dj), price in SHAPES.items():
                to = (i + di, j + dj)
                if to[0] <= len(a) and to[1] <= len(b):
                    cost = best[i, j][0] + price + _cost(a[i:to[0]], b[j:to[1]], ratio)
                    if to not in best or cost < best[to][0]:
                        best[to] = (cost, (i, j))
    end = (len(a), len(b))
    if end not in best:
        return [(a, b)]
    pairs = []
    while best[end][1] is not None:
        start = best[end][1]
        pairs.append((a[start[0]:end[0]], b[start[1]:end[1]]))
        end = start
    return pairs[::-1]


@functools.lru_cache(maxsize=256)
def paragraphs(code, slug, number):
    """The paragraphs of chapter *number* of a novel in language *code*, or
    None. The same slug in another language is a translation of the book."""
    from flaskblog.langsites import reading
    if code == 'ca':
        work = works.load(slug)
        place = works.find_chapter(work, number) if work and works.published(work) else None
        return place[1].paragraphs if place else None
    work = reading.work(code, slug)
    if work is None or work['kind'] != 'novel' or not works.published(work):
        return None
    index = next((item['number'] for item in work['parts'] if item['chapter'] == number), None)
    return reading.part(work, index)['paragraphs'] if index else None


def beside(code, slug, number, target):
    """The language whose text helps to translate this chapter into *target*:
    the target itself, else English for the model, else None."""
    here = paragraphs(code, slug, number)
    for other in (target, 'en'):
        there = paragraphs(other, slug, number) if here and other != code else None
        if there and len(there) == len(here):
            return other
    return None


@functools.lru_cache(maxsize=64)
def chapter(code, slug, number, other):
    """For every paragraph [[words here, the same in *other*], ...]: the words
    are counted as the page counts them, from one space to the next."""
    here, there = paragraphs(code, slug, number), paragraphs(other, slug, number)
    if not here or not there or len(here) != len(there):
        return None
    found = []
    for left, right in zip(here, there):
        rows = []
        for mine, theirs in align(left, right):
            if mine or not rows:
                rows.append([len(' '.join(mine).split()), ' '.join(theirs)])
            else:
                rows[-1][1] += ' ' + ' '.join(theirs)
        found.append(rows)
    return found
