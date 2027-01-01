# flaskblog/tests/test_langsites.py

import html
import os
import unittest
from unittest import mock
from urllib.parse import quote

from flaskblog import sites
from flaskblog.langsites import dictionary
from flaskblog.tests.helpers import AppTestCase


class DictionaryFileTests(unittest.TestCase):
    """The Ukrainian dictionary file made by ``flask langsites build uk``."""

    def test_size(self):
        self.assertGreater(dictionary.size('uk'), 40000)

    def test_keys_are_sorted(self):
        keys = dictionary.index('uk').keys
        self.assertEqual(keys, sorted(keys))

    def test_lookup_ignores_stress_and_case(self):
        for term in ('собака', 'Соба́ка'):
            entries = dictionary.lookup('uk', term)
            self.assertTrue(entries, term)
            self.assertEqual('соба́ка', entries[0]['w'])
            self.assertIn('dog', entries[0]['senses'][0]['en'])
            self.assertIn('gos', [item['w'] for item in entries[0]['ca']])

    def test_search_by_translation(self):
        entries, how = dictionary.search('uk', 'dog', ['en'])
        self.assertEqual('translation', how)
        self.assertIn('собака', [entry['k'] for entry in entries[:5]])
        entries, how = dictionary.search('uk', 'perro', ['en', 'es'])
        self.assertIn('собака', [entry['k'] for entry in entries])
        entries, how = dictionary.search('uk', 'gos', ['ca'])
        self.assertIn('собака', [entry['k'] for entry in entries])

    def test_search_by_beginning(self):
        entries, how = dictionary.search('uk', 'собачк', ['en'])
        self.assertEqual('prefix', how)
        self.assertTrue(all(entry['k'].startswith('собачк') for entry in entries))

    def test_search_inflected_word(self):
        entries, how = dictionary.search('uk', 'красива', ['en'])
        self.assertEqual('word', how)
        self.assertEqual('красивий', entries[0]['k'])

    def test_search_in_ukrainian_in_other_sections(self):
        """"красива" crashed the server: the index of translations was built
        in memory for every language. Now it is read from translations.tsv."""
        expected = {'es': 'guapo', 'en': 'beautiful', 'fr': 'beau', 'de': 'schön'}
        for code, word in expected.items():
            langs = [lang for lang in dictionary.LANGS if lang != code]
            with mock.patch.object(dictionary, '_scan', side_effect=AssertionError('scanned the file')):
                entries, how = dictionary.search(code, 'красива', langs)
            self.assertEqual('translation', how, code)
            self.assertIn(word, [entry['k'] for entry in entries], code)

    def test_translation_files_are_up_to_date(self):
        """Run ``flask langsites translations`` after changing a dictionary."""
        for code in ('uk', 'en', 'es', 'fr', 'de'):
            self.assertTrue(dictionary.translations_ready(code), code)

    def test_search_without_translation_file(self):
        with mock.patch.object(dictionary, 'translations_ready', return_value=False):
            entries, how = dictionary.search('uk', 'dog', ['en'])
        self.assertEqual('translation', how)
        self.assertIn('собака', [entry['k'] for entry in entries])

    def test_nothing(self):
        self.assertEqual(([], None), dictionary.search('uk', 'qqqzzz', ['en']))
        self.assertEqual([], dictionary.lookup('uk', 'qqqzzz'))

    def test_missing_language_file(self):
        self.assertFalse(dictionary.available('xx'))
        self.assertEqual(0, dictionary.size('xx'))


def content_of(code):
    """The raw content.json of section *code*, every language block in it."""
    from flaskblog.langsites import content
    return content._read(code)


def _hidden(slug):
    """Switch a section off for the length of a test."""
    site = sites.BY_SLUG[slug]._replace(enabled=False)
    return mock.patch.multiple(
        sites, BY_SLUG=dict(sites.BY_SLUG, **{slug: site}),
        SECTIONS=tuple(site if s.slug == slug else s for s in sites.SECTIONS))


class SectionTests(AppTestCase):

    def test_registry(self):
        self.assertEqual(['ukrainian', 'english', 'spanish', 'french', 'german'],
                         [site.slug for site in sites.SECTIONS])
        self.assertTrue(all(site.enabled for site in sites.SECTIONS))

    def test_open_to_everybody(self):
        for url in ('/ukrainian/', '/ukrainian/dictionary?q=dog', '/ukrainian/dictionary/собака',
                    '/english/', '/spanish/', '/french/', '/german/dictionary?q=Hund'):
            response = self.client.get(url)
            self.assertEqual(200, response.status_code, url)
            self.assertNotIn('лише ви як адміністратор', response.get_data(as_text=True))
        menu = self.client.get('/grammar').get_data(as_text=True)
        for slug in ('ukrainian', 'english', 'spanish', 'french', 'german'):
            self.assertIn('href="/{}/"'.format(slug), menu)

    def test_every_section_has_the_parts_of_the_catalan_site(self):
        parts = ('grammar', 'conjugator', 'phonetics', 'course', 'text', 'reading', 'translator')
        for site in sites.SECTIONS:
            home = self.client.get('/{}/'.format(site.slug)).get_data(as_text=True)
            for part in parts + ('dictionary',):
                self.assertIn('href="/{}/{}"'.format(site.slug, part), home, (site.slug, part))
            for part in parts:
                response = self.client.get('/{}/{}'.format(site.slug, part))
                self.assertEqual(200, response.status_code, (site.slug, part))
            # Some real starter material in every section, the translator still to come.
            for part in ('grammar', 'phonetics', 'course'):
                body = self.client.get('/{}/{}'.format(site.slug, part)).get_data(as_text=True)
                self.assertNotIn('ще готуються', body, (site.slug, part))
                # A list of lessons, like the Catalan grammar; each on its own page.
                self.assertIn('list-group-item', body, (site.slug, part))
                first = '/{}/{}/1'.format(site.slug, part)
                self.assertIn('href="{}"'.format(first), body, (site.slug, part))
                lesson = self.client.get(first).get_data(as_text=True)
                self.assertIn('unit-number-big', lesson, (site.slug, part))
                self.assertIn('href="/{}/{}"'.format(site.slug, part), lesson, (site.slug, part))
                self.assertEqual(404, self.client.get('/{}/{}/999'.format(site.slug, part)).status_code)
            self.assertIn('ще готуються', self.client.get('/{}/translator'.format(site.slug)).get_data(as_text=True))
        self.assertEqual(404, self.client.get('/ukrainian/nothing').status_code)
        self.assertEqual(404, self.client.get('/ukrainian/lessons').status_code)

    def test_starter_material(self):
        self.assertIn('bin', self.client.get('/german/conjugator').get_data(as_text=True))
        self.assertIn('DELE', self.client.get('/spanish/course').get_data(as_text=True))
        self.assertIn('ne … pas', self.client.get('/french/grammar').get_data(as_text=True))
        self.assertIn('The seven cases', self.client.get('/ukrainian/grammar').get_data(as_text=True))
        self.assertIn('data-lang="de"', self.client.get('/german/phonetics/1').get_data(as_text=True))
        lesson = self.client.get('/english/grammar/2').get_data(as_text=True)
        self.assertIn('href="/english/grammar/1"', lesson)  # the lesson before
        self.assertIn('href="/english/grammar/3"', lesson)  # and after

    def check_exercises(self, item):
        """The exercises of a lesson can be answered."""
        self.assertTrue(item['exercises'], item['title'])
        for block in item['exercises']:
            self.assertTrue(block['instruction'], item['title'])
            self.assertTrue(block['items'], item['title'])
            for task in block['items']:
                self.assertTrue(task['q'] and task['a'], (item['title'], task))
                # An answer for every gap: "llegué, había".
                gaps = task['q'].count('___')
                if gaps > 1:
                    self.assertEqual(gaps, len(task['a'].split(', ')), (item['title'], task))

    def test_spanish_grammar_from_a1_to_c2(self):
        """The Spanish grammar goes from A1 to C2 in order, every lesson with
        examples or a table and with exercises that can be answered."""
        lessons = content_of('es')['grammar']
        levels = [item['level'] for item in lessons]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual({'A1', 'A2', 'B1', 'B2', 'C1', 'C2'}, set(levels))
        self.assertEqual(len(lessons), len({item['title'] for item in lessons}))
        for item in lessons:
            self.assertTrue(item.get('examples') or item.get('table'), item['title'])
            table = item.get('table')
            if table:
                self.assertEqual({len(table['head'])}, {len(row) for row in table['rows']}, item['title'])
            self.check_exercises(item)
            self.assertGreaterEqual(len(item['exercises']), 3, item['title'])
            self.assertGreaterEqual(sum(len(block['items']) for block in item['exercises']), 15, item['title'])
            questions = [(block['instruction'], task['q']) for block in item.get('exercises', ()) for task in block['items']]
            self.assertEqual(len(questions), len(set(questions)), item['title'])
            examples = [example[0] for example in item.get('examples', ())]
            self.assertEqual(len(examples), len(set(examples)), item['title'])
        for number in range(1, len(lessons) + 1):
            self.assertEqual(200, self.client.get('/spanish/grammar/{}'.format(number)).status_code, number)

    def test_pictures_and_parts_of_lessons(self):
        """Every picture is of a known kind, with its fields and icons that
        exist; the parts of an explanation have something in them; a mistake
        has the wrong sentence, the right one and the reason."""
        from flaskblog.langsites import content
        count = 0
        for site in sites.SECTIONS:
            for part in ('grammar', 'vocabulary', 'phonetics', 'writing', 'course'):
                for lesson in content_of(site.code).get(part, ()):
                    for item in [lesson] + [lesson[code] for code in ('ca', 'es', 'en', 'fr', 'de', 'uk')
                                            if isinstance(lesson.get(code), dict)]:
                        name = (site.code, part, item.get('title'))
                        self.check_parts(item, name)
                        if 'picture' in item:
                            count += 1
                            self.check_picture(item['picture'], content, name)
        self.assertGreater(count, 50)

    def test_ukrainian_alphabet(self):
        """The whole alphabet, in its order, in every language of the site;
        each letter also in a word with a voice."""
        alphabet = 'абвгґдеєжзиіїйклмнопрстуфхцчшщьюя'
        lesson = content_of('uk')['phonetics'][0]
        versions = {'en': lesson}
        versions.update({code: lesson[code] for code in ('es', 'ca', 'fr', 'de', 'uk')})
        for code, item in versions.items():
            rows = item['table']['rows']
            self.assertEqual(alphabet, ''.join(row[0].split()[1] for row in rows), code)
            self.assertEqual([row[:3] for row in lesson['table']['rows']], [row[:3] for row in rows], code)
            if code != 'uk':
                spoken = [[pair[0] for pair in part.get('examples', ())] for part in item['more']]
                self.assertEqual([[pair[0] for pair in part.get('examples', ())] for part in lesson['more']], spoken, code)
                self.assertFalse(set(alphabet) - set(''.join(sum(spoken, [])).lower()), code)
        for lang, title in (('en', 'The Ukrainian alphabet'), ('es', 'El alfabeto ucraniano'), ('fr', 'L’alphabet ukrainien'),
                            ('ca', 'L’alfabet ucraïnès'), ('de', 'Das ukrainische Alphabet'), ('uk', 'Українська абетка')):
            page = self.client.get('/ukrainian/phonetics/1?lang=' + lang).get_data(as_text=True)
            self.assertIn(title, html.unescape(page), lang)
            self.assertIn("м&#39;який знак", page, lang)
            self.assertIn(title, html.unescape(self.client.get('/ukrainian/phonetics?lang=' + lang).get_data(as_text=True)), lang)

    def test_writing_lessons(self):
        """Every letter of the alphabet once printed and once handwritten,
        with a word that has it; the strokes of all of them; the page in
        every language; a part only the sections that have it show."""
        from flaskblog.langsites import strokes
        alphabet = 'абвгґдеєжзиіїйклмнопрстуфхцчшщьюя'
        lessons = content_of('uk')['writing']
        for style in ('print', 'hand'):
            rows = [row for lesson in lessons if lesson['sheet']['style'] == style for row in lesson['sheet'].get('letters', ())]
            self.assertEqual(sorted(alphabet), sorted(small for _capital, small, _word in rows), style)
            for capital, small, word in rows:
                # No word begins with ь: by hand only the small one is written.
                self.assertEqual('' if (style, small) == ('hand', 'ь') else small, capital.lower())
                self.assertIn(small, word.lower(), word)
        for char in alphabet + alphabet.upper():
            width, lines = strokes.letter(char)
            self.assertGreater(width, 5, char)
            spots = [mark[:2] for mark in strokes.marks(lines)]
            for index, one in enumerate(spots):  # no number covers another
                for other in spots[index + 1:]:
                    self.assertGreater(abs(one[0] - other[0]) + abs(one[1] - other[1]), 12, char)
        for lesson in lessons:
            sheet = lesson['sheet']
            words = sheet.get('lines') or [row[2] for row in sheet['letters']]
            for item in [lesson] + [lesson[code] for code in ('es', 'ca', 'fr', 'de', 'uk')]:
                self.assertEqual(words, [pair[0] for pair in item['examples']], item['title'])
        for lang, name in (('en', 'Writing'), ('es', 'Escritura'), ('fr', 'Écriture'), ('ca', 'Escriptura'), ('de', 'Schreiben'), ('uk', 'Письмо')):
            self.assertIn(name, self.client.get('/ukrainian/?lang=' + lang).get_data(as_text=True), lang)
            page = self.client.get('/ukrainian/writing/1?lang=' + lang).get_data(as_text=True)
            self.assertEqual(7, page.count('class="sheet-letter"'), lang)
            self.assertIn('/ukrainian/writing/1/pdf', page)
        self.assertIn('Мене звати Олена.', self.client.get('/ukrainian/writing/10').get_data(as_text=True))
        self.assertEqual(404, self.client.get('/english/writing').status_code)
        self.assertNotIn('/english/writing', self.client.get('/english/').get_data(as_text=True))

    def test_models_of_handwriting(self):
        """Two of them, each with every sign the lessons write and every pair
        inside its card; the one chosen stays for the next lessons and
        for the PDF."""
        from reportlab.pdfbase.ttfonts import TTFontFile
        from flaskblog.langsites import hands
        sheets = [lesson['sheet'] for lesson in content_of('uk')['writing'] if lesson['sheet']['style'] == 'hand']
        pairs = [row for sheet in sheets for row in sheet.get('letters', ())]
        text = ''.join(''.join(row) for row in pairs) + ''.join(line for sheet in sheets for line in sheet.get('lines', ()))
        for hand, path in hands.FILES.items():
            signs = TTFontFile(path).charToGlyph
            self.assertEqual([], [char for char in text if char != '\u0301' and ord(char) not in signs], hand)
            for capital, small, _word in pairs:
                _placed, width = hands.place(hand, [char for char in (capital, small) if char])
                self.assertLess(width + hands.OUTLINE[hand], hands.PAPER[hand], capital)
        for char in 'абвгґдеєжзиіїйклмнопрстуфхцчшщьюя':  # its last line reaches the next letter
            _left, right, advance = hands._MEASURES['joined']['letters'][char]
            self.assertGreater(right, advance + 40, char)
        page = self.client.get('/ukrainian/writing/6').get_data(as_text=True)
        self.assertIn('hand-joined', page)
        self.assertIn('/ukrainian/writing/6/pdf?hand=joined', page)
        self.assertIn('hand-plain', self.client.get('/ukrainian/writing/6?hand=plain').get_data(as_text=True))
        self.assertIn('/ukrainian/writing/7/pdf?hand=plain', self.client.get('/ukrainian/writing/7').get_data(as_text=True))
        self.assertIn('/ukrainian/writing/pdf?hand=plain', self.client.get('/ukrainian/writing').get_data(as_text=True))
        self.assertNotIn('sheet-hands', self.client.get('/ukrainian/writing/1').get_data(as_text=True))
        self.assertEqual(200, self.client.get('/ukrainian/writing/6?hand=other').status_code)

    def test_alphabet_opens_the_menu(self):
        """A beginner need not know that it is a lesson of the phonetics."""
        for lang, name in (('uk', 'Абетка'), ('en', 'Alphabet'), ('es', 'Alfabeto'), ('ca', 'Alfabet')):
            page = self.client.get('/ukrainian/?lang=' + lang).get_data(as_text=True)
            self.assertRegex(page, r'(?s)href="/ukrainian/phonetics/1">(?:(?!</a>).)*<span>' + name + '</span>', lang)
        page = self.client.get('/ukrainian/phonetics/1').get_data(as_text=True)
        self.assertRegex(page, r'lc-menu-link active"\s+href="/ukrainian/phonetics/1"')
        self.assertNotRegex(page, r'lc-menu-link active"\s+href="/ukrainian/phonetics"')
        self.assertRegex(self.client.get('/ukrainian/phonetics/2').get_data(as_text=True),
                         r'lc-menu-link active"\s+href="/ukrainian/phonetics"')
        self.assertNotIn('<span>Alphabet</span>', self.client.get('/german/?lang=en').get_data(as_text=True))

    def test_english_lessons_in_detail(self):
        """The English grammar, phonetics and vocabulary are explained in
        detail, in Ukrainian for now: the other languages do not show the
        Ukrainian parts."""
        for part in ('grammar', 'phonetics', 'vocabulary'):
            lessons = content_of('en')[part]
            for item in lessons:
                self.assertIn('picture', item, item['title'])
                self.assertGreaterEqual(len(item['more']), 2, item['title'])
                self.assertGreaterEqual(len(item['mistakes']), 2, item['title'])
            page = self.client.get(f'/english/{part}/1?lang=uk').get_data(as_text=True)
            self.assertIn('lesson-picture', page)
            self.assertIn(html.escape(lessons[0]['more'][0]['title'], quote=False), page)
            if 'es' not in lessons[0]:  # not translated yet: shown in Ukrainian, whole
                continue
            page = self.client.get(f'/english/{part}/1?lang=es').get_data(as_text=True)
            self.assertNotIn('lesson-picture', page)
            self.assertNotIn(html.escape(lessons[0]['more'][0]['title'], quote=False), page)

    def test_english_pronunciation_has_exercises(self):
        """Every lesson of English pronunciation has exercises and a page,
        also in the languages it is translated into."""
        raw = content_of('en')['phonetics']
        levels = [item['level'] for item in raw]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual(len(raw), len({item['title'] for item in raw}))
        for number, item in enumerate(raw, 1):
            self.check_exercises(item)
            for code in ('ca', 'es'):
                if code in item:
                    self.assertEqual([len(part['items']) for part in item['exercises']],
                                     [len(part['items']) for part in item[code]['exercises']], item['title'])
            self.assertEqual(200, self.client.get(f'/english/phonetics/{number}').status_code, number)
        self.assertEqual(404, self.client.get(f'/english/phonetics/{len(raw) + 1}').status_code)

    #: How many French grammar lessons, from the first one, are explained in
    #: detail: all of A1 to B2.
    FRENCH_IN_DETAIL = 439

    def test_french_lessons_in_detail(self):
        """The detailed French lessons have their picture, further parts and
        mistakes in Ukrainian, Catalan and Spanish, about the same French."""
        lessons = content_of('fr')['grammar'][:self.FRENCH_IN_DETAIL]
        for item in lessons + content_of('fr')['phonetics']:
            for block in (item, item['ca'], item['es']):
                self.assertEqual(block['picture']['type'], item['picture']['type'], item['title'])
                self.assertEqual(len(block['picture']['items']), len(item['picture']['items']), item['title'])
                self.assertGreaterEqual(len(block['more']), 2, item['title'])
                self.assertEqual([[row[0] for row in part.get('examples', ())] for part in block['more']],
                                 [[row[0] for row in part.get('examples', ())] for part in item['more']])
                self.assertGreaterEqual(len(block['mistakes']), 3, item['title'])
                self.assertGreaterEqual(len(block['exercises']), 3, item['title'])
                self.assertGreaterEqual(sum(len(part['items']) for part in block['exercises']), 16,
                                        item['title'])
        for code, block in (('uk', lessons[0]), ('ca', lessons[0]['ca']), ('es', lessons[0]['es'])):
            page = self.client.get(f'/french/grammar/1?lang={code}').get_data(as_text=True)
            self.assertIn('lesson-picture', page)
            self.assertIn(html.escape(block['more'][1]['title'], quote=False), page)

    def test_vocabulary_speaks_the_column_of_the_language(self):
        """The speaker stands at the English words of a vocabulary table, also
        when its first column is Ukrainian; steps are numbered."""
        lessons = content_of('en')['vocabulary']
        for number, item in enumerate(lessons, 1):
            for table in (part.get('table') for part in item.get('more', ())):
                column = (table.get('lang_columns') or [0])[0] if table else 0
                for row in table['rows'] if table else ():
                    self.assertNotRegex(row[column], '[а-яіїєґ]', (number, row))
        numbers = {item['title']: number for number, item in enumerate(lessons, 1)}
        page = self.client.get(f'/english/vocabulary/{numbers["Фразові дієслова: як вони влаштовані"]}?lang=uk').get_data(as_text=True)
        self.assertIn('data-say="wake up, grow up, sit down"', page)
        self.assertNotIn('data-say="без додатка"', page)
        page = self.client.get(f'/english/vocabulary/{numbers["Пошук роботи"]}?lang=uk').get_data(as_text=True)
        self.assertIn('<span class="pic-step" aria-hidden="true">5</span>', page)

    def check_parts(self, item, name):
        from flaskblog.langsites import content
        for section in item.get('more', ()):
            self.assertTrue(section['title'], name)
            self.assertTrue(any(section.get(key) for key in ('paragraphs', 'table', 'examples', 'text', 'listen')), name)
            if 'picture' in section:
                self.check_picture(section['picture'], content, name)
            for recording in section.get('listen', ()):
                speakers = [speaker for speaker, words in recording['lines'] if words]
                self.assertEqual(len(recording['lines']), len(speakers), name)
                # Two voices take turns; a single one has no name.
                self.assertTrue(speakers == [''] or len(set(speakers)) == 2, name)
                self.assertTrue(all(one != two for one, two in zip(speakers, speakers[1:])), name)
            if 'table' in section:
                table = section['table']
                self.assertEqual({len(table['head'])}, {len(row) for row in table['rows']}, name)
            self.assertTrue(all(len(pair) == 2 and all(pair) for pair in section.get('examples', ())), name)
        for mistake in item.get('mistakes', ()):
            self.assertEqual(3, len(mistake), name)
            self.assertTrue(all(mistake), name)
            self.assertNotEqual(mistake[0], mistake[1], name)

    def check_picture(self, picture, content, name):
        fields = content.PICTURES[picture['type']]
        self.assertGreaterEqual(len(picture['items']), 1, name)
        for entry in picture['items']:
            self.assertLessEqual(set(entry), set(fields), name)
            if 'icon' in entry:
                self.assertIn(entry['icon'], content.icons(), name)
            if 'where' in fields:
                self.assertIn(entry['where'], content.PLACES, name)
            if 'percent' in fields:
                self.assertTrue(0 <= entry['percent'] <= 100, name)
            for mark in entry.get('marks', ()):
                self.assertIn(mark[0], ('point', 'span', 'dots'), name)
                self.assertTrue(all(0 <= at <= 100 for at in mark[1:]), name)
                self.assertEqual(sorted(mark[1:]), mark[1:], name)

    def test_lesson_in_detail(self):
        """A lesson shows its picture, the parts of its explanation and the
        common mistakes; the pictures of places and clocks are drawn."""
        body = self.client.get('/spanish/grammar/1?lang=uk').get_data(as_text=True)
        for text in ('<figure class="content-section lesson-picture"', 'class="pic-icon"', 'class="pic-compare"',
                     'Узгодження крок за кроком', 'Типові помилки', '<s lang="es">la mapa</s>'):
            self.assertIn(text, body)
        self.assertIn('class="pic-dial"', self.client.get('/spanish/grammar/31?lang=uk').get_data(as_text=True))
        self.assertIn('class="pic-spot"', self.client.get('/spanish/grammar/42?lang=uk').get_data(as_text=True))
        from flaskblog.langsites import content
        with self.app.test_request_context():
            from flask import render_template
            for where in content.PLACES:
                html = render_template('partials/lesson_picture.html', icons={}, explained_in='uk',
                                       lang_site=sites.BY_SLUG['spanish'],
                                       item={'picture': {'type': 'place', 'items': [{'where': where, 'text': 'a'}]}})
                self.assertIn('class="pic-ball"', html, where)

    def test_parts_of_another_language_are_not_shown(self):
        """A translation without its own picture, parts or mistakes does not
        show those written in another language."""
        from flaskblog.langsites import content
        lesson = {'title': 'Рід', 'paragraphs': ['а'], 'more': [{'title': 'Ще'}], 'picture': {'type': 'cards'},
                  'mistakes': [['a', 'b', 'в']], 'es': {'title': 'Género', 'paragraphs': ['a']}}
        shown = content._shown(lesson, 'es', 'uk', False)
        self.assertEqual('Género', shown['title'])
        self.assertFalse({'more', 'picture', 'mistakes'} & set(shown))
        self.assertIn('more', content._shown(lesson, 'uk', 'uk', False))

    def test_spanish_stress_and_accents(self):
        """The written accent is taught in the phonetics, with exercises, and
        the answers of an accent exercise differ from the question only by it."""
        import unicodedata
        lessons = content_of('es')['phonetics']
        self.assertEqual(sorted(item['level'] for item in lessons), [item['level'] for item in lessons])
        for item in lessons:
            self.check_exercises(item)
            self.assertGreaterEqual(len(item['exercises']), 3, item['title'])
        tasks = [task for item in lessons for block in item.get('exercises', ())
                 if block['instruction'].startswith('Поставте графічний') for task in block['items']]
        self.assertGreaterEqual(len(tasks), 10)
        for task in tasks:
            plain = ''.join(c for c in unicodedata.normalize('NFD', task['a']) if not unicodedata.combining(c))
            self.assertEqual(plain, task['q'].split(' (')[0], task)
        body = self.client.get('/spanish/phonetics/3?lang=uk').get_data(as_text=True)
        self.assertIn('id="toggle-answers"', body)
        self.assertIn('teléfono', body)

    def test_exercises_of_a_lesson(self):
        """A lesson's exercises look like the Catalan grammar's: the answers
        are hidden until asked for, with or without JavaScript."""
        body = self.client.get('/spanish/grammar/1?lang=uk').get_data(as_text=True)
        self.assertIn('Поставте el або la.', body)
        self.assertIn('<span class="exercise-question" lang="es">___ problema</span>', body)
        self.assertIn('exercise-answer d-none', body)
        self.assertIn('id="toggle-answers"', body)
        self.assertIn('href="/spanish/grammar/1?answers=1"', body)
        shown = self.client.get('/spanish/grammar/1?lang=uk&answers=1').get_data(as_text=True)
        self.assertNotIn('exercise-answer d-none', shown)
        # A lesson without exercises has neither the heading nor the button.
        self.assertNotIn('toggle-answers', self.client.get('/german/grammar/1').get_data(as_text=True))

    def test_german_grammar_a2_is_a_whole_course(self):
        """Every A2 lesson is split into blocks A, B, C... and has a picture,
        the usual mistakes and plenty of exercises, the same in each language."""
        lessons = content_of('de')['grammar']
        levels = [item['level'] for item in lessons]
        self.assertEqual(sorted(levels), levels)
        a2 = [item for item in lessons if item['level'] == 'A2']
        self.assertGreaterEqual(len(a2), 81)
        for lang in ('ca', 'es'):
            self.assertEqual(len(lessons), len({item[lang]['title'] for item in lessons}), lang)
        self.assertEqual(len(a2), len({item['title'] for item in a2}))
        for item in a2:
            for block in (item, item['ca'], item['es']):
                title = block['title']
                self.assertTrue(block['summary'] and block['paragraphs'] and block['mistakes'], title)
                self.assertGreaterEqual(len(block['examples']), 4, title)
                letters = [part['title'][:3] for part in block['more']]
                self.assertEqual(['A. ', 'B. ', 'C. ', 'D. ', 'E. ', 'F. '][:len(letters)], letters, title)
                self.assertGreaterEqual(len(letters), 3, title)
                self.assertTrue('picture' in block or any('picture' in part for part in block['more']), title)
                self.check_exercises(block)
                self.assertGreaterEqual(len(block['exercises']), 5, title)
                self.assertGreaterEqual(sum(len(part['items']) for part in block['exercises']), 23, title)
                self.assertEqual([[task['a'] for task in part['items']] for part in item['ca']['exercises']],
                                 [[task['a'] for task in part['items']] for part in block['exercises']], title)

    def test_german_grammar_b1_is_a_whole_course(self):
        """The B1 lessons are longer than the A2 ones: at least four blocks, a
        text or a dialogue, six exercises and 30 questions, in three languages."""
        b1 = [item for item in content_of('de')['grammar'] if item['level'] == 'B1']
        self.assertGreaterEqual(len(b1), 91)
        self.assertEqual(len(b1), len({item['title'] for item in b1}))
        for item in b1:
            answers = [[task['a'] for task in part['items']] for part in item['exercises']]
            for block in (item, item['ca'], item['es']):
                title = block['title']
                self.assertTrue(block['summary'] and block['paragraphs'] and block['picture'], title)
                self.assertGreaterEqual(len(block['examples']), 5, title)
                self.assertGreaterEqual(len(block['mistakes']), 3, title)
                letters = [part['title'][:3] for part in block['more']]
                self.assertEqual(['A. ', 'B. ', 'C. ', 'D. ', 'E. ', 'F. '][:len(letters)], letters, title)
                self.assertGreaterEqual(len(letters), 4, title)
                self.assertTrue('text' in block['more'][-1] or 'listen' in block['more'][-1], title)
                self.check_exercises(block)
                self.assertGreaterEqual(len(block['exercises']), 6, title)
                self.assertGreaterEqual(sum(len(part['items']) for part in block['exercises']), 30, title)
                self.assertEqual(answers, [[task['a'] for task in part['items']] for part in block['exercises']], title)

    def test_a_german_b1_lesson_is_shown_in_three_languages(self):
        from flaskblog.tests.test_i18n import cyrillic_snippets
        titles = [item['es']['title'] for item in content_of('de')['grammar']]
        number = titles.index('Der Film, den ich sehe: el relativo en acusativo') + 1
        for lang, texts in (('ca', ('A. Den o der?', 'Bloc B. Posa la segona frase al mig.')),
                            ('es', ('A. ¿Den o der?', 'Bloque B. Pon la segunda frase en medio.')),
                            ('uk', ('A. Den чи der?', 'Блок B. Поставте друге речення всередину.'))):
            body = html.unescape(self.client.get('/german/grammar/{}?lang={}'.format(number, lang)).get_data(as_text=True))
            for text in texts + ('Der Brief, den ich lesen wollte, ist weg.', 'Auf dem Flohmarkt', 'id="toggle-answers"'):
                self.assertIn(text, body, lang)
            if lang != 'uk':
                self.assertEqual([], cyrillic_snippets(body), lang)

    def test_the_blocks_of_a_german_lesson_are_shown(self):
        titles = [item['ca']['title'] for item in content_of('de')['grammar']]
        number = titles.index('Weil: perquè (el verb va al final)') + 1
        body = html.unescape(self.client.get('/german/grammar/{}?lang=ca'.format(number)).get_data(as_text=True))
        for text in ('A. Un sol verb al final', 'D. Diàleg: per què?', 'Bloc B. Posa els dos verbs al final.',
                     'Weil sie zum Arzt gehen muss.', 'id="toggle-answers"'):
            self.assertIn(text, body)
        body = html.unescape(self.client.get('/german/grammar/{}?lang=es'.format(number)).get_data(as_text=True))
        self.assertIn('Bloque B. Pon los dos verbos al final.', body)

    def test_german_a2_and_b1_grammar_in_ukrainian(self):
        """The Ukrainian of a lesson is its own: nothing explained is left in
        Catalan or Spanish."""
        def left(uk, ca, es):
            if isinstance(uk, dict):
                return [text for key in uk if key not in ('ca', 'es', 'level', 'section')
                        for text in left(uk[key], ca[key], es[key])]
            if isinstance(uk, list):
                self.assertEqual(len(uk), len(es))
                return [text for parts in zip(uk, ca, es) for text in left(*parts)]
            return [uk] if ca != es and uk in (ca, es) else []

        lessons = content_of('de')['grammar']
        for item in lessons:
            if item['level'] in ('A2', 'B1'):
                self.assertEqual([], left(item, item['ca'], item['es']), item['title'])
                for text in [item['summary']] + [part[1] for part in item['examples']]:
                    self.assertRegex(text, '[а-яіїєґ]', item['title'])
                for part in item['exercises']:
                    if part['instruction'].endswith('Перекладіть німецькою.'):
                        for task in part['items']:
                            self.assertRegex(task['q'], '[а-яіїєґ]', item['title'])
        number = [item.get('title') for item in lessons].index('Weil: тому що (дієслово в кінці)') + 1
        body = html.unescape(self.client.get('/german/grammar/{}?lang=uk'.format(number)).get_data(as_text=True))
        for text in ('A. Одне дієслово в кінці', 'D. Діалог: чому?', 'Блок B. Поставте обидва дієслова в кінець.',
                     'Weil sie zum Arzt gehen muss.', 'Він телефонує, тому що має запитання.'):
            self.assertIn(text, body)
        self.assertNotIn('Цього уроку ще немає вашою мовою', body)

    def test_german_a2_exam_course(self):
        """The sections' course is "Course and exams"; German prepares for A2."""
        body = self.client.get('/german/course').get_data(as_text=True)
        self.assertIn('Курс та іспити', body)
        self.assertNotIn('Курс C1/C2', body)
        self.assertIn('Fit in Deutsch 2', body)
        lesson = self.client.get('/german/course/13').get_data(as_text=True)
        self.assertIn('Ich komme zwanzig Minuten später.', lesson)
        self.assertIn('data-lang="de"', lesson)
        self.assertIn('Course and exams', self.client.get('/german/course?lang=en').get_data(as_text=True))
        self.assertIn('Curso y exámenes', self.client.get('/german/course?lang=es').get_data(as_text=True))
        self.assertIn('Cours et examens', self.client.get('/german/course?lang=fr').get_data(as_text=True))

    def test_catalan_explanations(self):
        """With the site in Catalan, the German and French lessons are
        explained in Catalan, in the same order as in Ukrainian."""
        from flaskblog.tests.test_i18n import cyrillic_snippets
        cases = (('/german/grammar/1', 'Gènere i articles'), ('/german/phonetics/1', 'Umlauts'),
                 ('/german/course/13', 'Arribaré vint minuts més tard.'), ('/german/conjugator', 'ser, estar'),
                 ('/french/grammar/101', 'El passé composé amb avoir'), ('/french/phonetics/1', 'vocals nasals'),
                 ('/french/course', 'Exàmens dels nivells C1 i C2'), ('/german/grammar', 'El plural'))
        for url, text in cases:
            body = self.client.get(url + '?lang=ca').get_data(as_text=True)
            self.assertIn(text, body, url)
            self.assertEqual([], cyrillic_snippets(body), url)
        # Words of the language being learnt keep their lang in the Catalan tables.
        self.assertIn('<td lang="de">den</td>', self.client.get('/german/grammar/2?lang=ca').get_data(as_text=True))
        self.assertIn('<td lang="de">bin</td>', self.client.get('/german/conjugator?lang=ca').get_data(as_text=True))
        # German stays German: the lesson numbers and the examples are those of the Ukrainian version.
        uk = self.client.get('/german/course/13?lang=uk').get_data(as_text=True)
        self.assertIn('Письмо 1', uk)
        self.assertIn('Ich komme zwanzig Minuten später.', uk)
        # Ukrainian keeps the section's own explanations.
        self.assertIn('Рід і артиклі', self.client.get('/german/grammar/1?lang=uk').get_data(as_text=True))

    def test_spanish_explanations(self):
        """With the site in Spanish, the German and French lessons are
        explained in Spanish, with no note."""
        from flaskblog.tests.test_i18n import cyrillic_snippets
        cases = (('/german/grammar/1', 'Género y artículos'), ('/german/phonetics/1', 'Umlauts y ß'),
                 ('/german/conjugator', 'ser, estar'), ('/french/phonetics/1', 'Las vocales nasales'),
                 ('/german/grammar/8', 'Los posesivos'), ('/french/course/1', 'Tú o usted'))
        for url, text in cases:
            body = self.client.get(url + '?lang=es').get_data(as_text=True)
            self.assertIn(text, body, url)
            self.assertNotIn('todavía no está disponible', body, url)
            self.assertEqual([], cyrillic_snippets(body), url)
        self.assertIn('<td lang="de">meine</td>', self.client.get('/german/grammar/8?lang=es').get_data(as_text=True))

    def test_lessons_written_in_catalan_and_spanish_first(self):
        """A lesson with only Catalan and Spanish explanations is shown in the
        visitor's language if it can be, else in Spanish with a note; English
        and French visitors read Spanish rather than Ukrainian."""
        from flaskblog.tests.test_i18n import cyrillic_snippets
        uk = self.client.get('/german/grammar/8?lang=uk')
        self.assertEqual(200, uk.status_code)
        body = uk.get_data(as_text=True)
        self.assertIn('Los posesivos', body)
        self.assertIn('Цього уроку ще немає вашою мовою.', body)
        self.assertIn('<div class="content-section explanation" lang="es">', body)
        self.assertIn('Ihr Koffer', body)
        # The lessons before and after are named in their own languages.
        self.assertRegex(body, r'lang="uk" href="/german/grammar/7"')
        self.assertRegex(body, r'lang="es" href="/german/grammar/9"')
        ca = self.client.get('/german/grammar/8?lang=ca').get_data(as_text=True)
        self.assertIn('Els possessius', ca)
        self.assertNotIn('encara no està disponible', ca)
        listing = self.client.get('/german/grammar?lang=uk').get_data(as_text=True)
        self.assertIn('Рід і артиклі', listing)
        self.assertIn('Los posesivos', listing)
        self.assertIn('href="/german/grammar/20"', listing)
        for lang, note in (('en', 'This lesson is not available in your language yet.'),
                           ('fr', 'pas encore disponible dans votre langue.'), ('ca', None)):
            for code, slug in (('de', 'german'), ('fr', 'french')):
                for part in ('grammar', 'phonetics', 'course'):
                    count = len(content_of(code)[part])
                    for number in range(1, count + 1):
                        url = '/{}/{}/{}?lang={}'.format(slug, part, number, lang)
                        body = self.client.get(url).get_data(as_text=True)
                        if note and lang != code:  # French lessons read in French need no note
                            self.assertIn(note, body, url)
                        self.assertEqual([], cyrillic_snippets(body), url)
                body = self.client.get('/{}/conjugator?lang={}'.format(slug, lang)).get_data(as_text=True)
                self.assertEqual([], cyrillic_snippets(body), (slug, lang))

    def test_catalan_and_spanish_blocks_keep_the_language_being_learnt(self):
        """Every German and French lesson has Catalan and Spanish explanations,
        with the same examples and the same words of the language in its tables."""
        for code in ('de', 'fr'):
            for part in ('grammar', 'phonetics', 'conjugator', 'course'):
                for item in content_of(code)[part]:
                    blocks = [block for block in (item, item.get('ca'), item.get('es')) if block and block.get('title')]
                    self.assertTrue(item.get('ca') and item.get('es'), item)
                    name = blocks[0]['title']
                    self.assertEqual(1, len({tuple(pair[0] for pair in block.get('examples', ())) for block in blocks}), name)
                    tables = [block['table'] for block in blocks if 'table' in block]
                    self.assertEqual(len(tables), len(blocks) if tables else 0, name)
                    if tables:
                        columns = item.get('table', tables[-1]).get('lang_columns') or ()
                        words = {tuple(tuple(row[n] for n in columns) for row in table['rows']) for table in tables}
                        self.assertEqual(1, len(words), name)

    def test_french_grammar_from_a1_to_b2(self):
        """The French grammar goes from A1 to B2, one topic to a lesson, every
        lesson in Ukrainian, Catalan and Spanish with the same exercises."""
        from flaskblog.tests.test_i18n import cyrillic_snippets
        lessons = content_of('fr')['grammar']
        levels = [item['level'] for item in lessons]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual({'A1', 'A2', 'B1', 'B2'}, set(levels))
        for lang in ('ca', 'es'):
            self.assertEqual(len(lessons), len({item[lang]['title'] for item in lessons}), lang)
        self.assertEqual(len(lessons), len({item['title'] for item in lessons}))
        for item in lessons:
            versions = [item['ca'], item['es'], item]
            name = item['ca']['title']
            for version in versions:
                self.assertTrue(version['summary'] and version['paragraphs'], name)
                self.assertGreaterEqual(len(version['examples']), 4, name)
                self.check_exercises(version)
                table = version.get('table')
                if table:
                    self.assertEqual({len(table['head'])}, {len(row) for row in table['rows']}, name)
            # Only the instructions of the exercises are translated.
            tasks = [[block['items'] for block in version['exercises']] for version in versions]
            self.assertTrue(all(other == tasks[0] for other in tasks), name)
        for number in range(1, len(lessons) + 1):
            self.assertEqual(200, self.client.get('/french/grammar/{}?lang=es'.format(number)).status_code, number)
        for lang, title in (('ca', 'La preposició par'), ('es', 'La preposición par')):
            listing = self.client.get('/french/grammar?lang=' + lang).get_data(as_text=True)
            self.assertIn(title, listing)
            self.assertEqual([], cyrillic_snippets(listing), lang)
        lesson = self.client.get('/french/grammar/3?lang=uk').get_data(as_text=True)
        self.assertIn('Дієслово être у теперішньому часі', lesson)
        self.assertIn('id="toggle-answers"', lesson)

    def test_every_french_lesson_is_explained_in_ukrainian(self):
        """No French lesson falls back to Catalan or Spanish for a Ukrainian
        visitor, and none of the Catalan explanation is left in its text."""
        for part in ('grammar', 'phonetics', 'course', 'conjugator'):
            for item in content_of('fr')[part]:
                name = item['ca']['title']
                self.assertTrue(item.get('title'), name)
                self.assertEqual(set(item['ca']), set(item) - {'level', 'section', 'sound', 'ca', 'es'}, name)
                self.assertEqual(len(item['ca'].get('paragraphs', ())), len(item.get('paragraphs', ())), name)
                texts = [item.get('summary', '') + ' '.join(item['paragraphs'])] if item.get('paragraphs') else []
                texts += [pair[1] for pair in item.get('examples', ())]
                texts += [block['instruction'] for block in item.get('exercises', ()) if len(block['instruction']) > 40]
                for text in texts:
                    self.assertRegex(text, '[а-яіїєґ]', name)
        for path in ('grammar/404', 'course/47', 'phonetics/12'):
            body = self.client.get('/french/{}?lang=uk'.format(path)).get_data(as_text=True)
            self.assertNotIn('Цього уроку ще немає вашою мовою.', body, path)

    def test_german_a2_exam(self):
        """Each part of reading and listening has a lesson of its own and the
        five mock exams have every part, the same German in Catalan and Spanish."""
        course = content_of('de')['course']
        numbers = {item['ca']['title']: number for number, item in enumerate(course, 1)}
        parts = [title for title in numbers if title.startswith(('Lesen, part', 'Hören, part'))]
        mock_exams = ['Examen de prova {} (A2): {}'.format(n, part) for n in range(1, 6)
                      for part in ('Lesen', 'Hören', 'Schreiben', 'Sprechen')]
        self.assertEqual(8, len(parts))
        self.assertEqual(mock_exams, [title for title in numbers if title.startswith('Examen de prova')])
        german = lambda block: [(part.get('text'), part.get('listen')) for part in block.get('more', ())]
        for item in course:
            name = item['ca']['title']
            versions = [item['ca'], item['es']] + ([item] if item.get('title') else [])
            for version in versions[1:]:
                self.assertEqual(german(versions[0]), german(version), name)
                self.assertEqual([block['items'] for block in versions[0].get('exercises', ())],
                                 [block['items'] for block in version.get('exercises', ())], name)
            if item['ca'].get('exercises'):
                self.check_exercises(item['ca'])
        for title in mock_exams:  # Lesen and Hören: 20 questions, the examples apart
            if not title.endswith(('Lesen', 'Hören')):
                continue
            questions = [task['q'] for block in course[numbers[title] - 1]['ca']['exercises'] for task in block['items']]
            self.assertEqual(list(range(1, 21)), [int(q.split('.')[0]) for q in questions if not q.startswith('Beispiel')], title)
            adverts = [task['a'][0] for task in course[numbers[title] - 1]['ca']['exercises'][3]['items']]
            if title.endswith('Lesen'):  # nobody fits one person, and no advert fits two
                self.assertEqual((6, 1), (len(set(adverts)), adverts.count('X')), title)
        for number in numbers.values():
            self.assertEqual(200, self.client.get(f'/german/course/{number}?lang=ca').status_code, number)

    def test_text_and_recordings_of_a_lesson(self):
        """A text is in the language learnt; the words of a recording are under
        a fold, and a dialogue goes to the speaker line by line."""
        numbers = {item['ca']['title']: number for number, item in enumerate(content_of('de')['course'], 1)}
        page = self.client.get('/german/course/{}?lang=es'.format(
            numbers['Lesen, part 1: un article de revista'])).get_data(as_text=True)
        self.assertIn('<div class="lesson-text" lang="de"><p>Eine Nacht im Naturkundemuseum</p>', page)
        self.assertNotIn('lesson-listen', page)
        self.assertEqual(1, page.count('exercise-items exercise-numbered'))  # not "2. 1. Die Museumsnacht"
        page = self.client.get('/german/course/{}?lang=es'.format(
            numbers['Hören, part 3: cinc diàlegs amb dibuixos'])).get_data(as_text=True)
        self.assertEqual(5, page.count('data-dialogue="yes"'))
        self.assertIn('Guten Tag, was möchtest du?\nEin Kilo Äpfel, bitte.\n', page)
        self.assertIn('<summary>Mostrar el texto</summary>', page)
        self.assertEqual(5, page.count('class="pic-cards"'))
        page = self.client.get('/german/course/{}?lang=ca'.format(
            numbers['Hören, part 1: cinc missatges breus'])).get_data(as_text=True)
        self.assertEqual(5, page.count('class="lesson-listen"'))
        self.assertNotIn('data-dialogue', page)

    def test_french_course_with_reviews_tests_and_situations(self):
        """Each level of the French course has reviews, a final test of 20
        questions and situations; the main verbs have a table each."""
        content = content_of('fr')
        course, phonetics = content['course'], content['phonetics']
        for level in ('A1', 'A2', 'B1', 'B2'):
            titles = [item['ca']['title'] for item in course if item.get('level') == level]
            for kind in ('Repàs ' + level, 'Situació: '):
                self.assertTrue(any(title.startswith(kind) for title in titles), (level, kind))
            final = next(item for item in course if item['ca']['title'] == 'Prova final ' + level)
            for version in (final, final['ca'], final['es']):
                self.assertEqual(20, sum(len(block['items']) for block in version['exercises']), level)
        with_exercises = [item for item in course + phonetics if item['ca'].get('exercises')]
        self.assertGreater(len(with_exercises), 40)
        for item in with_exercises:
            self.check_exercises(item['ca'])
            for version in (item, item['es']):
                self.assertEqual([block['items'] for block in item['ca']['exercises']],
                                 [block['items'] for block in version['exercises']], item['ca']['title'])
        verbs = [item['ca']['title'].split(' – ')[0] for item in content['conjugator']]
        self.assertEqual(len(verbs), len(set(verbs)))
        for item in content['conjugator']:
            table = item['ca']['table']
            self.assertEqual({len(table['head'])}, {len(row) for row in table['rows']}, item['ca']['title'])
        page = self.client.get('/french/conjugator?lang=es').get_data(as_text=True)
        self.assertIn("que j&#39;écrive", page)

    def test_english_grammar_from_a1_to_c2(self):
        """Every English grammar lesson, A1 to C2, is explained in Ukrainian;
        the translated ones in Catalan and Spanish too, with the same examples
        and exercises. The newer lessons wait for their translations."""
        from flaskblog.langsites import content
        from markupsafe import escape
        from flaskblog.tests.test_i18n import cyrillic_snippets
        raw = content_of('en')['grammar']
        levels = [item['level'] for item in raw]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual({'A1', 'A2', 'B1', 'B2', 'C1', 'C2'}, set(levels))
        waiting = [item for item in raw if not ('ca' in item and 'es' in item)]
        self.assertGreaterEqual(len(raw) - len(waiting), 148)
        for item in waiting:  # both translations or none
            self.assertFalse('ca' in item or 'es' in item, item['title'])
        for lang in (None, 'ca', 'es'):  # one topic, one lesson
            titles = [(item[lang] if lang else item)['title'] for item in raw if not lang or item not in waiting]
            self.assertEqual(len(titles), len(set(titles)))

        def without_waiting(page):
            """*page* less the names of the lessons not translated yet, shown
            in Ukrainian in the list and in the links to the lesson before
            and after."""
            for item in waiting:
                for text in (item['title'], item['summary']):
                    page = page.replace(str(escape(text)), '')
            return page

        shown = {lang: content.load('en', lang)['grammar'] for lang in ('uk', 'ca', 'es')}
        for n in range(len(raw)):
            name = raw[n]['title']
            if raw[n] in waiting:
                self.assertGreaterEqual(len(raw[n]['examples']), 4, name)
                self.check_exercises(raw[n])
                for table in [raw[n].get('table')] + [part.get('table') for part in raw[n]['more']]:
                    if table:
                        self.assertEqual({len(table['head'])}, {len(row) for row in table['rows']}, name)
                url = '/english/grammar/{}?lang='.format(n + 1)
                self.assertEqual(200, self.client.get(url + 'uk').status_code, name)
                self.assertIn('encara no està disponible', self.client.get(url + 'ca').get_data(as_text=True), name)
                continue
            versions = [shown[lang][n] for lang in ('uk', 'ca', 'es')]
            self.assertEqual(['uk', 'ca', 'es'], [item['explained_in'] for item in versions], name)
            self.assertEqual(1, len({tuple(pair[0] for pair in item['examples']) for item in versions}), name)
            for item in versions:
                self.check_exercises(item)
            tasks = [[block['items'] for block in item['exercises']] for item in versions]
            self.assertTrue(tasks[0] == tasks[1] == tasks[2], name)
            for blocks in zip(*(item['exercises'] for item in versions)):  # only the instructions are translated
                self.assertEqual(3, len({block['instruction'] for block in blocks}), name)
            if 'table' in raw[n]:
                columns = raw[n]['table']['lang_columns']
                words = {tuple(tuple(row[c] for c in columns) for row in item['table']['rows']) for item in versions}
                self.assertEqual(1, len(words), name)
                self.assertEqual({len(raw[n]['table']['head'])},
                                 {len(row) for item in versions for row in [item['table']['head']] + item['table']['rows']},
                                 name)
            for lang, note in (('ca', None), ('es', None), ('en', None),
                               ('fr', 'pas encore disponible dans votre langue')):
                url = '/english/grammar/{}?lang={}'.format(n + 1, lang)
                response = self.client.get(url)
                self.assertEqual(200, response.status_code, url)
                body = response.get_data(as_text=True)
                self.assertEqual([], cyrillic_snippets(without_waiting(body)), url)
                if note:  # French visitors read Spanish; English is the section's own language
                    self.assertIn(note, body, url)
        for lang, title in (('ca', 'Els possessius i &#39;s'), ('es', 'Los posesivos y &#39;s')):
            listing = self.client.get('/english/grammar?lang=' + lang).get_data(as_text=True)
            self.assertIn(title, listing)
            self.assertEqual([], cyrillic_snippets(without_waiting(listing)), lang)
        listing = self.client.get('/english/grammar?lang=uk').get_data(as_text=True)
        self.assertIn('Present Perfect чи Past Simple', listing)
        lesson = self.client.get('/english/grammar/{}?lang=uk'.format(levels.index('B1') + 1)).get_data(as_text=True)
        self.assertIn('<td lang="en">have finished</td>', lesson)
        self.assertIn('data-lang="en-US"', lesson)

    def test_english_c2_lessons_in_blocks(self):
        """A C2 lesson is a whole unit of a textbook: one topic in blocks A, B,
        C, D, a text to read and at least five exercises."""
        for part in ('grammar', 'vocabulary'):
            lessons = [(number, item) for number, item in enumerate(content_of('en')[part], 1) if item['level'] == 'C2']
            self.assertGreaterEqual(len(lessons), 39, part)
            for number, item in lessons:
                name = item['title']
                self.assertEqual(['A', 'B', 'C', 'D'], [block['title'].split('. ')[0] for block in item['more']], name)
                self.assertTrue(any(block.get('text') for block in item['more']), name)
                self.check_exercises(item)
                self.assertGreaterEqual(len(item['exercises']), 5, name)
                questions = [(block['instruction'], task['q']) for block in item['exercises'] for task in block['items']]
                self.assertGreaterEqual(len(questions), 28, name)
                self.assertEqual(len(questions), len(set(questions)), name)
            number, item = lessons[0]
            page = self.client.get(f'/english/{part}/{number}?lang=uk').get_data(as_text=True)
            for block in item['more']:
                self.assertIn('<h2>{}</h2>'.format(html.escape(block['title'], quote=False)), page)
            self.assertIn('class="lesson-text"', page)
            self.assertIn('id="C2"', self.client.get(f'/english/{part}').get_data(as_text=True))

    def test_vocabulary_by_topic(self):
        """Only a section with vocabulary lessons has that part; the English
        words have listen buttons; the lessons are in Ukrainian for now."""
        raw = content_of('en')['vocabulary']
        levels = [item['level'] for item in raw]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual(len(raw), len({item['title'] for item in raw}))
        for item in raw:
            self.assertTrue(item['summary'] and item['paragraphs'], item['title'])
            rows = item['table']['rows']
            self.assertGreaterEqual(len(rows), 8, item['title'])
            self.assertEqual({len(item['table']['head'])}, {len(row) for row in rows}, item['title'])
            self.assertEqual(len(rows), len({row[0] for row in rows}), item['title'])
            self.assertGreaterEqual(len(item['examples']), 4, item['title'])
            self.check_exercises(item)
        for number in range(1, len(raw) + 1):
            self.assertEqual(200, self.client.get('/english/vocabulary/{}'.format(number)).status_code, number)
        self.assertEqual(404, self.client.get('/english/vocabulary/{}'.format(len(raw) + 1)).status_code)
        home = self.client.get('/english/?lang=uk').get_data(as_text=True)
        self.assertIn('href="/english/vocabulary"', home)
        self.assertIn('Лексика', home)
        listing = self.client.get('/english/vocabulary').get_data(as_text=True)
        self.assertIn('Вітання і знайомство', listing)
        for level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'):  # one level of the long list
            self.assertIn('href="/english/vocabulary?level={}"'.format(level), listing)
            self.assertEqual(1, listing.count(' id="{}"'.format(level)), level)
        lesson = self.client.get('/english/vocabulary/1').get_data(as_text=True)
        self.assertIn('data-say="good morning" data-lang="en-US"', lesson)
        self.assertNotIn('ще немає вашою мовою', lesson)
        catalan = self.client.get('/english/vocabulary/1?lang=ca').get_data(as_text=True)
        self.assertIn('encara no està disponible', catalan)
        self.assertNotIn('href="/german/vocabulary"', self.client.get('/german/?lang=uk').get_data(as_text=True))
        self.assertEqual(404, self.client.get('/german/vocabulary').status_code)
        self.assertEqual(404, self.client.get('/german/vocabulary/1').status_code)

    def test_spanish_lessons_in_english(self):
        """A Spanish lesson translated into English says the same: as many
        paragraphs, rows, examples and tasks, and the same Spanish in them;
        the page has no Ukrainian and no note about the language."""
        from flaskblog.tests.test_i18n import CYRILLIC, cyrillic_snippets

        def compare(ours, theirs, name):
            if isinstance(ours, dict):
                keys = set(ours) - {'level', 'section', 'sound', 'en', 'lang_columns'}
                self.assertEqual(keys, set(theirs) - {'lang_columns'}, name)
                for key in keys:
                    compare(ours[key], theirs[key], name)
            elif isinstance(ours, list):
                self.assertEqual(len(ours), len(theirs), name)
                for one, other in zip(ours, theirs):
                    compare(one, other, name)
            elif isinstance(ours, str) and CYRILLIC.search(ours):
                self.assertIsNone(CYRILLIC.search(theirs), (name, theirs))
                self.assertEqual(ours.count('___'), theirs.count('___'), (name, theirs))
            else:
                self.assertEqual(ours, theirs, name)

        for part in ('grammar', 'vocabulary', 'phonetics', 'course'):
            for number, item in enumerate(content_of('es')[part], 1):
                self.assertIn('en', item, item['title'])
                compare(item, item['en'], item['title'])
                url = '/spanish/{}/{}?lang=en'.format(part, number)
                body = self.client.get(url).get_data(as_text=True)
                self.assertNotIn('not available in your language yet', body, url)
                self.assertIn(item['en']['title'], html.unescape(body), url)
                self.assertEqual([], cyrillic_snippets(body), url)

    def test_spanish_vocabulary_by_topic(self):
        """The Spanish words by topic, in order of level, with exercises."""
        raw = content_of('es')['vocabulary']
        levels = [item['level'] for item in raw]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual(len(raw), len({item['title'] for item in raw}))
        for number, item in enumerate(raw, 1):
            self.assertTrue(item['summary'] and item['paragraphs'], item['title'])
            rows = item['table']['rows']
            self.assertGreaterEqual(len(rows), 8, item['title'])
            self.assertEqual({len(item['table']['head'])}, {len(row) for row in rows}, item['title'])
            self.assertEqual(len(rows), len({row[0] for row in rows}), item['title'])
            self.assertGreaterEqual(len(item['examples']), 4, item['title'])
            self.check_exercises(item)
            self.assertEqual(200, self.client.get('/spanish/vocabulary/{}'.format(number)).status_code, number)
        self.assertEqual(404, self.client.get('/spanish/vocabulary/{}'.format(len(raw) + 1)).status_code)
        self.assertIn('href="/spanish/vocabulary"', self.client.get('/spanish/?lang=uk').get_data(as_text=True))
        self.assertIn('data-say="el marido" data-lang="es', self.client.get('/spanish/vocabulary/1').get_data(as_text=True))

    def test_english_pronunciation_lessons(self):
        """One sound or rule to a lesson, in order of level; the newer lessons
        have exercises."""
        raw = content_of('en')['phonetics']
        levels = [item['level'] for item in raw]
        self.assertEqual(sorted(levels), levels)
        self.assertEqual(len(raw), len({item['title'] for item in raw}))
        practised = [item for item in raw if item.get('exercises')]
        self.assertGreaterEqual(len(practised), 41)
        for item in practised:
            self.check_exercises(item)
        for number in range(1, len(raw) + 1):
            self.assertEqual(200, self.client.get('/english/phonetics/{}?lang=uk'.format(number)).status_code, number)

    def test_text_page(self):
        body = self.client.get('/spanish/text').get_data(as_text=True)
        self.assertIn('id="reader-source"', body)
        self.assertIn('"wordUrl": "/spanish/word"', body)
        self.assertIn('"synonyms": false', body)
        self.assertIn('Los sábados', body)  # the example text

    def test_section_menu_logo_and_search(self):
        body = self.client.get('/french/grammar').get_data(as_text=True)
        self.assertIn('LangWave', body)
        self.assertIn('action="/french/dictionary"', body)
        self.assertIn('href="/french/phonetics"', body)
        self.assertNotIn('href="/grammar"', body)  # the Catalan menu is not shown
        self.assertIn('href="/catalan/"', body)  # back to the Catalan site
        self.assertNotIn('/api/words', body)  # no Catalan suggestions in the search box
        catalan = self.client.get('/grammar').get_data(as_text=True)
        self.assertIn('lc-logo-lang" lang="ca">Català<', catalan)
        self.assertNotIn('href="/french/phonetics"', catalan)

    def test_learning_and_known_language_pickers(self):
        body = self.client.get('/grammar').get_data(as_text=True)
        self.assertIn('Вивчаю', body)
        self.assertIn('Знаю', body)
        for url in ('/catalan/', '/ukrainian/', '/english/', '/spanish/', '/french/', '/german/'):
            self.assertIn('href="{}"'.format(url), body)
        # Sorted by the language's own name: Catalan is not put first.
        self.assertLess(body.index('>Català<'), body.index('>Deutsch<'))
        self.assertLess(body.index('>Deutsch<'), body.index('>English<'))
        self.assertLess(body.index('>Français<'), body.index('>Українська<'))
        french = self.client.get('/french/grammar').get_data(as_text=True)
        self.assertIn('<li class="lc-menu-heading"><span lang="fr">Français</span>', french)
        self.assertRegex(french, r'class="dropdown-item active" href="/french/"')

    def test_bootstrap_is_served_by_the_site(self):
        body = self.client.get('/').get_data(as_text=True)
        self.assertNotIn('cdn.jsdelivr.net', body)
        self.assertIn('/static/vendor/bootstrap-5.3.3/bootstrap.min.css', body)
        self.assertIn('/static/flex-gap.css', body)
        self.assertEqual(200, self.client.get('/static/vendor/bootstrap-5.3.3/bootstrap.bundle.min.js').status_code)

    def test_part_without_material(self):
        self.assertIn('Готується', self.client.get('/german/').get_data(as_text=True))  # translator
        self.assertIn('нічого не знайдено',
                      self.client.get('/german/dictionary?q=qqqzzz').get_data(as_text=True))

    def test_unknown_section(self):
        self.assertEqual(404, self.client.get('/klingon/').status_code)

    def test_catalan_pages_still_work(self):
        self.assertEqual(200, self.client.get('/grammar').status_code)
        self.assertEqual(200, self.client.get('/dictionary').status_code)


class FrenchA2Tests(AppTestCase):
    """French A2, as full as in a textbook."""

    check_exercises = SectionTests.check_exercises
    BLOCKS = ('A. ', 'B. ', 'C. ', 'D. ')

    def test_vocabulary(self):
        """30 topics in Ukrainian, Catalan and Spanish: a table of words, the
        blocks A to D with a dialogue and a text, and 30 questions or more."""
        from flaskblog.tests.test_i18n import cyrillic_snippets
        lessons = content_of('fr')['vocabulary']
        self.assertEqual(['A2'] * 30, [item['level'] for item in lessons])
        for number, item in enumerate(lessons, 1):
            versions = [item, item['ca'], item['es']]
            name = item['title']
            self.assertEqual(set(item['ca']), set(item) - {'level', 'section', 'ca', 'es'}, name)
            for version in versions:
                self.assertTrue(version['summary'] and version['paragraphs'], name)
                rows = version['table']['rows']
                self.assertGreaterEqual(len(rows), 8, name)
                self.assertEqual([row[0] for row in item['table']['rows']], [row[0] for row in rows], name)
                self.assertEqual(len(rows), len({row[0] for row in rows}), name)
                self.assertGreaterEqual(len(version['examples']), 4, name)
                self.assertGreaterEqual(len(version['mistakes']), 3, name)
                self.assertTrue(version['picture'], name)
                self.assertEqual(self.BLOCKS, tuple(part['title'][:3] for part in version['more']), name)
                self.assertTrue(any(part.get('text') for part in version['more']), name)
                self.assertTrue(any(part.get('listen') for part in version['more']), name)
                self.assertEqual([part.get('text') for part in item['more']],
                                 [part.get('text') for part in version['more']], name)
                self.check_exercises(version)
                self.assertEqual([block['items'] for block in item['exercises']],
                                 [block['items'] for block in version['exercises']], name)
            self.check_questions(item, 30)
            url = '/french/vocabulary/{}?lang='.format(number)
            self.assertIn(name, html.unescape(self.client.get(url + 'uk').get_data(as_text=True)))
            for lang in ('ca', 'es'):
                body = self.client.get(url + lang).get_data(as_text=True)
                self.assertIn(item[lang]['title'], html.unescape(body), url)
                self.assertEqual([], cyrillic_snippets(body), url + lang)
        for lang in ('ca', 'es'):
            self.assertEqual(30, len({item[lang]['title'] for item in lessons}), lang)
        self.assertEqual(30, len({item['title'] for item in lessons}))
        self.assertEqual(404, self.client.get('/french/vocabulary/31').status_code)
        self.assertIn('href="/french/vocabulary"', self.client.get('/french/?lang=uk').get_data(as_text=True))

    def test_grammar(self):
        """Every A2 grammar lesson ends its explanation with a text to read
        and has questions about it."""
        lessons = [item for item in content_of('fr')['grammar'] if item['level'] == 'A2']
        self.assertEqual(98, len(lessons))
        for item in lessons:
            name = item['title']
            texts = [version['more'][-1].get('text') for version in (item, item['ca'], item['es'])]
            self.assertTrue(texts[0], name)
            self.assertEqual([texts[0]] * 3, texts, name)
            self.assertEqual({'vrai', 'faux'}, {task['a'] for task in item['exercises'][-1]['items']}, name)
            self.check_questions(item, 27)
        body = html.unescape(self.client.get('/french/grammar/173?lang=uk').get_data(as_text=True))
        self.assertIn('Qui est-ce qui a cassé la fenêtre?', body)

    def check_questions(self, item, least):
        """Enough questions, and none of them asked twice."""
        tasks = [(task['q'], task['a']) for block in item['exercises'] for task in block['items']]
        self.assertGreaterEqual(len(tasks), least, item['title'])
        self.assertEqual(len(tasks), len(set(tasks)), item['title'])


class LessonVideoTests(AppTestCase):
    """The YouTube videos of the lessons (data/<code>/videos.json)."""

    def test_file(self):
        from flaskblog.langsites import content
        found = content.videos('en')
        self.assertEqual({'grammar', 'vocabulary', 'phonetics', 'course'}, set(found))
        for part, lessons in found.items():
            titles = [item['title'] for item in content_of('en')[part]]
            for title, clips in lessons.items():
                self.assertEqual(1, titles.count(title), title)
                self.assertTrue(1 <= len(clips) <= 3, title)
                self.assertEqual(len(clips), len({clip['id'] for clip in clips}), title)
                for clip in clips:
                    self.assertRegex(clip['id'], r'^[\w-]{11}$')
                    self.assertTrue(clip['title'] and clip['channel'], title)
                    self.assertNotRegex(clip['title'] + clip['channel'], '[а-яіїєґА-ЯІЇЄҐ]')

    def test_shown_in_the_lesson_without_loading_youtube(self):
        from flaskblog.langsites import content
        for lang, heading in (('uk', 'Відео до теми'), ('en', 'Videos on the topic'), ('de', 'Videos zum Thema')):
            for part, lessons in content.videos('en').items():
                title = next(iter(lessons))
                number = [item['title'] for item in content_of('en')[part]].index(title) + 1
                body = self.client.get('/english/{}/{}?lang={}'.format(part, number, lang)).get_data(as_text=True)
                self.assertIn(heading, body)
                for clip in lessons[title]:
                    self.assertIn('data-video="{}"'.format(clip['id']), body)
                    self.assertIn('https://www.youtube.com/watch?v=' + clip['id'], body)
                    self.assertIn(html.escape(clip['title'], quote=False).split('&')[0].split("'")[0].split('"')[0], body)
                self.assertIn('lesson-video.js', body)
                self.assertNotIn('<iframe', body)
                self.assertNotIn('ytimg.com', body)

    def test_a_lesson_without_videos_has_no_block(self):
        from flaskblog.langsites import content
        lessons = content.videos('en')['grammar']
        number = next(n for n, item in enumerate(content_of('en')['grammar'], 1) if item['title'] not in lessons)
        for address in ('/english/grammar/{}'.format(number), '/german/grammar/1'):
            response = self.client.get(address)
            self.assertEqual(200, response.status_code)
            body = response.get_data(as_text=True)
            self.assertNotIn('Відео до теми', body)
            self.assertNotIn('lesson-video.js', body)


class SectionDictionaryListTests(AppTestCase):
    """The dictionary of a section is browsed like the Catalan one: every
    word, the commonest first, with filters, a "+" and its own "My
    dictionary"."""

    def test_english_phrases_of_the_site(self):
        """Every phrase of data/en/phrases.tsv is in the dictionary with its
        Ukrainian, Catalan and Spanish, and is found and shown."""
        import csv
        file_path = os.path.join(dictionary.DATA_DIR, 'en', 'phrases.tsv')
        with open(file_path, encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle, delimiter='\t', quoting=csv.QUOTE_NONE))
        self.assertGreater(len(rows), 700)
        self.assertEqual(len(rows), len({dictionary.key(row['phrase']) for row in rows}))
        for row in rows:
            self.assertTrue(all(row.values()), row)
            self.assertIn(row['part of speech'], ('verb', 'phrase'))
            entries = dictionary.lookup('en', row['phrase'])
            self.assertTrue(any(entry.get('uk') and entry.get('ca') and entry.get('es') for entry in entries),
                            row['phrase'])
        for lang, word in (('uk', 'закінчити на сьогодні'), ('ca', 'plegar'), ('es', 'dejarlo por hoy')):
            body = self.client.get('/english/dictionary?q=call+it+a+day&lang=' + lang).get_data(as_text=True)
            self.assertIn(word, body)
        body = self.client.get('/english/dictionary?q=' + 'під тиском' + '&lang=uk').get_data(as_text=True)
        self.assertIn('under pressure', body)

    def test_catalog_files_are_up_to_date(self):
        """Run ``flask langsites catalog`` after changing a dictionary."""
        from flaskblog.langsites import catalog
        for code in ('uk', 'en', 'es', 'fr', 'de'):
            self.assertTrue(catalog.ready(code), code)

    def test_list_commonest_first(self):
        body = self.client.get('/english/dictionary').get_data(as_text=True)
        self.assertEqual(24, body.count('class="word-term"'))
        self.assertIn('>the</a>', body)
        self.assertIn('href="/english/dictionary?page=2"', body)
        spanish = self.client.get('/spanish/dictionary').get_data(as_text=True)
        self.assertNotIn("'tamo'", spanish)  # words not starting with a letter are not listed
        self.assertIn('>de</a>', spanish)

    def test_filters(self):
        body = self.client.get('/spanish/dictionary?level=A1&pos=verb').get_data(as_text=True)
        self.assertIn('>ser</a>', body)
        self.assertIn('>estar</a>', body)
        self.assertNotIn('>casa</a>', body)
        self.assertIn('value="verb" selected', body)
        self.assertIn('pos=verb', body.split('class="pagination')[1] if 'pos=verb&' in body else 'pos=verb')
        nouns = self.client.get('/german/dictionary?pos=noun&level=A1').get_data(as_text=True)
        self.assertIn('>Mann</a>', nouns)
        # Filters apply to search results too.
        found = self.client.get('/ukrainian/dictionary?q=dog&pos=verb').get_data(as_text=True)
        self.assertNotIn('>соба́ка</a>', found)
        self.assertIn('>соба́ка</a>', self.client.get('/ukrainian/dictionary?q=dog').get_data(as_text=True))

    def test_topics_and_varieties(self):
        food = self.client.get('/ukrainian/dictionary?topic=food').get_data(as_text=True)
        self.assertIn('>вода́</a>', food)
        self.assertIn('value="food" selected', food)
        british = self.client.get('/english/dictionary?dialect=uk').get_data(as_text=True)
        self.assertIn('>favourite</a>', british)
        self.assertNotIn('>favorite</a>', british)
        self.assertIn('value="latam"', self.client.get('/spanish/dictionary').get_data(as_text=True))
        # Varieties of another language are ignored.
        body = self.client.get('/german/dictionary?dialect=latam').get_data(as_text=True)
        self.assertEqual(24, body.count('class="word-term"'))

    def test_bad_filters_are_ignored(self):
        body = self.client.get('/french/dictionary?pos=nothing&level=Z9&page=-3').get_data(as_text=True)
        self.assertEqual(24, body.count('class="word-term"'))

    def test_save_and_my_dictionary(self):
        from flaskblog.models import UserWord
        user = self.create_user()
        self.login_as(user)
        self.assertIn('Додати до мого словника', self.client.get('/english/dictionary').get_data(as_text=True))
        self.client.post('/english/my-dictionary/save', data={'word': 'house', 'pos': 'noun'})
        self.client.post('/english/my-dictionary/save', data={'word': 'house', 'pos': 'noun'})
        saved = UserWord.query.filter_by(user_id=user.id, lang='en').all()
        self.assertEqual(['house'], [item.term for item in saved])
        self.assertEqual('noun', saved[0].part_of_speech)
        self.assertTrue(saved[0].translation)
        mine = self.client.get('/english/my-dictionary').get_data(as_text=True)
        self.assertIn('href="/english/dictionary/house"', mine)
        self.assertIn('href="/english/my-dictionary?status=known"', mine)
        # Kept apart from the Catalan "My dictionary", and from other sections.
        self.assertNotIn('house', self.client.get('/my-dictionary').get_data(as_text=True))
        self.assertNotIn('house', self.client.get('/spanish/my-dictionary').get_data(as_text=True))
        self.assertIn('у словнику', self.client.get('/english/dictionary/house').get_data(as_text=True))
        # The menu's "My dictionary" stays in the section.
        self.assertIn('href="/english/my-dictionary"', self.client.get('/english/').get_data(as_text=True))
        self.assertIn('href="/my-dictionary"', self.client.get('/grammar').get_data(as_text=True))
        # Marking it known and removing it go back to the section's page.
        response = self.client.post('/my-dictionary/{}/remove'.format(saved[0].id))
        self.assertTrue(response.headers['Location'].endswith('/english/my-dictionary'))

    def test_own_word_and_export(self):
        user = self.create_user()
        self.login_as(user)
        self.client.post('/spanish/my-dictionary/add', data={'term': 'gato', 'translation': 'кіт'})
        csv_text = self.client.get('/spanish/my-dictionary/export.csv').get_data(as_text=True)
        self.assertIn('gato,кіт', csv_text)
        self.assertNotIn('gato', self.client.get('/my-dictionary/export.csv').get_data(as_text=True))

    def test_my_dictionary_needs_login(self):
        self.assertEqual(302, self.client.get('/english/my-dictionary').status_code)
        self.assertEqual(302, self.client.post('/english/my-dictionary/save', data={'word': 'house'}).status_code)


class AccountInSectionTests(AppTestCase):
    """The account pages belong to no language: they wear the header of
    the section the visitor was last in."""

    def setUp(self):
        super().setUp()
        self.login_as(self.create_user())

    def header_language(self, url):
        page = self.client.get(url).get_data(as_text=True)
        if 'lc-logo-lang' not in page:
            return None
        return page.split('lc-logo-lang', 1)[1].split('>', 1)[1].split('<', 1)[0]

    def test_the_account_follows_the_section(self):
        self.assertIsNone(self.header_language('/account'))
        self.client.get('/german/')
        self.assertEqual('Deutsch', self.header_language('/account'))
        self.assertEqual('Deutsch', self.header_language('/account/ai-keys'))
        # A request of a page's own script does not change it, nor do the privacy pages.
        self.client.get('/api/v1/')
        self.client.get('/privacy')
        self.assertEqual('Deutsch', self.header_language('/account'))
        self.client.get('/english/')
        self.assertEqual('English', self.header_language('/account'))
        # The first page belongs to no language and changes nothing.
        self.assertIsNone(self.header_language('/'))
        self.assertEqual('English', self.header_language('/account'))
        self.client.get('/catalan/')
        self.assertEqual('Català', self.header_language('/account'))

    def test_logging_in_in_the_section(self):
        self.client.get('/logout')
        self.client.get('/french/')
        self.assertEqual('Français', self.header_language('/login'))


class HiddenSectionTests(AppTestCase):
    """A switched-off section: only the editor sees it."""

    def test_hidden_from_visitors(self):
        with _hidden('english'):
            for url in ('/english/', '/english/dictionary?q=dog'):
                self.assertEqual(404, self.client.get(url).status_code, url)
            self.login_as(self.create_user())
            self.assertEqual(404, self.client.get('/english/').status_code)
            self.assertNotIn('href="/english/"', self.client.get('/grammar').get_data(as_text=True))

    def test_editor_sees_it(self):
        with _hidden('english'):
            self.login_as(self.create_admin())
            body = self.client.get('/english/').get_data(as_text=True)
            self.assertIn('лише ви як адміністратор', body)
            self.assertIn('href="/english/"', body)


class AdminSectionTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.login_as(self.create_admin())

    def test_home(self):
        body = self.client.get('/ukrainian/').get_data(as_text=True)
        self.assertIn('Українська', body)
        self.assertIn('/ukrainian/dictionary', body)

    def test_search_and_word_page(self):
        body = self.client.get('/ukrainian/dictionary?q=dog').get_data(as_text=True)
        self.assertIn('Слова з перекладом', body)
        self.assertIn('/ukrainian/dictionary/' + quote('собака'), body)
        word = self.client.get('/ukrainian/dictionary/собака')
        self.assertEqual(200, word.status_code)
        body = word.get_data(as_text=True)
        self.assertIn('соба́ка', body)
        self.assertIn('dog (animal)', body)
        self.assertIn('perro', body)
        self.assertIn('/dictionary?q=gos', body)
        self.assertIn('жіночий рід', self.client.get('/ukrainian/dictionary/авеню').get_data(as_text=True))

    def test_unknown_word(self):
        self.assertEqual(404, self.client.get('/ukrainian/dictionary/qqqzzz').status_code)

    def test_interface_language_orders_translations(self):
        body = self.client.get('/ukrainian/dictionary/собака?lang=es').get_data(as_text=True)
        self.assertLess(body.index('perro'), body.index('dog (animal)'))
        self.assertIn('Diccionario', body)

    def test_aspect_partner(self):
        body = self.client.get('/ukrainian/dictionary/написати').get_data(as_text=True)
        self.assertIn('доконаний вид', body)
        self.assertIn('/ukrainian/dictionary/' + quote('писати'), body)


class OtherDictionariesTests(unittest.TestCase):
    """The English, Spanish and French dictionaries (flask langsites build)."""

    def test_sizes(self):
        self.assertGreater(dictionary.size('en'), 35000)
        self.assertGreater(dictionary.size('es'), 60000)
        self.assertGreater(dictionary.size('fr'), 80000)
        self.assertGreater(dictionary.size('de'), 80000)

    def test_english(self):
        house = dictionary.lookup('en', 'house')
        noun = next(entry for entry in house if entry['pos'] == 'noun')
        self.assertIn('дім', noun['uk'])
        self.assertIn('casa', noun['ca'])
        self.assertIn('human abode', [sense['en'] for sense in noun['senses']])
        self.assertIn('albergar', next(e for e in house if e['pos'] == 'verb')['ca'])  # DACCO
        entries, how = dictionary.search('en', 'хата', ['uk'])
        self.assertIn('house', [entry['k'] for entry in entries])

    def test_spanish_and_french(self):
        casa = dictionary.lookup('es', 'casa')[0]
        self.assertIn('casa', casa['ca'])
        self.assertIn('дім', [w.replace('\u0301', '') for w in casa['uk']])
        self.assertIn('house', casa['en'])
        maison = next(e for e in dictionary.lookup('fr', 'maison') if e['pos'] == 'noun')
        self.assertEqual(['casa'], maison['ca'])
        self.assertIn({'en': 'house'}, maison['senses'])  # Wiktionary
        self.assertEqual('f', maison['g'])
        hund = dictionary.lookup('de', 'Hund')[0]
        self.assertEqual('m', hund['g'])
        self.assertIn('dog', hund['senses'][0]['en'])
        self.assertTrue(dictionary.meta('fr')['sources'])

    def test_ukrainian_derived_through_english(self):
        hund = dictionary.lookup('de', 'Hund')[0]
        words = [item['w'].replace('\u0301', '') for item in hund['uk']]
        self.assertIn('собака', words)
        self.assertTrue(all(item['unsure'] for item in hund['uk']))
        # Not for descriptions of names and places.
        for entry in dictionary.lookup('de', 'Behne'):
            self.assertNotIn('uk', entry)
        # A Ukrainian equivalent that came from elsewhere is kept as it is.
        maison = next(e for e in dictionary.lookup('fr', 'maison') if e['pos'] == 'noun')
        self.assertEqual(['дім, будинок'], maison['uk'])
        for code in ('de', 'es', 'fr'):
            self.assertTrue(any('derived through English' in source
                                for source in dictionary.meta(code)['sources']), code)

    def test_inflected_forms(self):
        from flaskblog.langsites import kaikki
        for code, form, lemma in (('uk', 'собаки', 'собака'), ('es', 'abrió', 'abrir'),
                                  ('fr', 'ouvrit', 'ouvrir'), ('de', 'ging', 'gehen'),
                                  ('fr', "C'était", 'être'), ('fr', 'acheva-t-elle', 'achever')):
            entries, found = dictionary.find(code, form)
            self.assertTrue(entries, (code, form))
            self.assertEqual(lemma, dictionary.key(found), (code, form))
        entries, found = dictionary.find('fr', 'suis')
        self.assertEqual({'suivre', 'être'}, {entry['k'] for entry in entries})
        self.assertEqual([], kaikki.lemmas('es', 'qqqzzz'))
        self.assertEqual([], kaikki.lemmas('en', 'walked'))  # English has rules, no table

    def test_most_words_of_the_translated_chapter_are_found(self):
        from flaskblog.langsites import reading
        for code in ('uk', 'es', 'fr', 'de', 'en'):
            chapter = reading.part(reading.work(code, 'martin-eden'), 1)
            words = [m.group() for p in chapter['paragraphs'] for m in reading.WORD.finditer(p)]
            found = sum(1 for word in words if dictionary.find(code, word)[0])
            self.assertGreater(found / len(words), 0.9, code)

    def test_words_as_they_stand_in_a_text(self):
        for word, form in (('walked', 'walk'), ('Houses', 'house'), ('ran', 'run'),
                           ('went', 'go'), ('stopped', 'stop'), ('cities', 'city'), ('Hath', 'have')):
            entries, found = dictionary.find('en', word)
            self.assertEqual(form, found, word)
        self.assertEqual(([], None), dictionary.find('en', 'qqqzzz'))


class ConjugatorTests(AppTestCase):

    def test_suggestions(self):
        """Infinitives while one types, and when the verb is not found."""
        from flaskblog.langsites import conjugator
        for slug, query, verb in (('spanish', 'habl', 'hablar'), ('french', 'parl', 'parler'),
                                  ('german', 'geh', 'gehen'), ('ukrainian', 'чита', 'читати')):
            verbs = self.client.get('/{}/conjugator/verbs'.format(slug), query_string={'q': query}).get_json()['verbs']
            self.assertIn(verb, [word.replace('\u0301', '') for word in verbs], slug)
            self.assertLessEqual(len(verbs), 8)
            for word in verbs:  # everything offered can be conjugated
                self.assertIsNotNone(conjugator.conjugate(sites.BY_SLUG[slug].code, word), (slug, word))
        self.assertEqual([], self.client.get('/spanish/conjugator/verbs?q=').get_json()['verbs'])
        self.assertEqual([], self.client.get('/english/conjugator/verbs?q=go').get_json()['verbs'])  # no conjugator yet
        body = self.client.get('/spanish/conjugator?verb=hablaar').get_data(as_text=True)
        self.assertIn('Можливо, ви мали на увазі', body)
        self.assertIn('href="/spanish/conjugator?verb=hablar"', body)
        self.assertIn('data-verbs="/spanish/conjugator/verbs"', body)

    def test_from_the_word_and_to_my_dictionary(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        word = self.client.get('/spanish/dictionary/hablar').get_data(as_text=True)
        self.assertIn('href="/spanish/conjugator?verb=hablar"', word)
        # No button where the conjugator has nothing: a noun, an expression, a form.
        for url in ('/spanish/dictionary/casa', '/spanish/dictionary/hablar por boca de ganso',
                    '/spanish/dictionary/habemus', '/english/dictionary/go'):
            page = self.client.get(url)
            self.assertEqual(200, page.status_code, url)
            self.assertNotIn('/conjugator?verb=', page.get_data(as_text=True), url)
        self.assertNotIn('/my-dictionary/save', self.client.get('/spanish/conjugator?verb=hablar').get_data(as_text=True))
        self.app.config['WTF_CSRF_ENABLED'] = False
        user = self.create_user()
        self.login_as(user)
        self.app.config['WTF_CSRF_ENABLED'] = True
        import re
        body = self.client.get('/spanish/conjugator?verb=hablar').get_data(as_text=True)
        form = re.search(r'(?s)action="/spanish/my-dictionary/save">.*?</form>', body).group()
        fields = dict(re.findall(r'name="([^"]+)"[^>]*value="([^"]*)"', form))
        self.client.post('/spanish/my-dictionary/save', data=fields)
        from flaskblog.models import UserWord
        self.assertEqual(['hablar'], [item.term for item in UserWord.query.filter_by(user_id=user.id)])
        self.assertIn('у вашому словнику', self.client.get('/spanish/conjugator?verb=hablar').get_data(as_text=True))

    def test_tables_from_wiktionary(self):
        from flaskblog.langsites import conjugator
        gehen = conjugator.conjugate('de', 'ging')
        self.assertEqual('gehen', gehen['w'])
        self.assertEqual('ging', gehen['asked'])
        titles = [table['title'] for table in gehen['tables']]
        for title in ('Präsens', 'Präteritum', 'Perfekt', 'Konjunktiv II', 'Imperativ', 'Grundformen'):
            self.assertIn(title, titles)
        presens = gehen['tables'][0]['rows']
        self.assertEqual(['ich', 'gehe'], presens[0])
        self.assertEqual(['du', 'gehst'], presens[1])
        chytaty = conjugator.conjugate('uk', 'читати')
        tables = {table['title']: dict(table['rows']) for table in chytaty['tables']}
        self.assertEqual('чита́ю', tables['Present']['я'])
        self.assertEqual('чита́ла', tables['Past']['вона'])
        self.assertEqual('прочита́ти', tables['Forms']['Perfective'])
        self.assertEqual('написати', dictionary.key(conjugator.conjugate('uk', 'написав')['w']))

    def test_verbecc_for_spanish_and_french(self):
        from flaskblog.langsites import conjugator
        hablar = conjugator.conjugate('es', 'hablo')
        self.assertEqual('hablar', hablar['w'])
        self.assertEqual(['yo hablo'], hablar['tables'][0]['rows'][0])
        suis = conjugator.conjugate('fr', 'suis')
        self.assertEqual({'suivre', 'être'}, {suis['w']} | set(suis['others']))
        self.assertIsNone(conjugator.conjugate('es', 'qqqzzz'))
        self.assertIsNone(conjugator.conjugate('en', 'go'))  # English has no tables yet

    def test_pages(self):
        body = self.client.get('/german/conjugator?verb=ging').get_data(as_text=True)
        self.assertIn('tense-card', body)
        self.assertIn('gingst', body)
        body = self.client.get('/french/conjugator?verb=suis').get_data(as_text=True)
        self.assertIn('Також може бути формою', body)
        self.assertIn('nous sommes', body)
        self.assertIn('не знайдено', self.client.get('/spanish/conjugator?verb=qqqzzz').get_data(as_text=True))
        empty = self.client.get('/spanish/conjugator').get_data(as_text=True)
        self.assertIn('Основні дієслова', empty)
        self.assertIn('/spanish/conjugator?verb=hablar', empty)
        english = self.client.get('/english/conjugator').get_data(as_text=True)
        self.assertIn('ще готується', english)
        self.assertIn('Основні дієслова', english)
        self.assertIn('form of', self.client.get('/german/conjugator?verb=ging&lang=en').get_data(as_text=True))


class ReadingTests(AppTestCase):

    def test_works_of_every_language(self):
        from flaskblog.langsites import reading
        works = {work['slug']: work for work in reading.works('en')}
        self.assertEqual(46, len(works['martin-eden']['files']))
        self.assertEqual('novel', works['martin-eden']['kind'])
        self.assertEqual(15, len(works['othello']['files']))
        self.assertEqual('play', works['othello']['kind'])
        for code, first_words in (('uk', 'Перший відімкнув'), ('es', 'El uno abrió'),
                                  ('fr', 'Le premier ouvrit'), ('de', 'Der eine öffnete')):
            work = reading.work(code, 'martin-eden')
            self.assertEqual(46, len(work['files']), code)
            self.assertTrue(reading.part(work, 1)['paragraphs'][0].startswith(first_words), code)
            if code == 'de':  # Erwin Magnus's translation: his own dashes (test_stories.py)
                continue
            for number in range(1, len(work['files']) + 1):
                paragraphs = reading.part(work, number)['paragraphs']
                original = reading.part(works['martin-eden'], number)['paragraphs']
                self.assertEqual(len(original), len(paragraphs), (code, number))  # paragraph for paragraph
                self.assertNotRegex(''.join(paragraphs), '[—–"]', (code, number))

    def test_pages_look_like_the_catalan_reading(self):
        library = self.client.get('/english/reading').get_data(as_text=True)
        self.assertIn('reading-shelf', library)
        self.assertIn('Martin Eden', library)
        self.assertIn('Othello', library)
        contents = self.client.get('/english/reading/othello').get_data(as_text=True)
        self.assertIn('reading-toc', contents)
        chapter = self.client.get('/english/reading/martin-eden/1').get_data(as_text=True)
        self.assertIn('reader-panel', chapter)
        self.assertIn('data-words>The one opened the door', chapter)
        self.assertIn('static/reader.js', chapter)
        self.assertIn('/english/reading/martin-eden/2', chapter)
        scene = self.client.get('/english/reading/othello/1').get_data(as_text=True)
        self.assertIn('play-speaker', scene)
        self.assertIn('RODERIGO', scene)
        self.assertEqual(404, self.client.get('/english/reading/othello/16').status_code)
        self.assertEqual(404, self.client.get('/english/reading/nothing').status_code)
        for slug in ('ukrainian', 'spanish', 'french', 'german'):
            body = self.client.get('/{}/reading/martin-eden/1'.format(slug)).get_data(as_text=True)
            self.assertIn('reader-text prose', body, slug)

    def test_word_panel(self):
        data = self.client.get('/english/word?w=walked,').get_json()
        self.assertEqual('walked', data['word'])
        self.assertEqual([], data['groups'])
        reading = data['readings'][0]
        self.assertEqual('walk', reading['lemma'])
        self.assertEqual('/english/dictionary/walk', reading['url'])
        self.assertIn('Українська', reading['translation'])
        self.assertEqual([], self.client.get('/english/word?w=qqqzzz').get_json()['readings'])

    def test_translations_lead_to_other_sections(self):
        body = self.client.get('/english/dictionary/house').get_data(as_text=True)
        self.assertIn('/ukrainian/dictionary?q=', body)
        self.assertIn('/spanish/dictionary?q=casa', body)
        self.assertIn('/dictionary?q=casa', body)


if __name__ == '__main__':
    unittest.main()
