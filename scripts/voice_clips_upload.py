"""The voice clips (scripts/voice_clips.py) from their packs to Cloudflare R2.

The site plays a clip from ``clips/<lang>/<name>.mp3`` next to the
audiobooks' ``audio/``. The packs of the release are read one by one and
only what the bucket does not have yet is sent (R2 takes a million writes a
month free, and the clips are about 600,000).

    R2_ACCOUNT_ID=... AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... R2_BUCKET=... \\
      python scripts/voice_clips_upload.py --packs <folder> --lang ca
"""

import argparse
import concurrent.futures
import glob
import os
import sys
import tarfile

THREADS = 64
AT_ONCE = 2000  # clips held in memory


def key_of(lang, name):
    return 'clips/{}/{}.mp3'.format(lang, name)


def clips(folder, lang):
    """(name, MP3) of every clip in the packs of a language."""
    for path in sorted(glob.glob(os.path.join(folder, 'clips-{}-*.tar'.format(lang)))):
        with tarfile.open(path) as tar:
            for member in tar:
                yield member.name[:-len('.mp3')], tar.extractfile(member).read()


def upload(client, bucket, folder, lang):
    """How many clips were sent, and how many the bucket had."""
    there = set()
    for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket, Prefix='clips/{}/'.format(lang)):
        there.update(item['Key'] for item in page.get('Contents', ()))
    sent, waiting = 0, []

    def put(clip):
        client.put_object(Bucket=bucket, Key=key_of(lang, clip[0]), Body=clip[1], ContentType='audio/mpeg',
                          CacheControl='public, max-age=31536000, immutable')

    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        for clip in clips(folder, lang):
            if key_of(lang, clip[0]) in there:
                continue
            waiting.append(clip)
            if len(waiting) == AT_ONCE:
                sent += len(list(pool.map(put, waiting)))
                waiting = []
                print('{} {}'.format(lang, sent), flush=True)
        sent += len(list(pool.map(put, waiting)))
    return sent, len(there)


def main():
    import boto3
    from botocore.config import Config

    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--packs', required=True)
    parser.add_argument('--lang', required=True, help='ca, ca2 (the second voice), en...')
    args = parser.parse_args()
    client = boto3.client('s3', region_name='auto',
                          endpoint_url='https://{}.r2.cloudflarestorage.com'.format(os.environ['R2_ACCOUNT_ID']),
                          config=Config(max_pool_connections=THREADS, retries={'max_attempts': 8, 'mode': 'standard'},
                                        request_checksum_calculation='when_required'))
    print('{}: {} sent, {} were there'.format(args.lang, *upload(client, os.environ['R2_BUCKET'], args.packs, args.lang)))


if __name__ == '__main__':
    sys.exit(main())
