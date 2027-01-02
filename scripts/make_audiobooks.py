"""Make the audiobooks: one MP3 per chapter or scene, read by Piper.

Piper (https://github.com/OHF-Voice/piper1-gpl) is an open text-to-speech
engine that runs on a CPU; its voices are on Hugging Face
(rhasspy/piper-voices). The site does not need either: the MP3s are made
once, here, and published as assets of the GitHub releases ``audiobooks-<lang>``;
``flaskblog/audiobooks.json`` lists them (``--manifest``), and
``flaskblog/audiobook_timings/`` keeps when each sentence is read, for the
text shown while listening.

    pip install piper-tts lameenc
    python scripts/make_audiobooks.py --voices <folder with the .onnx voices> --out <folder>
    python scripts/make_audiobooks.py --out <folder> --manifest

.github/workflows/audiobooks.yml does all of it on GitHub: it downloads the
voices, makes the parts the releases do not have yet and those whose text
has changed since, uploads each (``--publish``, a command given the part's
MP3) and commits the new flaskblog/audiobooks.json to dev.

The texts are the site's own, as flaskblog/audiobook_text.py lays them
out (the same text the listening page shows). They are read sentence by
sentence, without the quotation marks; a short pause follows each sentence
and a longer one each paragraph. Mono MP3 at 40 kbit/s: about 18 MB an hour of speech.
"""

import argparse
import glob
import io
import json
import os
import shlex
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Voice for each language and its licence (shown on the site).
VOICES = {
    'ca': ('ca_ES-upc_ona-medium', 'Piper voice "upc_ona" (UPC Festcat corpus, CC BY-SA 3.0 ES)'),
    'uk': ('uk_UA-tetiana-high', 'Piper voice "tetiana" (Apache 2.0)'),
    'en': ('en_US-kristin-medium', 'Piper voice "kristin" (public domain)'),
    'es': ('es_ES-davefx-medium', 'Piper voice "davefx" (CC0)'),
    'fr': ('fr_FR-siwis-medium', 'Piper voice "siwis" (SIWIS corpus, CC BY 4.0)'),
    'de': ('de_DE-thorsten-medium', 'Piper voice "thorsten" (Thorsten-Voice, CC0)'),
}
BITRATE = 40
PAUSE = 0.7  # seconds after a paragraph
SENTENCE_PAUSE = 0.25  # seconds between the sentences of a paragraph
# Version of the way a part is made: parts made otherwise are made again.
# 2: sentence by sentence, with the timings for the text shown while
#    listening; quotation marks no longer read out.
VERSION = 2


def parts(lang):
    """[(slug, number, title of the work, the text's pieces)] for a language."""
    from flaskblog import audiobook_text
    return audiobook_text.parts(lang)


def synthesize(voice, pieces, out_path):
    """Read *pieces* aloud into an MP3, sentence by sentence.

    Returns (seconds, bytes, timings): timings are
    [piece, first character, end character, start second, end second] for
    every sentence, the characters counted in the piece as it is shown.
    """
    import lameenc

    from flaskblog import audiobook_text

    state = {'encoder': None, 'rate': 22050, 'samples': 0}
    data = bytearray()

    def add(audio):
        if state['encoder'] is None:
            return
        data.extend(state['encoder'].encode(audio))
        state['samples'] += len(audio) // 2

    def silence(seconds):
        add(bytes(int(state['rate'] * seconds) * 2))

    def now():
        return state['samples'] / float(state['rate'])

    timings = []
    for index, piece in enumerate(pieces):
        spans = audiobook_text.sentences(piece)
        for position, (start, end) in enumerate(spans):
            words = audiobook_text.spoken(piece[start:end])
            if not words:
                continue
            began = None
            for chunk in voice.synthesize(words):
                if state['encoder'] is None:
                    state['rate'] = chunk.sample_rate
                    encoder = lameenc.Encoder()
                    encoder.set_bit_rate(BITRATE)
                    encoder.set_in_sample_rate(state['rate'])
                    encoder.set_channels(1)
                    encoder.set_quality(5)
                    state['encoder'] = encoder
                if began is None:
                    began = now()
                add(chunk.audio_int16_bytes)
            if began is not None:
                timings.append([index, start, end, round(began, 2), round(now(), 2)])
            if position < len(spans) - 1:
                silence(SENTENCE_PAUSE)
        silence(PAUSE)
    data += state['encoder'].flush()
    with open(out_path, 'wb') as handle:
        handle.write(data)
    return round(now()), len(data), timings


def timing_path(mp3_path):
    """<part>.timing.json next to <part>.mp3."""
    return mp3_path[:-len('.mp3')] + '.timing.json'


def file_name(lang, slug, number):
    return '{}-{}-{:02d}.mp3'.format(lang, slug, number)


RELEASE = 'https://github.com/Andriy-Rudyi/learn-catalan/releases/download/audiobooks/'
# The release keeps the files, but serves them as downloads
# (application/octet-stream), which Safari on iPhone and older Android
# browsers refuse to play. The workflow copies them to GitHub Pages, which
# serves audio/mpeg, and the manifest points there (--base).
PAGES = 'https://andriy-rudyi.github.io/learn-catalan/audio/'
MANIFEST = os.path.join(ROOT, 'flaskblog', 'audiobooks.json')
TIMINGS = os.path.join(ROOT, 'flaskblog', 'audiobook_timings')


def voice_label(lang, voice_id):
    """The name shown in the player for a voice, as scripts/azure_voices.json
    has it now (so a renamed voice changes without making the parts again)."""
    part = {'azure': 'voices', 'azure2': 'second'}.get(voice_id)
    if part is None:
        return None
    path = os.path.join(ROOT, 'scripts', 'azure_voices.json')
    try:
        with io.open(path, encoding='utf-8') as handle:
            return json.load(handle)[part][lang]['label']
    except (OSError, ValueError, KeyError):
        return None


def write_manifest(out, base=RELEASE, there=None):
    """flaskblog/audiobooks.json from the .json files next to the MP3s.

    Parts without a "voice" (Piper, LibriVox) are the work's own audio
    ("works"); parts with one (scripts/azure_audiobooks.py: "azure") are
    other voices of the same work ("editions"), offered in the player. With
    *there*, only the MP3s named in it."""
    works, credits, editions = {}, {}, {}
    for path in sorted(glob.glob(os.path.join(out, '*.mp3.json'))):
        if there is not None and os.path.basename(path)[:-5] not in there:
            continue
        with io.open(path, encoding='utf-8') as handle:
            info = json.load(handle)
        item = (info['number'], {'file': os.path.basename(path)[:-5], 'seconds': info['seconds'],
                                 'bytes': info['bytes']})
        if info.get('voice'):
            item[1]['number'] = info['number']  # an edition may not have every part yet
            info['label'] = voice_label(info['lang'], info['voice']) or info.get('label')
            edition = editions.setdefault(info['lang'], {}).setdefault(info['slug'], {}).setdefault(
                info['voice'], {'label': info.get('label') or info['voice'], 'credit': info.get('credit', ''),
                                'parts': []})
            edition['parts'].append(item)
            continue
        works.setdefault(info['lang'], {}).setdefault(info['slug'], []).append(item)
        if info.get('credit'):
            credits.setdefault(info['lang'], {})[info['slug']] = info['credit']

    def ordered(found):
        return [part for _number, part in sorted(found, key=lambda pair: pair[0])]

    for slugs in editions.values():
        for voices in slugs.values():
            for edition in voices.values():
                edition['parts'] = ordered(edition['parts'])
    data = {'base': base,
            'voices': {lang: VOICES[lang][1] for lang in works},
            'credits': credits,
            'works': {lang: {slug: ordered(found) for slug, found in sorted(slugs.items())}
                      for lang, slugs in sorted(works.items())},
            'editions': editions}
    with io.open(MANIFEST, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.write('\n')
    # The timings of the sentences, for the text shown while listening.
    os.makedirs(TIMINGS, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(out, '*.timing.json'))):
        name = os.path.basename(path)[:-len('.timing.json')] + '.json'
        with io.open(path, encoding='utf-8') as source, io.open(os.path.join(TIMINGS, name), 'w', encoding='utf-8') as target:
            target.write(source.read())
    return sum(len(found) for slugs in works.values() for found in slugs.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--voices')
    parser.add_argument('--out', required=True)
    parser.add_argument('--langs', default=','.join(VOICES))
    parser.add_argument('--only', help='only this work (its slug)')
    parser.add_argument('--skip', help='every work but this one')
    parser.add_argument('--publish', help='a command given the MP3 of each part as soon as it is made')
    parser.add_argument('--minutes', type=float, help='start no new part after so many; the next run goes on')
    parser.add_argument('--manifest', action='store_true',
                        help='only write flaskblog/audiobooks.json from the files in --out')
    parser.add_argument('--base', default=RELEASE,
                        help='address the MP3s are played from (with --manifest)')
    parser.add_argument('--there', help='a file with the names of the MP3s at that address (with --manifest)')
    args = parser.parse_args()
    if args.manifest:
        there = None
        if args.there:
            with io.open(args.there, encoding='utf-8') as handle:
                there = set(handle.read().split())
        print('parts:', write_manifest(args.out, args.base, there))
        return
    from piper import PiperVoice

    import librivox_audiobooks
    from flaskblog import audiobook_text
    os.makedirs(args.out, exist_ok=True)
    begun = time.time()
    for lang in args.langs.split(','):
        name, _credit = VOICES[lang]
        voice = PiperVoice.load(os.path.join(args.voices, name + '.onnx'))
        for slug, number, title, pieces in parts(lang):
            if librivox_audiobooks.handled(lang, slug):
                continue  # read by a person: scripts/librivox_audiobooks.py
            if slug == args.skip or args.only not in (None, slug):
                continue
            path = os.path.join(args.out, file_name(lang, slug, number))
            started = time.time()
            if os.path.exists(path + '.json'):
                with io.open(path + '.json', encoding='utf-8') as handle:
                    made = json.load(handle)
                if made.get('version') == VERSION and audiobook_text.recorded_as_now(
                        made, file_name(lang, slug, number), pieces):
                    continue
            if args.minutes and time.time() - begun > args.minutes * 60:
                print('Out of time: the next run goes on from', file_name(lang, slug, number), flush=True)
                return
            seconds, size, timings = synthesize(voice, pieces, path)
            info = {'lang': lang, 'slug': slug, 'number': number, 'title': title,
                    'seconds': seconds, 'bytes': size, 'version': VERSION,
                    'text': audiobook_text.fingerprint(pieces)}
            with io.open(path + '.json', 'w', encoding='utf-8') as handle:
                json.dump(info, handle, ensure_ascii=False)
            with io.open(timing_path(path), 'w', encoding='utf-8') as handle:
                json.dump({'version': VERSION, 'sentences': timings}, handle, separators=(',', ':'))
            print('{} {}s audio in {:.0f}s'.format(file_name(lang, slug, number), seconds,
                                                   time.time() - started), flush=True)
            if args.publish:
                subprocess.run(shlex.split(args.publish) + [path], check=True)


if __name__ == '__main__':
    main()
