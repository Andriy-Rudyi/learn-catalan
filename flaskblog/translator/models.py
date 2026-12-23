"""The neural models of /translator: which files, and where they are.

They are the small models Firefox translates pages with (Mozilla, MPL 2.0),
made for an ordinary processor: the visitor's browser downloads them once
and translates by itself (static/translator-model.js), so neither the
server's memory nor its processor is needed. Every model has English on one
side: Catalan to Ukrainian goes through English.

Mozilla's own storage does not let other sites' pages read it, so the files
come from copies on Hugging Face, at a fixed revision. A file is used only
when its SHA-256 is the one of Mozilla's original (their list:
https://mozilla.github.io/translations/model-registry/), so a copy can
disappear but not change. To update a model: its new name, size and hash
here, and a revision of the copies that has it.
"""

from flask import url_for

from flaskblog import features
from flaskblog.i18n import get_locale, gettext as _

_ENGINE = 'vendor/bergamot-0.4.9/bergamot-translator-worker'

# {direction: ((file, bytes to download, SHA-256 of the file unpacked), ...)},
# the model first, then its vocabulary. The "lexical shortlist" that comes
# with each is left out on purpose: it is faster, but short sentences came
# out with broken words ("Plou" -> "Їхає дощ").
FILES = {
    'ca-en': (
        ('model.caen.intgemm.alphas.bin', 22787743,
         'b7f9c70823052f60c257eb1c4eff893abea3648aa9d1c23c8774e1e5ef061434'),
        ('vocab.caen.spm', 409662,
         '6d22da90905873c2793d0805e34e5c27901b16e7e7a7a427696696f67dfe1f0e'),
    ),
    'en-ca': (
        ('model.enca.intgemm.alphas.bin', 23174479,
         '735881c99ff303e55eb2e92a3b86762523d5dd1a4797b2574b851062051426ee'),
        ('vocab.enca.spm', 409866,
         '64ebcb5f6cb5a954ced615e48a44a85e77a644e4910544014b299b8ee0fa1b1f'),
    ),
    'uk-en': (
        ('model.uken.intgemm.alphas.bin', 12677432,
         '2e7b8bc9d2569d8b4ae244e964cdc343a0aa3735cc83ecb664be84a37cb45f48'),
        ('vocab.uken.spm', 415266,
         '8b51480dfc4ca2d7a08d2bfdaa9e57353ca97e6cf3d5f9aba4c0179d3665bfc0'),
    ),
    'en-uk': (
        ('model.enuk.intgemm.alphas.bin', 22864374,
         'ed8bb4a811e1c45a259e91052080d25e5c8b4e2df0e59cb1521c04a57855ef97'),
        ('vocab.enuk.spm', 436850,
         '4dd6a91feff71e745395dcc0d52f885848ca0d843d5f70628ca51b3be1b70b45'),
    ),
    'fr-en': (
        ('model.fren.intgemm.alphas.bin', 23175075,
         '15f997bc0d13808b0b0fbd0786e684a3c8a52adcd8071844b76123fdacbf2b90'),
        ('vocab.fren.spm', 409706,
         '783abf3abe075afdf8d85d233994bef2c3a064e935ab1bed946820aff6ac002a'),
    ),
    'en-fr': (
        ('model.enfr.intgemm.alphas.bin', 23045432,
         '6322e296d4fecfe395a8d5723da4ec37ecbe6d7613bb1dfcf4b28e2a47498b68'),
        ('vocab.enfr.spm', 409706,
         '783abf3abe075afdf8d85d233994bef2c3a064e935ab1bed946820aff6ac002a'),
    ),
    'en-es': (
        ('model.enes.intgemm.alphas.bin', 22698792,
         '3b1c399511c01c84c36fae5c0524df44096288efdc8236e182b5c97d7ad2244c'),
        ('vocab.enes.spm', 409312,
         '5ae254fa9b15aa182e70fd2a6186b1333c63a29a48043a9224c6aa4fcac058ad'),
    ),
    'es-en': (
        ('model.esen.intgemm.alphas.bin', 23288494,
         '4aed7734152ae0045d1a69ae49c86cfda18f53c61f90e95e1d1de1c7c7c3b033'),
        ('vocab.esen.spm', 409312,
         '5ae254fa9b15aa182e70fd2a6186b1333c63a29a48043a9224c6aa4fcac058ad'),
    ),
}

# Tried in turn; the first has the files gzipped.
MIRRORS = (
    'https://huggingface.co/mukowaty/firefox-translations/resolve/'
    'e43e74a227e023469fb1d1c0e560dd69c0408410/{direction}/{name}.gz',
    'https://huggingface.co/midudev/firefox-translations/resolve/'
    '6f6acd72c26975a06a8e61b72d1fbacbd184c23f/{direction}/{name}',
)


def route(source, target):
    """The models a translation goes through, in order."""
    if 'en' in (source, target):
        return ['{}-{}'.format(source, target)]
    return [source + '-en', 'en-' + target]


def can(source, target):
    return source != target and all(direction in FILES for direction in route(source, target))


def page_config(pairs):
    """What static/translator-model.js needs for these (source, target) pairs."""
    return {
        'routes': {'{}-{}'.format(*pair): route(*pair) for pair in pairs},
        'files': {direction: [{'name': name, 'size': size, 'sha256': digest} for name, size, digest in files]
                  for direction, files in FILES.items()},
        'mirrors': list(MIRRORS),
        'worker': url_for('static', filename='translator-worker.js'),
        'glue': url_for('static', filename=_ENGINE + '.js'),
        'wasm': url_for('static', filename=_ENGINE + '.wasm.gz'),
        'hints': url_for('static', filename='translator-hints.json.gz'),
    }


def reader_config(source='ca'):
    """The same for the panel of a text in *source*, where a selection is
    translated into the page's language; None when there is no such model or
    the translator is switched off."""
    target = target_language(source)
    if not features.enabled('translator') or not can(source, target):
        return None
    return dict(page_config([(source, target)]), pair='{}-{}'.format(source, target), strings=strings())


def target_language(source):
    """The language a text in *source* is translated into on this page."""
    target = get_locale()
    if target == source:
        return 'en' if source in ('ca', 'uk') else 'uk'
    return target


def strings():
    return {
        'model': _('Машинний переклад'),
        'wordsShow': _('Слово за словом'),
        'modelOffer': _('Для точного перекладу браузер має один раз завантажити модель ({size} МБ). Далі вона працює на вашому пристрої; краще вмикати через Wi-Fi.'),
        'modelStart': _('Увімкнути точний переклад'),
        'modelLoading': _('Готую точний переклад. Перший раз завантажується модель ({size} МБ), потім усе буде одразу.'),
        'modelFailed': _('Не вдалося завантажити модель точного перекладу. Поки що перекладаю слово за словом.'),
        'modelRetry': _('Спробувати ще раз'),
    }
