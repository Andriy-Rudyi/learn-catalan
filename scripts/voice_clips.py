"""The site's words and examples said by Azure neural voices, one MP3 each.

The 🔊 buttons use the device's own voice, and a device without a Catalan one
stays silent. This script records what those buttons say (their ``data-say``):
the words and examples of the Catalan dictionary and lessons, the examples and
word tables of the language sections, then the sections' commonest words. The
voices are those of the audiobooks (scripts/azure_voices.json).

A clip is named after its text (``name_of``), so a page can find the clip of
what it says. The clips are kept in packs: ``clips-<lang>-<NNN>.tar`` with
``clips-<lang>-<NNN>.tsv`` (name, voice, text). Each word is a request of its
own: Azure counts the marks that would hold many words apart as characters.

A pack is written as soon as it is full, and what is in the .tsv files of the
folder is not made again, so the script can be stopped and run once more.
``--publish`` is a command given each pack's two files.

    AZURE_SPEECH_KEY=... AZURE_SPEECH_REGION=westeurope \\
      python scripts/voice_clips.py --out <folder> --words dictionary.csv [--budget 1000000]
    python scripts/voice_clips.py --count --words dictionary.csv   # no voice, only numbers
"""

import argparse
import collections
import concurrent.futures
import csv
import glob
import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import tarfile
import threading
import time
import unicodedata
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

SECTIONS = ('en', 'es', 'fr', 'de', 'uk')
PACK = 2000           # clips of a pack
PER_SECOND = 28       # the paid tier takes 30 requests a second, the audiobooks need some
THREADS = 120         # an answer may take some seconds
LONGEST = 600         # characters of a clip: longer texts are not words or examples
COMMON = 20000        # rank of the last common word (langsites/catalog.py)
FORMAT = 'audio-24khz-48kbitrate-mono-mp3'
STOPPED = 3


def name_of(lang, text):
    return hashlib.sha1('{}\n{}'.format(lang, text).encode('utf-8')).hexdigest()[:20]


def _json(*path):
    with io.open(os.path.join(ROOT, 'flaskblog', *path), encoding='utf-8') as handle:
        return json.load(handle)


def _spoken_in(node, vocabulary):
    """What the buttons of a lesson say (templates/langsite_lesson.html)."""
    if isinstance(node, list):
        for item in node:
            for text in _spoken_in(item, vocabulary):
                yield text
        return
    if not isinstance(node, dict):
        return
    for example in node.get('examples') or ():
        if isinstance(example, list) and example:
            yield example[0]
    table = node.get('table')
    if vocabulary and isinstance(table, dict):
        column = (table.get('lang_columns') or [0])[0]
        for row in table.get('rows') or ():
            if len(row) > column:
                yield row[column]
    for recording in node.get('listen') or ():
        for turn in recording.get('lines') or ():
            yield turn[1]
    for key, value in node.items():
        if key != 'examples':
            for text in _spoken_in(value, vocabulary):
                yield text


def catalan(words_csv):
    """The Catalan course and dictionary: the site's own words first."""
    own = {}
    with io.open(os.path.join(ROOT, 'flaskblog', 'vocabulary', 'data', 'words.csv'), encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            own[row['term']] = row.get('example_ca') or ''
    yield from own
    for path in sorted(glob.glob(os.path.join(ROOT, 'flaskblog', 'grammar', 'data', 'units_*.json'))):
        for unit in _json('grammar', 'data', os.path.basename(path)):
            yield from (example['ca'] for example in unit['examples'])
    for lesson in _json('phonetics', 'data', 'lessons.json'):
        yield from (sound['example'] for sound in lesson.get('sounds') or () if sound.get('example'))
        yield from (word['ca'] for word in lesson.get('words') or () if word.get('ca'))
    yield from (item['text'] for item in _json('phonetics', 'data', 'tongue_twisters.json'))
    yield from (phrase['ca'] for phrase in _json('course', 'data', 'frases_fetes.json'))
    yield from own.values()
    if words_csv:
        with io.open(words_csv, encoding='utf-8-sig') as handle:
            yield from (row['term'] for row in csv.DictReader(handle))


def lessons(lang):
    content = _json('langsites', 'data', lang, 'content.json')
    for part in ('phonetics', 'vocabulary', 'grammar', 'course'):
        yield from _spoken_in(content.get(part) or [], part == 'vocabulary')
    yield from (item['text'] for item in _json('langsites', 'data', lang, 'tongue_twisters.json'))


def headwords(lang, common):
    """The section's dictionary: its common words by rank (catalog.tsv), or all the others."""
    base = os.path.join(ROOT, 'flaskblog', 'langsites', 'data', lang)
    with io.open(os.path.join(base, 'dictionary.jsonl'), encoding='utf-8') as handle:
        words = [json.loads(line)['w'] for line in handle if line.strip()]
    ranks = {}
    with io.open(os.path.join(base, 'catalog.tsv'), encoding='utf-8') as handle:
        next(handle)
        for line in handle:
            first, count, _parts, rank = line.split('\t')[:4]
            for row in range(int(first), int(first) + int(count)):
                ranks[row] = int(rank)
    chosen = [(ranks.get(row) or 0, row, word) for row, word in enumerate(words)
              if (0 < (ranks.get(row) or 0) <= COMMON) == common]
    return [word for _rank, _row, word in sorted(chosen)]


def queue(words_csv=None, everything=False):
    """[(lang, text)] in the order to say them, each once."""
    found, seen = [], set()

    def add(lang, texts):
        for text in texts:
            text = (text or '').strip()
            if (lang, text) in seen or len(text) > LONGEST or not any(char.isalpha() for char in text):
                continue
            seen.add((lang, text))
            found.append((lang, text))

    add('ca', catalan(words_csv))
    for lang in SECTIONS:
        add(lang, lessons(lang))
    for lang in SECTIONS:
        add(lang, headwords(lang, True))
    if everything:
        for lang in SECTIONS:
            add(lang, headwords(lang, False))
    return found


def aloud(lang, text):
    """The text as the voice should get it."""
    text = unicodedata.normalize('NFC', text)
    if lang == 'uk':
        text = text.replace('\u0301', '')  # the stress mark of the dictionary
    return text


class Stopped(Exception):
    pass


class Azure(object):
    """Requests to the voices, at most PER_SECOND of them a second."""

    def __init__(self):
        import requests

        with io.open(os.path.join(ROOT, 'scripts', 'azure_voices.json'), encoding='utf-8') as handle:
            self.voices = {lang: voice['voice'] for lang, voice in json.load(handle)['voices'].items()}
        self.url = 'https://{}.tts.speech.microsoft.com/cognitiveservices/v1'.format(os.environ['AZURE_SPEECH_REGION'])
        self.headers = {'Ocp-Apim-Subscription-Key': os.environ['AZURE_SPEECH_KEY'],
                        'Content-Type': 'application/ssml+xml', 'X-Microsoft-OutputFormat': FORMAT,
                        'User-Agent': 'voice-clips'}
        self.session = requests.Session()
        self.session.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=THREADS))
        self.lock = threading.Lock()
        self.next = 0.0
        self.took, self.problems = [], collections.Counter()

    def turn(self):
        with self.lock:
            now = time.monotonic()
            self.next = max(self.next, now) + 1.0 / PER_SECOND
            wait = self.next - now
        time.sleep(max(0, wait))

    def say(self, lang, text):
        """The MP3 of the text; None when the voice cannot say it."""
        import requests

        voice = self.voices[lang]
        body = ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{0}">'
                '<voice name="{1}">{2}</voice></speak>').format('-'.join(voice.split('-')[:2]), voice,
                                                                escape(aloud(lang, text))).encode('utf-8')
        problem = ''
        for attempt in range(7):
            self.turn()
            began = time.monotonic()
            try:
                answer = self.session.post(self.url, data=body, headers=self.headers, timeout=60)
            except requests.RequestException as error:
                problem = type(error).__name__
                self.problems[problem] += 1
                time.sleep(2 ** attempt)
                continue
            self.took.append(time.monotonic() - began)
            if answer.status_code == 200:
                return answer.content or None
            problem = '{} {}'.format(answer.status_code, answer.text[:200])
            self.problems[answer.status_code] += 1
            if answer.status_code == 400:
                return None
            if answer.status_code in (401, 403):
                raise Stopped(problem)
            time.sleep(2 ** attempt)
        raise Stopped(problem)


def known(out):
    """({names of the clips made}, {lang: number of its last pack})."""
    names, last = set(), {}
    for path in glob.glob(os.path.join(out, 'clips-*.tsv')):
        _clips, lang, number = os.path.basename(path)[:-len('.tsv')].split('-')
        last[lang] = max(last.get(lang, 0), int(number))
        with io.open(path, encoding='utf-8') as handle:
            names.update(line.split('\t', 1)[0] for line in handle)
    return names, last


def write_pack(out, lang, number, clips, voice, publish):
    base = os.path.join(out, 'clips-{}-{:03d}'.format(lang, number))
    with tarfile.open(base + '.tar', 'w') as tar:
        for name, _text, sound in clips:
            info = tarfile.TarInfo(name + '.mp3')
            info.size = len(sound)
            tar.addfile(info, io.BytesIO(sound))
    with io.open(base + '.tsv', 'w', encoding='utf-8') as handle:
        for name, text, _sound in clips:
            handle.write('{}\t{}\t{}\n'.format(name, voice, ' '.join(text.split())))
    if publish:
        for attempt in range(5):  # an upload fails now and then: the clips are paid for
            if subprocess.run(shlex.split(publish) + [base + '.tar', base + '.tsv']).returncode == 0:
                os.remove(base + '.tar')
                break
            time.sleep(20 * (attempt + 1))


def run(out, words_csv, budget, everything, publish):
    azure = Azure()
    os.makedirs(out, exist_ok=True)
    names, last = known(out)
    todo = [item for item in queue(words_csv, everything) if name_of(*item) not in names]
    print('{} clips there, {} to make'.format(len(names), len(todo)), flush=True)
    said = refused = 0
    started = time.time()
    while todo:
        lang = todo[0][0]
        batch = []
        while todo and todo[0][0] == lang and len(batch) < PACK:
            batch.append(todo.pop(0))
        size = sum(len(text) for _lang, text in batch)
        if budget and said + size > budget:
            print('Budget of {} characters reached.'.format(budget))
            return STOPPED
        clips, stopped = [], None
        with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
            waiting = {pool.submit(azure.say, *item): item for item in batch}
            for future in concurrent.futures.as_completed(waiting):
                text = waiting[future][1]
                try:
                    sound = future.result()
                except concurrent.futures.CancelledError:
                    continue
                except Stopped as error:
                    if stopped is None:
                        stopped = error
                        for other in waiting:
                            other.cancel()
                    continue
                if sound:
                    clips.append((name_of(lang, text), text, sound))
                    said += len(text)
                else:
                    refused += 1
        if clips:
            last[lang] = last.get(lang, 0) + 1
            write_pack(out, lang, last[lang], clips, azure.voices[lang], publish)
            print('{} {}: {} clips, {} characters in all, {} refused, {:.0f} min'.format(
                lang, last[lang], len(clips), said, refused, (time.time() - started) / 60), flush=True)
            if azure.took:
                took = sorted(azure.took)
                print('   answers: half within {:.1f} s, the slowest {:.1f} s; problems: {}'.format(
                    took[len(took) // 2], took[-1], dict(azure.problems)), flush=True)
                azure.took = []
                azure.problems.clear()
        if stopped is not None:
            print('Azure stopped: {}'.format(stopped))
            return STOPPED
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--out')
    parser.add_argument('--words', help='the Catalan dictionary as /api/v1/dictionary.csv gives it')
    parser.add_argument('--budget', type=int, default=0, help='characters, 0: no limit')
    parser.add_argument('--everything', action='store_true', help="the sections' rare words too")
    parser.add_argument('--publish', help='a command given the two files of each pack')
    parser.add_argument('--count', action='store_true')
    args = parser.parse_args()
    if args.count:
        totals = {}
        for lang, text in queue(args.words, args.everything):
            clips, characters = totals.get(lang, (0, 0))
            totals[lang] = (clips + 1, characters + len(text))
        for lang, (clips, characters) in totals.items():
            print('{}: {} clips, {} characters'.format(lang, clips, characters))
        print('all: {} clips, {} characters'.format(*(sum(column) for column in zip(*totals.values()))))
        return 0
    return run(args.out, args.words, args.budget, args.everything, args.publish)


if __name__ == '__main__':
    sys.exit(main())
