"""List the lesson videos that no longer open or may not be embedded.

    python scripts/check_videos.py [en ...]

Asks YouTube's oEmbed address about every video of
flaskblog/langsites/data/<code>/videos.json: 404 or 400 is a video that is
gone, 401 or 403 one that may not be played on other sites.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'flaskblog', 'langsites', 'data')
OEMBED = 'https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v='


def problem(video_id):
    """Why the video cannot be used, or None."""
    try:
        with urllib.request.urlopen(OEMBED + video_id, timeout=20):
            return None
    except urllib.error.HTTPError as error:
        return 'HTTP {}'.format(error.code)
    except OSError as error:
        return 'not checked: {}'.format(error)


def main(codes):
    for code in codes:
        with open(os.path.join(DATA, code, 'videos.json'), encoding='utf-8') as handle:
            parts = json.load(handle)
        lessons = {}
        for part, titles in parts.items():
            for title, clips in titles.items():
                for clip in clips:
                    lessons.setdefault(clip['id'], []).append('{}: {}'.format(part, title))
        with ThreadPoolExecutor(8) as pool:
            for video_id, why in zip(lessons, pool.map(problem, lessons)):
                if why:
                    print(video_id, why, *lessons[video_id], sep='\n  ')
        print('{}: {} videos checked'.format(code, len(lessons)))


if __name__ == '__main__':
    main(sys.argv[1:] or ['en'])
