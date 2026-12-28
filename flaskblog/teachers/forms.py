import re

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from PIL import Image
from wtforms import (BooleanField, IntegerField, RadioField, SelectField, SelectMultipleField,
                     StringField, SubmitField, TextAreaField)
from wtforms.validators import (DataRequired, InputRequired, Length, NumberRange, Optional,
                                ValidationError)
from wtforms.widgets import CheckboxInput, ListWidget

from flaskblog.i18n import gettext as _, lazy_gettext as _l
from flaskblog.teachers.constants import KINDS, LESSON_TYPES, MAX_PRICE, SPEAKS, TEACHES

_VIDEO = re.compile(r'(?:https?://)?(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|shorts/|embed/)'
                    r'|youtu\.be/)([\w-]{11})(?![\w-])', re.ASCII)


def video_id(link):
    """The id of a YouTube address, or None."""
    match = _VIDEO.match((link or '').strip())
    return match.group(1) if match else None


def _strip(value):
    return value.strip() if value else value


class Checkboxes(SelectMultipleField):
    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class TeacherForm(FlaskForm):
    """A teacher's page: filled in once to sign up, then to change it."""

    name = StringField(_l('Ім’я, яке побачать учні'), filters=[_strip],
                       validators=[DataRequired(), Length(min=2, max=60)])
    picture = FileField(_l('Фото'), validators=[FileAllowed(['jpg', 'jpeg', 'png'])])
    kind = RadioField(_l('Хто ви'), choices=KINDS, validators=[DataRequired()])
    teaches = Checkboxes(_l('Які мови викладаєте'), choices=TEACHES, validators=[DataRequired()])
    speaks = Checkboxes(_l('Якими мовами можете пояснювати'), choices=SPEAKS, validators=[DataRequired()])
    lesson_types = Checkboxes(_l('Які уроки проводите'), choices=LESSON_TYPES)
    headline = StringField(_l('Коротко про себе, одним реченням'), filters=[_strip],
                           validators=[DataRequired(), Length(max=120)])
    about = TextAreaField(_l('Про себе і свої уроки'), filters=[_strip],
                          validators=[DataRequired(), Length(min=100, max=3000)])
    experience = TextAreaField(_l('Освіта, сертифікати, досвід'), filters=[_strip],
                               validators=[Optional(), Length(max=2000)])
    availability = StringField(_l('Коли ви вільні'), filters=[_strip],
                               validators=[Optional(), Length(max=200)])
    price = IntegerField(_l('Ціна за 60 хвилин, €'),
                         validators=[InputRequired(), NumberRange(min=0, max=MAX_PRICE)])
    trial_price = IntegerField(_l('Ціна пробного уроку, €'),
                               validators=[Optional(), NumberRange(min=0, max=MAX_PRICE)])
    video = StringField(_l('Відео-знайомство на YouTube'), validators=[Optional(), Length(max=200)])
    accepting = BooleanField(_l('Беру нових учнів'), default=True)
    agree = BooleanField(_l('Мені є 18 років, і я погоджуюся, щоб ця анкета була видима всім на сайті'),
                         validators=[DataRequired()])
    submit = SubmitField(_l('Надіслати на перевірку'))

    def validate_video(self, field):
        if video_id(field.data) is None:
            raise ValidationError(_('Потрібне посилання на відео YouTube.'))

    def validate_picture(self, field):
        if not field.data:
            return
        try:
            Image.open(field.data).verify()
        except Exception:  # Pillow raises many kinds for a file that is no picture
            raise ValidationError(_('Не вдалося прочитати фото. Виберіть інший файл JPG або PNG.'))
        field.data.seek(0)


class LessonRequestForm(FlaskForm):
    lang = SelectField(_l('Мова уроків'))
    trial = BooleanField(_l('Хочу пробний урок'))
    message = TextAreaField(_l('Повідомлення викладачу'), filters=[_strip],
                            validators=[DataRequired(), Length(min=10, max=1500)])
    contact = StringField(_l('Як з вами зв’язатися'), filters=[_strip],
                          validators=[DataRequired(), Length(max=120)])
    submit = SubmitField(_l('Надіслати запит'))


class AnswerForm(FlaskForm):
    """The teacher's answer to a request; the button pressed says which."""

    reply = TextAreaField(_l('Відповідь учневі'), filters=[_strip],
                          validators=[Optional(), Length(max=1500)])
