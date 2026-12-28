from urllib.parse import urlparse

from flask_wtf import FlaskForm
from wtforms import RadioField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from flaskblog.i18n import gettext as _
from flaskblog.i18n import lazy_gettext as _l
from flaskblog.models import SiteSuggestion

KINDS = (
    ('book', _l('Книга')),
    ('video', _l('Відео')),
    ('lesson', _l('Урок')),
    ('other', _l('Інше')),
)


def _strip(value):
    return value.strip() if value else value


def _with_scheme(value):
    """"youtube.com/..." as people type it is an https address."""
    value = _strip(value)
    return 'https://' + value if value and '://' not in value else value


def _web_address(_form, field):
    """Only http(s): the link is shown to the editors as a link."""
    try:
        parsed = urlparse(field.data)
        good = parsed.scheme in ('http', 'https') and '.' in (parsed.hostname or '')
    except ValueError:
        good = False
    if not good or any(letter.isspace() for letter in field.data):
        raise ValidationError(_('Перевірте посилання: воно має виглядати як https://…'))


class SuggestionForm(FlaskForm):
    """A book, a video, a lesson or anything else for the site."""

    kind = RadioField(_l('Що ви пропонуєте?'), choices=KINDS, default='book', validators=[DataRequired()])
    lang = SelectField(_l('Для якої мови'), validators=[Optional()])
    title = StringField(_l('Назва або тема'), filters=[_strip],
                        validators=[DataRequired(), Length(max=SiteSuggestion.TITLE_LENGTH)])
    link = StringField(_l('Посилання (необов’язково)'), filters=[_with_scheme],
                       validators=[Optional(), Length(max=SiteSuggestion.LINK_LENGTH), _web_address])
    details = TextAreaField(_l('Коментар (необов’язково)'), filters=[_strip],
                            validators=[Optional(), Length(max=SiteSuggestion.DETAILS_LENGTH)])
    submit = SubmitField(_l('Надіслати'))
