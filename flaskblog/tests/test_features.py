# flaskblog/tests/test_features.py
"""The editor's switches (flaskblog/features.py, /admin/features/), and the
admin panel as a whole: every page of it renders."""

from flaskblog import db, features
from flaskblog.models import FeatureFlag
from flaskblog.tests.helpers import AppTestCase


class FeatureSwitchTests(AppTestCase):

    def setUp(self):
        super().setUp()
        self.admin = self.create_admin()
        self.login_as(self.admin)

    def _switch(self, key, state):
        return self.client.post('/admin/features/', data={'key': key, 'state': state})

    def test_the_setting_applies_without_a_switch(self):
        with self.app.test_request_context():
            self.assertTrue(features.enabled('translator'))
            self.app.config['TRANSLATOR'] = False
            self.assertFalse(features.enabled('translator'))

    def test_switching_the_translator_off_and_back(self):
        self.assertEqual(200, self.client.get('/translator').status_code)
        response = self._switch('translator', 'off')
        self.assertEqual(302, response.status_code)
        row = FeatureFlag.query.one()
        self.assertEqual(('translator', False, self.admin.id), (row.key, row.enabled, row.updated_by_id))
        # The page, its menu item and its sitemap entry go together.
        self.assertEqual(404, self.client.get('/translator').status_code)
        self.assertEqual(404, self.client.post('/translator/run', json={'text': 'hola'}).status_code)
        home = self.client.get('/catalan/').get_data(as_text=True)
        self.assertNotIn('href="/translator"', home)
        sitemap = self.client.get('/sitemap.xml', headers={'Accept-Encoding': ''}).get_data(as_text=True)
        self.assertNotIn('/translator<', sitemap)
        # Back to the setting: the row goes.
        self._switch('translator', 'setting')
        self.assertEqual(0, FeatureFlag.query.count())
        self.assertEqual(200, self.client.get('/translator').status_code)
        self.assertIn('href="/translator"', self.client.get('/catalan/').get_data(as_text=True))

    def test_a_switch_beats_the_setting(self):
        self.app.config['COURSE_C1'] = False
        self.assertEqual(404, self.client.get('/c1').status_code)
        self._switch('course_c1', 'on')
        self.assertEqual(200, self.client.get('/c1').status_code)

    def test_dictionary_sources(self):
        """DACCO and Apertium words leave the dictionary with their switch."""
        from flaskblog.models import Word
        db.session.add(Word(term='zzdacco', slug='zzdacco', translation='x', source='dacco'))
        db.session.commit()
        self.assertEqual(200, self.client.get('/dictionary/zzdacco').status_code)
        self._switch('dacco', 'off')
        self.assertEqual(404, self.client.get('/dictionary/zzdacco').status_code)

    def test_the_admin_page(self):
        self._switch('faq', 'off')
        page = self.client.get('/admin/features/').get_data(as_text=True)
        self.assertIn('Перемикачі', page)
        self.assertIn('SHOW_FAQ=True', page)  # the setting, overridden
        self.assertIn('вимкнено', page)
        self.assertIn(self.admin.username, page)  # who changed it

    def test_bad_requests(self):
        self.assertEqual(400, self._switch('nothing', 'off').status_code)
        self.assertEqual(400, self._switch('faq', 'maybe').status_code)

    def test_only_the_editor(self):
        self.client.get('/logout')
        self.assertEqual(403, self.client.get('/admin/features/').status_code)
        user = self.create_user('someone')
        self.login_as(user)
        self.assertEqual(403, self.client.get('/admin/features/').status_code)
        self.assertEqual(403, self._switch('faq', 'off').status_code)
        self.assertEqual(0, FeatureFlag.query.count())

    def test_an_unreadable_table_leaves_the_settings(self):
        FeatureFlag.__table__.drop(db.engine)
        try:
            self.assertEqual(200, self.client.get('/translator').status_code)
            self.assertEqual(200, self.client.get('/catalan/').status_code)
        finally:
            FeatureFlag.__table__.create(db.engine)

    def test_overrides_are_cached_and_forgotten(self):
        self.app.testing = False
        try:
            with self.app.test_request_context():
                self.assertTrue(features.enabled('faq'))
                db.session.add(FeatureFlag(key='faq', enabled=False))
                db.session.commit()
                self.assertTrue(features.enabled('faq'))  # the cached answer
                features.forget()
                self.assertFalse(features.enabled('faq'))
        finally:
            self.app.testing = True


class AdminPagesTests(AppTestCase):
    """Every admin page renders (the restyle of 6 December broke them)."""

    def test_every_view(self):
        from flask_admin.contrib.sqla import ModelView
        admin_user = self.create_admin()
        self.login_as(admin_user)
        extension = self.app.extensions['admin'][0]
        checked = 0
        for view in extension._views:
            with self.app.test_request_context():
                url = view.get_url('{}.index'.format(view.endpoint) if not isinstance(view, ModelView)
                                   else '{}.index_view'.format(view.endpoint))
            response = self.client.get(url)
            self.assertEqual(200, response.status_code, url)
            self.assertIn('admin.css', response.get_data(as_text=True), url)
            if isinstance(view, ModelView) and view.can_create:
                with self.app.test_request_context():
                    new = view.get_url('{}.create_view'.format(view.endpoint))
                page = self.client.get(new).get_data(as_text=True)
                self.assertIn('<form', page, new)
                self.assertGreater(page.count('name="'), 2, new)  # the model's fields are there
            checked += 1
        self.assertGreater(checked, 10)
        # An edit page with its fields.
        page = self.client.get('/admin/user/edit/?id={}'.format(admin_user.id)).get_data(as_text=True)
        self.assertIn('name="username"', page)


class CsrfOnTests(AppTestCase):
    """With CSRF checks on, as on the real sites: the pages that post without
    a form token keep working, and the switches need the token."""

    def setUp(self):
        super().setUp()
        self.app.config['WTF_CSRF_ENABLED'] = True

    def tearDown(self):
        self.app.config['WTF_CSRF_ENABLED'] = False
        super().tearDown()

    def test_pages_posting_without_a_token(self):
        self.assertEqual(200, self.client.post('/conjugator', data={'verb': 'anar'}).status_code)
        response = self.client.post('/translator/run', json={'text': 'hola', 'source': 'ca', 'target': 'uk'})
        self.assertNotEqual(400, response.status_code)

    def test_switch_without_a_token(self):
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.login_as(self.create_admin())
        self.app.config['WTF_CSRF_ENABLED'] = True
        response = self.client.post('/admin/features/', data={'key': 'faq', 'state': 'off'})
        self.assertEqual(302, response.status_code)
        self.assertEqual(0, FeatureFlag.query.count())
        self.assertIn('форма застаріла', self.client.get('/admin/features/').get_data(as_text=True))


class MainSiteDefaultsTests(AppTestCase):
    """The main site (no TEST_SITE): the parts still in beta are off unless
    their variable or a switch says otherwise; the test site has them on."""

    def _config(self, **environ):
        import importlib.util
        import os
        from unittest import mock
        spec = importlib.util.spec_from_file_location('config_copy', os.path.join(
            os.path.dirname(features.__file__), 'config.py'))
        module = importlib.util.module_from_spec(spec)
        names = ('TEST_SITE', 'TRANSLATOR', 'READER', 'COURSE_C1', 'LANGUAGE_SECTIONS', 'READING', 'WORD_REVIEW',
                 'TONGUE_TWISTERS', 'SPEECH_CHECK', 'ASSISTANT', 'TEACHERS', 'ADMIN_PANEL')
        clean = {key: value for key, value in os.environ.items() if key not in names}
        with mock.patch.dict(os.environ, dict(clean, **environ), clear=True):
            spec.loader.exec_module(module)
        return module.Config

    def test_beta_parts_off_on_the_main_site(self):
        main = self._config()
        self.assertEqual((False, False, False, False),
                         (main.TRANSLATOR, main.READER, main.COURSE_C1, main.LANGUAGE_SECTIONS))
        self.assertTrue(main.READING)
        self.assertTrue(main.PHONETICS_TRAINER)
        self.assertFalse(main.WORD_REVIEW)
        self.assertFalse(main.TONGUE_TWISTERS)
        self.assertFalse(main.SPEECH_CHECK)
        self.assertFalse(main.ASSISTANT)
        self.assertFalse(main.TEACHERS)
        test = self._config(TEST_SITE='True')
        self.assertTrue(test.WORD_REVIEW)
        self.assertTrue(test.TONGUE_TWISTERS)
        self.assertTrue(test.SPEECH_CHECK)
        self.assertTrue(test.ASSISTANT)
        self.assertTrue(test.TEACHERS)
        self.assertEqual((True, True, True, True),
                         (test.TRANSLATOR, test.READER, test.COURSE_C1, test.LANGUAGE_SECTIONS))
        self.assertTrue(self._config(TRANSLATOR='True').TRANSLATOR)  # a variable still wins

    def test_no_admin_panel_on_the_main_site(self):
        """/admin/ answers 404 on the main site, to the editor as well: the
        users' email addresses and every switch rested on one password."""
        self.assertFalse(self._config().ADMIN_PANEL)
        self.assertTrue(self._config(TEST_SITE='True').ADMIN_PANEL)
        self.assertTrue(self._config(ADMIN_PANEL='True').ADMIN_PANEL)

        from flaskblog import create_app, db
        from flaskblog.config import TestConfig

        class MainSite(TestConfig):
            ADMIN_PANEL = False

        app = create_app(MainSite)
        self.assertNotIn('admin', app.extensions)
        client = app.test_client()
        with app.app_context():
            db.create_all()
            editor = self.create_admin()
            client.post('/login', data={'email': editor.email, 'password': 'secret'})
            self.assertIn('Вийти', client.get('/catalan/').get_data(as_text=True))  # logged in as the editor
            for url in ('/admin/', '/admin/features/', '/admin/user/'):
                self.assertEqual(404, client.get(url).status_code, url)
            db.session.remove()
            db.drop_all()

    def test_main_site_pages(self):
        for name in ('TRANSLATOR', 'READER', 'COURSE_C1', 'LANGUAGE_SECTIONS'):
            self.app.config[name] = False
        for url in ('/translator', '/text', '/c1', '/english/', '/english/dictionary'):
            self.assertEqual(404, self.client.get(url).status_code, url)
        self.assertEqual(200, self.client.get('/reading').status_code)
        home = self.client.get('/').get_data(as_text=True)
        for gone in ('href="/translator"', 'href="/text"', 'href="/c1"', '/english/'):
            self.assertNotIn(gone, home)
        self.assertIn('href="/reading"', home)
        # Reading and the pronunciation trainer are no longer marked Beta.
        self.assertNotIn('Beta', self.client.get('/reading').get_data(as_text=True).split('<main')[-1])
        self.assertNotIn('Beta', self.client.get('/phonetics').get_data(as_text=True).split('<main')[-1])
        # The editor still sees a hidden section.
        self.login_as(self.create_admin())
        self.assertEqual(200, self.client.get('/english/').status_code)
