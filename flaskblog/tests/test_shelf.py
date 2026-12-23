# flaskblog/tests/test_shelf.py
"""The editors' private shelf (flaskblog/admin/shelf_view.py): books under
copyright, on the test site only and for the editors only."""

import io
import os
import re
import shutil
import tempfile
import unittest
import unittest.mock
import zipfile

from flaskblog import create_app, db
from flaskblog.config import Config, TestConfig
from flaskblog.tests.helpers import AppTestCase

BOOK = b'%PDF-1.4 a book under copyright'


class ShelfCase(AppTestCase):
    """A test site with an empty shelf."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)

        class TestSite(TestConfig):
            TEST_SITE = True
            PRIVATE_FILES_DIR = self.folder

        from flaskblog import security
        security.reset_attempts()
        self.app = create_app(TestSite)
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()
        from flaskblog.admin import shelf_view
        # The room on the machine that runs the tests does not matter here.
        for name in ('KEEP_FREE', 'KEEP_FREE_SHARE'):
            patcher = unittest.mock.patch.object(shelf_view, name, 0)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _send(self, name, data, folder='', offset=0, total=None, **extra):
        return self.client.post('/admin/shelf/upload', data=dict({
            'name': name, 'folder': folder, 'offset': str(offset), 'modified': '1',
            'total': str(len(data) if total is None else total), 'chunk': (io.BytesIO(data), 'chunk')}, **extra))

    @staticmethod
    def _zip(files):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w') as bundle:
            for name, data in files.items():
                bundle.writestr(name, data)
        return out.getvalue()


class ShelfTests(ShelfCase):

    def test_editors_only(self):
        self.login_as(self.create_admin())
        self.assertTrue(self._send('Livre.pdf', BOOK, folder='A1').get_json()['done'])
        url = '/admin/shelf/file/A1/Livre.pdf'
        response = self.client.get(url)
        self.assertEqual((200, BOOK), (response.status_code, response.data))
        self.assertEqual('application/pdf', response.mimetype)
        self.assertIn('private', response.headers['Cache-Control'])
        self.assertIn('noindex', response.headers['X-Robots-Tag'])
        response.close()
        self.assertIn(url, self.client.get('/admin/shelf/').get_data(as_text=True))
        self.client.get('/logout')
        for person in (None, self.create_user('reader')):
            if person:
                self.login_as(person)
            for address in ('/admin/shelf/', url):
                response = self.client.get(address)
                self.assertEqual(403, response.status_code, address)
                self.assertNotIn(BOOK, response.data)
            self.assertEqual(403, self._send('B.pdf', BOOK).status_code)
            self.assertEqual(403, self.client.post('/admin/shelf/delete', data={'path': 'A1'}).status_code)
        self.assertTrue(os.path.exists(os.path.join(self.folder, 'A1', 'Livre.pdf')))

    def test_a_file_in_pieces_goes_on_after_a_break(self):
        self.login_as(self.create_admin())
        first = self._send('Livre.pdf', BOOK[:10], total=len(BOOK)).get_json()
        self.assertEqual((10, False), (first['received'], first['done']))
        # Not shown while unfinished; the page starts again and is told where to go on from.
        self.assertNotIn('Livre', self.client.get('/admin/shelf/').get_data(as_text=True))
        self.assertEqual(10, self._send('Livre.pdf', BOOK[:10], total=len(BOOK)).get_json()['received'])
        self.assertTrue(self._send('Livre.pdf', BOOK[10:], offset=10, total=len(BOOK)).get_json()['done'])
        with open(os.path.join(self.folder, 'Livre', 'Livre.pdf'), 'rb') as handle:
            self.assertEqual(BOOK, handle.read())

    def test_an_archive_is_unpacked(self):
        self.login_as(self.create_admin())
        archive = self._zip({'débutant/Audio/Track 10.mp3': b'ten', 'débutant/Audio/Track 2.mp3': b'two',
                             'débutant/Livre.pdf': BOOK, 'débutant/run.exe': b'no',
                             '__MACOSX/débutant/._Livre.pdf': b'no', '../../out.pdf': b'no'})
        answer = self._send('débutant.zip', archive).get_json()
        self.assertEqual((True, 3), (answer['done'], answer['files']))
        page = self.client.get('/admin/shelf/').get_data(as_text=True)
        self.assertLess(page.index('>Track 2.mp3<'), page.index('>Track 10.mp3<'))
        self.assertEqual(2, page.count('<audio'))
        self.assertNotIn('run.exe', page)
        # Audio can be wound forward: a part of the file.
        response = self.client.get('/admin/shelf/file/débutant/Audio/Track 10.mp3', headers={'Range': 'bytes=1-2'})
        self.assertEqual((206, b'en'), (response.status_code, response.data))
        response.close()
        self.assertEqual([], os.listdir(os.path.join(self.folder, '.uploads')))

    def test_what_is_refused(self):
        self.login_as(self.create_admin())
        for name, data in (('page.html', b'<script>'), ('x.svg', b'<svg>'), ('a.zip', b'not a zip'),
                           ('b.zip', self._zip({'a.txt': b'text'})), ('.pdf', BOOK)):
            response = self._send(name, data)
            self.assertEqual(400, response.status_code, name)
            self.assertTrue(response.get_json()['error'])
        with unittest.mock.patch('flaskblog.admin.shelf_view.KEEP_FREE_SHARE', 1):
            self.assertIn('замало місця', self._send('Livre.pdf', BOOK).get_json()['error'])
        self.assertTrue(self._send('../../Livre.pdf', BOOK, folder='../..').get_json()['done'])
        self.assertEqual(['.uploads', 'Livre'], sorted(os.listdir(self.folder)))
        with open(os.path.join(self.folder, '.uploads', 'half.pdf'), 'wb') as handle:
            handle.write(b'half')
        for path in ('../config.py', '%2e%2e/config.py', '.uploads/half.pdf', 'Livre', 'none.pdf'):
            self.assertIn(self.client.get('/admin/shelf/file/' + path).status_code, (308, 404), path)

    def test_delete(self):
        self.login_as(self.create_admin())
        self._send('A.pdf', BOOK, folder='Livres')
        self._send('B.pdf', BOOK, folder='Livres')
        self.client.post('/admin/shelf/delete', data={'path': 'Livres/A.pdf'})
        self.assertEqual(['B.pdf'], os.listdir(os.path.join(self.folder, 'Livres')))
        for path in ('', '..', '.uploads', 'Livres/..'):
            self.assertEqual(404, self.client.post('/admin/shelf/delete', data={'path': path}).status_code, path)
        self.client.post('/admin/shelf/delete', data={'path': 'Livres'})
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'Livres')))

    def test_with_csrf(self):
        self.login_as(self.create_admin())
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(400, self._send('Livre.pdf', BOOK).status_code)
        page = self.client.get('/admin/shelf/').get_data(as_text=True)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
        answer = self._send('Livre.pdf', BOOK, csrf_token=token).get_json()
        self.assertTrue(answer['done'])
        self.client.post('/admin/shelf/delete', data={'path': 'Livre'})
        self.assertTrue(os.path.exists(os.path.join(self.folder, 'Livre')))
        self.client.post('/admin/shelf/delete', data={'path': 'Livre', 'csrf_token': answer['csrf_token']})
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'Livre')))


class NoShelfTests(AppTestCase):

    def test_not_on_the_main_site_even_with_the_admin_panel(self):
        self.assertTrue(self.app.config['ADMIN_PANEL'])
        self.login_as(self.create_admin())
        self.assertEqual(404, self.client.get('/admin/shelf/').status_code)
        self.assertNotIn('/admin/shelf/', self.client.get('/admin/').get_data(as_text=True))

    def test_the_folder_is_outside_the_code(self):
        code = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if not os.getenv('PRIVATE_FILES_DIR'):
            self.assertFalse(Config.PRIVATE_FILES_DIR.startswith(code + os.sep))


if __name__ == '__main__':
    unittest.main()
