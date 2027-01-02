import os
import secrets
import warnings


# Set by the hosting platforms; there a missing setting must be an error
# rather than a silent fallback.
HOSTED_MARKERS = ('RENDER', 'RAILWAY_ENVIRONMENT', 'DYNO', 'FLY_APP_NAME')

# Parts still being tried out (the translator, the /text page, the C1/C2
# course, the sections of the other languages): on by default only on the
# test site (TEST_SITE=True). The main site shows them once their variable
# says True (or, on a site with the admin panel, the editor switches them on
# at /admin/features/).
BETA_DEFAULT = 'True' if os.getenv('TEST_SITE', 'False') == 'True' else 'False'

# Local development without any settings: the SQLite file in instance/.
LOCAL_DATABASE_URL = 'sqlite:///learn_catalan.db'


def is_hosted():
    return any(os.getenv(marker) for marker in HOSTED_MARKERS)


def database_url():
    """Database URL from the hosting environment.

    Railway exposes DATABASE_PUBLIC_URL; Render, Heroku and Fly use
    DATABASE_URL. Some of them still hand out the old ``postgres://``
    scheme, which SQLAlchemy no longer accepts. On a developer's machine
    with neither set, the local SQLite database is used.
    """
    url = os.getenv('DATABASE_PUBLIC_URL') or os.getenv('DATABASE_URL')
    if url and url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    if not url and not is_hosted():
        url = LOCAL_DATABASE_URL
    return url


def secret_key():
    """SECRET_KEY from the environment.

    Without one, outside a known host, a random key is made for this run of
    the app: forms and logins work, but nobody can forge a session cookie,
    because the key is never written anywhere. (A fixed fallback key would
    be public, since the code is.) You are logged out when the app restarts.
    """
    key = os.getenv('SECRET_KEY')
    if key or is_hosted():
        return key
    warnings.warn('SECRET_KEY is not set: using a random key for this run only.')
    return secrets.token_hex(32)


class Config:
    # Local db (.bash_profile)
    # SECRET_KEY = os.environ.get('SECRET_KEY') 
    # SQLALCHEMY_DATABASE_URI = os.environ.get('SQLALCHEMY_DATABASE_URI')

    # Production db
    SECRET_KEY = secret_key()
    SQLALCHEMY_DATABASE_URI = database_url()
    # Free hosted databases (Neon, Render) close idle connections; check each
    # pooled connection before use instead of failing the next request.
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}

    #DB_URL = 'postgresql+psycopg2://{user}:{pw}@{url}/{db}'.format(user=POSTGRES_USER, pw=POSTGRES_PW, url=POSTGRES_URL, db=POSTGRES_DB)
    #SQLALCHEMY_DATABASE_URI = DB_URL


    # Photos of notes a user may have read in a day, with their own AI key
    # (flaskblog/notes/scan.py, flaskblog/ai_keys): the site has no key.
    OWN_KEY_PHOTOS_PER_DAY = int(os.getenv('OWN_KEY_PHOTOS_PER_DAY', '200'))
    # Encrypts people's own AI keys; SECRET_KEY when unset. Changing it makes
    # the stored keys unreadable (their owners add them again).
    AI_KEYS_SECRET = os.getenv('AI_KEYS_SECRET')
    # The largest upload (a photo from a phone: up to about 10 MB).
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    # A test copy of the site (the laptop server, with its own database):
    # TEST_SITE=True shows a banner on every page and asks search engines not
    # to index it.
    TEST_SITE = os.getenv('TEST_SITE', 'False') == 'True'

    # The admin panel (/admin/: users, words, grammar, the switches): only on
    # the test site, as everything behind it on the main site rests on one
    # password. ADMIN_PANEL=True turns it on elsewhere (a developer's machine).
    ADMIN_PANEL = os.getenv('ADMIN_PANEL', BETA_DEFAULT) == 'True'

    # The editors' private shelf (/admin/shelf/, test site only): books and
    # recordings under copyright. Next to the code, never inside it.
    PRIVATE_FILES_DIR = os.getenv('PRIVATE_FILES_DIR') or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'private-files')

    # Log in with Telegram (flaskblog/users/telegram_login.py): the id of the
    # bot @langs_app, which is also its Telegram Login client id. Public, like
    # the bot's name; TELEGRAM_BOT_ID= (empty) takes the buttons away.
    TELEGRAM_BOT_ID = os.getenv('TELEGRAM_BOT_ID', '9262856540')

    # The same bot's token (from @BotFather): with it reading reminders can also
    # come in Telegram (flaskblog/reminders/send.py).
    LANGS_BOT_TOKEN = os.getenv('LANGS_BOT_TOKEN')

    # Log in with Google (flaskblog/users/google_login.py): the OAuth client id
    # of the Google Cloud project "langsite" (public: it is in the page);
    # GOOGLE_CLIENT_ID= (empty) takes the buttons away.
    GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID',
                                 '555309864524-tii5p0ofjhsbi3jtj21be6in22ugjrc1.apps.googleusercontent.com')

    # FAQ is shown in the menu; set SHOW_FAQ=False to hide the page.
    SHOW_FAQ = os.getenv('SHOW_FAQ', 'True') == 'True'

    # Look of the site for visitors who have not picked one in the menu:
    # 'modern' (rounded, with a pinned menu) or 'classic' (the earlier look).
    # DESIGN=classic rolls everybody back to the earlier look.
    DESIGN = os.getenv('DESIGN', 'modern')

    # Tags for search engines and link previews, /robots.txt and /sitemap.xml
    # (flaskblog/seo.py). SEO=False brings back the pages as they were before.
    SEO = os.getenv('SEO', 'True') == 'True'
    # Public address of the site for canonical links and the sitemap, e.g.
    # https://learn-catalan.com. Without it the address of the request is used.
    SITE_URL = os.getenv('SITE_URL')

    # One domain for all the language sites (flaskblog/sites.py), e.g.
    # langwave.app: the domain itself shows the language picker,
    # catalan.langwave.app is this site, and one login works on all of them.
    # Without it every address is the Catalan site, as before.
    BASE_DOMAIN = os.getenv('BASE_DOMAIN')

    # Site language for visitors whose browser asks for none of the site's
    # languages (English, Ukrainian, French; Russian gets Ukrainian).
    DEFAULT_LANGUAGE = os.getenv('DEFAULT_LANGUAGE', 'en')

    # Dictionary words show their meanings one by one, each translated
    # (flaskblog/vocabulary/senses.py). SENSES=False shows one translation
    # line per language, as before; nothing in the database changes.
    SENSES = os.getenv('SENSES', 'True') == 'True'

    # /text: paste a Catalan text, click a word for its form, translation and
    # synonyms in that form. READER=False takes the page and its menu item away.
    READER = os.getenv('READER', BETA_DEFAULT) == 'True'
    # A PDF of the visitor's own on /text and /<section>/text
    # (flaskblog/reader/pdf.py). TEXT_PDF=False takes the button away.
    TEXT_PDF = os.getenv('TEXT_PDF', BETA_DEFAULT) == 'True'
    # Lessons and books as PDF (flaskblog/lesson_pdf).
    LESSON_PDF = os.getenv('LESSON_PDF', BETA_DEFAULT) == 'True'

    # /reading: whole works in Catalan (flaskblog/reader/works.py), every word
    # clickable as on /text. READING=False takes the section and its menu
    # item away; it does not depend on READER (the main site has reading
    # without the /text page).
    READING = os.getenv('READING', 'True') == 'True'

    # Dictionary words show how they sound: IPA and Ukrainian letters, from the
    # editor's "Вимова" field, the pronunciation lessons or spelling rules
    # (flaskblog/vocabulary/transcription.py). TRANSCRIPTION=False shows only
    # what an editor typed in, as before.
    TRANSCRIPTION = os.getenv('TRANSCRIPTION', 'True') == 'True'

    # /translator: the site's own translator, Catalan <-> Ukrainian, English,
    # French (flaskblog/translator/engine.py). TRANSLATOR=False takes the page
    # and its menu item away; the translation memory stays in the database.
    TRANSLATOR = os.getenv('TRANSLATOR', BETA_DEFAULT) == 'True'

    # /phonetics/trainer: self-checking practice for the pronunciation lessons
    # (flaskblog/phonetics/trainer.py). PHONETICS_TRAINER=False takes the page
    # and its links away.
    PHONETICS_TRAINER = os.getenv('PHONETICS_TRAINER', 'True') == 'True'

    # /tongue-twisters: Catalan tongue twisters, one sound each
    # (flaskblog/phonetics/twisters.py). TONGUE_TWISTERS=False takes the page,
    # its menu item and the links from the pronunciation lessons away.
    TONGUE_TWISTERS = os.getenv('TONGUE_TWISTERS', BETA_DEFAULT) == 'True'

    # "What did the program hear" under a recording of the learner's voice,
    # recognised in the browser (flaskblog/phonetics/speech.py).
    # SPEECH_CHECK=False takes the button away.
    SPEECH_CHECK = os.getenv('SPEECH_CHECK', BETA_DEFAULT) == 'True'

    # Cards for the words of "My dictionary" (flaskblog/vocabulary/review.py).
    # WORD_REVIEW=False takes the pages and the button away.
    WORD_REVIEW = os.getenv('WORD_REVIEW', BETA_DEFAULT) == 'True'

    # /teachers: teachers sign up, an editor approves them, learners write to
    # them (flaskblog/teachers). TEACHERS=False takes all of it away.
    TEACHERS = os.getenv('TEACHERS', BETA_DEFAULT) == 'True'

    # /c1: the C1/C2 course (flaskblog/course): its programme mapped to the
    # site, frases fetes, opinion article and monologue trainers.
    # COURSE_C1=False takes the pages and the menu item away.
    COURSE_C1 = os.getenv('COURSE_C1', BETA_DEFAULT) == 'True'

    # /assistant: a tutor to talk to, on the visitor's own AI key
    # (flaskblog/assistant). ASSISTANT=False takes the pages and the menu item away.
    ASSISTANT = os.getenv('ASSISTANT', BETA_DEFAULT) == 'True'

    # Dictionary pages show the word's entries from the open DACCO dictionary
    # (flaskblog/vocabulary/dacco.py). DACCO=False hides them; the words
    # imported from it go with `flask vocabulary dacco-import --remove`.
    DACCO = os.getenv('DACCO', 'True') == 'True'

    # The dictionary shows the Catalan words added from Apertium's
    # Spanish-Catalan dictionary (flaskblog/vocabulary/apertium.py), which
    # have a Spanish translation and often nothing else.
    # APERTIUM_WORDS=False hides them; `flask vocabulary apertium-words
    # --remove` deletes them.
    APERTIUM_WORDS = os.getenv('APERTIUM_WORDS', 'True') == 'True'

    # Open API (/api/v1): requests a minute per client address; 0 = no limit.
    # The sections of the other languages (/english, /spanish...; flaskblog/langsites).
    # LANGUAGE_SECTIONS=False leaves only the Catalan site: the sections answer
    # 404 and leave the pickers and the sitemap; the editor still sees them.
    LANGUAGE_SECTIONS = os.getenv('LANGUAGE_SECTIONS', BETA_DEFAULT) == 'True'
    API_RATE_LIMIT = int(os.getenv('API_RATE_LIMIT', '120'))

    # The site's mailbox (password reset, email confirmation): any SMTP
    # service, e.g. smtp.gmail.com with an app password, or Brevo.
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp-mail.outlook.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '587'))
    MAIL_USE_TLS = True
    MAIL_TIMEOUT = 10  # seconds for a mail server that does not answer (flaskblog/mailer.py)
    MAIL_USERNAME = os.environ.get('EMAIL_USER')
    MAIL_PASSWORD = os.environ.get('EMAIL_PASS')
    # The From address: MAIL_SENDER, else the mailbox itself.
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_SENDER') or os.environ.get('EMAIL_USER')

    # Who runs the site and where to write, for the privacy policy (/privacy).
    # Without LEGAL_NAME the policy names the project's team, not a person.
    LEGAL_NAME = os.getenv('LEGAL_NAME', '')
    CONTACT_EMAIL = os.getenv('CONTACT_EMAIL', 'support@learn-catalan.com')

    # A new account opens only after its email is confirmed by a link in a
    # letter (flaskblog/users/email_confirm.py). On by default once the site
    # can send mail (EMAIL_USER set): without a mailbox nobody could confirm.
    EMAIL_CONFIRMATION = os.getenv('EMAIL_CONFIRMATION',
                                   'True' if os.environ.get('EMAIL_USER') else 'False') == 'True'

class TestConfig(Config):
    """Configuration for the test suite.

    Uses an in-memory database so tests never touch the real one, and
    turns off CSRF and outgoing mail.
    """

    TESTING = True
    SECRET_KEY = 'test-secret-key'
    SQLALCHEMY_DATABASE_URI = os.getenv('TEST_DATABASE_URI', 'sqlite:///:memory:')
    WTF_CSRF_ENABLED = False
    LANGS_BOT_TOKEN = None
    MAIL_SUPPRESS_SEND = True
    MAIL_DEFAULT_SENDER = 'site@example.com'
    EMAIL_CONFIRMATION = False  # its own tests switch it on
    SHOW_FAQ = True
    DESIGN = 'modern'
    SEO = True
    SENSES = True
    READER = True
    TEXT_PDF = True
    LESSON_PDF = True
    READING = True
    TRANSLATOR = True
    PHONETICS_TRAINER = True
    TONGUE_TWISTERS = True
    SPEECH_CHECK = True
    WORD_REVIEW = True
    TEACHERS = True
    ADMIN_PANEL = True
    COURSE_C1 = True
    ASSISTANT = True
    DACCO = True
    APERTIUM_WORDS = True
    TRANSCRIPTION = True
    LANGUAGE_SECTIONS = True
    SITE_URL = None
    BASE_DOMAIN = None
    # The suite was written against the Ukrainian pages.
    DEFAULT_LANGUAGE = 'uk'
