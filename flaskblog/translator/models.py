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


def page_config(pairs):
    """What static/translator-model.js needs for these (source, target) pairs."""
    return {
        'routes': {'{}-{}'.format(*pair): route(*pair) for pair in pairs},
        'files': {direction: [{'name': name, 'size': size, 'sha256': digest} for name, size, digest in files]
                  for direction, files in FILES.items()},
        'mirrors': list(MIRRORS),
    }
