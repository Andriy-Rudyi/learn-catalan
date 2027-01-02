"""A PDF of the visitor's own on the text pages (reader/pdf.py) and the words
the dictionaries lack, which the editors decide on (/suggestions/words)."""

import io
import re
import time
from unittest import mock

from flaskblog import db, features
from flaskblog.models import UserNote, Word, WordSuggestion
from flaskblog.reader import pdf, routes
from flaskblog.tests.helpers import AppTestCase


def make_pdf(*pages, password=None):
    from reportlab.pdfgen import canvas
    out = io.BytesIO()
    paper = canvas.Canvas(out, encrypt=password)
    for lines in pages:
        for number, line in enumerate(lines):
            paper.drawString(72, 750 - 16 * number, line)
        paper.showPage()
    paper.save()
    return out.getvalue()


ENGLISH = ['The old house stood near the river and the children', 'played there every day with a zzqxing dog of',
           'the good farmer. He loved Brunhilde and his small gar-', 'den. The zzqxing dog slept in the house.']


class WordsTests(AppTestCase):
    """Which words are missing."""

    def test_forms_of_words_we_have(self):
        own = pdf.Catalan({'propi', 'examen', 'humà', 'procés', 'casa', 'gat', 'anar', 'blanc', 'vint', 'quatre', 'boig',
                           'tranquil'})
        for word in ('pròpia', 'exàmens', 'humana', 'processos', 'cases', 'gatet', 'vaig',
                     "anar-se'n", 'blanca', 'bojos', 'tranquil·la', 'llarguíssima', 'vint-i-quatre', 'aquelles', "d'una", 'hi'):
            self.assertIsNone(own.missing(word), word)
        self.assertEqual('maldestresa', own.missing('maldestresa'))
        self.assertEqual('decidir', own.missing('decidiren'))      # the dictionary form is suggested
        self.assertEqual('zzqx', own.missing("d'zzqx"))

    def test_sections(self):
        for code, known in (('en', ("doesn't", "farmer's", 'houses')), ('es', ('decírselo', 'dándoselo')),
                            ('fr', ("n'y", "jusqu'à", 'mangées')), ('de', ('mußte', 'gedruckte'))):
            for word in known:
                self.assertIsNone(pdf.Section(code).missing(word), word)
            self.assertEqual('zzqxw', pdf.Section(code).missing('zzqxw'))

    def test_names_and_sentences(self):
        words, capitals = pdf.count_words(["Ahir l'Alícia va venir. Zzqx va dir: «Zzqx és a casa de l’Alícia». Casa 12"])
        self.assertEqual(2, words["l'alícia"])
        self.assertEqual({"l'alícia"}, capitals)                   # Zzqx only begins sentences

    def test_german_nouns_keep_their_capital(self):
        text = 'Der Mann sieht das Haus und die Zzqxung. Die Frau ist mit dem Kind in der Stadt und das Haus ist gut.'
        self.assertEqual({'Zzqxung': 1}, dict(pdf.analyse([text], 'de')[1]))

    def test_lines_become_paragraphs(self):
        def has(word):
            return word in ('conill', 'anar-se')
        text = ('I. Title\r\nA long line of the page that goes on to the co\ufffenill and then it is\r\n'
                'over.\r\nThe next paragraph of the page goes on and on until anar\ufffese at last')
        self.assertEqual('I. Title\n\nA long line of the page that goes on to the conill and then it is over.\n\n'
                         'The next paragraph of the page goes on and on until anar-se at last', pdf.flow(text, has))

    def test_a_hostile_text_takes_no_time(self):
        began = time.monotonic()
        for text in ('a' * 300000, '.' * 300000 + 'x', '"' * 300000 + 'x', 'a\ufffe' * 100000):
            pdf.analyse([pdf.flow(text, lambda word: True)], 'en')
        self.assertLess(time.monotonic() - began, 10)

    def test_same_edges_in_the_browser(self):
        with open('flaskblog/static/reader.js', encoding='utf-8') as handle:
            script = re.search(r"EDGES = '(\[.*\])\+'", handle.read()).group(1).replace('\\\\', '\\')
        letters = ''.join(map(chr, range(0x3100)))
        # Python and JavaScript do not agree on what \\s is among control characters.
        self.assertEqual(*(set(re.findall(edges, letters)) - set(map(chr, range(0x20)))
                           for edges in ('[{}]'.format(pdf.EDGES), script)))


class UploadTests(AppTestCase):

    def setUp(self):
        super().setUp()
        routes._pdf_limiter.hits.clear()
        self.user = self.create_user()

    def upload(self, data, url='/english/text/pdf', **form):
        return self.client.post(url, data=dict(form, pdf=(io.BytesIO(data), 'book.pdf')),
                                headers={'X-Requested-With': 'fetch'})

    def test_a_visitor_logs_in_first(self):
        for url in ('/text', '/english/text'):
            page = self.client.get(url).get_data(as_text=True)
            self.assertIn('Увійдіть, щоб завантажити свій PDF', page)
            self.assertNotIn('type="file"', page)
        self.assertEqual(401, self.upload(make_pdf(ENGLISH)).status_code)
        self.login_as(self.user)
        for url in ('/text', '/english/text'):
            self.assertIn('type="file" id="reader-pdf"', self.client.get(url).get_data(as_text=True))

    def test_the_whole_text_and_its_missing_words(self):
        self.login_as(self.user)
        answer = self.upload(make_pdf(ENGLISH, ['The second page is short.'])).get_json()
        self.assertEqual('book.pdf', answer['name'])
        self.assertEqual(2, len(answer['pages']))
        self.assertIn('his small garden. The', answer['pages'][0])
        self.assertEqual([['zzqxing', 2]], answer['missing'])
        self.assertIn('2 сторінки', answer['notes'][0])
        row = WordSuggestion.query.one()
        self.assertEqual(('en', 'zzqxing', 1, 'open'), (row.lang, row.term, row.count, row.status))
        # Nothing else of the file is kept.
        self.assertEqual(0, UserNote.query.count())

    def test_catalan(self):
        for term in ('casa', 'gat', 'dormir', 'el', 'a', 'ser', 'gran'):
            db.session.add(Word(term=term, slug=term, translation='x'))
        db.session.commit()
        self.login_as(self.user)
        answer = self.upload(make_pdf(['Els gats dormen a la casa. La casa', 'era gran i el zzqx dorm.']),
                             '/text/pdf').get_json()
        self.assertEqual([['zzqx', 1]], answer['missing'])
        self.assertEqual(['zzqx'], [row.term for row in WordSuggestion.query.filter_by(lang='ca')])

    def test_another_language_suggests_nothing(self):
        self.login_as(self.user)
        answer = self.upload(make_pdf(ENGLISH), '/spanish/text/pdf').get_json()
        self.assertEqual([], answer['missing'])
        self.assertIn('іншою мовою', ' '.join(answer['notes']))
        self.assertEqual(0, WordSuggestion.query.count())

    def test_a_decided_word_is_not_asked_about_again(self):
        db.session.add(WordSuggestion(lang='en', term='zzqxing', status=WordSuggestion.REJECTED))
        db.session.commit()
        self.login_as(self.user)
        self.upload(make_pdf(ENGLISH))
        row = WordSuggestion.query.one()
        self.assertEqual((2, 'rejected'), (row.count, row.status))

    def test_what_cannot_be_read(self):
        self.login_as(self.user)
        for data, reason in ((b'hello', 'Це не PDF'), (b'%PDF-1.4 broken', 'Не вдалося прочитати'),
                             (make_pdf([]), 'немає тексту'), (make_pdf(ENGLISH, password='x'), 'паролем'),
                             (b'', 'Виберіть файл')):
            routes._pdf_limiter.hits.clear()
            answer = self.upload(data)
            self.assertEqual(400, answer.status_code)
            self.assertIn(reason, answer.get_json()['error'])
        with mock.patch.object(pdf, 'MAX_BYTES', 10):
            self.assertIn('завеликий', self.upload(make_pdf(ENGLISH)).get_json()['error'])

    def test_a_long_file_and_too_many(self):
        self.login_as(self.user)
        data = make_pdf(*[ENGLISH] * 3)
        with mock.patch.object(pdf, 'MAX_PAGES', 2):
            answer = self.upload(data).get_json()
        self.assertEqual(2, len(answer['pages']))
        self.assertIn('2 з 3', ' '.join(answer['notes']))
        for _again in range(routes.PDFS_PER_MINUTE):
            last = self.upload(b'x')
        self.assertEqual(429, last.status_code)

    def test_with_and_without_the_token(self):
        self.login_as(self.user)
        self.app.config['WTF_CSRF_ENABLED'] = True
        refused = self.upload(make_pdf(ENGLISH))
        self.assertEqual(419, refused.status_code)
        self.assertEqual(0, WordSuggestion.query.count())
        answer = self.upload(make_pdf(ENGLISH), csrf_token=refused.get_json()['token'])
        self.assertEqual(200, answer.status_code)

    def test_switched_off(self):
        self.login_as(self.user)
        features.set_override('text_pdf', False)
        for url in ('/text', '/english/text'):
            page = self.client.get(url).get_data(as_text=True)
            self.assertNotIn('reader-pdf-upload', page)
        for url in ('/text/pdf', '/english/text/pdf'):
            self.assertEqual(404, self.upload(make_pdf(ENGLISH), url).status_code)

    def test_no_cyrillic_in_other_languages(self):
        self.login_as(self.user)
        for lang in ('en', 'fr', 'ca', 'de'):
            routes._pdf_limiter.hits.clear()
            for data in (make_pdf(ENGLISH), b'x'):
                answer = self.upload(data, '/english/text/pdf?lang=' + lang).get_json()
                self.assertNotRegex(str(answer), '[а-яіїєґ]')


class EditorsTests(AppTestCase):

    def setUp(self):
        super().setUp()
        for lang, term, count in (('ca', 'lluïssor', 3), ('ca', 'zzqx', 1), ('en', 'could', 9)):
            db.session.add(WordSuggestion(lang=lang, term=term, count=count))
        db.session.commit()

    def ids(self, *terms):
        return [row.id for row in WordSuggestion.query.filter(WordSuggestion.term.in_(terms))]

    def status(self, term):
        return WordSuggestion.query.filter_by(term=term).one().status

    def news(self):
        return self.client.get('/my-dictionary/reminder').get_json()['suggested']

    def test_only_editors(self):
        self.login_as(self.create_user())
        self.assertEqual(403, self.client.get('/suggestions/words').status_code)
        self.assertEqual(403, self.client.post('/suggestions/words/accept', data={'word': self.ids('zzqx')}).status_code)
        self.assertNotIn('suggested', self.client.get('/my-dictionary/reminder').get_json())
        self.assertNotIn('word-bell-suggested', self.client.get('/text').get_data(as_text=True))

    def test_the_bell_until_the_list_is_opened(self):
        self.login_as(self.create_admin())
        self.assertIn('word-bell-suggested', self.client.get('/text').get_data(as_text=True))
        self.assertEqual([('ca', '2 слова', '/suggestions/words?language=ca'), ('en', '1 слово', '/suggestions/words?language=en')],
                         [(item['code'], item['text'], item['url']) for item in self.news()])
        page = self.client.get('/suggestions/words').get_data(as_text=True)
        self.assertLess(page.index('could'), page.index('lluïssor'))     # the commonest first
        self.assertEqual([], self.news())
        db.session.add(WordSuggestion(lang='en', term='would'))
        db.session.commit()
        self.assertEqual(['1 слово'], [item['text'] for item in self.news()])

    def test_accepted_and_rejected(self):
        self.login_as(self.create_admin())
        self.client.post('/suggestions/words/accept', data={'word': self.ids('lluïssor', 'could'), 'status': 'open'})
        self.client.post('/suggestions/words/reject', data={'word': self.ids('zzqx'), 'status': 'open'})
        self.assertEqual(['accepted', 'accepted', 'rejected'],
                         [self.status(term) for term in ('lluïssor', 'could', 'zzqx')])
        self.assertEqual(['lluïssor'], [word.term for word in Word.query])     # Catalan is in the database
        slug = Word.query.one().slug
        self.assertIn('/dictionary/' + slug, self.client.get('/suggestions/words?status=accepted').get_data(as_text=True))
        # Back and accepted again: still one word.
        self.client.post('/suggestions/words/reopen', data={'word': self.ids('lluïssor')})
        self.assertEqual('open', self.status('lluïssor'))
        self.client.post('/suggestions/words/accept', data={'word': self.ids('lluïssor')})
        self.assertEqual(1, Word.query.count())

    def test_one_language_and_nothing_chosen(self):
        self.login_as(self.create_admin())
        page = self.client.get('/suggestions/words?language=en').get_data(as_text=True)
        self.assertIn('could', page)
        self.assertNotIn('lluïssor', page)
        page = self.client.post('/suggestions/words/accept', data={}, follow_redirects=True).get_data(as_text=True)
        self.assertIn('Позначте хоча б одне слово', page)
        self.assertIn('/suggestions/words', self.client.get('/suggestions').get_data(as_text=True))

    def test_the_token_is_needed(self):
        self.login_as(self.create_admin())
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.client.post('/suggestions/words/accept', data={'word': self.ids('zzqx')})
        self.assertEqual('open', self.status('zzqx'))
        page = self.client.get('/suggestions/words').get_data(as_text=True)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
        self.client.post('/suggestions/words/accept', data={'word': self.ids('zzqx'), 'csrf_token': token})
        self.assertEqual('accepted', self.status('zzqx'))

    def test_no_cyrillic_in_other_languages(self):
        self.login_as(self.create_admin())
        for lang in ('en', 'fr', 'ca', 'de'):
            page = self.client.get('/suggestions/words?lang=' + lang).get_data(as_text=True)
            main = page[page.index('<h1'):page.index('</form>', page.index('<h1'))]
            self.assertNotRegex(main, '[а-яіїєґ]', lang)
