"""The vocabulary found in a photo of notes: which words the site's
dictionaries know, adding them to "My dictionary", and keeping the others
as suggestions for the dictionaries (WordSuggestion)."""

import re
from datetime import datetime

from flaskblog import db, sites
from flaskblog.langsites import dictionary
from flaskblog.models import UserWord, Word, WordSuggestion
from flaskblog.notes.scan import LANGS, split_endings


# Words are learnt with their article ("el cuello", "der Hund", "to envy"),
# but the dictionaries list them without it.
_ARTICLES = {lang: re.compile(pattern, re.I) for lang, pattern in {
    'ca': r"(?:(?:el|la|els|les|un|una|uns|unes)\s+|l['’]\s*)(?=\w)",
    'es': r'(?:el|la|los|las|un|una|unos|unas)\s+(?=\w)',
    'fr': r"(?:(?:le|la|les|un|une|des)\s+|l['’]\s*)(?=\w)",
    'de': r'(?:der|die|das|ein|eine)\s+(?=\w)',
    'en': r'(?:the|an?|to)\s+(?=\w)',
}.items()}


def without_article(word, lang):
    """("el cuello", "es") -> "cuello"; the word itself when it has none."""
    article = _ARTICLES.get(lang)
    match = article.match(word) if article else None
    return word[match.end():] if match else word


def _section_codes():
    return {site.code for site in sites.SECTIONS if site.code != 'ca'}


def known(word, lang):
    """What the site's dictionary of *lang* has for *word*: a Catalan Word,
    a section's entry (dict), or None. "gaitero, -a" is looked up as "gaitero",
    "el cuello" as it is and then as "cuello"."""
    word = split_endings(word)[0]
    found = _find(word, lang)
    bare = without_article(word, lang)
    return found if found is not None or bare == word else _find(bare, lang)


def _find(word, lang):
    if lang == 'ca':
        return Word.query.filter(db.func.lower(Word.term) == word.lower()).first()
    if lang in _section_codes() and dictionary.available(lang):
        entries, _form = dictionary.find(lang, word) if ' ' not in word else (dictionary.lookup(lang, word), word)
        return entries[0] if entries else None
    return None


def describe(words):
    """The words with 'known' (True/False/None: a language without a
    dictionary) and 'url' of their dictionary page."""
    from flask import url_for
    slugs = {site.code: site.slug for site in sites.SECTIONS}
    out = []
    for item in words:
        lang = item.get('lang')
        found = known(item['word'], lang) if lang in LANGS else None
        url = None
        if isinstance(found, Word):
            url = url_for('vocabulary.word', slug=found.slug)
        elif isinstance(found, dict) and lang in slugs:
            url = url_for('langsites.word', slug=slugs[lang], word=found['k'])
        translations = item.get('translations') or (
            [{'text': item['translation'], 'lang': item.get('translation_lang', '')}]
            if item.get('translation') else [])
        out.append(dict(item, translations=translations, url=url,
                        known=(found is not None) if lang in LANGS else None))
    return out


def suggest(words):
    """Count the words no dictionary of the site has, as suggestions."""
    now = datetime.utcnow()
    for item in words:
        lang = item.get('lang')
        if lang not in LANGS or known(item['word'], lang) is not None:
            continue
        term = without_article(split_endings(item['word'])[0], lang)[:100]
        row = WordSuggestion.query.filter_by(lang=lang, term=term).first()
        if row is None:
            db.session.add(WordSuggestion(lang=lang, term=term, translation=item.get('translation') or None,
                                          first_seen=now, last_seen=now))
        else:
            row.count += 1
            row.last_seen = now
            if not row.translation and item.get('translation'):
                row.translation = item['translation']


def save(user_id, items):
    """Add words to the user's "My dictionary" (each in its language's).
    Returns how many were added."""
    added = 0
    for item in items:
        lang = item.get('lang')
        if lang not in LANGS:
            continue
        word = split_endings(item['word'])[0]
        found = known(word, lang)
        translation = (item.get('translation') or '')[:255] or None
        if lang == 'ca':
            if isinstance(found, Word):
                if UserWord.query.filter_by(user_id=user_id, word_id=found.id).first():
                    continue
                db.session.add(UserWord(user_id=user_id, word_id=found.id))
            else:
                if UserWord.query.filter(UserWord.user_id == user_id, UserWord.lang.is_(None),
                                         db.func.lower(UserWord.term) == word.lower()).first():
                    continue
                db.session.add(UserWord(user_id=user_id, term=word[:100],
                                        translation=translation or '—'))
        else:
            term = found['w'].replace('́', '') if isinstance(found, dict) else word
            pos = found['pos'] if isinstance(found, dict) else None
            if UserWord.query.filter(UserWord.user_id == user_id, UserWord.lang == lang,
                                     db.func.lower(UserWord.term) == term.lower()).first():
                continue
            db.session.add(UserWord(user_id=user_id, lang=lang, term=term[:100], part_of_speech=pos,
                                    translation=translation))
        added += 1
    return added
