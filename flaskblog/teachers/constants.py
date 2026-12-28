"""The choices of a teacher's page: codes in the database, labels here."""

from flaskblog.i18n import lazy_gettext as _l
from flaskblog.sites import SITES

# What can be taught: the languages of the site, shown or not.
TEACHES = tuple((site.code, site.name) for site in SITES)
SPEAKS = TEACHES + (
    ('it', _l('Італійська')),
    ('pt', _l('Португальська')),
    ('pl', _l('Польська')),
)
KINDS = (
    ('professional', _l('Професійний викладач')),
    ('tutor', _l('Репетитор')),
)
LESSON_TYPES = (
    ('conversation', _l('Розмовна практика')),
    ('grammar', _l('Граматика з нуля')),
    ('exam', _l('Підготовка до іспитів')),
    ('business', _l('Мова для роботи')),
    ('children', _l('Уроки для дітей')),
    ('relocation', _l('Мова для переїзду')),
)
LABELS = {'teaches': dict(TEACHES), 'speaks': dict(SPEAKS), 'kind': dict(KINDS),
          'lesson_types': dict(LESSON_TYPES)}

MAX_PRICE = 500  # euros an hour: a typing mistake above it
