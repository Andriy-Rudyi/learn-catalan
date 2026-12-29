"""The admin panel in the language of the page.

Flask-Admin has words of its own ("List", "Create", "Record was successfully
saved."). It takes their translations from Flask-Babel, which this site does
not use, so its panel was always in English; the ones it brings are poor too
(the Catalan "Failed to create record" says "delete"). Here its English
strings are matched to Ukrainian ones, translated like every other string of
the site (flaskblog/i18n, /translate).

Flask-Admin's modules take ``gettext`` by name when they are imported, so this
module replaces it first: import ModelView through ``PanelView`` here, never
from flask_admin.contrib.sqla.
"""

from datetime import datetime

from flask_admin import babel

from flaskblog.i18n import gettext, get_locale, lazy_gettext as _l

# Flask-Admin's string -> ours. A string that is not here stays in English.
WORDS = {
    'Home': 'Головна',
    'List': 'Список',
    'Create': 'Створити',
    'New': 'Новий запис',
    'Edit': 'Редагувати',
    'Delete': 'Видалити',
    'Delete?': 'Видалити?',
    'Details': 'Докладніше',
    'Filter': 'Фільтр',
    'Add': 'Додати',
    'Add Filter': 'Додати фільтр',
    'Apply': 'Застосувати',
    'Reset Filters': 'Скинути фільтри',
    'Search': 'Пошук',
    'Export': 'Експорт',
    'items': 'на сторінці',
    'Save': 'Зберегти',
    'Save and Add Another': 'Зберегти й додати ще',
    'Save and Continue Editing': 'Зберегти й редагувати далі',
    'Cancel': 'Скасувати',
    'Yes': 'Так',
    'No': 'Ні',
    'With selected': 'З вибраними',
    'Select all records': 'Вибрати всі записи',
    'Select record': 'Вибрати запис',
    'Sort by %(name)s': 'Упорядкувати: %(name)s',
    'Create New Record': 'Новий запис',
    'Edit Record': 'Редагувати запис',
    'View Record': 'Переглянути запис',
    'Delete Record': 'Видалити запис',
    'Delete record': 'Видалити запис',
    'Please select model': 'Виберіть запис',
    'Please select at least one record.': 'Виберіть хоча б один запис.',
    'Are you sure you want to delete this record?': 'Видалити цей запис?',
    'Are you sure you want to delete selected records?': 'Видалити вибрані записи?',
    'There are no items in the table.': 'Записів немає.',
    'Record does not exist.': 'Такого запису немає.',
    'Record was successfully created.': 'Запис створено.',
    'Record was successfully saved.': 'Запис збережено.',
    'Record was successfully deleted.': 'Запис видалено.',
    '%(count)s records were successfully deleted.': 'Видалено записів: %(count)s.',
    'Failed to create record. %(error)s': 'Не вдалося створити запис. %(error)s',
    'Failed to update record. %(error)s': 'Не вдалося зберегти запис. %(error)s',
    'Failed to delete record. %(error)s': 'Не вдалося видалити запис. %(error)s',
    'Failed to delete records. %(error)s': 'Не вдалося видалити записи. %(error)s',
    'Integrity error. %(message)s': 'База даних не прийняла запис. %(message)s',
    'Permission denied.': 'Доступ заборонено.',
    'Invalid Filter Value: %(value)s': 'Хибне значення фільтра: %(value)s',
    'Not a valid choice': 'Такого варіанта немає',
    'Invalid Choice: could not coerce': 'Такого варіанта немає',
    'Already exists.': 'Таке вже є.',
    'Invalid time format': 'Хибний формат часу',
    'This field requires at least one item.': 'Тут потрібен хоча б один запис.',
    'equals': 'дорівнює',
    'not equal': 'не дорівнює',
    'contains': 'містить',
    'not contains': 'не містить',
    'greater than': 'більше за',
    'smaller than': 'менше за',
    'empty': 'порожнє',
    'in list': 'є у списку',
    'not in list': 'немає у списку',
    'between': 'між',
    'not between': 'не між',
}


def _panel_text(string, **variables):
    # Some of the strings end up between '' in the onclick of a button.
    text = gettext(WORDS[string]).replace("'", '’') if string in WORDS else string
    try:
        return text % variables if variables else text
    except (KeyError, TypeError, ValueError):  # a broken translation from /translate
        return string % variables


def _panel_plural(singular, plural, num, **variables):
    variables.setdefault('num', num)
    return _panel_text(singular if num == 1 else plural, **variables)


def _panel_lazy(string, **_variables):
    return _l(WORDS[string]) if string in WORDS else string


babel.gettext, babel.ngettext, babel.lazy_gettext = _panel_text, _panel_plural, _panel_lazy

from flask_admin.contrib.sqla import ModelView  # noqa: E402 (after the replacement, see above)
from flask_admin.form import BaseForm  # noqa: E402
from flask_admin.model.typefmt import BASE_FORMATTERS  # noqa: E402
from flask_admin.tools import rec_getattr  # noqa: E402


class _FormTranslations:
    """Messages of a form's fields: Flask-Admin's own, else those of WTForms."""

    def __init__(self, wtforms):
        self.wtforms = wtforms

    def gettext(self, string):
        return _panel_text(string) if string in WORDS else self.wtforms.gettext(string)

    def ngettext(self, singular, plural, n):
        return self.wtforms.ngettext(singular, plural, n)


class _FormMeta:
    locales = property(lambda meta: [get_locale()])

    def get_translations(self, form):
        return _FormTranslations(super().get_translations(form))


BaseForm.Meta = _FormMeta

# The columns and form fields of every table in the panel.
LABELS = {
    'id': _l('№'),
    'author': _l('Автор'),
    'box': _l('Коробка карток'),
    'content': _l('Текст'),
    'count': _l('Скільки разів'),
    'date_added': _l('Додано'),
    'date_posted': _l('Опубліковано'),
    'display_term': _l('Слово'),
    'display_translation': _l('Переклад'),
    'due_at': _l('Повторити'),
    'email': _l('Електронна адреса'),
    'email_confirmed_at': _l('Адресу підтверджено'),
    'email_pending': _l('Нова адреса (не підтверджена)'),
    'example': _l('Приклад'),
    'example_ca': _l('Приклад каталонською'),
    'examples': _l('Приклади'),
    'exercises': _l('Вправи'),
    'explanation': _l('Пояснення'),
    'first_seen': _l('Уперше'),
    'gender': _l('Рід'),
    'google_id': _l('Номер у Google'),
    'image_file': _l('Файл фото'),
    'lang': _l('Мова'),
    'languages': _l('Мови'),
    'last_reviewed': _l('Останнє повторення'),
    'last_seen': _l('Востаннє'),
    'level': _l('Рівень'),
    'note': _l('Нотатка'),
    'notes': _l('Примітки'),
    'number': _l('Номер'),
    'owner': _l('Власник'),
    'part_of_speech': _l('Частина мови'),
    'password': _l('Пароль (зашифрований)'),
    'post': _l('Допис'),
    'post_id': _l('Номер допису'),
    'pronunciation': _l('Вимова'),
    'reviewed': _l('Перевірено'),
    'section': _l('Розділ граматики'),
    'status': _l('Стан'),
    'summary': _l('Коротко'),
    'telegram_id': _l('Номер у Telegram'),
    'term': _l('Слово'),
    'text': _l('Текст'),
    'title': _l('Заголовок'),
    'topic': _l('Тема'),
    'translation': _l('Переклад'),
    'translation_en': _l('Переклад англійською'),
    'translations': _l('Переклади'),
    'user': _l('Користувач'),
    'user_id': _l('Номер користувача'),
    'username': _l('Ім’я користувача'),
    'variety': _l('Різновид'),
    'variety_source': _l('Звідки відомий різновид'),
    'video_links': _l('Посилання на відео'),
    'word': _l('Слово'),
    'word.term': _l('Слово'),
    'word_id': _l('Номер слова'),
}


class PanelView(ModelView):
    """A table of the database in the panel, with its columns named in the
    language of the page.

    One column names the record (the first, or ``name_column``): in the list
    it leads to the form, and it heads the form."""

    name_column = None

    column_labels = LABELS
    column_type_formatters = {**BASE_FORMATTERS, datetime: lambda view, value, name: view.show_date(value)}
    can_set_page_size = True
    list_template = 'admin/panel_list.html'
    create_template = 'admin/panel_create.html'
    edit_template = 'admin/panel_edit.html'

    @staticmethod
    def show_date(value):
        return value.strftime('%d.%m.%Y %H:%M') if value else ''

    def record_name(self, record):
        value = rec_getattr(record, self.name_column or self.column_list[0], None)
        name = ' '.join(str(value or '').split())
        return name if len(name) <= 80 else name[:79] + '…'

    def search_placeholder(self):
        if not self.column_searchable_list:
            return None
        return ', '.join(str(self.column_labels.get(name, name)) for name in self.column_searchable_list)

    def _get_list_extra_args(self):
        # Flask-Admin carries unknown arguments along in its links: an old
        # ?lang= there would undo a language chosen since.
        found = super()._get_list_extra_args()
        found.extra_args.pop('lang', None)
        return found
