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
        home = self.client.get('/').get_data(as_text=True)
        self.assertNotIn('href="/translator"', home)
        sitemap = self.client.get('/sitemap.xml', headers={'Accept-Encoding': ''}).get_data(as_text=True)
        self.assertNotIn('/translator<', sitemap)
        # Back to the setting: the row goes.
        self._switch('translator', 'setting')
        self.assertEqual(0, FeatureFlag.query.count())
        self.assertEqual(200, self.client.get('/translator').status_code)
        self.assertIn('href="/translator"', self.client.get('/').get_data(as_text=True))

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
            self.assertEqual(200, self.client.get('/').status_code)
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
