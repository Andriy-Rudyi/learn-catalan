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


def distance(first, second, limit=2):
    """How many letters to add, drop, change or swap with the next to turn
    *first* into *second*; limit + 1 once it is clearly more than *limit*."""
    if abs(len(first) - len(second)) > limit:
        return limit + 1
    before, row = None, list(range(len(second) + 1))
    for i, a in enumerate(first, 1):
        current = [i] + [0] * len(second)
        for j, b in enumerate(second, 1):
            current[j] = min(row[j] + 1, current[j - 1] + 1, row[j - 1] + (a != b))
            if before is not None and i > 1 and j > 1 and a == second[j - 2] and first[i - 2] == b:
                current[j] = min(current[j], before[j - 2] + 1)
        if min(current) > limit:
            return limit + 1
        before, row = row, current
    return min(row[-1], limit + 1)
