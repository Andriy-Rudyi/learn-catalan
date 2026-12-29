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

    def test_first_stories_translated(self):
        for code, section, title in (('uk', 'ukrainian', 'Де Мімі?'), ('es', 'spanish', '¿Dónde está Mimi?')):
            self.assertEqual(6, len(reading.work(code, 'first-stories')['files']), code)
            for number in range(1, 7):
                text = parallel.paragraphs(code, 'first-stories', number)
                self.assertEqual(len(parallel.paragraphs('en', 'first-stories', number)), len(text), (code, number))
                self.assertNotRegex(' '.join(text), '["—]', (code, number))
                self.assertTrue(all(p.count('«') == p.count('»') for p in text), (code, number))
            page = self.client.get('/{}/reading/first-stories/3'.format(section)).get_data(as_text=True)
            self.assertIn(title, page)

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

    def test_alice(self):
        """All twelve chapters, with their titles, in the languages that had no
        free translation."""
        for code, address, name in (('ca', '/reading', 'Alícia'), ('uk', '/ukrainian/reading', 'Аліса'),
                                    ('es', '/spanish/reading', 'Alicia')):
            for number in range(1, 13):
                text = parallel.paragraphs(code, 'alice-in-wonderland', number)
                original = parallel.paragraphs('en', 'alice-in-wonderland', number)
                self.assertEqual(len(original), len(text), (code, number))
                for index, (here, there) in enumerate(zip(text, original), 1):
                    place = (code, number, index)
                    self.assertTrue(here.strip(), place)
                    self.assertEqual(there.count(' / '), here.count(' / '), place)
                    self.assertEqual(here.count('«'), here.count('»'), place)
                    self.assertEqual(here.count('„'), here.count('“'), place)
                    self.assertNotIn('"', here, place)
                    if code == 'uk':  # but for the Mouse's French
                        self.assertNotRegex(here.replace('Où est ma chatte', ''), '[A-Za-z]', place)
                    else:
                        self.assertNotRegex(here, '[а-яіїєґА-ЯІЇЄҐ]', place)
            self.assertIn(name, self.client.get(address).get_data(as_text=True))
            self.assertIn('XII. ', self.client.get(address + '/alice-in-wonderland').get_data(as_text=True))
            page = self.client.get(address + '/alice-in-wonderland/12')
            self.assertEqual(200, page.status_code, code)
            self.assertIn(name, page.get_data(as_text=True))

    def test_othello(self):
        """The Ukrainian play follows the original line for line."""
        original, work = reading.work('en', 'othello'), reading.work('uk', 'othello')
        self.assertEqual(('play', 15), (work['kind'], len(work['files'])))
        for number in range(1, 16):
            here, there = reading.part(work, number), reading.part(original, number)
            self.assertEqual((there['act'], there['scene']), (here['act'], here['scene']))
            self.assertEqual(len(there['blocks']), len(here['blocks']), number)
            for block, english in zip(here['blocks'], there['blocks']):
                self.assertEqual('stage' in english, 'stage' in block, (number, block))
                self.assertEqual(len(english.get('lines', ())), len(block.get('lines', ())), (number, block))
                text = ' '.join([block.get('stage', ''), block.get('speaker', '')] + block.get('lines', []))
                self.assertNotRegex(text, r'[A-Za-z"_*=<>]|--|  ', number)
        self.assertIn('Отелло', self.client.get('/ukrainian/reading').get_data(as_text=True))
        self.assertIn('ДЕЗДЕМОНА', self.client.get('/ukrainian/reading/othello/15').get_data(as_text=True))


class OldTranslationsTests(AppTestCase):
    """Translations by others, long in the public domain: whole, clean of the
    marks of the scanned books, and with their translators named."""

    NOVELS = (('de', 'martin-eden', 46, 'Erwin Magnus'), ('de', 'alice-in-wonderland', 12, 'Antonie Zimmermann'),
              ('fr', 'alice-in-wonderland', 12, 'Henri Bué'), ('fr', 'rikki-tikki-tavi', 1, 'Louis Fabulet'))
    PLAYS = (('fr', 'François Guizot', 'JAGO'), ('es', 'Marcelino Menéndez Pelayo', 'YAGO'),
             ('de', 'Wolf Graf Baudissin', 'JAGO'))
    # Paragraphs divided as in the original, so that a selection finds its translation.
    MATCHED = {('de', 'martin-eden'): 46, ('de', 'alice-in-wonderland'): 12,
               ('fr', 'alice-in-wonderland'): 12, ('fr', 'rikki-tikki-tavi'): 1}

    def test_novels(self):
        for code, slug, count, translator in self.NOVELS:
            work = reading.work(code, slug)
            self.assertEqual(count, len(work['files']), (code, slug))
            self.assertIn(translator, work['source'])
            matched = 0
            for number in range(1, count + 1):
                text = parallel.paragraphs(code, slug, number)
                matched += len(text) == len(parallel.paragraphs('en', slug, number))
                opening, closing = '„“' if code == 'de' else '«»'
                for index, paragraph in enumerate(text, 1):
                    place = (code, slug, number, index)
                    self.assertTrue(paragraph.strip(), place)
                    self.assertNotRegex(paragraph, r'["_*\[\]]|--|  ', place)
                    depth = 0
                    for sign in paragraph:
                        depth += (sign == opening) - (sign == closing)
                        self.assertIn(depth, (0, 1), place)
                    self.assertEqual(0, depth, place)
            self.assertGreaterEqual(matched, self.MATCHED[code, slug], (code, slug))

    def test_old_spelling_is_gone(self):
        text = ' '.join(p for n in range(1, 13) for p in parallel.paragraphs('de', 'alice-in-wonderland', n))
        self.assertNotRegex(text, r'\b(Thür|Thee|seyn|gieb|Theil|roth)')
        spanish = reading.work('es', 'othello')
        text = ' '.join(line for n in range(1, 16) for block in reading.part(spanish, n)['blocks']
                        for line in block.get('lines', ()))
        self.assertNotRegex(text, r'\b(á|fué|dió|corazon|tambien|habia|podeis)\b')

    def test_plays_have_the_scenes_of_the_original(self):
        original = reading.work('en', 'othello')
        for code, translator, villain in self.PLAYS:
            work = reading.work(code, 'othello')
            self.assertEqual('play', work['kind'], code)
            self.assertIn(translator, work['source'])
            self.assertEqual(15, len(work['files']), code)
            for number in range(1, 16):
                here, there = reading.part(work, number), reading.part(original, number)
                self.assertEqual((there['act'], there['scene']), (here['act'], here['scene']), (code, number))
                self.assertTrue(here['setting'], (code, number))
                for block in here['blocks']:
                    lines = block.get('lines') or [block.get('stage')]
                    self.assertTrue(all(line and line.strip() for line in lines), (code, number, block))
                    self.assertNotRegex(' '.join(lines), r'["_*=<>]|--|  ', (code, number))
            speakers = {block.get('speaker') for block in reading.part(work, 1)['blocks']}
            self.assertIn(villain, speakers, code)

    def test_pages(self):
        for code, slug, count, translator in self.NOVELS:
            section = TranslatedStoriesTests.SECTIONS[code]
            title = reading.work(code, slug)['title'].replace("'", '&#39;')
            for page in ('', '/1', '/%d' % count):
                answer = self.client.get('/{}/reading/{}{}'.format(section, slug, page))
                self.assertEqual(200, answer.status_code, (code, slug, page))
                self.assertIn(title, answer.get_data(as_text=True))
            contents = self.client.get('/{}/reading/{}'.format(section, slug)).get_data(as_text=True)
            self.assertIn(translator, contents)
        for code, translator, villain in self.PLAYS:
            url = '/{}/reading/othello'.format(TranslatedStoriesTests.SECTIONS[code])
            self.assertIn(translator, self.client.get(url).get_data(as_text=True))
            self.assertIn(villain, self.client.get(url + '/1').get_data(as_text=True))
            self.assertEqual(200, self.client.get(url + '/15').status_code)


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

    def test_pooh_translated_in_full(self):
        original = reading.work('en', 'winnie-the-pooh')
        for code in ('ca', 'uk', 'es', 'fr', 'de'):
            work = works.load('winnie-the-pooh') if code == 'ca' else reading.work(code, 'winnie-the-pooh')
            self.assertEqual((original['available_from'], 'B1'), (work['available_from'], work['level']), code)
            for number in range(1, 11):
                english = reading.part(original, number)['paragraphs']
                here = (works.find_chapter(work, number)[1].paragraphs if code == 'ca'
                        else reading.part(work, number)['paragraphs'])
                self.assertEqual([p.count(' / ') for p in english], [p.count(' / ') for p in here], (code, number))

    def test_pooh_translations_wait_for_their_day(self):
        pages = ('/reading/winnie-the-pooh/7', '/ukrainian/reading/winnie-the-pooh/7',
                 '/spanish/reading/winnie-the-pooh/7', '/french/reading/winnie-the-pooh/7',
                 '/german/reading/winnie-the-pooh/7')
        for day, status in (('2026-12-31', 404), ('2027-01-01', 200)):
            with _today(day):
                for page in pages:
                    self.assertEqual(status, self.client.get(page).status_code, (day, page))

    def test_the_date_itself(self):
        self.assertTrue(works.published({}))
        self.assertTrue(works.published({'available_from': '2000-01-01'}))
        self.assertFalse(works.published({'available_from': '2999-01-01'}))
