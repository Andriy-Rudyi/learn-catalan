# flaskblog/tests/test_stories.py
"""Stories to read: the A1-A2 collections, Winnie-the-Pooh, chapter titles
and works shown only from a given day ("available_from")."""

from unittest import mock

from flaskblog.langsites import reading
from flaskblog.reader import parallel, works
from flaskblog.tests.helpers import AppTestCase

POOH = {'en': 'winnie-the-pooh', 'fr': 'winnie-l-ourson', 'de': 'pu-der-baer'}
STORIES = {'en': ('english', 'first-stories', 'Where Is Mimi?'),
           'fr': ('french', 'premieres-histoires', 'Où est Mimi ?'),
           'de': ('german', 'erste-geschichten', 'Wo ist Mimi?')}


def _today(day):
    """works.published() as if today were *day* (YYYY-MM-DD)."""
    return mock.patch.object(works, 'published', lambda work: not work.get('available_from')
                             or work['available_from'] <= day)


class StoryCollectionsTests(AppTestCase):

    def test_section_collections(self):
        for code, (slug, work_slug, title) in STORIES.items():
            work = reading.work(code, work_slug)
            self.assertEqual(('A1–A2', 6), (work['level'], len(work['parts'])), code)
            for part in work['parts']:
                self.assertTrue(150 < part['words'] < 400, (code, part))
            page = self.client.get('/{}/reading/{}'.format(slug, work_slug)).get_data(as_text=True)
            self.assertIn(title, page)  # the stories by their titles, not "Chapter 3"
            story = self.client.get('/{}/reading/{}/3'.format(slug, work_slug))
            self.assertEqual(200, story.status_code, code)
            self.assertIn(title, story.get_data(as_text=True))

    def test_catalan_collection(self):
        work = works.load('primeres-histories')
        self.assertEqual(('novel', 6), (work['kind'], len(work['chapters'])))
        self.assertEqual('3. On és la Mimi?', works.chapter_label(work['chapters'][2]))
        self.assertIn('Primeres històries', self.client.get('/reading').get_data(as_text=True))
        page = self.client.get('/reading/primeres-histories/3').get_data(as_text=True)
        self.assertIn('On és la Mimi?', page)
        self.assertIn('Mèu', page)

    def test_other_chapters_keep_their_labels(self):
        martin = works.load('martin-eden')
        self.assertEqual('Capítol I', works.chapter_label(martin['chapters'][0]))


class SchoolReadingTests(AppTestCase):
    """English originals from the school reading lists."""

    WORKS = {'alice-in-wonderland': (12, 26000, 'Alice was beginning to get very tired', 'happy summer days.'),
             'the-gift-of-the-magi': (1, 2000, 'One dollar and eighty-seven cents.', 'They are the magi.'),
             'the-last-leaf': (1, 2300, 'In a little district west of Washington', 'the last leaf fell."'),
             'rikki-tikki-tavi': (1, 5800, 'At the hole where he went in / Red-Eye', 'the song is lost.)')}

    def test_whole_and_clean(self):
        for slug, (parts, words, start, end) in self.WORKS.items():
            work = reading.work('en', slug)
            self.assertEqual(parts, len(work['parts']), slug)
            self.assertGreater(work['words'], words, slug)
            paragraphs = [text for number in range(1, parts + 1) for text in reading.part(work, number)['paragraphs']]
            self.assertTrue(paragraphs[0].startswith(start), slug)
            self.assertTrue(paragraphs[-1].endswith(end), slug)
            self.assertNotRegex(' '.join(paragraphs), r'[_*\[\]“”‘’]|--|Gutenberg|Illustration')

    def test_pages(self):
        library = self.client.get('/english/reading').get_data(as_text=True)
        for slug, (parts, _words, _start, _end) in self.WORKS.items():
            self.assertIn('/english/reading/' + slug, library)
            self.assertEqual(200, self.client.get('/english/reading/{}/{}'.format(slug, parts)).status_code)
            self.assertEqual(404, self.client.get('/english/reading/{}/{}'.format(slug, parts + 1)).status_code)
        contents = self.client.get('/english/reading/alice-in-wonderland').get_data(as_text=True)
        self.assertIn('VII. A Mad Tea-Party', contents)


class TranslatedStoriesTests(AppTestCase):
    """The short English stories in the site's other languages, whole and
    paragraph for paragraph (the selections take their translation from there)."""

    SLUGS = {'the-gift-of-the-magi': 45, 'the-last-leaf': 55, 'rikki-tikki-tavi': 121}
    SECTIONS = {'uk': 'ukrainian', 'es': 'spanish', 'fr': 'french', 'de': 'german'}

    def test_paragraphs_match_the_original(self):
        for slug, count in self.SLUGS.items():
            original = parallel.paragraphs('en', slug, 1)
            self.assertEqual(count, len(original), slug)
            for code in ('ca', *self.SECTIONS):
                text = parallel.paragraphs(code, slug, 1)
                self.assertEqual(count, len(text), (code, slug))
                opening, closing = '„“' if code == 'de' else '«»'
                for number, (here, there) in enumerate(zip(text, original), 1):
                    place = (code, slug, number)
                    self.assertTrue(here.strip(), place)
                    self.assertEqual(there.count(' / '), here.count(' / '), place)  # the lines of a poem
                    self.assertEqual(here.count(opening), here.count(closing), place)
                    self.assertNotIn('"', here, place)
                    self.assertNotRegex(here, '[A-Za-z]' if code == 'uk' else '[а-яіїєґА-ЯІЇЄҐ]', place)

    def test_pages(self):
        for slug in self.SLUGS:
            title = works.load(slug)['title'].replace("'", '&#39;')
            self.assertIn(title, self.client.get('/reading').get_data(as_text=True))
            self.assertIn(title, self.client.get('/reading/{}/1'.format(slug)).get_data(as_text=True))
            for code, section in self.SECTIONS.items():
                title = reading.work(code, slug)['title']
                self.assertIn(title, self.client.get('/{}/reading'.format(section)).get_data(as_text=True))
                for page in ('', '/1'):
                    answer = self.client.get('/{}/reading/{}{}'.format(section, slug, page))
                    self.assertEqual(200, answer.status_code, (code, slug))
                    self.assertIn(title, answer.get_data(as_text=True))


class PoohTests(AppTestCase):

    def test_the_original_and_the_retellings(self):
        original = reading.work('en', POOH['en'])
        self.assertEqual(10, len(original['parts']))
        self.assertEqual('I. In Which We Are Introduced to Winnie-the-Pooh and Some Bees, and the Stories Begin',
                         original['parts'][0]['title'])
        self.assertGreater(original['words'], 20000)
        first = reading.part(original, 1)
        self.assertTrue(first['paragraphs'][0].startswith('Here is Edward Bear, coming downstairs now'))
        # Pooh's hum: one paragraph, its lines joined with " / ".
        self.assertTrue(any(p.startswith("Isn't it funny / How a bear likes honey? / ")
                            for p in first['paragraphs']))
        self.assertNotIn('_', ' '.join(first['paragraphs']))
        for code in ('fr', 'de'):
            retelling = reading.work(code, POOH[code])
            self.assertEqual(('A2', 2), (retelling['level'], len(retelling['parts'])), code)

    def test_hidden_from_visitors_until_2027(self):
        with _today('2026-12-10'):
            library = self.client.get('/english/reading').get_data(as_text=True)
            self.assertNotIn('Winnie-the-Pooh', library)
            self.assertIn('First Stories', library)
            self.assertEqual(404, self.client.get('/english/reading/winnie-the-pooh').status_code)
            self.assertEqual(404, self.client.get('/french/reading/winnie-l-ourson/1').status_code)
            # The editor sees it, marked.
            self.login_as(self.create_admin())
            library = self.client.get('/english/reading').get_data(as_text=True)
            self.assertIn('Winnie-the-Pooh', library)
            self.assertIn('2027-01-01', library)
            self.assertEqual(200, self.client.get('/english/reading/winnie-the-pooh/1').status_code)

    def test_shown_from_2027(self):
        with _today('2027-01-01'):
            self.assertIn('Winnie-the-Pooh', self.client.get('/english/reading').get_data(as_text=True))
            page = self.client.get('/german/reading/pu-der-baer/1').get_data(as_text=True)
            self.assertIn('Pu und die Bienen', page)

    def test_the_date_itself(self):
        self.assertTrue(works.published({}))
        self.assertTrue(works.published({'available_from': '2000-01-01'}))
        self.assertFalse(works.published({'available_from': '2999-01-01'}))
