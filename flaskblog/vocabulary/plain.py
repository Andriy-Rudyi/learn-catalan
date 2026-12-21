"""Catalan words without accents, for a search that does not need them.

"cafe" finds "cafè", "collegi" or "col.legi" finds "col·legi". Only the
marks on Latin letters go: the Cyrillic й and ї keep theirs.
"""

import unicodedata


def plain(text):
    """*text* in lower case, without accents, ç as c and l·l as ll."""
    out = []
    for char in unicodedata.normalize('NFD', (text or '').lower()):
        if unicodedata.combining(char) and out and out[-1].isascii():
            continue
        out.append(char)
    text = unicodedata.normalize('NFC', ''.join(out))
    return text.replace('ŀ', 'l').replace('l.l', 'll').replace('·', '')
