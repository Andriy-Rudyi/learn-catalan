"""``flask langsites ...`` commands."""

import click
from flask.cli import AppGroup

from flaskblog.langsites import build as builder, dictionary

langsites_cli = AppGroup('langsites', help='Розділи інших мов.')


@langsites_cli.command('build')
@click.argument('code')
@click.argument('extract', required=False, type=click.Path(exists=True, dir_okay=False))
def build_command(code, extract):
    """Write the dictionary file of a language section (e.g. uk), with the
    English meanings of a Wiktionary extract where given (needed for de)."""
    try:
        count = builder.build(code, extract)
    except KeyError:
        raise click.UsageError('Немає даних для мови {}. Є: {}.'.format(
            code, ', '.join(sorted(builder.BUILDERS))))
    click.echo('Записів: {}; слів: {}.'.format(count, dictionary.size(code)))


@langsites_cli.command('translations')
@click.argument('codes', nargs=-1)
def translations_command(codes):
    """Rewrite translations.tsv (search in other languages) of the given
    sections, or of every section with a dictionary."""
    import os
    codes = codes or sorted(name for name in os.listdir(dictionary.DATA_DIR) if dictionary.available(name))
    for code in codes:
        click.echo('{}: {} рядків.'.format(code, dictionary.write_translations(code)))


@langsites_cli.command('catalog')
@click.argument('codes', nargs=-1)
@click.option('--frequencies', type=click.Path(file_okay=False), default=None,
              help='Folder for the frequency lists (downloaded there when missing).')
@click.option('--wiktionary', type=click.Path(file_okay=False), default=None,
              help='Folder with <code>.jsonl: topics and regional labels taken from the '
                   'Wiktionary extracts (scripts/wiktionary_labels.py).')
def catalog_command(codes, frequencies, wiktionary):
    """Rewrite catalog.tsv (the list of words, with levels, topics and
    varieties) of the given sections, or of every section with a dictionary."""
    import os
    import tempfile
    from flaskblog.langsites import catalog
    folder = frequencies or os.path.join(tempfile.gettempdir(), 'frequency-words')
    os.makedirs(folder, exist_ok=True)
    codes = codes or sorted(name for name in os.listdir(dictionary.DATA_DIR) if dictionary.available(name))
    for code in codes:
        labels = os.path.join(wiktionary, code + '.jsonl') if wiktionary else None
        topics, dialects = catalog.section_topics_and_dialects(code, labels)
        listed = catalog.write_catalog(code, catalog.download_frequencies(code, folder), topics, dialects)
        click.echo('{}: {} слів у списку.'.format(code, listed))


@langsites_cli.command('icons')
@click.argument('folder', type=click.Path(exists=True, file_okay=False))
@click.argument('names', nargs=-1, required=True)
def icons_command(folder, names):
    """Add line icons to the lesson pictures: NAMES of the .svg files in
    FOLDER (icons/outline of the npm package @tabler/icons, or icons of
    lucide-static)."""
    import json
    import os
    import re
    from flaskblog.langsites import content
    icons = dict(content.icons()) if os.path.exists(content.ICONS) else {}
    for name in names:
        with open(os.path.join(folder, name + '.svg'), encoding='utf-8') as handle:
            drawing = re.search(r'<svg[^>]*>(.*)</svg>', handle.read(), re.S).group(1)
        drawing = drawing.replace('<path stroke="none" d="M0 0h24v24H0z" fill="none" />', '')
        if set(re.findall(r'<(\w+)', drawing)) - {'path', 'circle', 'rect', 'line', 'polyline', 'polygon', 'ellipse'}:
            raise click.UsageError('Не лише лінії: {}.'.format(name))
        icons[name] = re.sub(r'\s*\n\s*', '', drawing).replace(' />', '/>')
    with open(content.ICONS, 'w', encoding='utf-8') as handle:
        json.dump(icons, handle, ensure_ascii=False, indent=1, sort_keys=True)
        handle.write('\n')
    click.echo('Іконок: {}.'.format(len(icons)))


@langsites_cli.command('import-play')
@click.argument('xml_path', type=click.Path(exists=True, dir_okay=False))
@click.argument('code')
@click.argument('slug')
@click.option('--title', help='Назва (інакше з XML).')
@click.option('--short-title')
@click.option('--author')
@click.option('--year', type=int)
@click.option('--level')
@click.option('--source', help='Звідки текст і його ліцензія.')
def import_play_command(xml_path, code, slug, **info):
    """Import a play in Shakespeare XML (Jon Bosak) into a section."""
    from flaskblog.langsites import reading
    count = reading.import_play(xml_path, code, slug,
                                **{name: value for name, value in info.items() if value})
    click.echo('Сцен: {}.'.format(count))


@langsites_cli.command('forms')
@click.argument('code')
@click.argument('extract', type=click.Path(exists=True, dir_okay=False))
def forms_command(code, extract):
    """Write the table of word forms of a section from a Wiktionary extract."""
    from flaskblog.langsites import kaikki
    click.echo('Форм: {}.'.format(kaikki.write_forms(code, extract)))


@langsites_cli.command('conjugation')
@click.argument('code')
@click.argument('extract', type=click.Path(exists=True, dir_okay=False))
def conjugation_command(code, extract):
    """Write the conjugation tables of a section (de, uk) from a Wiktionary extract."""
    from flaskblog.langsites import conjugator
    click.echo('Дієслів: {}.'.format(conjugator.write_tables(code, extract)))
