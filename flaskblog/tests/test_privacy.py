"""The privacy policy (/privacy) and deleting one's account: the policy is
there in every interface language and linked from the footer and the sign
up form; deleting takes the person's own rows and keeps what they gave the
site without their name."""

import re

from flaskblog import db
from flaskblog.main import privacy, terms
from flaskblog.models import TranslationMemory, User, UserAIKey, UserNote, UserWord, Word
from flaskblog.tests.helpers import AppTestCase


class PrivacyPageTests(AppTestCase):

    def test_the_page_in_every_language(self):
        for lang in privacy.BY_LANGUAGE:
            page = self.client.get('/privacy?lang=' + lang).get_data(as_text=True)
            self.assertIn('aepd.es', page, lang)
            self.assertIn('mailto:support@learn-catalan.com', page, lang)
            self.assertIn('/my-dictionary/export.csv', page, lang)
            if lang in ('en', 'fr', 'ca', 'es', 'de'):
                body = page.split('<main', 1)[-1]
                self.assertIsNone(re.search('[а-яіїєґ]', body, re.I), lang)
        self.assertEqual([key for key, _t, _b in privacy.UK], [key for key, _t, _b in privacy.EN])
        for sections in privacy.BY_LANGUAGE.values():
            self.assertEqual(len(privacy.UK), len(sections))

    def test_the_team_without_a_name(self):
        self.app.config['LEGAL_NAME'] = ''
        for lang, team in (('uk', 'команда Learn Catalan'), ('en', 'the Learn Catalan team'),
                           ('es', 'el equipo de Learn Catalan')):
            self.assertIn(team, self.client.get('/privacy?lang=' + lang).get_data(as_text=True))
        self.assertNotIn('Rudyy', self.client.get('/privacy').get_data(as_text=True))

    def test_the_contact_comes_from_the_settings(self):
        self.app.config['CONTACT_EMAIL'] = 'privacy@example.org'
        self.app.config['LEGAL_NAME'] = 'Somebody Else'
        page = self.client.get('/privacy').get_data(as_text=True)
        self.assertIn('privacy@example.org', page)
        self.assertIn('Somebody Else', page)

    def test_linked_from_the_footer_sign_up_and_sitemap(self):
        self.assertIn('href="/privacy"', self.client.get('/').get_data(as_text=True))
        self.assertIn('href="/privacy"', self.client.get('/register').get_data(as_text=True))
        self.assertIn('/privacy', self.client.get('/sitemap.xml').get_data(as_text=True))


class TermsPageTests(AppTestCase):

    def test_the_page_in_every_language(self):
        for lang in terms.BY_LANGUAGE:
            page = self.client.get('/terms?lang=' + lang).get_data(as_text=True)
            self.assertIn('href="/developers"', page, lang)
            self.assertIn('href="/privacy"', page, lang)
            self.assertIn('Learn Catalan', page, lang)
            if lang != 'uk':
                self.assertIsNone(re.search('[а-яіїєґ]', page.split('<main', 1)[-1], re.I), lang)
        keys = [key for key, _t, _b in terms.UK]
        for sections in terms.BY_LANGUAGE.values():
            self.assertEqual(keys, [key for key, _t, _b in sections])

    def test_linked_where_people_agree_and_in_the_sitemap(self):
        self.assertIn('href="/terms"', self.client.get('/').get_data(as_text=True))
        register = self.client.get('/register').get_data(as_text=True)
        self.assertIn('погоджуєтеся з <a href="/terms">умовами користування</a>', register)
        self.assertIn('<a href="/privacy">політикою приватності</a>', register)
        self.assertIn('href="/terms"', self.client.get('/login').get_data(as_text=True))
        self.assertIn('/terms', self.client.get('/sitemap.xml').get_data(as_text=True))


class DeleteAccountTests(AppTestCase):

    def test_deleting_takes_own_rows_and_keeps_contributions_without_the_name(self):
        anna = self.create_user(username='anna')
        word = Word(term='casa', user_id=anna.id)
        db.session.add(word)
        db.session.flush()
        db.session.add_all([
            UserWord(user_id=anna.id, word_id=word.id),
            UserNote(user_id=anna.id, title='t', body='b'),
            UserAIKey(user_id=anna.id, provider='gemini', model='m', sealed_key='x', key_end='abcd'),
            TranslationMemory(source_lang='ca', target_lang='uk', source_key='k', source_text='Hola',
                              target_text='Привіт', created_by=anna.id),
        ])
        db.session.commit()
        other = self.create_user(username='bob')
        self.login_as(anna)
        self.assertIn('Видалити акаунт', self.client.get('/account').get_data(as_text=True))
        # A wrong name changes nothing.
        self.client.post('/account/delete', data={'confirm': 'Anna'})
        self.assertIsNotNone(db.session.get(User, anna.id))
        self.client.post('/account/delete', data={'confirm': 'anna'})
        self.assertIsNone(db.session.get(User, anna.id))
        self.assertEqual(0, UserWord.query.count() + UserNote.query.count() + UserAIKey.query.count())
        self.assertIsNone(Word.query.one().user_id)                  # the word stays, nameless
        self.assertIsNone(TranslationMemory.query.one().created_by)  # so does the translation
        self.assertIsNotNone(db.session.get(User, other.id))
        self.assertEqual(302, self.client.get('/account').status_code)  # logged out

    def test_an_editor_cannot_delete_this_way(self):
        editor = self.create_admin()
        self.login_as(editor)
        self.assertNotIn('Видалити акаунт назавжди', self.client.get('/account').get_data(as_text=True))
        self.client.post('/account/delete', data={'confirm': editor.username})
        self.assertIsNotNone(db.session.get(User, editor.id))

    def test_with_csrf_on(self):
        anna = self.create_user(username='anna')
        self.login_as(anna)
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.client.post('/account/delete', data={'confirm': 'anna'})  # no token: refused
        self.assertIsNotNone(db.session.get(User, anna.id))
        page = self.client.get('/account').get_data(as_text=True)
        token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', page).group(1)
        self.client.post('/account/delete', data={'confirm': 'anna', 'csrf_token': token})
        self.assertIsNone(db.session.get(User, anna.id))
