"""Draft new lessons for the language sections with a free model.

For each topic of scripts/lesson_plan.json that a section's content.json
does not have yet, asks Gemini (GEMINI_API_KEY; when it is busy, lighter
Gemini models, then GitHub Models with GITHUB_TOKEN) for one lesson in the
format of content.json, checks it, and writes it to <out>/<code>.json:

    {"grammar": [lesson, ...], "phonetics": [...], "course": [...],
     "problems": ["...", ...]}

German and French lessons are written in Catalan and Spanish first (see
CLAUDE.md): for them a lesson is drafted in Catalan, then translated into
Spanish with the examples and the words of the language left as they are,
and comes as {"level": ..., "ca": {...}, "es": {...}}, the form of content.json.

Nothing goes on the site from here: the drafts are read and corrected first,
then moved into flaskblog/langsites/data/<code>/content.json by hand, each with
its topic ("section") beside the level. Run by
.github/workflows/lesson-drafts.yml (manually), or locally:

    GEMINI_API_KEY=... python scripts/draft_lessons.py --codes es fr --limit 4 --out drafts
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DATA = os.path.join(ROOT, 'flaskblog', 'langsites', 'data')
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lesson_plan.json')

GEMINI = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
GEMINI_MODELS = ('gemini-flash-latest', 'gemini-3.5-flash', 'gemini-3.5-flash-lite',
                 'gemini-flash-lite-latest')
GITHUB = 'https://models.github.ai/inference/chat/completions'
GITHUB_MODELS = ('openai/gpt-4.1', 'openai/gpt-4.1-mini')

LANG_NAMES = {'uk': 'Ukrainian', 'en': 'English', 'es': 'Spanish', 'fr': 'French', 'de': 'German',
              'ca': 'Catalan'}
# Sections whose lessons are written in these languages rather than in their explained_in.
FIRST_LANGUAGES = {'de': ('ca', 'es'), 'fr': ('ca', 'es')}
LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
PARTS = ('grammar', 'phonetics', 'course')

PROMPT = """You write one lesson for a {language} course on a language-learning website.
The learners speak {explained_name}: every explanation, title and translation is in
{explained_name}; examples are in {language}.

Topic: {topic}
Part of the course: {part}
Level: {level}

Write it like a good textbook unit: short, accurate, practical, nothing invented.
- "title": the topic, in {explained_name}, short (the {language} terms may stay in {language}).
- "summary": one sentence, what the learner will be able to do.
- "paragraphs": 2 to 4 short paragraphs explaining the rule or the sounds, with the
  {language} forms in them. Plain text: no Markdown, no lists, no headings.
- "table": a table when the topic has forms to learn (endings, conjugation, pairs of
  sounds), else omit it: "head" (column titles) and "rows" (lists of cells of the same
  length); "lang_columns": the numbers (from 0) of the columns written in {language}.
- "examples": 4 to 8 pairs [sentence in {language}, its translation into {explained_name}],
  natural everyday sentences at level {level}.
{part_rules}
Style rules: do not use the long dash or the en dash anywhere (write a comma, a colon or
a new sentence instead); straight apostrophes; no emoji; {explained_rules}
"""

PART_RULES = {
    'grammar': '- Explain when the form is used, how it is built, and the usual exceptions.',
    'phonetics': ('- Describe each sound by how it is made and by the nearest sound of '
                  '{explained_name}, and say which letters write it. Examples are words or short '
                  'phrases with the sound, translated.'),
    'course': ('- Practical advice for using the language at level {level}: what to say or write, '
               'and useful set phrases (in the examples).'),
}
EXPLAINED_RULES = {
    'uk': 'Ukrainian guillemets « » for quotes; modern Ukrainian spelling.',
    'en': 'plain English.',
    'ca': 'Catalan guillemets « » for quotes; standard Catalan of the IEC.',
    'es': 'Spanish guillemets « » for quotes; standard Spanish of Spain.',
}

TRANSLATE = """Translate this {language} lesson, written for {source_name} speakers, into
{target_name}, for {target_name} speakers. Keep the same JSON keys. Leave every
{language} word, sentence and table cell exactly as it is: translate only the
explanations, the titles, the table head, the table cells that are not in {language}
(lang_columns lists the {language} ones) and the second item of each example.
Where the lesson compares {language} with {source_name}, compare it with {target_name}
instead. Style rules: no long dash or en dash; straight apostrophes; {explained_rules}

{lesson}
"""

SCHEMA = {
    'type': 'OBJECT',
    'properties': {
        'title': {'type': 'STRING'},
        'summary': {'type': 'STRING'},
        'paragraphs': {'type': 'ARRAY', 'items': {'type': 'STRING'}},
        'table': {'type': 'OBJECT', 'properties': {
            'head': {'type': 'ARRAY', 'items': {'type': 'STRING'}},
            'rows': {'type': 'ARRAY', 'items': {'type': 'ARRAY', 'items': {'type': 'STRING'}}},
            'lang_columns': {'type': 'ARRAY', 'items': {'type': 'INTEGER'}},
        }},
        'examples': {'type': 'ARRAY', 'items': {'type': 'ARRAY', 'items': {'type': 'STRING'}}},
    },
    'required': ['title', 'summary', 'paragraphs', 'examples'],
}


class Busy(Exception):
    pass


def _post(url, body, headers, timeout=120):
    request = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'),
                                     headers=dict(headers, **{'Content-Type': 'application/json'}))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return json.loads(reply.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        raise Busy('HTTP {} {}'.format(error.code, error.read()[:200]))
    except ValueError as error:
        raise Busy('not JSON ({})'.format(error))
    except (urllib.error.URLError, OSError) as error:
        raise Busy(str(error))


def _gemini(model, prompt):
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise Busy('no GEMINI_API_KEY')
    answer = _post(GEMINI.format(model), {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {'responseMimeType': 'application/json', 'responseSchema': SCHEMA,
                             'temperature': 0.4},
    }, {'x-goog-api-key': key})
    try:
        return json.loads(answer['candidates'][0]['content']['parts'][0]['text'])
    except (KeyError, IndexError, TypeError, ValueError):
        raise Busy('no text')


def _github(model, prompt):
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise Busy('no GITHUB_TOKEN')
    answer = _post(GITHUB, {
        'model': model, 'temperature': 0.4, 'response_format': {'type': 'json_object'},
        'messages': [{'role': 'system', 'content': 'Answer with one JSON object with the keys '
                      'title, summary, paragraphs, table (optional: head, rows, lang_columns), examples.'},
                     {'role': 'user', 'content': prompt}],
    }, {'Authorization': 'Bearer ' + token})
    try:
        return json.loads(answer['choices'][0]['message']['content'])
    except (KeyError, IndexError, TypeError, ValueError):
        raise Busy('no JSON: ' + str(answer)[:150])


def ask(prompt):
    """(lesson, model) from the first model that answers."""
    tries = [(_gemini, model) for model in GEMINI_MODELS] + [(_github, model) for model in GITHUB_MODELS]
    errors = []
    for call, model in tries:
        try:
            return call(model, prompt), model
        except Busy as error:
            errors.append('{}: {}'.format(model, error))
    raise Busy('; '.join(errors))


_DASHES = re.compile(r'\s*[–—]\s*')


def clean(lesson, level):
    """The lesson in the form of content.json, and the problems found."""
    problems = []

    def text(value):
        value = ' '.join(str(value or '').split())
        if _DASHES.search(value):
            problems.append('dash replaced in: ' + value[:60])
            value = _DASHES.sub(', ', value)
        return value.replace('’', "'")

    out = {'title': text(lesson.get('title')), 'level': level, 'summary': text(lesson.get('summary')),
           'paragraphs': [p for p in (text(p) for p in lesson.get('paragraphs') or ()) if p]}
    if not out['title'] or not out['paragraphs']:
        problems.append('no title or no paragraphs')
    table = lesson.get('table') or {}
    rows = [[text(cell) for cell in row] for row in table.get('rows') or () if isinstance(row, list)]
    if rows:
        width = len(table.get('head') or rows[0])
        if any(len(row) != width for row in rows):
            problems.append('table rows of different lengths')
        out['table'] = {'rows': rows}
        if table.get('head'):
            out['table']['head'] = [text(cell) for cell in table['head']]
        columns = [n for n in table.get('lang_columns') or () if isinstance(n, int) and 0 <= n < width]
        if columns:
            out['table']['lang_columns'] = columns
    examples = [[text(pair[0]), text(pair[1])] for pair in lesson.get('examples') or ()
                if isinstance(pair, list) and len(pair) >= 2]
    if len(examples) < 3:
        problems.append('fewer than 3 examples')
    out['examples'] = examples
    return out, problems


def _same_language_parts(first, second):
    """Problems where *second*, a translation of *first*, changed the words of
    the language being learnt (examples and lang_columns cells)."""
    problems = []
    if [pair[0] for pair in first.get('examples', ())] != [pair[0] for pair in second.get('examples', ())]:
        problems.append('the examples differ between the translations')
    columns = (first.get('table') or {}).get('lang_columns') or ()
    rows = [(first.get('table') or {}).get('rows') or (), (second.get('table') or {}).get('rows') or ()]
    if len(rows[0]) != len(rows[1]) or any(
            [row[n] for n in columns] != [other[n] for n in columns] for row, other in zip(*rows)):
        problems.append('the table words differ between the translations')
    return problems


def draft(code, part, topic, level, explained):
    """(item, model, problems) for one topic, in *explained* (a language or
    a tuple of them: the first written, the others translated from it)."""
    languages = explained if isinstance(explained, tuple) else (explained,)
    explained_name = LANG_NAMES[languages[0]]
    prompt = PROMPT.format(
        language=LANG_NAMES[code], explained_name=explained_name, topic=topic,
        part=part, level=level,
        part_rules=PART_RULES[part].format(explained_name=explained_name, level=level),
        explained_rules=EXPLAINED_RULES.get(languages[0], ''))
    lesson, model = ask(prompt)
    item, problems = clean(lesson, level)
    if len(languages) == 1:
        return item, model, problems
    columns = (item.get('table') or {}).get('lang_columns')
    blocks = {languages[0]: item}
    for other in languages[1:]:
        source = {key: value for key, value in item.items() if key != 'level'}
        translated, _model = ask(TRANSLATE.format(
            language=LANG_NAMES[code], source_name=explained_name, target_name=LANG_NAMES[other],
            explained_rules=EXPLAINED_RULES.get(other, ''),
            lesson=json.dumps(source, ensure_ascii=False, indent=1)))
        block, more = clean(translated, level)
        if columns and 'table' in block:
            block['table']['lang_columns'] = columns
        problems += ['{}: {}'.format(other, problem) for problem in more + _same_language_parts(item, block)]
        blocks[other] = block
    for block in blocks.values():
        block.pop('level', None)
    return dict({'level': level}, **blocks), model, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--codes', nargs='+', default=list(LANG_NAMES))
    parser.add_argument('--parts', nargs='+', default=list(PARTS))
    parser.add_argument('--limit', type=int, default=10, help='lessons per section in this run')
    parser.add_argument('--out', default='lesson-drafts')
    parser.add_argument('--pause', type=float, default=6.0, help='seconds between requests')
    args = parser.parse_args()

    with open(PLAN, encoding='utf-8') as handle:
        plan = json.load(handle)
    os.makedirs(args.out, exist_ok=True)
    total = 0
    for code in args.codes:
        with open(os.path.join(DATA, code, 'content.json'), encoding='utf-8') as handle:
            content = json.load(handle)
        explained = FIRST_LANGUAGES.get(code, content.get('explained_in', 'uk'))
        drafts = {'problems': []}
        made = 0
        for part in args.parts:
            have = {block.get('title', '').lower() for item in content.get(part, ())
                    for block in [item] + [value for value in item.values() if isinstance(value, dict)]}
            drafts[part] = []
            for topic, level in plan.get(code, {}).get(part, ()):
                if made >= args.limit:
                    break
                if topic.lower() in have:
                    continue
                try:
                    item, model, problems = draft(code, part, topic, level, explained)
                except Busy as error:
                    drafts['problems'].append('{} / {}: not written ({})'.format(part, topic, error))
                    print(code, part, topic, 'FAILED', file=sys.stderr)
                    continue
                item['_topic'], item['_model'] = topic, model
                drafts[part].append(item)
                drafts['problems'] += ['{} / {}: {}'.format(part, topic, p) for p in problems]
                made += 1
                total += 1
                title = item['title'] if 'title' in item else item[explained[0]]['title']
                print(code, part, level, topic, '->', title, '({})'.format(model))
                time.sleep(args.pause)
        with open(os.path.join(args.out, code + '.json'), 'w', encoding='utf-8') as handle:
            json.dump(drafts, handle, ensure_ascii=False, indent=1)
            handle.write('\n')
    print('Lessons drafted:', total)
    return 0 if total else 1


if __name__ == '__main__':
    sys.exit(main())
