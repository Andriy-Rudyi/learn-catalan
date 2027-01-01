"""Lessons and books as PDF (flaskblog/lesson_pdf)."""

import io
import re
import shutil
import tempfile
from unittest import mock

import pypdfium2

from flaskblog import lesson_pdf
from flaskblog.grammar import service
from flaskblog.lesson_pdf import render
from flaskblog.tests.helpers import AppTestCase


def pages(data):
    """The text of each page of a PDF."""
    document = pypdfium2.PdfDocument(io.BytesIO(data))
    try:
        return [document[index].get_textpage().get_text_range() for index in range(len(document))]
    finally:
        document.close()


class LessonPdfTests(AppTestCase):

    def setUp(self):
        super().setUp()
        cache = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, cache, True)
        patcher = mock.patch.object(lesson_pdf, '_CACHE', cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        service.seed()
        from flaskblog import db
        db.session.commit()

    def get_pdf(self, url):
        response = self.client.get(url)
        self.assertEqual(200, response.status_code, url)
        self.assertEqual('application/pdf', response.mimetype)
        return pages(response.data)

    def test_a_catalan_unit(self):
        from flaskblog.models import GrammarUnit
        unit = GrammarUnit.query.filter_by(number=1).one()
        text = self.get_pdf('/grammar/{}/pdf'.format(unit.slug))
        self.assertIn('ser', text[0])
        self.assertIn('У каталонській два дієслова', text[0])
        # The exercises on a page of their own, the answers only on the last one.
        self.assertIn('Вправи 1', text[1])
        self.assertIn('Відповіді', text[-1])
        self.assertEqual([len(text) - 1], [index for index, page in enumerate(text) if 'Відповіді' in page])
        self.assertIn(unit.get_exercises()[0]['items'][1]['a'], text[-1])
        self.assertIn('не продавати', text[0])
        self.assertEqual(404, self.client.get('/grammar/nothing-here/pdf').status_code)

    def test_in_the_interface_language(self):
        from flaskblog.models import GrammarUnit
        unit = GrammarUnit.query.filter_by(number=1).one()
        self.client.get('/?lang=en')
        text = self.get_pdf('/grammar/{}/pdf'.format(unit.slug))
        self.assertIn('Exercises 1', ''.join(text))
        self.assertIn('Answers', text[-1])

    def test_the_book_opens_each_unit_on_a_left_page(self):
        text = self.get_pdf('/grammar/pdf')
        self.assertIn('Каталанська граматика', text[0])
        contents = next(index for index, page in enumerate(text) if page.lstrip().startswith('Зміст'))
        self.assertGreater(contents, 0)
        # A unit's page opens with "ЮНІТ n" and its title; its exercises page with "Вправи".
        starts = [index + 1 for index, page in enumerate(text)
                  if index > contents and re.match(r'\s*ЮНІТ \d+', page)
                  and page.splitlines()[1].strip() != 'Вправи']
        self.assertEqual(71, len(starts))
        self.assertTrue(starts)
        self.assertTrue(all(number % 2 == 0 for number in starts), starts)
        self.assertIn('Відповіді', text[-1])

    def test_a_book_of_one_level(self):
        text = self.get_pdf('/grammar/pdf?level=C1')
        self.assertIn('рівень C1', text[0])
        self.assertEqual(404, self.client.get('/grammar/pdf?level=Z9').status_code)
        self.assertEqual(404, self.client.get('/grammar/pdf?level=C1&volume=2').status_code)

    def test_a_section_lesson_and_book(self):
        text = self.get_pdf('/german/grammar/1/pdf')
        self.assertIn('der, die, das', text[0])
        self.get_pdf('/german/phonetics/pdf')
        # The German grammar is long: it comes a level at a time.
        self.assertEqual(404, self.client.get('/german/grammar/pdf').status_code)
        book = self.get_pdf('/german/grammar/pdf?level=B1')
        self.assertIn('Der Film, den ich sehe', ''.join(book))
        self.assertEqual(404, self.client.get('/german/grammar/9999/pdf').status_code)

    def test_catalan_phonetics(self):
        text = ' '.join(self.get_pdf('/phonetics/naholos/pdf'))
        for words in ('Наголос і знак наголосу', 'Слова для тренування', 'cantar', 'kənˈta', 'співати', 'Відповіді'):
            self.assertIn(words, text)
        self.assertIn('Голосні', ' '.join(self.get_pdf('/phonetics/pdf?level=A2')))
        for lang, words in (('en', 'to sing'), ('es', 'cantar'), ('ca', 'cantar'), ('de', 'cantar'), ('fr', 'cantar')):
            text = ' '.join(self.get_pdf('/phonetics/naholos/pdf?lang=' + lang))
            self.assertIn(words, text, lang)
            self.assertNotRegex(text, '[а-яіїєґ]', lang)
        self.client.get('/phonetics?lang=uk')
        self.assertEqual(404, self.client.get('/phonetics/nothing-here/pdf').status_code)
        self.app.config['LESSON_PDF'] = False
        self.assertEqual(404, self.client.get('/phonetics/naholos/pdf').status_code)
        self.assertNotIn('/phonetics/naholos/pdf', self.client.get('/phonetics/naholos').get_data(as_text=True))

    def test_practice_sheets(self):
        """A writing lesson: its letters with their words, then a page of empty lines."""
        for number, word in ((1, 'та́то'), (6, 'па́спорт'), (10, 'Щасливої дороги!')):
            text = self.get_pdf('/ukrainian/writing/{}/pdf'.format(number))
            self.assertIn(word.replace('\u0301', ''), ''.join(text).replace('\u0301', ''))
            self.assertIn('Порожні рядки', text[-1])
        self.get_pdf('/ukrainian/writing/pdf')
        self.assertIn('па́спорт', ''.join(self.get_pdf('/ukrainian/writing/6/pdf?hand=plain')))
        joined, plain = (self.client.get('/ukrainian/writing/6/pdf?hand=' + hand).data for hand in ('joined', 'plain'))
        self.assertIn(b'PropysJoined', joined)
        self.assertIn(b'PropysPlain', plain)
        self.assertEqual(404, self.client.get('/ukrainian/writing/6/pdf?hand=other').status_code)

    def test_a_long_part_comes_a_level_at_a_time(self):
        self.assertEqual(404, self.client.get('/english/vocabulary/pdf').status_code)
        choices = lesson_pdf.book_choices(['B2'] * 220 + ['C1'] * 10)
        self.assertIsNone(choices['whole'])
        self.assertEqual([('B2', '1/3', 1, 100), ('B2', '2/3', 2, 100), ('B2', '3/3', 3, 20), ('C1', '', None, 10)],
                         [(item['label'], item['part'], item['volume'], item['count']) for item in choices['levels']])
        self.assertEqual({'whole': 5, 'levels': []}, lesson_pdf.book_choices(['A1'] * 5))

    def test_buttons_and_the_switch(self):
        from flaskblog.models import GrammarUnit
        unit = GrammarUnit.query.filter_by(number=1).one()
        self.assertIn('/grammar/{}/pdf'.format(unit.slug),
                      self.client.get('/grammar/{}'.format(unit.slug)).get_data(as_text=True))
        self.assertIn('/grammar/pdf?level=A1', self.client.get('/grammar').get_data(as_text=True))
        self.assertIn('/german/grammar/1/pdf', self.client.get('/german/grammar/1').get_data(as_text=True))
        self.assertIn('/german/grammar/pdf', self.client.get('/german/grammar').get_data(as_text=True))
        self.app.config['LESSON_PDF'] = False
        self.assertNotIn('/pdf', self.client.get('/grammar/{}'.format(unit.slug)).get_data(as_text=True))
        self.assertEqual(404, self.client.get('/grammar/{}/pdf'.format(unit.slug)).status_code)
        self.assertEqual(404, self.client.get('/german/grammar/1/pdf').status_code)

    def test_hidden_section(self):
        self.app.config['LANGUAGE_SECTIONS'] = False
        self.assertEqual(404, self.client.get('/german/grammar/1/pdf').status_code)

    def test_cached_until_the_lesson_changes(self):
        from flaskblog.models import GrammarUnit
        unit = GrammarUnit.query.filter_by(number=1).one()
        url = '/grammar/{}/pdf'.format(unit.slug)
        with mock.patch.object(render, 'lesson_pdf', wraps=render.lesson_pdf) as made:
            self.client.get(url)
            self.client.get(url)
            self.assertEqual(1, made.call_count)
            unit.explanation = '<p>Новий текст пояснення.</p>'
            from flaskblog import db
            db.session.commit()
            self.assertIn('Новий текст', ''.join(pages(self.client.get(url).data)))
            self.assertEqual(2, made.call_count)


class RenderTests(AppTestCase):

    def test_signs_missing_in_the_font(self):
        self.assertIn('DejaVu', render.markup('a\u0329'))
        self.assertNotIn('DejaVu', render.markup('a → b'))
        self.assertEqual('l·l &lt;b&gt;', render.markup('l·l <b>'))

    def test_every_block(self):
        lesson = {'number': 3, 'title': 'Тест', 'level': 'A2', 'subtitle': 'Граматика',
                  'blocks': [('paragraphs', ['Абзац.']), ('heading', 'Частина'), ('text', ['Ein Text.']),
                             ('lines', [('A', 'Hallo!'), ('', 'Tschüss.')]),
                             ('table', {'head': ['a', 'b'], 'rows': [['1', '2']]}),
                             ('examples_heading', None), ('examples', [('Hallo', 'Привіт')]),
                             ('mistakes', [('falsch', 'richtig', 'Чому.')]),
                             ('html', '<p><strong>x</strong> ≠ y</p><ul><li>z</li></ul>')],
                  'exercises': [{'instruction': 'Заповніть.', 'items': [{'q': 'Ich ___ hier.', 'a': 'bin'}]},
                                {'instruction': 'Перекладіть.', 'numbered': True,
                                 'items': [{'q': '1) Я тут.', 'a': 'Ich bin hier.'}]}]}
        labels = {'site': 'LangWave', 'unit': 'Урок', 'exercises': 'Вправи', 'answers': 'Відповіді',
                  'contents': 'Зміст', 'examples': 'Приклади', 'mistakes': 'Типові помилки'}
        text = ''.join(pages(render.lesson_pdf(lesson, labels)))
        for expected in ('Абзац.', 'Hallo!', 'Привіт', 'richtig', 'Ich bin hier.', '3.2'):
            self.assertIn(expected, text)
