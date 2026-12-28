"""The two models of handwriting in the writing lessons: *joined* (letters
joined, large loops in the capitals) and *plain* (letters apart). Both are
fonts, made by scripts/handwriting_fonts.py together with their measures:
a capital like Г reaches far over its neighbour, so a letter is placed by
where its ink begins and ends. Sizes are in hundredths of a capital."""

import json
import os

_HERE = os.path.dirname(__file__)
FILES = {hand: os.path.join(os.path.dirname(_HERE), 'static', 'vendor', 'propys', file)
         for hand, file in (('joined', 'PropysJoined.ttf'), ('plain', 'PropysPlain.ttf'))}
NAMES = {'joined': 'З’єднане', 'plain': 'Просте'}
DEFAULT = 'joined'
OUTLINE = {'joined': 10, 'plain': 8}  # how wide the outline is drawn: the plain letters are thicker themselves
PAPER = {'joined': 380, 'plain': 312}  # how wide a card must be for the widest pair

with open(os.path.join(_HERE, 'data', 'hands.json'), encoding='utf-8') as _file:
    _MEASURES = json.load(_file)


def size(hand):
    """The font size at which a capital is 100 high."""
    return 100000 / _MEASURES[hand]['capital']


def small(hand):
    """How high a small letter is."""
    return 100 * _MEASURES[hand]['small'] / _MEASURES[hand]['capital']


def reach(hand, text):
    """Where the ink of *text* begins and ends, from where it is written."""
    unit = 100 / _MEASURES[hand]['capital']
    letters, at, left, right = _MEASURES[hand]['letters'], 0, 0, 0
    for index, char in enumerate(text):
        begins, ends, advance = letters.get(char, (0, 0, 0))
        left = min(left, at + begins) if index else begins
        right = max(right, at + ends)
        at += advance
    return left * unit, right * unit


def place(hand, chars, gap=24):
    """*chars* side by side, their ink *gap* apart: ([(char, x)], width)."""
    out, at = [], 0
    for char in chars:
        left, right = reach(hand, char)
        out.append((char, round(at - left, 1)))
        at += right - left + gap
    return out, round(at - gap, 1)
