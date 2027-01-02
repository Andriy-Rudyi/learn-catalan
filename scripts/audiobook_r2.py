"""The audiobooks' MP3s to Cloudflare R2, where the site plays them from.

10 GB there are free, and the bucket also has the recorded words
(scripts/voice_clips.py). The account has no card, and a bucket over the
limit might stop, all the site's sound with it: what does not fit under
``--limit`` MB is not copied. New texts of parts already there go first, then
the works' own voices (the shortest works first), then the other voices.

``--list`` gets the names of the parts in the bucket afterwards, so that
flaskblog/audiobooks.json has only what can be played
(``make_audiobooks.py --manifest --there``).

    R2_ACCOUNT_ID=... AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... R2_BUCKET=... \\
      python scripts/audiobook_r2.py --audio <folder> --list <file> --limit 9800
"""

import argparse
import concurrent.futures
import glob
import io
import os
import re
import sys

PREFIX = 'audio/'
THREADS = 8


def work_of(name):
    """'uk-othello-01.mp3' → 'uk-othello', 'uk-othello-azure-01.mp3' → 'uk-othello-azure'."""
    return re.sub(r'-\d+\.mp3$', '', name)


def plan(files, there, used, limit):
    """([names to copy], [names there is no room for]).

    *files* and *there* are {name: bytes}: here and in the bucket; *used* is
    how much the whole bucket holds."""
    wanted = [name for name in files if files[name] != there.get(name)]
    size = {}
    for name in wanted:
        size[work_of(name)] = size.get(work_of(name), 0) + files[name]
    wanted.sort(key=lambda name: (name not in there, bool(re.search(r'-azure\d*-\d+\.mp3$', name)),
                                  size[work_of(name)], name))
    copied = []
    for name in wanted:
        used += files[name] - there.get(name, 0)
        if used > limit:
            break  # not the smaller ones after it: a book has no gaps
        copied.append(name)
    return copied, wanted[len(copied):]


def copy(client, bucket, folder, limit):
    """Copy what fits; returns the names of the parts now in the bucket."""
    there, used = {}, 0
    for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket):
        for item in page.get('Contents', ()):
            used += item['Size']
            if item['Key'].startswith(PREFIX):
                there[item['Key'][len(PREFIX):]] = item['Size']
    files = {os.path.basename(path): os.path.getsize(path) for path in glob.glob(os.path.join(folder, '*.mp3'))}
    copied, left = plan(files, there, used, limit)
    print('in the bucket: {:.0f} MB, {:.0f} of them audiobooks; to copy: {} parts, {:.0f} MB'.format(
        used / 1e6, sum(there.values()) / 1e6, len(copied), sum(files[name] for name in copied) / 1e6), flush=True)
    if left:
        print('::warning::No room in R2 for {} parts, {:.0f} MB: {}'.format(
            len(left), sum(files[name] for name in left) / 1e6, ', '.join(sorted(set(map(work_of, left))))))

    def put(name):
        with io.open(os.path.join(folder, name), 'rb') as handle:
            client.put_object(Bucket=bucket, Key=PREFIX + name, Body=handle, ContentType='audio/mpeg',
                              CacheControl='public, max-age=86400')

    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(put, copied))
    return sorted(set(there) | set(copied))


def main():
    import boto3
    from botocore.config import Config

    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--audio', required=True)
    parser.add_argument('--list', required=True)
    parser.add_argument('--limit', type=int, required=True, help='MB the whole bucket may hold')
    args = parser.parse_args()
    client = boto3.client('s3', region_name='auto',
                          endpoint_url='https://{}.r2.cloudflarestorage.com'.format(os.environ['R2_ACCOUNT_ID']),
                          config=Config(retries={'max_attempts': 8, 'mode': 'standard'},
                                        request_checksum_calculation='when_required'))
    names = copy(client, os.environ['R2_BUCKET'], args.audio, args.limit * 10 ** 6)
    with io.open(args.list, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(names) + '\n')


if __name__ == '__main__':
    sys.exit(main())
