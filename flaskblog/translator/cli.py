# flaskblog/translator/cli.py

import click
from flask.cli import AppGroup

from flaskblog.translator import hints

translator_cli = AppGroup('translator', help='Дані перекладача.')


@translator_cli.command('hints')
def write_hints():
    """Підказки нейромоделі зі словника (static/translator-hints.json.gz)."""
    plain, packed = hints.write()
    click.echo('{}: {} KB ({} KB gzip)'.format(hints.OUTPUT, plain // 1024, packed // 1024))
