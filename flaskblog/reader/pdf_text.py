"""The text of a PDF from standard input, as JSON on standard output:
{"pages": [...], "total": N} or {"error": "password" | "broken"}.

Run by pdf.py as a program of its own, never imported: the file comes from a
visitor, and a broken or hostile one must not take the site down with it. So
it has no access to the site's settings and little memory and time.
"""

import json
import sys

MEMORY = 1024 * 1024 * 1024
SECONDS = 40


def limit():
    try:
        import resource
    except ImportError:    # Windows, a developer's machine
        return
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (SECONDS, SECONDS))


def read(data, max_pages, max_characters):
    import pypdfium2
    try:
        document = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as error:
        return {'error': 'password' if 'password' in str(error).lower() else 'broken'}
    pages, left = [], max_characters
    for number in range(min(len(document), max_pages)):
        try:
            text = document[number].get_textpage().get_text_range()
        except pypdfium2.PdfiumError:
            text = ''          # one bad page is no reason to lose the others
        left -= len(text)
        if left < 0:
            break
        pages.append(text)
    return {'pages': pages, 'total': len(document)}


if __name__ == '__main__':
    limit()
    print(json.dumps(read(sys.stdin.buffer.read(), int(sys.argv[1]), int(sys.argv[2]))))
