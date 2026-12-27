"""Cards: the words of "My dictionary" come back just before they would be
forgotten (a Leitner schedule).

Each word sits in a box. Remembering it moves it up a box and shows it
again later (1, 3, 7, 14, 30, 60 days); "hard" keeps it in its box;
forgetting it puts it back in box 0, to be shown again in a couple of
minutes. A word remembered in the top box is marked "known" and leaves the
cards. Only the person's own words of one language are shown (Catalan, or a
language section), "learning" ones only, and at most SESSION_SIZE in a row
before a break, so that a list of hundreds of words does not come at once.
"""

from datetime import timedelta

from flaskblog import db
from flaskblog.models import UserWord

AGAIN, HARD, GOOD = 'again', 'hard', 'good'
GRADES = (AGAIN, HARD, GOOD)
BOX_DAYS = (0, 1, 3, 7, 14, 30, 60)
TOP_BOX = len(BOX_DAYS) - 1
AGAIN_MINUTES = 2
# A forgotten word is shown again this early when nothing else is left.
AGAIN_AHEAD = timedelta(minutes=10)
SESSION_SIZE = 20
# The reminder (templates/layout.html, static/popups.js) counts a word never
# reviewed only from the day after it was saved, not the moment it is added.
NEW_WORD_DELAY = timedelta(days=1)


def schedule(box, grade):
    """(new box, when to show it again, learnt) after *grade*."""
    if grade == AGAIN:
        return 0, timedelta(minutes=AGAIN_MINUTES), False
    if grade == HARD:
        box = max(1, box)
        return box, timedelta(days=BOX_DAYS[box]), False
    if box >= TOP_BOX:
        return TOP_BOX, timedelta(days=BOX_DAYS[TOP_BOX]), True
    return box + 1, timedelta(days=BOX_DAYS[box + 1]), False


def answer(item, grade, now):
    """Record the answer *grade* about *item*."""
    box, delay, learnt = schedule(item.box or 0, grade)
    item.box = box
    item.due_at = now + delay
    item.last_reviewed = now
    if learnt:
        item.status = UserWord.STATUS_KNOWN


def reset(item):
    """A word marked "learning" again starts over."""
    item.box = 0
    item.due_at = None


def _learning(user_id, lang):
    return UserWord.query.filter_by(user_id=user_id, lang=lang,
                                    status=UserWord.STATUS_LEARNING)


def _due(user_id, lang, now):
    return _learning(user_id, lang).filter(
        db.or_(UserWord.due_at.is_(None), UserWord.due_at <= now))


def due_count(user_id, lang, now):
    return _due(user_id, lang, now).count()


def reminder(user_id, now):
    """({language code or None: how many words wait}, when the next word
    comes back or None), for the reminder shown on the pages of the site."""
    def words():
        return UserWord.query.filter_by(user_id=user_id, status=UserWord.STATUS_LEARNING)

    waiting = (words()
               .filter(db.or_(UserWord.due_at <= now,
                              db.and_(UserWord.due_at.is_(None),
                                      UserWord.date_added <= now - NEW_WORD_DELAY)))
               .with_entities(UserWord.lang, db.func.count(UserWord.id))
               .group_by(UserWord.lang).all())
    following = words().filter(UserWord.due_at > now).order_by(UserWord.due_at).first()
    return dict(waiting), following.due_at if following is not None else None


def next_card(user_id, lang, now):
    """The word to show now: words seen before that are due (the longest
    waiting first), then new ones (the oldest first), then a word just
    forgotten even if its couple of minutes are not over."""
    card = (_due(user_id, lang, now)
            .order_by(UserWord.due_at.is_(None), UserWord.due_at, UserWord.date_added, UserWord.id)
            .first())
    if card is None:
        card = (_learning(user_id, lang)
                .filter(UserWord.box == 0, UserWord.due_at <= now + AGAIN_AHEAD)
                .order_by(UserWord.due_at).first())
    return card


def next_due_at(user_id, lang):
    """When the next word comes back, for the "all done" page."""
    item = (_learning(user_id, lang).filter(UserWord.due_at.isnot(None))
            .order_by(UserWord.due_at).first())
    return item.due_at if item is not None else None


def intervals(box):
    """{grade: (box, delay, learnt)}, for the labels of the buttons."""
    return {grade: schedule(box or 0, grade) for grade in GRADES}
