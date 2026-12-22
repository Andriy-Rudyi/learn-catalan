"""Set the Telegram bot's name, descriptions, menu button and webhook from
deploy/telegram/langs_app.json, in every language listed there.

BotFather sets these in one language only; the Bot API takes a language code
("" = everyone else). Run by the workflow "Telegram bot profile" with the
bot's token in TELEGRAM_BOT_TOKEN (a GitHub secret): the token is part of the
API's address, so it never appears in what this prints.

    TELEGRAM_BOT_TOKEN=... python scripts/telegram_bot_profile.py [--dry-run]
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

PROFILE = os.path.join(os.path.dirname(__file__), '..', 'deploy', 'telegram', 'langs_app.json')
LIMITS = {'name': 64, 'description': 512, 'short_description': 120}


def load(path=PROFILE):
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def texts(profile):
    """{language code: {name, description, short_description}}, "same_as" resolved."""
    languages = profile['languages']
    return {code: languages[entry['same_as']] if 'same_as' in entry else entry
            for code, entry in languages.items()}


def calls(profile):
    """The Bot API calls that set the profile, in order."""
    out = []
    for code, entry in texts(profile).items():
        out.append(('setMyName', {'name': entry['name'], 'language_code': code}))
        out.append(('setMyDescription', {'description': entry['description'], 'language_code': code}))
        out.append(('setMyShortDescription', {'short_description': entry['short_description'],
                                              'language_code': code}))
    button = profile['menu_button']
    out.append(('setChatMenuButton', {'menu_button': {
        'type': 'web_app', 'text': button['text'], 'web_app': {'url': button['url']}}}))
    if profile.get('webhook'):
        # Messages go to the site, which answers /start (flaskblog/telegram.py).
        out.append(('setWebhook', {'url': profile['webhook'], 'allowed_updates': ['message'],
                                   'drop_pending_updates': True}))
    return out


def call(token, method, params):
    request = urllib.request.Request(
        'https://api.telegram.org/bot{}/{}'.format(token, method),
        data=json.dumps(params).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            answer = json.load(error)
            wait = answer.get('parameters', {}).get('retry_after')
            if error.code == 429 and wait and wait <= 120 and attempt < 2:
                print('  {}: too many requests, waiting {} s'.format(method, wait))
                time.sleep(wait + 1)
                continue
            return answer
        except (urllib.error.URLError, ConnectionError) as error:
            # A dropped connection (it happened once, 22.12): try again.
            if attempt == 2:
                return {'ok': False, 'description': 'no connection ({})'.format(
                    getattr(error, 'reason', error))}
            time.sleep(5 * (attempt + 1))
    return answer


def main(argv):
    profile = load()
    planned = calls(profile)
    if '--dry-run' in argv:
        for method, params in planned:
            print(method, json.dumps(params, ensure_ascii=False))
        return 0
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not token:
        print('TELEGRAM_BOT_TOKEN is not set: nothing changed.')
        return 1
    me = call(token, 'getMe', {})
    username = (me.get('result') or {}).get('username', '')
    if username.lower() != profile['bot'].lower():
        # A token of another bot (the laptop's alerts) must not get this profile.
        print('The token belongs to @{}, not @{}: nothing changed.'.format(username or '?', profile['bot']))
        return 1
    print('Bot: @{} (id {})'.format(username, me['result'].get('id')))
    failed = 0
    for method, params in planned:
        answer = call(token, method, params)
        language = params.get('language_code', '')
        print('{} [{}]: {}'.format(method, language or 'default',
                                   'ok' if answer.get('ok') else answer.get('description', 'failed')))
        failed += not answer.get('ok')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
