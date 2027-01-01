"""The home of a language, the same for all six (templates/language_home.html):
the Catalan one (main/routes.py) and the sections' (langsites/routes.py)."""

from flaskblog.i18n import gettext as _
from flaskblog.lesson_list import LEVELS

_TITLES = {
    'ca': 'Вивчайте каталонську українською',
    'uk': 'Вивчайте українську',
    'en': 'Вивчайте англійську',
    'es': 'Вивчайте іспанську',
    'fr': 'Вивчайте французьку',
    'de': 'Вивчайте німецьку',
}
# What a part is, on its card.
_ABOUT = {
    'alphabet': 'Літери та їхні звуки: із цього починають.',
    'vocabulary': 'Слова за темами: пояснення, приклади й вправи.',
    'dictionary': 'Слова з перекладом, прикладами та рівнем. Збирайте власний словник і позначайте вивчене.',
    'conjugator': 'Усі часи та способи дієслів із перекладом.',
    'phonetics': 'Звуки, наголос і вимова з транскрипцією та озвученими прикладами.',
    'writing': 'Друковані й рукописні літери: прописи на екрані та для друку.',
    'tongue-twisters': 'Короткі фрази для вимови: слухайте, повторюйте й записуйте себе.',
    'course': 'Розмова, повторення й підготовка до іспитів.',
    'text': 'Вставте будь-який текст: натиснуте слово одразу перекладається.',
    'reading': 'Книжки й оповідання з перекладом та озвученням.',
    'translator': 'Переклад слів, речень і цілих текстів.',
}


def about_grammar(levels):
    """The grammar's card, with the levels the course really has."""
    present = [level for level in LEVELS if level in levels]
    if len(present) < 2:
        return _('Короткі пояснення, приклади й вправи з відповідями.')
    return _('Короткі пояснення, приклади й вправи з відповідями, від {first} до {last}.',
             first=present[0], last=present[-1])


def card(key, name, icon, url, count='', about=None, ready=True):
    return {'key': key, 'name': name, 'icon': icon, 'url': url, 'count': count, 'ready': ready,
            'about': about or _(_ABOUT[key])}


def page(code, native, cards):
    """What the template takes; the two buttons lead to the grammar and the phonetics."""
    urls = {item['key']: item['url'] for item in cards}
    return {'home_code': code, 'home_native': native, 'home_title': _(_TITLES[code]), 'cards': cards,
            'start_url': urls.get('grammar'), 'sounds_url': urls.get('alphabet') or urls.get('phonetics')}
