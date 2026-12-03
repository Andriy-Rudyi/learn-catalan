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
    word = (e.get('word') or '').replace('\u0301', '').lower().strip()
    if not pos or not word:
        continue
    real = [s for s in e.get('senses') or () if not s.get('form_of') and not s.get('alt_of')]
    if not real:
        continue
    # Topics: those of the first meaning only (English "can": a tin is
    # cooking, but the word is not about food).
    topics = set(real[0].get('topics') or ())
    # Regional labels: those all its meanings share (a word used everywhere
    # with one regional meaning is not regional).
    tags = None
    for sense in real:
        own = {t for t in (sense.get('tags') or ()) if t[:1].isupper()}
        tags = own if tags is None else tags & own
    slot = out.get((word, pos))
    if slot is None:
        out[(word, pos)] = [topics, tags]
    else:
        slot[0] |= topics
        slot[1] &= tags  # every entry of the word must be regional too
for (word, pos), (topics, tags) in out.items():
    if topics or tags:
        sys.stdout.write(json.dumps({'k': word, 'pos': pos, 'topics': sorted(topics),
                                     'tags': sorted(tags)}, ensure_ascii=False) + '\n')
