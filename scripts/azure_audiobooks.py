"""Audiobooks read by Azure neural voices, next to the Piper and LibriVox ones.

Every part is made again with the Azure voice of its language
(scripts/azure_voices.json) and published as a second "voice" of the work:
files ``<lang>-<slug>-azure-<NN>.mp3`` with their ``.mp3.json`` (``"voice":
"azure"``) and ``.timing.json``. The recordings already published stay as
they are, unless their text has changed since; the player offers the voice
once it has read all of a work (flaskblog/audiobooks.py).

Azure tells the time of every word it says (word boundary events), so the
text lights up exactly the word being read: those words are matched to the
site's text as for LibriVox (scripts/librivox_audiobooks.py).

The free tier (F0) gives 500,000 characters a month; when it is used up,
Azure refuses, nothing is charged, and this script stops with exit code 3,
keeping what it made. The next run (the workflow runs monthly) goes on
where it stopped. ``--budget`` also stops it after so many characters.

    pip install azure-cognitiveservices-speech lameenc
    AZURE_SPEECH_KEY=... AZURE_SPEECH_REGION=westeurope \\
      python scripts/azure_audiobooks.py --out <folder> [--langs uk,es] [--budget 450000]
"""

import argparse
import io
import json
import os
import sys
import time
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

CONFIG = os.path.join(ROOT, 'scripts', 'azure_voices.json')
VOICE_ID = 'azure'
VOICES = {'azure': 'voices', 'azure2': 'second'}  # voice id -> its part of azure_voices.json
SOURCE = 'azure'
VERSION = 1
BITRATE = 40
RATE = 24000          # Raw24Khz16BitMonoPcm
CHUNK = 3000          # characters per request (Azure: at most 10 minutes of audio each)
PAUSE = 0.7           # seconds between paragraphs
QUOTA_EXHAUSTED = 3


class QuotaExhausted(Exception):
    pass


def config():
    with io.open(CONFIG, encoding='utf-8') as handle:
        return json.load(handle)


def file_name(lang, slug, number, voice_id=VOICE_ID):
    return '{}-{}-{}-{:02d}.mp3'.format(lang, slug, voice_id, number)


def chunks(pieces):
    """[[piece index, ...]] groups of paragraphs of at most CHUNK characters."""
    groups, current, size = [], [], 0
    for index, piece in enumerate(pieces):
        if current and size + len(piece) > CHUNK:
            groups.append(current)
            current, size = [], 0
        current.append(index)
        size += len(piece)
    if current:
        groups.append(current)
    return groups


def ssml(voice, pieces, indexes):
    from flaskblog import audiobook_text

    locale = '-'.join(voice.split('-')[:2])
    body = '<break time="{}ms"/>'.format(int(PAUSE * 1000)).join(
        escape(audiobook_text.spoken(pieces[index])) for index in indexes)
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{0}">'
            '<voice name="{1}">{2}</voice></speak>').format(locale, voice, body)


def speak(synthesizer, document):
    """(raw 16-bit PCM, [(word, start, end)]) of one SSML document."""
    import azure.cognitiveservices.speech as speechsdk

    words = []

    def boundary(event):
        if event.boundary_type != speechsdk.SpeechSynthesisBoundaryType.Word:
            return
        start = event.audio_offset / 10_000_000
        duration = event.duration.total_seconds() if hasattr(event.duration, 'total_seconds') else 0
        words.append((event.text, start, start + duration))

    synthesizer.synthesis_word_boundary.connect(boundary)
    try:
        for attempt in range(4):
            result = synthesizer.speak_ssml_async(document).get()
            if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
                return bytes(result.audio_data), words
            details = result.cancellation_details
            message = '{} {}'.format(details.reason, details.error_details or '')
            if 'quota' in message.lower() or '4429' in message or 'exceeded' in message.lower():
                raise QuotaExhausted(message)
            if '429' in message or 'throttl' in message.lower():
                words.clear()
                time.sleep(30 * (attempt + 1))
                continue
            raise RuntimeError(message)
        raise QuotaExhausted('Azure kept refusing (too many requests)')
    finally:
        synthesizer.synthesis_word_boundary.disconnect_all()


def synthesize(synthesizer, voice, pieces, out_path):
    """Read a part aloud; returns (seconds, bytes, sentence timings, characters sent)."""
    import lameenc
    from librivox_audiobooks import match

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(BITRATE)
    encoder.set_in_sample_rate(RATE)
    encoder.set_channels(1)
    encoder.set_quality(5)
    data, heard, samples, sent = bytearray(), [], 0, 0
    for indexes in chunks(pieces):
        document = ssml(voice, pieces, indexes)
        sent += len(document)
        audio, words = speak(synthesizer, document)
        offset = samples / float(RATE)
        heard.extend((word, start + offset, end + offset) for word, start, end in words)
        data += encoder.encode(audio)
        samples += len(audio) // 2
        pause = bytes(int(RATE * PAUSE) * 2)
        data += encoder.encode(pause)
        samples += len(pause) // 2
        time.sleep(3)  # the free tier allows about 20 requests a minute
    data += encoder.flush()
    with open(out_path, 'wb') as handle:
        handle.write(data)
    return round(samples / float(RATE)), len(data), match(pieces, heard), sent


def done(out, name, pieces):
    """Whether the part is there, made this way and from this text."""
    from flaskblog import audiobook_text

    path = os.path.join(out, name + '.json')
    if not os.path.exists(path):
        return False
    with io.open(path, encoding='utf-8') as handle:
        info = json.load(handle)
    return info.get('version') == VERSION and audiobook_text.recorded_as_now(info, name, pieces)


def queue(settings, langs=None):
    """[(lang, slug, number, title, pieces)] in the order to read them: the
    languages as "order" has them, a work to its end before the next one (a
    voice is offered only for a whole work); in each language the shortest
    works first, so that new short stories do not wait behind a novel."""
    from flaskblog import audiobook_text

    def wanted(lang):
        return not langs or lang in langs

    def short_first(lang):
        """The parts of a language, the shortest works first (a story
        collection before a novel), each work's parts in order."""
        parts = [(lang,) + part for part in audiobook_text.parts(lang)]
        size = {}
        for item in parts:
            size[item[1]] = size.get(item[1], 0) + sum(len(piece) for piece in item[4])
        return sorted(parts, key=lambda item: size[item[1]])  # stable: parts stay in order

    found = []
    for lang in settings['order']:
        if wanted(lang):
            found.extend(short_first(lang))
    return found


def run(out, langs=None, budget=None, voice_id=VOICE_ID):
    import azure.cognitiveservices.speech as speechsdk

    from flaskblog import audiobook_text

    settings = config()
    speech = speechsdk.SpeechConfig(subscription=os.environ['AZURE_SPEECH_KEY'],
                                    region=os.environ['AZURE_SPEECH_REGION'])
    speech.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Raw24Khz16BitMonoPcm)
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech, audio_config=None)
    os.makedirs(out, exist_ok=True)
    used = 0
    for lang, slug, number, title, pieces in queue(settings, langs):
        voice = settings[VOICES[voice_id]][lang]
        name = file_name(lang, slug, number, voice_id)
        if done(out, name, pieces):
            continue
        size = sum(len(piece) for piece in pieces)
        if budget and used + size > budget:
            print('Budget of {} characters reached.'.format(budget))
            return QUOTA_EXHAUSTED
        started = time.time()
        path = os.path.join(out, name)
        try:
            seconds, length, sentences, sent = synthesize(synthesizer, voice['voice'], pieces, path)
        except QuotaExhausted as error:
            print('Azure quota used up for now: {}'.format(error))
            if os.path.exists(path):
                os.remove(path)
            return QUOTA_EXHAUSTED
        used += sent
        info = {'lang': lang, 'slug': slug, 'number': number, 'title': title, 'seconds': seconds,
                'bytes': length, 'version': VERSION, 'source': SOURCE, 'voice': voice_id,
                'text': audiobook_text.fingerprint(pieces),
                'label': voice['label'],
                'credit': 'Microsoft Azure neural voice "{}"'.format(voice['voice'])}
        with io.open(path + '.json', 'w', encoding='utf-8') as handle:
            json.dump(info, handle, ensure_ascii=False)
        with io.open(path[:-len('.mp3')] + '.timing.json', 'w', encoding='utf-8') as handle:
            json.dump({'version': VERSION, 'sentences': sentences}, handle, separators=(',', ':'))
        print('{} {}s, {} characters, {:.0f}s'.format(name, seconds, sent, time.time() - started), flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--out', required=True)
    parser.add_argument('--langs', help='only these languages, e.g. uk,es')
    parser.add_argument('--budget', type=int, help='stop after so many characters')
    parser.add_argument('--voice', choices=sorted(VOICES), default=VOICE_ID)
    args = parser.parse_args()
    sys.exit(run(args.out, args.langs.split(',') if args.langs else None, args.budget, args.voice))


if __name__ == '__main__':
    main()
