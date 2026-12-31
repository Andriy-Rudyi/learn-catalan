# flaskblog/tests/test_i18n.py

import glob
import json
import os
import re
import unittest

from flaskblog import db, i18n
from flaskblog.grammar import service as grammar_service
from flaskblog.models import GrammarUnit, UserWord, Word
from flaskblog.phonetics import service as phonetics_service
from flaskblog.tests.helpers import AppTestCase
from flaskblog.vocabulary import service as vocabulary_service

CYRILLIC = re.compile('[Ѐ-ӿ]')
LANGUAGE_LINK = re.compile(r'<div class="dropdown lang-menu[^"]*">.*?</ul>\s*</div>', re.S)
GRAMMAR_DIR = os.path.join(os.path.dirname(grammar_service.__file__), 'data')


def cyrillic_snippets(html):
    """Bits of an English page that are still in Ukrainian."""
    html = LANGUAGE_LINK.sub('', html)  # the language menus name Українська
    html = html.replace(' lang="uk">Українська<', '><')  # so do the first page and its menu
    return [html[max(m.start() - 40, 0):m.end() + 40] for m in CYRILLIC.finditer(html)][:5]


class LanguageChoiceTests(AppTestCase):

    def _nav(self, url, **kwargs):
        return self.client.get(url, **kwargs).data.decode()

    def test_ukrainian_is_the_default(self):
        self.assertIn('Граматика', self._nav('/catalan/'))
        self.assertIn('<html lang="uk"', self._nav('/catalan/'))

    def test_english_by_query_parameter_is_remembered(self):
        response = self.client.get('/catalan/?lang=en')
        body = response.data.decode()
        self.assertIn('<html lang="en"', body)
        self.assertIn('Grammar', body)
        self.assertIn('lang=en', response.headers.get('Set-Cookie', ''))
        # The cookie keeps the choice on the next page.
        self.assertIn('Grammar', self._nav('/grammar'))

    def test_switching_back_to_ukrainian(self):
        self.client.get('/catalan/?lang=en')
        self.assertIn('Граматика', self._nav('/catalan/?lang=uk'))
        self.assertIn('Граматика', self._nav('/grammar'))

    def test_browser_language(self):
        english = {'Accept-Language': 'en-GB,en;q=0.9'}
        self.assertIn('Grammar', self._nav('/catalan/', headers=english))
        russian = {'Accept-Language': 'ru-RU,ru;q=0.9'}
        self.assertIn('Граматика', self._nav('/catalan/', headers=russian))
        # Someone who reads neither gets English rather than Ukrainian.
        polish = {'Accept-Language': 'pl-PL,pl;q=0.9'}
        self.assertIn('Grammar', self._nav('/catalan/', headers=polish))

    def test_unknown_language_is_ignored(self):
        self.assertIn('Граматика', self._nav('/catalan/?lang=xx'))

    def test_switch_link_keeps_the_page_and_its_filters(self):
        body = self._nav('/dictionary?level=A1')
        self.assertIn('href="/dictionary?level=A1&amp;lang=en"', body)


class PluralTests(AppTestCase):

    def _plural(self, lang, count):
        with self.app.test_request_context('/?lang=' + lang):
            return i18n.plural(count, ('юніт', 'юніти', 'юнітів'), ('unit', 'units'))

    def test_ukrainian_forms(self):
        self.assertEqual('1 юніт', self._plural('uk', 1))
        self.assertEqual('3 юніти', self._plural('uk', 3))
        self.assertEqual('5 юнітів', self._plural('uk', 5))
        self.assertEqual('11 юнітів', self._plural('uk', 11))
        self.assertEqual('21 юніт', self._plural('uk', 21))
        self.assertEqual('22 юніти', self._plural('uk', 22))
        self.assertEqual('112 юнітів', self._plural('uk', 112))

    def test_english_forms(self):
        self.assertEqual('1 unit', self._plural('en', 1))
        self.assertEqual('70 units', self._plural('en', 70))


class EnglishPagesTests(AppTestCase):
    """Every page of the English site is entirely in English."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        vocabulary_service.import_seed()
        db.session.commit()
        self.client.get('/catalan/?lang=en')

    def assertEnglish(self, url):
        response = self.client.get(url)
        self.assertIn(response.status_code, (200, 404), url)
        snippets = cyrillic_snippets(response.data.decode())
        self.assertEqual([], snippets, url)

    def test_public_pages(self):
        unit = GrammarUnit.query.filter_by(number=17).first()
        lesson = phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]
        word = Word.query.filter_by(term='anar').first()
        for url in (
            '/',
            '/grammar',
            '/grammar?sort=topic',
            '/grammar/' + unit.slug,
            '/grammar/unit/70',
            '/phonetics',
            '/phonetics/' + lesson['slug'],
            '/dictionary',
            '/dictionary?q=house',
            '/dictionary?topic=food&level=A1',
            '/dictionary/' + word.slug,
            '/dictionary/eixir',
            '/dictionary?variety=regional',
            '/login',
            '/register',
            '/reset_password',
            '/no-such-page',
            '/faq',
            '/developers',
            '/text',
        ):
            self.assertEnglish(url)

    def test_conjugator(self):
        self.assertEnglish('/conjugator?verb=anar')
        self.assertEnglish('/conjugator?verb=rentar-se')
        self.assertEnglish('/conjugator?verb=xyzzy')
        self.assertEnglish('/conjugator?verb=eixir')

    def test_pages_for_a_logged_in_user(self):
        user = self.create_user()
        self.login_as(user)
        word = Word.query.filter_by(term='casa').first()
        db.session.add(UserWord(user_id=user.id, word_id=word.id))
        db.session.commit()
        for url in ('/my-dictionary', '/my-dictionary?status=known', '/account'):
            self.assertEnglish(url)

    def test_form_errors_and_messages(self):
        response = self.client.post('/register', data={'username': '', 'email': 'bad'})
        self.assertEqual([], cyrillic_snippets(response.data.decode()))
        self.assertIn('This field is required.', response.data.decode())
        response = self.client.post(
            '/login', data={'email': 'nobody@example.com', 'password': 'x'}
        )
        self.assertIn('Login failed', response.data.decode())

    def test_dictionary_search_finds_english_words(self):
        body = self.client.get('/dictionary?q=house').data.decode()
        self.assertIn('/dictionary/casa', body)


class EnglishContentTests(unittest.TestCase):
    """The adapted English course data is complete and has no Ukrainian left."""

    def test_every_grammar_unit_has_an_english_version(self):
        units = grammar_service.load_units()
        english = grammar_service.load_translations('en')
        self.assertEqual({u['number'] for u in units}, set(english))
        for number, version in english.items():
            for field in ('title', 'summary', 'explanation', 'examples', 'exercises'):
                self.assertTrue(version.get(field), (number, field))
            for example in version['examples']:
                self.assertTrue(example.get('ca') and example.get('en'), number)

    def test_english_grammar_files_have_no_cyrillic(self):
        for path in glob.glob(os.path.join(GRAMMAR_DIR, 'en', '*.json')):
            with open(path, encoding='utf-8') as handle:
                text = handle.read()
            self.assertIsNone(CYRILLIC.search(text), path)
            self.assertNotIn('?..', text, path)

    def test_english_phonetics_matches_the_ukrainian_course(self):
        path = phonetics_service.LANGUAGE_FILES['en']
        if not os.path.exists(path):
            self.skipTest('no English phonetics yet')
        source = phonetics_service.load_lessons(phonetics_service.DATA_FILE)
        english = phonetics_service.load_lessons(path)
        self.assertEqual([l['slug'] for l in source], [l['slug'] for l in english])
        for lesson in english:
            for key in ('title', 'summary', 'explanation'):
                self.assertIsNone(CYRILLIC.search(lesson[key]), (lesson['number'], key))
            for entry in lesson['sounds'] + lesson['words']:
                self.assertTrue(entry.get('en'), lesson['number'])
                self.assertIsNone(CYRILLIC.search(json.dumps(entry, ensure_ascii=False)),
                                  lesson['number'])
            self.assertIsNone(CYRILLIC.search(json.dumps(lesson['exercises'], ensure_ascii=False)),
                              lesson['number'])

    def test_every_dictionary_word_has_an_english_translation(self):
        for row in vocabulary_service.seed_rows():
            self.assertTrue(row.get('translation_en'), row['term'])
            for key in ('translation_en', 'example_en', 'notes_en'):
                self.assertIsNone(CYRILLIC.search(row.get(key) or ''), (row['term'], key))
            if row.get('example_ca'):
                self.assertTrue(row.get('example_en'), row['term'])


class FrenchPagesTests(AppTestCase):
    """French: the interface in French, everything without a French
    version (courses, FAQ) in English, never in Ukrainian."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        vocabulary_service.import_seed()
        db.session.commit()
        self.client.get('/catalan/?lang=fr')

    def test_pages_have_no_ukrainian(self):
        unit = GrammarUnit.query.filter_by(number=17).first()
        lesson = phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]
        for url in ('/', '/catalan/', '/grammar', '/grammar/' + unit.slug, '/phonetics',
                    '/phonetics/' + lesson['slug'], '/dictionary', '/dictionary/anar',
                    '/conjugator?verb=anar', '/faq', '/developers', '/text', '/login', '/register'):
            body = self.client.get(url).data.decode()
            self.assertEqual([], cyrillic_snippets(body), url)
            self.assertIn('<html lang="fr"', body, url)

    def test_interface_is_french_and_courses_english(self):
        home = self.client.get('/catalan/').data.decode()
        self.assertIn('Grammaire', home)
        self.assertIn('71 unités', home)
        unit = self.client.get('/grammar/unit/1').data.decode()
        self.assertIn('Exercices', unit)
        faq = self.client.get('/faq').data.decode()
        self.assertIn('How do I turn on audio', faq)

    def test_word_page_in_french(self):
        body = self.client.get('/dictionary/aigua').data.decode()
        self.assertIn('eau', body)
        self.assertIn('Traduction automatique', body)
        word = Word.query.filter_by(term='aigua').first()
        self.assertFalse(word.translation_in('fr').reviewed)
        self.assertTrue(word.translation_in('en').reviewed)

    def test_text_page_lookup_in_french(self):
        data = self.client.get('/text/word?w=anava').get_json()
        reading = next(r for r in data['readings'] if r['lemma'] == 'anar')
        self.assertEqual([], cyrillic_snippets(reading['form']))

    def test_browser_asking_for_french(self):
        self.client.delete_cookie('lang')
        body = self.client.get('/catalan/', headers={'Accept-Language': 'fr-FR,fr;q=0.9'}).data.decode()
        self.assertIn('<html lang="fr"', body)

    def test_catalogue_matches_english(self):
        from flaskblog.i18n.en import MESSAGES as EN
        from flaskblog.i18n.fr import MESSAGES as FR
        self.assertEqual([], [key for key in EN if key not in FR])


class CatalanPagesTests(AppTestCase):
    """Catalan: the interface in Catalan, chosen by hand only; courses without
    a Catalan version in English, never in Ukrainian."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        vocabulary_service.import_seed()
        db.session.commit()
        self.client.get('/catalan/?lang=ca')

    def test_pages_have_no_ukrainian(self):
        unit = GrammarUnit.query.filter_by(number=17).first()
        lesson = phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]
        word = Word.query.filter_by(term='anar').first()
        for url in ('/', '/catalan/', '/grammar', '/grammar?sort=topic', '/grammar/' + unit.slug, '/grammar/unit/70',
                    '/phonetics', '/phonetics/' + lesson['slug'], '/phonetics/trainer',
                    '/dictionary', '/dictionary?q=house', '/dictionary?topic=food&level=A1',
                    '/dictionary/' + word.slug, '/dictionary/eixir', '/dictionary?variety=regional',
                    '/conjugator?verb=anar', '/conjugator?verb=rentar-se', '/conjugator?verb=xyzzy',
                    '/faq', '/developers', '/text', '/login', '/register', '/reset_password', '/no-such-page',
                    '/c1', '/c1/frases-fetes', '/c1/article', '/c1/monologue', '/reading', '/translator'):
            body = self.client.get(url).data.decode()
            # The translator's language list names Ukrainian in Ukrainian, like the language menu.
            body = body.replace('<option value="uk">Українська</option>', '')
            self.assertEqual([], cyrillic_snippets(body), url)
            self.assertIn('<html lang="ca"', body, url)

    def test_pages_for_a_logged_in_user(self):
        user = self.create_user()
        self.login_as(user)
        word = Word.query.filter_by(term='casa').first()
        db.session.add(UserWord(user_id=user.id, word_id=word.id))
        db.session.commit()
        for url in ('/my-dictionary', '/my-dictionary?status=known', '/account', '/my-notes', '/my-notes/new'):
            body = self.client.get(url).data.decode()
            self.assertEqual([], cyrillic_snippets(body), url)

    def test_interface_is_catalan_and_courses_english(self):
        home = self.client.get('/catalan/').data.decode()
        self.assertIn('Gramàtica', home)
        self.assertIn('71 unitats', home)
        self.assertIn('Català', home)  # the language menu
        unit = self.client.get('/grammar/unit/1').data.decode()
        self.assertIn('Exercicis', unit)
        faq = self.client.get('/faq').data.decode()
        self.assertIn('How do I turn on audio', faq)

    def test_plural(self):
        from flaskblog.i18n import plural
        with self.app.test_request_context('/?lang=ca'):
            self.assertEqual('1 lliçó', plural(1, ('урок', 'уроки', 'уроків'), ('lesson', 'lessons')))
            self.assertEqual('5 lliçons', plural(5, ('урок', 'уроки', 'уроків'), ('lesson', 'lessons')))

    def test_the_browser_never_picks_catalan(self):
        """A Ukrainian in Catalonia whose browser lists Catalan first keeps
        the Ukrainian interface and course."""
        self.client.delete_cookie('lang')
        body = self.client.get('/catalan/', headers={'Accept-Language': 'ca-ES,ca;q=0.9,uk;q=0.8'}).data.decode()
        self.assertIn('<html lang="uk"', body)
        body = self.client.get('/catalan/', headers={'Accept-Language': 'ca-ES,ca;q=0.9'}).data.decode()
        self.assertIn('<html lang="en"', body)

    def test_catalogue_matches_english(self):
        import re
        from flaskblog.i18n.ca import MESSAGES as CA
        from flaskblog.i18n.en import MESSAGES as EN
        self.assertEqual([], [key for key in EN if key not in CA])
        marks = re.compile(r'\{[a-z_0-9]*\}|<[a-z/][^>]*>')
        self.assertEqual([], [key for key in EN
                              if sorted(marks.findall(EN[key])) != sorted(marks.findall(CA[key]))])


class SpanishPagesTests(AppTestCase):
    """Spanish: the interface in Spanish, the dictionary with the Spanish
    translations from Apertium, courses without a Spanish version in English."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        vocabulary_service.import_seed()
        db.session.commit()
        self.client.get('/catalan/?lang=es')

    def test_pages_have_no_ukrainian(self):
        unit = GrammarUnit.query.filter_by(number=17).first()
        lesson = phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]
        for url in ('/', '/catalan/', '/grammar', '/grammar/' + unit.slug, '/phonetics',
                    '/phonetics/' + lesson['slug'], '/phonetics/trainer', '/dictionary',
                    '/dictionary/anar', '/conjugator?verb=anar', '/faq', '/developers', '/text',
                    '/reading', '/translator', '/c1', '/c1/frases-fetes', '/c1/article',
                    '/c1/monologue', '/translate/', '/login', '/register', '/no-such-page'):
            body = self.client.get(url).data.decode()
            # Language pickers name Ukrainian in Ukrainian.
            self.assertEqual([], cyrillic_snippets(body.replace('Українська', '')), url)
            self.assertIn('<html lang="es"', body, url)

    def test_interface_is_spanish(self):
        home = self.client.get('/catalan/').data.decode()
        self.assertIn('Gramática', home)
        self.assertIn('71 unidades', home)
        self.assertIn('Español', home)

    def test_word_page_shows_the_spanish_translation(self):
        from flaskblog.vocabulary import apertium
        word = Word.query.filter_by(term='aigua').first()
        apertium.import_translations([word])
        db.session.commit()
        body = self.client.get('/dictionary/aigua').data.decode()
        self.assertIn('agua', body)

    def test_browser_asking_for_spanish(self):
        self.client.delete_cookie('lang')
        body = self.client.get('/catalan/', headers={'Accept-Language': 'es-ES,es;q=0.9'}).data.decode()
        self.assertIn('<html lang="es"', body)

    def test_catalogue_matches_english(self):
        from flaskblog.i18n.en import MESSAGES as EN
        from flaskblog.i18n.es import MESSAGES as ES
        self.assertEqual([], [key for key in EN if key not in ES])


class GermanPagesTests(AppTestCase):
    """German: the interface in German; the course and the dictionary have no
    German version yet and are shown in English, never in Ukrainian."""

    def setUp(self):
        super().setUp()
        grammar_service.seed()
        vocabulary_service.import_seed()
        db.session.commit()
        self.client.get('/catalan/?lang=de')

    def test_pages_have_no_ukrainian(self):
        unit = GrammarUnit.query.filter_by(number=17).first()
        lesson = phonetics_service.load_lessons(phonetics_service.DATA_FILE)[0]
        for url in ('/', '/catalan/', '/grammar', '/grammar?sort=topic', '/grammar/' + unit.slug, '/phonetics',
                    '/phonetics/' + lesson['slug'], '/phonetics/trainer', '/dictionary', '/dictionary?q=house',
                    '/dictionary/anar', '/dictionary/eixir', '/dictionary?variety=regional',
                    '/conjugator?verb=anar', '/conjugator?verb=xyzzy', '/faq', '/developers', '/text',
                    '/reading', '/translator', '/c1', '/c1/frases-fetes', '/c1/article', '/c1/monologue',
                    '/translate/', '/privacy', '/terms', '/german/', '/french/', '/login', '/register',
                    '/reset_password', '/no-such-page'):
            body = self.client.get(url).data.decode()
            # Language pickers name Ukrainian in Ukrainian.
            self.assertEqual([], cyrillic_snippets(body.replace('Українська', '')), url)
            self.assertIn('<html lang="de"', body, url)

    def test_pages_for_a_logged_in_user(self):
        user = self.create_user()
        self.login_as(user)
        word = Word.query.filter_by(term='casa').first()
        db.session.add(UserWord(user_id=user.id, word_id=word.id))
        db.session.commit()
        for url in ('/my-dictionary', '/my-dictionary?status=known', '/account', '/my-notes', '/my-notes/new'):
            body = self.client.get(url).data.decode()
            self.assertEqual([], cyrillic_snippets(body), url)

    def test_interface_is_german_and_courses_english(self):
        home = self.client.get('/catalan/').data.decode()
        self.assertIn('Grammatik', home)
        self.assertIn('71 Einheiten', home)
        self.assertIn('Deutsch', home)  # the language menu
        self.assertIn('Übungen', self.client.get('/grammar/unit/1').data.decode())
        self.assertIn('How do I turn on audio', self.client.get('/faq').data.decode())

    def test_form_errors_are_german(self):
        response = self.client.post('/register', data={'username': '', 'email': 'bad'})
        self.assertIn('Dieses Feld wird benötigt.', response.data.decode())

    def test_plural(self):
        with self.app.test_request_context('/?lang=de'):
            self.assertEqual('1 Wort', i18n.plural(1, ('слово', 'слова', 'слів'), ('word', 'words')))
            self.assertEqual('5 Wörter', i18n.plural(5, ('слово', 'слова', 'слів'), ('word', 'words')))

    def test_browser_asking_for_german(self):
        self.client.delete_cookie('lang')
        body = self.client.get('/catalan/', headers={'Accept-Language': 'de-AT,de;q=0.9,en;q=0.8'}).data.decode()
        self.assertIn('<html lang="de"', body)

    def test_catalogue_matches_english(self):
        from flaskblog.i18n.de import MESSAGES as DE
        from flaskblog.i18n.en import MESSAGES as EN
        self.assertEqual([], [key for key in EN if key not in DE])
        self.assertEqual([], [key for key, text in DE.items() if CYRILLIC.search(text)])
        marks = re.compile(r'\{[a-z_0-9]*\}|<[a-z/][^>]*>')
        self.assertEqual([], [key for key in EN
                              if sorted(marks.findall(EN[key])) != sorted(marks.findall(DE[key]))])


class DefaultLanguageTests(AppTestCase):

    def test_english_is_the_default(self):
        self.app.config['DEFAULT_LANGUAGE'] = 'en'
        self.assertIn('<html lang="en"', self.client.get('/catalan/').data.decode())
        polish = {'Accept-Language': 'pl-PL,pl;q=0.9'}
        self.assertIn('<html lang="en"', self.client.get('/catalan/', headers=polish).data.decode())


if __name__ == '__main__':
    unittest.main()
