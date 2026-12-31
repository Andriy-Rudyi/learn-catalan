"""Search engines and link previews.

Adds to every page a canonical link, links to the other language version
(hreflang), a robots tag for pages that should stay out of search results,
Open Graph tags for previews in messengers and social networks, and serves
/robots.txt and /sitemap.xml.

All of it is switched off with SEO=False in the environment: pages then get
the head they had before (title "Learn Catalan - Page", no extra tags) and
/robots.txt and /sitemap.xml answer 404.

The two languages share URLs and the language normally comes from a cookie or
the browser, so for search engines each version gets an explicit address:
``?lang=uk`` and ``?lang=en``. The bare address is the ``x-default``.
"""

import gzip
import io
import time
from urllib.parse import urlencode

from flask import Blueprint, Response, abort, current_app, request, url_for
from markupsafe import escape

from flaskblog import features, sites
from flaskblog.i18n import LANGUAGES, get_locale

seo = Blueprint('seo', __name__)

# Pages worth finding in a search engine. Everything else (login, account,
# forms, search results with filters, errors) gets "noindex".
INDEXABLE = {
    'main.home',
    'main.catalan',
    'main.faq',
    'main.privacy',
    'main.terms',
    'main.updates',
    'main.conjugator',
    'grammar.index',
    'grammar.unit',
    'grammar.unit_by_number',
    'phonetics.index',
    'phonetics.lesson',
    'phonetics.trainer_page',
    'course.index',
    'course.phrases_page',
    'course.article',
    'course.monologue',
    'vocabulary.dictionary',
    'vocabulary.word',
    'api_docs.developers',
    'reader.index',
    'reader.library',
    'reader.work',
    'reader.scene',
    'reader.chapter',
    'translator.index',
    'teachers.index',
    'teachers.join',
    'teachers.profile',
}

# Query parameters that make a different page rather than a different view.
CANONICAL_ARGS = {
    'main.conjugator': ('verb',),
    'vocabulary.dictionary': ('page',),
}

# Dictionary filters: a filtered list is a search result, not a page to index.
DICTIONARY_FILTERS = ('q', 'topic', 'level', 'part_of_speech', 'variety')

OG_LOCALES = {'uk': 'uk_UA', 'en': 'en_US', 'es': 'es_ES', 'fr': 'fr_FR', 'ca': 'ca_ES', 'de': 'de_DE'}

SITEMAP_TTL = 3600  # seconds
_sitemap_cache = {}


def enabled():
    return features.enabled('seo')


def site_url():
    """Scheme and host of the public site, without a trailing slash."""
    if sites.active():
        return sites.site_url()
    configured = current_app.config.get('SITE_URL')
    if configured:
        return configured.rstrip('/')
    scheme = request.headers.get('X-Forwarded-Proto', request.scheme).split(',')[0].strip()
    return '{}://{}'.format(scheme, request.host)


def _url(path, args):
    query = urlencode(args)
    return site_url() + path + ('?' + query if query else '')


def _page_args(endpoint):
    args = []
    for name in CANONICAL_ARGS.get(endpoint, ()):
        value = (request.args.get(name) or '').strip()
        if value and not (name == 'page' and value == '1'):
            args.append((name, value))
    return args


def is_indexable(endpoint):
    if endpoint not in INDEXABLE:
        return False
    if endpoint == 'vocabulary.dictionary':
        return not any(request.args.get(name) for name in DICTIONARY_FILTERS)
    if endpoint == 'teachers.index':
        return not any(name != 'lang' for name in request.args)
    return True


def head(canonical_path=None, noindex=False):
    """Values for the <head> of the current page (see layout.html).

    A template can pass ``canonical_path`` when the same page has two
    addresses, and ``noindex`` for a page that should not be found
    (e.g. a conjugation of a word that is not a verb).
    """
    endpoint = request.endpoint or ''
    path = canonical_path or request.path
    args = _page_args(endpoint)
    alternates = [(lang, _url(path, args + [('lang', lang)])) for lang in LANGUAGES]
    locale = get_locale()
    return {
        'canonical': _url(path, args + [('lang', locale)]),
        'alternates': alternates,
        'x_default': _url(path, args),
        'robots': None if is_indexable(endpoint) and not noindex else 'noindex, follow',
        'og_locale': OG_LOCALES.get(locale, 'uk_UA'),
        'og_locale_alternates': [OG_LOCALES[lang] for lang in LANGUAGES if lang != locale],
        'site_url': site_url(),
    }


def website_data():
    """schema.org description of the site, with its dictionary search."""
    root = site_url()
    return {
        '@context': 'https://schema.org',
        '@type': 'WebSite',
        'name': sites.brand(),
        'url': root + '/',
        'inLanguage': list(LANGUAGES),
        'potentialAction': {
            '@type': 'SearchAction',
            'target': {
                '@type': 'EntryPoint',
                'urlTemplate': root + url_for('vocabulary.dictionary') + '?q={search_term_string}',
            },
            'query-input': 'required name=search_term_string',
        },
    }


@seo.route('/robots.txt')
def robots_txt():
    if not enabled():
        abort(404)
    lines = [
        'User-agent: *',
        'Disallow: /admin',
        'Disallow: /account',
        'Disallow: /my-dictionary',
        'Disallow: /api/',
        'Allow: /api/v1/openapi.json',
        'Disallow: /reset_password',
        'Disallow: /dictionary/export.csv',
        'Disallow: /dictionary/import',
        'Disallow: /translate/',
        'Disallow: /teachers/me',
        'Disallow: /teachers/requests',
        'Disallow: /teachers/review',
        '',
        'Sitemap: ' + site_url() + url_for('seo.sitemap_xml'),
        '',
    ]
    return Response('\n'.join(lines), mimetype='text/plain')


def _sitemap_paths():
    """Paths of every page worth indexing, as (path, extra query args)."""
    from flaskblog.conjugation import get_service
    from flaskblog.models import GrammarUnit, Word
    from flaskblog.phonetics.service import load_lessons

    yield url_for('main.home'), []
    if sites.many_languages():
        yield url_for('main.catalan'), []
    yield url_for('grammar.index'), []
    for (slug,) in GrammarUnit.query.with_entities(GrammarUnit.slug).order_by(GrammarUnit.number):
        yield url_for('grammar.unit', slug=slug), []
    yield url_for('phonetics.index'), []
    if features.enabled('phonetics_trainer'):
        yield url_for('phonetics.trainer_page'), []
    if features.enabled('tongue_twisters'):
        yield url_for('phonetics.tongue_twisters'), []
    if features.enabled('course_c1'):
        for endpoint in ('course.index', 'course.phrases_page', 'course.article', 'course.monologue'):
            yield url_for(endpoint), []
    for lesson in load_lessons():
        yield url_for('phonetics.lesson', slug=lesson['slug']), []
    yield url_for('vocabulary.dictionary'), []
    # Imported words (DACCO, Apertium) stay out: with them the sitemap would
    # pass the 50,000 addresses a sitemap file may list.
    words = (Word.query.filter(Word.source.is_(None))
             .with_entities(Word.slug, Word.term, Word.part_of_speech).order_by(Word.term).all())
    for slug, _term, _pos in words:
        yield url_for('vocabulary.word', slug=slug), []
    conjugator = url_for('main.conjugator')
    yield conjugator, []
    verbs = get_service()
    for _slug, term, pos in words:
        if pos == 'verb' and verbs.is_known_verb(term):
            yield conjugator, [('verb', term)]
    if features.enabled('faq'):
        yield url_for('main.faq'), []
    yield url_for('main.privacy'), []
    yield url_for('main.terms'), []
    yield url_for('main.updates'), []
    yield url_for('api_docs.developers'), []
    if features.enabled('teachers'):
        from flaskblog.models import TeacherProfile
        yield url_for('teachers.index'), []
        yield url_for('teachers.join'), []
        for (number,) in (TeacherProfile.query.filter_by(status=TeacherProfile.APPROVED)
                          .with_entities(TeacherProfile.id).order_by(TeacherProfile.id)):
            yield url_for('teachers.profile', number=number), []
    if features.enabled('translator'):
        yield url_for('translator.index'), []
    if features.enabled('reader'):
        yield url_for('reader.index'), []
    if features.enabled('reading'):
        from flaskblog.reader import works
        yield url_for('reader.library'), []
        for work in filter(works.published, works.all_works()):
            yield url_for('reader.work', slug=work['slug']), []
            for scene in work['scenes']:
                yield url_for('reader.scene', slug=work['slug'], act=scene.act,
                              scene=scene.scene), []
            for chapter in work['chapters']:
                yield url_for('reader.chapter', slug=work['slug'], number=chapter.number), []


def _build_sitemap():
    """The sitemap, gzip-compressed as it is written: with every page in
    every language it is tens of megabytes of text, a few as gzip."""
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', compresslevel=6, mtime=0) as out:
        out.write(b'<?xml version="1.0" encoding="UTF-8"?>\n'
                  b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
                  b' xmlns:xhtml="http://www.w3.org/1999/xhtml">\n')
        for path, args in _sitemap_paths():
            versions = [(lang, _url(path, args + [('lang', lang)])) for lang in LANGUAGES]
            links = ''.join(
                '<xhtml:link rel="alternate" hreflang="{}" href="{}"/>'.format(lang, escape(href))
                for lang, href in versions
            ) + '<xhtml:link rel="alternate" hreflang="x-default" href="{}"/>'.format(escape(_url(path, args)))
            out.write(''.join('<url><loc>{}</loc>{}</url>\n'.format(escape(href), links)
                              for _lang, href in versions).encode('utf-8'))
        out.write(b'</urlset>\n')
    return buffer.getvalue()


@seo.route('/sitemap.xml')
def sitemap_xml():
    if not enabled():
        abort(404)
    key = site_url()
    cached = _sitemap_cache.get(key)
    if cached is None or time.time() - cached[0] > SITEMAP_TTL or current_app.testing:
        cached = (time.time(), _build_sitemap())
        _sitemap_cache[key] = cached
    if 'gzip' in request.headers.get('Accept-Encoding', ''):
        response = Response(cached[1], mimetype='application/xml')
        response.headers['Content-Encoding'] = 'gzip'
        response.vary.add('Accept-Encoding')
        return response
    return Response(gzip.decompress(cached[1]), mimetype='application/xml')


def init_app(app):
    app.register_blueprint(seo)

    @app.context_processor
    def inject_seo():
        return {'seo_head': head, 'seo_website_data': website_data}
