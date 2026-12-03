"""The topics and regional labels of a language's words in Wiktionary, for
the word lists of the sections (flaskblog/langsites/catalog.py).

Reads a kaikki.org extract on stdin (it is large: stream it, do not keep
it) and writes JSON lines {"k": word, "pos": part of speech, "topics":
[...], "tags": [...]}: the fields its meanings belong to, and the regional
labels all its meanings share. For example:

    curl -s https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl |
        python scripts/wiktionary_labels.py > labels/es.jsonl
    flask langsites catalog es --wiktionary labels
"""
import json, sys
POS = {'noun': 'noun', 'verb': 'verb', 'adj': 'adjective', 'adv': 'adverb', 'pron': 'pronoun',
       'prep': 'preposition', 'conj': 'conjunction', 'intj': 'interjection', 'num': 'numeral',
       'det': 'pronoun', 'article': 'article', 'phrase': 'phrase', 'name': 'noun'}
out = {}
for line in sys.stdin:
    try:
        e = json.loads(line)
    except ValueError:
        continue
    pos = POS.get(e.get('pos'))
    word = (e.get('word') or '').replace('́', '').lower().strip()
    if not pos or not word:
        continue
    topics, tags = set(), set()
    senses = e.get('senses') or []
    real = [s for s in senses if not s.get('form_of') and not s.get('alt_of')]
    for s in real:
        topics.update(s.get('topics') or ())
        for t in s.get('tags') or ():
            if t[:1].isupper():
                tags.add(t)
    # A tag counts for the word only when all its meanings carry it
    # (a word used everywhere with one regional meaning is not regional).
    if real:
        common = None
        for s in real:
            own = {t for t in (s.get('tags') or ()) if t[:1].isupper()}
            common = own if common is None else common & own
        tags = common or set()
    if topics or tags:
        slot = out.setdefault((word, pos), [set(), set()])
        slot[0] |= topics
        slot[1] |= tags
for (word, pos), (topics, tags) in out.items():
    sys.stdout.write(json.dumps({'k': word, 'pos': pos, 'topics': sorted(topics), 'tags': sorted(tags)},
                                ensure_ascii=False) + '\n')
