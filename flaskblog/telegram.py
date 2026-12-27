"""The Telegram bot @langs_app answers a private message (/start, or
anything else) with a welcome and a button that opens the site as a Mini App.

Telegram posts each message to /telegram/webhook (set by the workflow
"Telegram bot profile"), and the answer goes back in the same response as a
Bot API call ("method": "sendMessage"), so the site needs no token. Anyone
else posting here only gets that JSON back: nothing is stored or sent.
"""

from flask import Blueprint, jsonify, request, url_for

from flaskblog.i18n import gettext as _
from flaskblog.i18n import use_language

telegram = Blueprint('telegram', __name__)

# As layout.html maps the Telegram language: Russian to Ukrainian, Catalan
# (never picked automatically) to Spanish, the rest to English.
LANGUAGES = {'uk': 'uk', 'ru': 'uk', 'en': 'en', 'es': 'es', 'fr': 'fr', 'de': 'de', 'ca': 'es'}


@telegram.route('/telegram/webhook', methods=['POST'])
def webhook():
    update = request.get_json(silent=True)
    message = update.get('message') if isinstance(update, dict) else None
    chat = message.get('chat') if isinstance(message, dict) else None
    if not isinstance(chat, dict) or chat.get('type') != 'private' or not isinstance(chat.get('id'), int):
        return '', 200  # groups, edits, anything else: nothing to say
    sender = message.get('from') if isinstance(message.get('from'), dict) else {}
    code = str(sender.get('language_code') or '').lower().split('-')[0]
    use_language(LANGUAGES.get(code, 'en'))
    return jsonify(
        method='sendMessage',
        chat_id=chat['id'],
        text=_('Привіт! Тут можна вивчати каталанську: граматика від A1 до C1, словник, дієвідміна і уроки вимови з озвученням. Натисніть кнопку нижче, щоб почати.'),
        reply_markup={'inline_keyboard': [[{
            'text': _('Відкрити Langs'),
            'web_app': {'url': url_for('main.home', _external=True, _scheme='https')},
        }]]},
    )
