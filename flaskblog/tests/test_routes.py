# flaskblog/tests/test_routes.py

import unittest

from flaskblog import db
from flaskblog.models import Post
from flaskblog.tests.helpers import AppTestCase


class RouteTests(AppTestCase):

    def test_home_page(self):
        response = self.client.get('/catalan/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('LangWave', response.data.decode())

    def test_lessons_page(self):
        response = self.client.get('/lessons')
        self.assertEqual(response.status_code, 200)
        self.assertIn('LangWave', response.data.decode())

    def test_faq_is_in_the_menu(self):
        self.assertEqual(self.client.get('/faq').status_code, 200)
        self.assertIn('FAQ', self._navbar('/catalan/'))

    def test_faq_can_be_switched_off(self):
        self.app.config['SHOW_FAQ'] = False
        self.assertEqual(self.client.get('/faq').status_code, 404)
        self.assertNotIn('FAQ', self._navbar('/catalan/'))

    def test_faq_explains_how_to_turn_on_sound(self):
        body = self.client.get('/faq').data.decode()
        self.assertIn('id="sound"', body)
        for platform in ('Android', 'iPhone', 'Windows', 'Mac'):
            self.assertIn(platform, body)
        # The phonetics pages and the "no Catalan voice" message link to it.
        self.assertIn('/faq#sound', self.client.get('/phonetics').data.decode())
        self.assertIn('/faq#sound', body[body.index('SPEAK_HINT'):])

    def test_faq_has_contents_and_links_to_every_question(self):
        body = self.client.get('/faq').data.decode()
        self.assertIn('id="faq-toc"', body)
        self.assertIn('href="#sound"', body)
        self.assertIn('id="faqFilter"', body)
        self.assertNotIn('Хто стоїть', body)

    def test_design_can_be_switched_back_to_classic(self):
        body = self.client.get('/catalan/').data.decode()
        self.assertIn('data-design="modern"', body)
        self.assertIn('modern.css', body)
        # No button in the menu; ?design=classic switches one browser.
        self.assertNotIn('designToggle', body)
        self.assertIn('design=(modern|classic)', body)
        self.app.config['DESIGN'] = 'classic'
        self.assertIn('data-design="classic"', self.client.get('/catalan/').data.decode())

    def _navbar(self, url):
        body = self.client.get(url).data.decode()
        return body[body.index('<nav'):body.index('</nav>')]

    def test_menu_has_the_current_sections_only(self):
        for url in ('/catalan/', '/conjugator'):
            navbar = self._navbar(url)
            for present in ('Дієвідміна', 'Словник', 'Граматика', 'Фонетика', 'FAQ'):
                self.assertIn(present, navbar, url)
            for absent in ('Уроки', 'Оголошення', 'Оновлення'):
                self.assertNotIn(absent, navbar, url)

    def test_menu_order_is_grammar_dictionary_conjugator(self):
        navbar = self._navbar('/catalan/')
        positions = [navbar.index(name) for name in ('Граматика', 'Словник', 'Дієвідміна')]
        self.assertEqual(sorted(positions), positions)

    def test_current_section_is_highlighted(self):
        navbar = self._navbar('/grammar')
        grammar_link = navbar[:navbar.index('Граматика')]
        self.assertIn('active', grammar_link[grammar_link.rindex('<a'):])
        conjugator = self._navbar('/conjugator')
        self.assertNotIn('active', conjugator[:conjugator.index('Словник')].split('<a')[-1])

    def test_theme_toggle_and_mobile_viewport(self):
        body = self.client.get('/catalan/').data.decode()
        self.assertIn('id="themeToggle"', body)
        self.assertIn('data-bs-theme', body)
        self.assertIn('name="viewport"', body)
        self.assertIn('bootstrap.bundle.min.js', body)

    def test_the_page_stays_still_under_an_open_menu(self):
        self.assertIn('html.page-locked { overflow: hidden; }',
                      self.client.get('/static/main.css').get_data(as_text=True))
        body = self.client.get('/').get_data(as_text=True)
        self.assertIn("'show.bs.' + kind", body)
        self.assertIn("'hidden.bs.' + kind", body)

    def test_home_page_starts_with_the_grammar_course(self):
        self.assertIn('/grammar', self.client.get('/catalan/').data.decode())

    def test_login_lands_on_the_home_page(self):
        user = self.create_user()
        response = self.client.post(
            '/login', data={'email': user.email, 'password': 'secret'}
        )
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.headers['Location'].endswith('/home'))

    def test_login_leads_back_to_the_language(self):
        user = self.create_user()
        for url in ('/german/', '/catalan/'):
            self.client.get(url)
            response = self.client.post('/login', data={'email': user.email, 'password': 'secret'})
            self.assertTrue(response.headers['Location'].endswith(url), response.headers['Location'])
            self.client.get('/logout')

    def test_conjugator_page(self):
        self.assertEqual(self.client.get('/conjugator').status_code, 200)

    def test_dictionary_page(self):
        self.assertEqual(self.client.get('/dictionary').status_code, 200)

    def test_lesson_page_shows_a_post(self):
        user = self.create_user()
        post = Post(title='Primera lliçó', content='Hola!', author=user)
        db.session.add(post)
        db.session.commit()
        response = self.client.get('/lesson/{}'.format(post.slug))
        self.assertEqual(response.status_code, 200)
        self.assertIn('Primera lli', response.data.decode())

    def test_login_required_pages_redirect(self):
        for url in ('/account', '/lesson/new', '/my-dictionary'):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn('/login', response.headers['Location'], url)


if __name__ == '__main__':
    unittest.main()


class TestSiteTests(AppTestCase):
    """TEST_SITE=True (the laptop's copy): a banner and no indexing."""

    def test_banner_and_noindex(self):
        self.app.config['TEST_SITE'] = True
        response = self.client.get('/grammar')
        self.assertIn('Тестова версія сайту', response.get_data(as_text=True))
        self.assertEqual('noindex, nofollow', response.headers.get('X-Robots-Tag'))

    def test_main_site_unchanged(self):
        response = self.client.get('/grammar')
        self.assertNotIn('Тестова версія сайту', response.get_data(as_text=True))
        self.assertIsNone(response.headers.get('X-Robots-Tag'))
