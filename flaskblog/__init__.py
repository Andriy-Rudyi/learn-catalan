import hashlib
import os

from flask import Flask, Response, request
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_ckeditor import CKEditor
from flaskblog.config import Config
from flaskblog.mailer import SiteMail
from flask_migrate import Migrate




db = SQLAlchemy()
#app._context().push()
bcrypt = Bcrypt()
login_manager = LoginManager()
login_manager.login_view = 'users.login'
login_manager.login_message_category = 'info'
login_manager.login_message = 'Увійдіть, щоб відкрити цю сторінку.'

mail = SiteMail()
ckeditor = CKEditor()
migrate = Migrate()

def _keep_search_path(app):
    """On PostgreSQL, set search_path to public whenever a connection is
    taken from the pool. Behind Neon's connection pooler (PgBouncer,
    transaction mode) a session setting of another client stays on the
    server connection: pg_dump sets search_path to '' and once left every
    query of the site failing with 'relation "word" does not exist'."""
    from sqlalchemy import event

    uri = app.config.get('SQLALCHEMY_DATABASE_URI') or ''
    if not uri.startswith('postgres'):
        return
    with app.app_context():
        engine = db.engine

    @event.listens_for(engine, 'checkout')
    def set_search_path(dbapi_connection, _record, _proxy):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute('SET search_path TO public')
        finally:
            cursor.close()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    _keep_search_path(app)
    #app._context().push()
    bcrypt.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    ckeditor.init_app(app)
    migrate.init_app(app, db)

    from flaskblog.reminders import send as reminders_send

    @app.before_request
    def healthz():
        """/healthz for keep-alive pings: it answers before anything else and
        never opens the database itself."""
        if request.path == '/healthz':
            reminders_send.start(app)
            return Response('ok\n', mimetype='text/plain')

    versions = {}

    @app.url_defaults
    def static_version(endpoint, values):
        """/static/main.css?v=<hash of the file>: a browser that kept an old
        or broken copy (Telegram's view on an iPhone showed the pages without
        main.css) fetches the file again as soon as it changes."""
        filename = values.get('filename')
        if endpoint != 'static' or not filename or 'v' in values:
            return
        path = os.path.join(app.static_folder, filename)
        try:
            stamp = os.stat(path).st_mtime_ns
        except OSError:
            return
        if versions.get(filename, (None,))[0] != stamp:
            with open(path, 'rb') as handle:
                versions[filename] = (stamp, hashlib.md5(handle.read(), usedforsecurity=False).hexdigest()[:10])
        values['v'] = versions[filename][1]

    from flaskblog import security
    security.init_app(app)

    from flaskblog import features
    features.init_app(app)

    from flaskblog import i18n
    i18n.init_app(app)
    login_manager.localize_callback = i18n.gettext

    from flaskblog import sites
    sites.init_app(app)

    from flaskblog import seo
    seo.init_app(app)

    from flaskblog import api
    api.init_app(app)
    
    from flaskblog.admin.routes import admin_bp, init_admin
    if app.config.get('ADMIN_PANEL'):
        init_admin(app)
    # with app.app_context():
    #     # Create database tables if they do not exist
    #     db.create_all()

    from flaskblog.users.routes import users
    from flaskblog.posts.routes import posts
    from flaskblog.main.routes import main
    from flaskblog.errors.handler import errors
    from flaskblog.grammar.routes import grammar
    from flaskblog.phonetics.routes import phonetics
    from flaskblog.vocabulary.routes import vocabulary
    from flaskblog.translate.routes import translate
    from flaskblog.reader.progress import reading_progress
    from flaskblog.reader.routes import reader
    from flaskblog.reader.messages import reading_messages
    from flaskblog.reader.pairs import reading_pairs
    from flaskblog.reminders.routes import reminders
    from flaskblog.translator.routes import translator
    from flaskblog.course.routes import course
    from flaskblog.langsites.routes import langsites
    from flaskblog.audiobooks import audio_files
    from flaskblog.notes.books import book_notes
    from flaskblog.notes.routes import notes
    from flaskblog.ai_keys.routes import ai_keys
    from flaskblog.assistant.routes import assistant
    from flaskblog.telegram import telegram
    from flaskblog.lesson_pdf import lesson_pdf
    from flaskblog.suggestions.routes import suggestions
    from flaskblog.teachers.routes import teachers
    app.register_blueprint(users)
    app.register_blueprint(posts)
    app.register_blueprint(main)
    app.register_blueprint(errors)
    app.register_blueprint(admin_bp)
    app.register_blueprint(vocabulary)
    app.register_blueprint(grammar)
    app.register_blueprint(phonetics)
    app.register_blueprint(translate)
    app.register_blueprint(reader)
    app.register_blueprint(reading_progress)
    app.register_blueprint(reading_pairs)
    app.register_blueprint(reading_messages)
    app.register_blueprint(reminders)
    app.register_blueprint(translator)
    app.register_blueprint(course)
    app.register_blueprint(langsites)
    app.register_blueprint(audio_files)
    app.register_blueprint(notes)
    app.register_blueprint(book_notes)
    app.register_blueprint(ai_keys)
    app.register_blueprint(assistant)
    app.register_blueprint(telegram)
    app.register_blueprint(lesson_pdf)
    app.register_blueprint(suggestions)
    app.register_blueprint(teachers)

    from flaskblog.conjugation.cli import conjugation_cli
    from flaskblog.grammar.cli import grammar_cli
    from flaskblog.vocabulary.cli import vocabulary_cli
    from flaskblog.translate.cli import translations_cli
    from flaskblog.langsites.cli import langsites_cli
    from flaskblog.translator.cli import translator_cli
    app.cli.add_command(conjugation_cli)
    app.cli.add_command(grammar_cli)
    app.cli.add_command(vocabulary_cli)
    app.cli.add_command(translations_cli)
    app.cli.add_command(langsites_cli)
    app.cli.add_command(translator_cli)

    return app