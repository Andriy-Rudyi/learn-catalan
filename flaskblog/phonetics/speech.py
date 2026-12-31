"""What the recogniser heard ("record yourself and compare"): which models of
TinyASR, Telegram's speech recognition for the device itself, and where they are.

The visitor's browser downloads the model of the language once and recognises
by itself (static/speech-check.js), so the recording never leaves the device
and the server does nothing. TinyASR has no Catalan: its Spanish model calls
three words in four wrong, so the Catalan model is the site's own, trained
from en-es-it-pt with TinyASR's recipe (static/vendor/tinyasr-ca/README.md).

The files come from the project's own repository, at a fixed commit (the
Catalan one from this site), and one is used only when its SHA-256 is the one
below. To update: the commit, the sizes and hashes here, and the engine in
static/vendor/ of the same version.
"""

from flask import url_for

from flaskblog import features
from flaskblog.i18n import gettext as _

_COMMIT = 'c2e03f26442ab2e4b9e14c3919a85eede2f86d84'
_ENGINE = 'vendor/tinyasr-10/tinyasr.wasm.gz'

# (file, bytes to download, SHA-256 of the file unpacked)
_EN_UK = ('en-ru-uk.tzf.gz', 33400935, '78ab8bfdf294829dcc804ec9403283bb9ce4e69483ea59812c49ea5934b7ee69')
_ES = ('en-es-it-pt.tzf.gz', 32201841, '93d31b5893148bc52012611ad0075fd84d1b51eee5b32bac8fca39fa1c8afdf3')
_FR_DE = ('fr-de.tzf.gz', 32274593, '18d414e8063fc51930fde88790432d1072043f8a23962c494371471d3cdbb4dc')
_CA = ('ca.tzf.gz', 29152984, '38c2a27220c664f05e4179775a44a4a4020de4c51e9c0525d6bfed78a12d8fe3')
MODELS = {'en': _EN_UK, 'uk': _EN_UK, 'es': _ES, 'fr': _FR_DE, 'de': _FR_DE, 'ca': _CA}
# Ours, from the site itself. Not named .gz: a server would send that as
# Content-Encoding: gzip, the browser would unpack it on the way and the
# download would pass 100 %.
OWN = {'ca.tzf.gz': 'vendor/tinyasr-ca/ca.tzf.gz.bin'}
# Tells speech from silence; every model needs it.
PAUSES = ('silero_vad.onnx.gz', 1936861, 'f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31')

# Tried in turn.
MIRRORS = (
    'https://raw.githubusercontent.com/dkaraush/tinyasr/' + _COMMIT + '/models/{name}',
    'https://dkaraush.github.io/tinyasr/models/{name}',
)


def page_config(voice):
    """What static/speech-check.js needs for a page read by *voice* ("en-US",
    "fr"); None when there is no model or the check is switched off."""
    lang = voice.split('-')[0]
    if lang not in MODELS or not features.enabled('speech_check'):
        return None
    return {
        'lang': lang,
        'files': [dict({'name': name, 'size': size, 'sha256': digest},
                       **({'url': url_for('static', filename=OWN[name])} if name in OWN else {}))
                  for name, size, digest in (MODELS[lang], PAUSES)],
        'mirrors': list(MIRRORS),
        'worker': url_for('static', filename='speech-worker.js'),
        'wasm': url_for('static', filename=_ENGINE),
        'strings': _strings(round((MODELS[lang][1] + PAUSES[1]) / 1e6), MODELS[lang][0] in OWN),
    }


def _strings(size, ours):
    if ours:
        note = _('Мовлення розпізнає модель TinyASR від Telegram, яку ми навчили каталанської, просто у вашому браузері: запис нікуди не надсилається. Вона ще вчиться й помиляється частіше, ніж для інших мов. Перший раз вона завантажується ({size} МБ), краще через Wi-Fi.')
    else:
        note = _('Мовлення розпізнає модель TinyASR від Telegram просто у вашому браузері: запис нікуди не надсилається. Перший раз вона завантажується ({size} МБ), краще через Wi-Fi.')
    return {
        'start': _('Що почула програма?'),
        'note': note.format(size=size),
        'loading': _('Завантажую модель: {percent}%'),
        'wait': _('Розпізнаю запис…'),
        'heard': _('Програма почула:'),
        'nothing': _('Програма нічого не розчула. Запишіть ще раз, ближче до мікрофона.'),
        'silence': _('Мікрофон записав лише тишу. Запишіть ще раз, а якщо не допоможе, оновіть сторінку.'),
        'all': _('Усі слова розпізнано.'),
        'other': _('Позначені слова програма почула інакше. Повторіть їх повільніше й порівняйте зі зразком.'),
        'mistakes': _('Програма теж помиляється, найчастіше на коротких словах і на словах, що звучать однаково.'),
        'failed': _('Не вдалося розпізнати запис.'),
    }
