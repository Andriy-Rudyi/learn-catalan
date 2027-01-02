from datetime import datetime
from itsdangerous.url_safe import URLSafeTimedSerializer as Serializer
from flask import current_app
from flaskblog import db, login_manager
from flaskblog.admin.panel import PanelView
from flaskblog.i18n import content_language, get_locale, gettext
from flaskblog.languages import CODES as LANGUAGE_CODES, SOURCE, fallback_chain
from flaskblog.permissions import is_admin
from flask_login import UserMixin
from slugify import slugify
from sqlalchemy import event
from sqlalchemy.orm import attribute_keyed_dict, declared_attr
import json

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# The confirmation date of the accounts made before email confirmation:
# their address was accepted as typed (the migration that added the column).
EMAIL_ACCEPTED = datetime(1970, 1, 1)

# An account made with Telegram has no email: it gets tg<id>@ this reserved
# domain (RFC 2606) until its owner gives one.
TELEGRAM_EMAIL_DOMAIN = 'telegram.invalid'


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    image_file = db.Column(db.String(20), nullable=False, default='default.jpg')
    password = db.Column(db.String(60), nullable=False)
    # Set when the account logs in with Telegram (flaskblog/users/telegram_login.py).
    telegram_id = db.Column(db.BigInteger, unique=True, index=True)
    # Set when the account logs in with Google (flaskblog/users/google_login.py).
    google_id = db.Column(db.String(255), unique=True, index=True)
    # When the email was confirmed by the link in a letter (EMAIL_CONFIRMATION);
    # accounts older than that get EMAIL_ACCEPTED. An address typed on the
    # account page waits in email_pending until its link is opened.
    email_confirmed_at = db.Column(db.DateTime, nullable=True)
    email_pending = db.Column(db.String(120), nullable=True)
    posts = db.relationship('Post', backref='author', lazy=True, cascade="all, delete-orphan")
    comments = db.relationship('Comment', backref='author', lazy=True, cascade="all, delete-orphan")
    saved_words = db.relationship('UserWord', backref='owner', lazy=True, cascade="all, delete-orphan")
    notes = db.relationship('UserNote', backref='owner', lazy=True, cascade="all, delete-orphan")
    ai_keys = db.relationship('UserAIKey', backref='owner', lazy=True, cascade="all, delete-orphan",
                              order_by='UserAIKey.id')

    @property
    def has_email(self):
        """False for an account made with Telegram that has no address yet."""
        return not (self.email or '').endswith('@' + TELEGRAM_EMAIL_DOMAIN)

    def get_reset_token(self):
        s = Serializer(current_app.config['SECRET_KEY'])
        return s.dumps({'user_id': self.id})

    @staticmethod
    def verify_reset_token(token):
        s = Serializer(current_app.config['SECRET_KEY'])
        try:
            user_id = s.loads(token, max_age=1800)['user_id']
        except:
            return None
        return User.query.get(user_id)

    def __repr__(self):
        return f"User('{self.username}', '{self.email}', '{self.image_file}')"
    
    def __str__(self):
        return f"{self.id}. {self.username}"
    
class UserView(PanelView):
    # An account is made on the site only: a password typed here would be
    # stored as it is, and nobody could log in with it. What belongs to the
    # person (words, notes, keys) is not in the form: a slip there deletes it.
    can_create = False
    column_list = ['username', 'email', 'email_confirmed_at', 'telegram_id', 'google_id']
    column_searchable_list = ['username', 'email']
    column_default_sort = ('id', True)
    column_formatters = {'email_confirmed_at': lambda view, context, user, name: (
        gettext('без перевірки') if user.email_confirmed_at == EMAIL_ACCEPTED
        else view.show_date(user.email_confirmed_at))}
    form_columns = ['username', 'email', 'email_confirmed_at', 'email_pending', 'image_file',
                    'telegram_id', 'google_id']

    def is_accessible(self):
        return is_admin()
    
class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    date_posted = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comments = db.relationship('Comment', backref='post', lazy=True, cascade="all, delete-orphan")
    slug = db.Column(db.String(100), unique=True, nullable=False)
    video_links = db.Column(db.Text, nullable=True)

    def __init__(self, *args, **kwargs):
        super(Post, self).__init__(*args, **kwargs)
        if not self.slug:
            self.slug = slugify(self.title)

    def set_video_links(self, links):
        self.video_links = json.dumps(links)

    def get_video_links(self):
        if self.video_links:
            return json.loads(self.video_links)
        return []

    def __repr__(self):
        return f"User('{self.title}', '{self.date_posted}')"

    def __str__(self):
        return self.title


class PostView(PanelView):
    form_columns = ['title', 'content', 'author', 'video_links']
    form_ajax_refs = {'author': {'fields': ['username'], 'page_size': 20}}
    column_list = ['title', 'author', 'date_posted']
    column_searchable_list = ['title']
    column_default_sort = ('date_posted', True)

    def is_accessible(self):
        return is_admin()

    def on_model_change(self, form, model, is_created):
        # Flask-Admin makes the record without Post.__init__.
        if not model.slug and model.title:
            model.slug = slugify(model.title)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(250), nullable=False)
    date_posted = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete="CASCADE"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id', ondelete="CASCADE"), nullable=False)

class CommentView(PanelView):
    form_columns = ['text', 'date_posted', 'author', 'post']
    form_ajax_refs = {'author': {'fields': ['username'], 'page_size': 20},
                      'post': {'fields': ['title'], 'page_size': 20}}
    column_list = ['text', 'author', 'post', 'date_posted']
    column_searchable_list = ['text']
    column_default_sort = ('date_posted', True)

    def is_accessible(self):
        return is_admin()
    
class Update(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    date_posted = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    content = db.Column(db.Text, nullable=False)

class UpdateView(PanelView):
    form_columns = ['title', 'content']
    column_list = ['title', 'date_posted']

    column_default_sort = ('date_posted', True)

    def is_accessible(self):
        return is_admin()
    
class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    date_posted = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    content = db.Column(db.Text, nullable=False)

class AnnouncementView(PanelView):
    form_columns = ['title', 'content']
    column_list = ['title', 'date_posted']

    def is_accessible(self):
        return is_admin()

class Word(db.Model):
    """A Catalan entry of the shared dictionary.

    Everything about the Catalan word lives here; its translation, example
    and notes in each language are WordTranslation rows (``word.translations``
    is a dict by language code). ``translation``, ``example_uk``, ``notes``
    and the ``*_en`` attributes read and write the Ukrainian and English rows,
    as the columns of the same names did before.
    """

    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(100), nullable=False, index=True)
    # The term without accents, for the search (vocabulary/plain.py); kept
    # in step with ``term`` by _keep_term_plain below.
    term_plain = db.Column(db.String(100), nullable=True, index=True)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    part_of_speech = db.Column(db.String(20), nullable=True, index=True)
    gender = db.Column(db.String(10), nullable=True)
    pronunciation = db.Column(db.String(100), nullable=True)
    topic = db.Column(db.String(50), nullable=True, index=True)
    level = db.Column(db.String(5), nullable=True, index=True)
    example_ca = db.Column(db.String(255), nullable=True)
    # Not used in Central Catalan: comma-separated codes from
    # flaskblog.vocabulary.varieties ("valencian,balearic"), and where the mark
    # comes from ("review", "wiktionary-en", "wiktionary-ca", "manual").
    variety = db.Column(db.String(80), nullable=True, index=True)
    variety_source = db.Column(db.String(20), nullable=True)
    # Where the word came from: None for words written for the site,
    # 'dacco' for words imported from DACCO (flaskblog/vocabulary/dacco.py).
    source = db.Column(db.String(20), nullable=True, index=True)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    added_by = db.relationship('User', backref='added_words')
    saved_by = db.relationship(
        'UserWord', backref='word', lazy=True, cascade="all, delete-orphan"
    )
    # {'uk': WordTranslation, 'en': ...}; loaded together with lists of words.
    translations = db.relationship(
        'WordTranslation', back_populates='word', lazy='selectin',
        cascade='all, delete-orphan',
        collection_class=attribute_keyed_dict('lang'),
    )
    # Its meanings, in order (flaskblog/vocabulary/senses.py).
    senses = db.relationship(
        'WordSense', back_populates='word', lazy='selectin',
        cascade='all, delete-orphan', order_by='WordSense.position',
    )

    def __init__(self, *args, **kwargs):
        super(Word, self).__init__(*args, **kwargs)
        if not self.slug and self.term:
            self.slug = slugify(self.term)

    @property
    def is_verb(self):
        return self.part_of_speech == 'verb'

    # -- translations ------------------------------------------------------
    def translation_in(self, lang, fallback=True):
        """The WordTranslation for *lang*, or for the first fallback that has one."""
        chain = fallback_chain(lang) if fallback else [lang]
        for code in chain:
            entry = self.translations.get(code)
            if entry is not None and entry.translation:
                return entry
        return None

    def _get(self, lang, field):
        entry = self.translations.get(lang)
        return getattr(entry, field) if entry is not None else None

    def _set(self, lang, field, value):
        value = value or None
        entry = self.translations.get(lang)
        if entry is None:
            if value is None:
                return
            entry = self.translations[lang] = WordTranslation(lang=lang, translation='')
        setattr(entry, field, value if field != 'translation' else (value or ''))
        if not (entry.translation or entry.example or entry.notes):
            del self.translations[lang]

    def set_translation(self, lang, translation=None, example=None, notes=None):
        self._set(lang, 'translation', translation)
        self._set(lang, 'example', example)
        self._set(lang, 'notes', notes)

    @property
    def languages(self):
        """Codes of the languages this word is translated into."""
        return [code for code in LANGUAGE_CODES if self._get(code, 'translation')]

    # The Ukrainian and English rows under their former column names.
    translation = property(lambda self: self._get('uk', 'translation'),
                           lambda self, value: self._set('uk', 'translation', value))
    example_uk = property(lambda self: self._get('uk', 'example'),
                          lambda self, value: self._set('uk', 'example', value))
    notes = property(lambda self: self._get('uk', 'notes'),
                     lambda self, value: self._set('uk', 'notes', value))
    translation_en = property(lambda self: self._get('en', 'translation'),
                              lambda self, value: self._set('en', 'translation', value))
    example_en = property(lambda self: self._get('en', 'example'),
                          lambda self, value: self._set('en', 'example', value))
    notes_en = property(lambda self: self._get('en', 'notes'),
                        lambda self, value: self._set('en', 'notes', value))

    @property
    def variety_codes(self):
        from flaskblog.vocabulary.varieties import parse_codes
        return parse_codes(self.variety)

    @property
    def is_central(self):
        return not self.variety_codes

    @property
    def central_alternative(self):
        """What Central Catalan says instead, from data/varieties.json."""
        from flaskblog.vocabulary import varieties
        return (varieties.load().get(self.term) or {}).get('central')

    # -- text in the interface language, or the nearest one there is ----------
    def t_translation(self):
        entry = self.translation_in(get_locale())
        return entry.translation if entry else ''

    def _t_field(self, field):
        """*field* of the translation in the interface language, or of the
        nearest language that has it (a Spanish translation from Apertium
        has no example of its own, the English one shows instead)."""
        for code in fallback_chain(get_locale()):
            entry = self.translations.get(code)
            if entry is not None and getattr(entry, field):
                return getattr(entry, field)
        return None

    def t_example(self):
        return self._t_field('example')

    def t_notes(self):
        return self._t_field('notes')

    def __repr__(self):
        return f"Word('{self.term}', '{self.translation}')"

    def __str__(self):
        return f"{self.term}: {self.translation}"


@event.listens_for(Word, 'before_insert')
@event.listens_for(Word, 'before_update')
def _keep_term_plain(_mapper, _connection, word):
    from flaskblog.vocabulary.plain import plain
    word.term_plain = plain(word.term)


class WordTranslation(db.Model):
    """A dictionary word in one language: translation, example and notes."""

    __tablename__ = 'word_translation'
    __table_args__ = (
        db.UniqueConstraint('word_id', 'lang', name='uq_word_translation_lang'),
    )

    id = db.Column(db.Integer, primary_key=True)
    word_id = db.Column(
        db.Integer, db.ForeignKey('word.id', ondelete='CASCADE'), nullable=False, index=True
    )
    lang = db.Column(db.String(10), nullable=False, index=True)
    translation = db.Column(db.String(255), nullable=False, default='')
    example = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    # False for a draft (e.g. a machine translation) nobody has checked yet.
    reviewed = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    # Changed on the site (editor, translation platform, CSV upload): the
    # bundled files no longer overwrite it on deploy.
    edited = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    word = db.relationship('Word', back_populates='translations')

    def __repr__(self):
        return f"WordTranslation({self.lang!r}, {self.translation!r})"

    def __str__(self):
        return f"{self.lang}: {self.translation}"


class WordSense(db.Model):
    """One meaning of a dictionary word ("tocar": 1. touch, 2. play).

    Translations are attached to meanings: ``sense.translations`` is a dict
    by language code. The meanings of a word follow its English translation
    (the pivot language); WordTranslation.translation keeps every
    language's meanings joined with ";" (flaskblog/vocabulary/senses.py
    keeps the two in step).
    """

    __tablename__ = 'word_sense'

    id = db.Column(db.Integer, primary_key=True)
    word_id = db.Column(
        db.Integer, db.ForeignKey('word.id', ondelete='CASCADE'), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False, default=1)

    word = db.relationship('Word', back_populates='senses')
    translations = db.relationship(
        'SenseTranslation', back_populates='sense', lazy='selectin',
        cascade='all, delete-orphan',
        collection_class=attribute_keyed_dict('lang'),
    )

    def text_in(self, lang, fallback=True):
        """The SenseTranslation for *lang*, or for the first fallback that has one."""
        for code in (fallback_chain(lang) if fallback else [lang]):
            entry = self.translations.get(code)
            if entry is not None and entry.text:
                return entry
        return None

    def __repr__(self):
        return f"WordSense({self.word_id!r}, {self.position!r})"


class SenseTranslation(db.Model):
    """A meaning of a word in one language."""

    __tablename__ = 'sense_translation'
    __table_args__ = (
        db.UniqueConstraint('sense_id', 'lang', name='uq_sense_translation_lang'),
    )

    id = db.Column(db.Integer, primary_key=True)
    sense_id = db.Column(
        db.Integer, db.ForeignKey('word_sense.id', ondelete='CASCADE'), nullable=False, index=True
    )
    lang = db.Column(db.String(10), nullable=False, index=True)
    text = db.Column(db.String(255), nullable=False, default='')
    reviewed = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())

    sense = db.relationship('WordSense', back_populates='translations')

    def __repr__(self):
        return f"SenseTranslation({self.lang!r}, {self.text!r})"


class Translator(db.Model):
    """Someone who may translate and review one language on /translate
    (``lang`` '*' for all of them). Granted in the admin panel."""

    __tablename__ = 'translator'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'lang', name='uq_translator_lang'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True
    )
    lang = db.Column(db.String(10), nullable=False)

    user = db.relationship(
        'User', backref=db.backref('translator_roles', cascade='all, delete-orphan')
    )

    def __str__(self):
        return f"{self.user.username if self.user else self.user_id}: {self.lang}"


class UiTranslation(db.Model):
    """An interface string translated on /translate. It overrides the
    catalogue in flaskblog/i18n (``flask translations export`` writes it
    back there)."""

    __tablename__ = 'ui_translation'
    __table_args__ = (
        db.UniqueConstraint('lang', 'key', name='uq_ui_translation_key'),
    )

    id = db.Column(db.Integer, primary_key=True)
    lang = db.Column(db.String(10), nullable=False, index=True)
    # sha1 of the source (Ukrainian) string, which can be long.
    key = db.Column(db.String(40), nullable=False)
    source = db.Column(db.Text, nullable=False)
    text = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)


class VoiceListen(db.Model):
    """How much each voice of an audiobook is listened to: one count for a
    part heard for at least a minute (flaskblog/audiobooks.py). The voice
    listened to most in a language becomes its default for new listeners.
    Counts only, nothing about who listened."""

    __tablename__ = 'voice_listen'
    __table_args__ = (
        db.UniqueConstraint('lang', 'slug', 'voice', name='uq_voice_listen'),
    )

    id = db.Column(db.Integer, primary_key=True)
    lang = db.Column(db.String(10), nullable=False, index=True)
    slug = db.Column(db.String(80), nullable=False)
    voice = db.Column(db.String(40), nullable=False)
    count = db.Column(db.Integer, nullable=False, default=0)


class TranslationMemory(db.Model):
    """A sentence and its translation for the translator (/translator):
    proposed by someone on the site, used once a translator of the language
    approves it (or straight away when they wrote it themselves). The
    sentences bundled with the course need no rows: they are read from the
    data files."""

    __tablename__ = 'translation_memory'

    PENDING, APPROVED, REJECTED = 'pending', 'approved', 'rejected'

    id = db.Column(db.Integer, primary_key=True)
    source_lang = db.Column(db.String(10), nullable=False)
    target_lang = db.Column(db.String(10), nullable=False)
    # sha1 of the normalised source sentence, to find it again.
    source_key = db.Column(db.String(40), nullable=False, index=True)
    source_text = db.Column(db.Text, nullable=False)
    target_text = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(10), nullable=False, default=PENDING, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    decided_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    author = db.relationship('User', foreign_keys=[created_by])


class _TranslationTarget(object):
    """What a suggestion or a change is about: a meaning of a word
    (``kind`` 'sense'), the word's example or notes in a language
    ('example', 'notes'), or an interface string ('ui')."""

    lang = db.Column(db.String(10), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)

    @declared_attr
    def sense_id(cls):
        return db.Column(db.Integer, db.ForeignKey('word_sense.id', ondelete='CASCADE'),
                         nullable=True, index=True)

    @declared_attr
    def word_id(cls):
        return db.Column(db.Integer, db.ForeignKey('word.id', ondelete='CASCADE'),
                         nullable=True, index=True)

    ui_key = db.Column(db.String(40), nullable=True, index=True)
    ui_source = db.Column(db.Text, nullable=True)

    @declared_attr
    def user_id(cls):
        return db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)

    @declared_attr
    def sense(cls):
        return db.relationship('WordSense')

    @declared_attr
    def word(cls):
        return db.relationship('Word')

    @declared_attr
    def user(cls):
        return db.relationship('User', foreign_keys='{}.user_id'.format(cls.__name__))


class TranslationSuggestion(_TranslationTarget, db.Model):
    """A translation someone without translator rights proposes; a
    translator of the language accepts or rejects it."""

    __tablename__ = 'translation_suggestion'

    OPEN, ACCEPTED, REJECTED = 'open', 'accepted', 'rejected'

    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(10), nullable=False, default=OPEN, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    decided_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)


class TranslationChange(_TranslationTarget, db.Model):
    """History of /translate: every save, review, accepted suggestion and
    revert, with the text before and after, so any of them can be undone."""

    __tablename__ = 'translation_change'

    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(10), nullable=False)  # edit, review, accept, revert
    old_text = db.Column(db.Text, nullable=True)
    new_text = db.Column(db.Text, nullable=True)
    old_reviewed = db.Column(db.Boolean, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)


class UserWord(db.Model):
    """A word in someone's personal dictionary.

    Either a word saved from the shared dictionary (``word_id``) or one
    the user typed in themselves (``term`` and ``translation``).
    """

    STATUS_LEARNING = 'learning'
    STATUS_KNOWN = 'known'
    # A whole sentence can be added from a text.
    TERM_LENGTH = 300
    TRANSLATION_LENGTH = 600
    EXAMPLE_LENGTH = 500

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('user.id'), nullable=False, index=True
    )
    word_id = db.Column(
        db.Integer, db.ForeignKey('word.id'), nullable=True, index=True
    )
    term = db.Column(db.String(TERM_LENGTH), nullable=True)
    translation = db.Column(db.String(TRANSLATION_LENGTH), nullable=True)
    # The sentence of the text it was added from (static/reader.js).
    example = db.Column(db.String(EXAMPLE_LENGTH), nullable=True)
    note = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(10), nullable=False, default=STATUS_LEARNING)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    # A word of a language section (flaskblog/langsites): its language
    # code ("en", "es"...) and part of speech; empty for Catalan words.
    lang = db.Column(db.String(5), nullable=True, index=True)
    part_of_speech = db.Column(db.String(20), nullable=True)
    # Cards (flaskblog/vocabulary/review.py): the Leitner box, 0 for a word
    # not yet learnt or just forgotten, and when it is shown again (empty:
    # never reviewed, shown now).
    box = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    due_at = db.Column(db.DateTime, nullable=True)
    last_reviewed = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'word_id', name='uq_user_word'),
        db.Index('uq_user_section_word', 'user_id', 'lang', 'term', 'part_of_speech', unique=True,
                 postgresql_where=db.text('lang IS NOT NULL'),
                 sqlite_where=db.text('lang IS NOT NULL')),
    )

    @property
    def display_term(self):
        return self.word.term if self.word else self.term

    @property
    def display_translation(self):
        if self.translation:
            return self.translation
        return self.word.t_translation() if self.word else ''

    @property
    def is_known(self):
        return self.status == self.STATUS_KNOWN

    def __repr__(self):
        return f"UserWord('{self.display_term}', '{self.status}')"


class TeacherProfile(db.Model):
    """A teacher's page in the catalogue (/teachers, flaskblog/teachers).
    Written by the teacher; everyone sees it once an editor approves it, and
    again after a change of what an editor reads (``REVIEWED``).
    ``teaches``, ``speaks`` and ``lesson_types`` are codes: ",ca,uk,"."""

    __tablename__ = 'teacher_profile'

    PENDING, APPROVED, REJECTED = 'pending', 'approved', 'rejected'
    REVIEWED = ('name', 'kind', 'headline', 'about', 'experience', 'availability', 'video_id')

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False,
                        unique=True)
    name = db.Column(db.String(60), nullable=False)
    # 'professional' (a teacher by training) or 'tutor' (a fluent speaker).
    kind = db.Column(db.String(15), nullable=False)
    headline = db.Column(db.String(120), nullable=False)
    about = db.Column(db.Text, nullable=False)
    experience = db.Column(db.Text, nullable=True)
    availability = db.Column(db.String(200), nullable=True)
    teaches = db.Column(db.String(60), nullable=False)
    speaks = db.Column(db.String(60), nullable=False)
    lesson_types = db.Column(db.String(120), nullable=False, default='')
    # Whole euros for 60 minutes; the trial lesson's price, 0 when it is
    # free, None when there is none.
    price = db.Column(db.Integer, nullable=False)
    trial_price = db.Column(db.Integer, nullable=True)
    video_id = db.Column(db.String(11), nullable=True)
    accepting = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(db.String(10), nullable=False, default=PENDING, index=True)
    # Why an editor refused it, for the teacher.
    review_note = db.Column(db.String(500), nullable=True)
    # The language of the letters to the teacher.
    locale = db.Column(db.String(5), nullable=False, default='uk')
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref(
        'teacher_profile', uselist=False, cascade='all, delete-orphan'))
    requests = db.relationship('LessonRequest', back_populates='teacher',
                               cascade='all, delete-orphan')

    @staticmethod
    def pack(codes):
        return ',{},'.format(','.join(codes)) if codes else ''

    @staticmethod
    def unpack(value):
        return [code for code in (value or '').split(',') if code]

    @property
    def approved(self):
        return self.status == self.APPROVED

    def __str__(self):
        return self.name


class LessonRequest(db.Model):
    """A learner's request for a lesson with a teacher, and the answer. Only
    the two of them see it."""

    __tablename__ = 'lesson_request'

    NEW, ACCEPTED, DECLINED = 'new', 'accepted', 'declined'

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher_profile.id', ondelete='CASCADE'),
                           nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'),
                           nullable=False, index=True)
    lang = db.Column(db.String(5), nullable=False)
    trial = db.Column(db.Boolean, nullable=False, default=False)
    message = db.Column(db.Text, nullable=False)
    contact = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(10), nullable=False, default=NEW)
    reply = db.Column(db.Text, nullable=True)
    # The language of the letter to the learner.
    locale = db.Column(db.String(5), nullable=False, default='uk')
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_answered = db.Column(db.DateTime, nullable=True)

    teacher = db.relationship('TeacherProfile', back_populates='requests')
    student = db.relationship('User', backref=db.backref(
        'lesson_requests', cascade='all, delete-orphan'))


class UserNote(db.Model):
    """A note in someone's own notebook ("My notes"): Catalan, or the
    language of a section (``lang``: "en", "es"...). ``body_html``: the note
    with its tables and colours (notes/rich.py), ``body`` its plain text
    for the search; notes written before have only ``body``."""

    TITLE_LENGTH = 120
    BODY_LENGTH = 20000

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False,
                        index=True)
    lang = db.Column(db.String(5), nullable=True, index=True)
    title = db.Column(db.String(TITLE_LENGTH), nullable=False)
    body = db.Column(db.Text, nullable=False, default='')
    body_html = db.Column(db.Text, nullable=True)
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    # "photo" for a note read from a photo (flaskblog/notes/scan.py), and the
    # vocabulary found in it: JSON [{"word", "lang", "translation", ...}].
    source = db.Column(db.String(10), nullable=True)
    words_json = db.Column(db.Text, nullable=True)
    # What the model that read the photo takes for mistakes, until the person
    # accepts or dismisses it: JSON [{"written", "suggested", "why"}];
    # "corrected": the model seems to have put it right itself, and
    # "suggested" is what the page may say.
    mistakes_json = db.Column(db.Text, nullable=True)

    @staticmethod
    def _list(value):
        try:
            found = json.loads(value or '[]')
        except ValueError:
            return []
        return found if isinstance(found, list) else []

    def words(self):
        return self._list(self.words_json)

    def mistakes(self):
        return self._list(self.mistakes_json)

    def __repr__(self):
        return f"UserNote('{self.title}', '{self.lang}')"


class BookNote(db.Model):
    """A reader's own note to a book of /reading (``lang`` "ca") or of a
    language section, written beside its text (flaskblog/notes/books.py).
    ``part`` is the chapter or scene, counted from 1;
    ``first_word`` and ``last_word`` are the places of the passage it is
    about (words of the chapter counted from 0, as static/reader.js counts
    them) and ``quote`` that passage: all three empty for a note to the
    whole chapter."""

    TEXT_LENGTH = 5000

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    lang = db.Column(db.String(5), nullable=False)
    work = db.Column(db.String(80), nullable=False)
    part = db.Column(db.Integer, nullable=False)
    first_word = db.Column(db.Integer, nullable=True)
    last_word = db.Column(db.Integer, nullable=True)
    quote = db.Column(db.Text, nullable=True)
    text = db.Column(db.Text, nullable=False)
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (db.Index('ix_book_note_user_work', 'user_id', 'lang', 'work'),)

    def __repr__(self):
        return f"BookNote('{self.work}', {self.part})"


class ReadingProgress(db.Model):
    """How far a reader has got in a chapter or scene (``part``, counted from
    1) of a work of /reading (``lang`` "ca") or of a language section
    (flaskblog/reader/progress.py). ``word`` is how many of its ``words`` have
    been read, at the furthest; ``finished`` is kept apart, so that a chapter
    read stays read when its text is corrected later."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    lang = db.Column(db.String(5), nullable=False)
    work = db.Column(db.String(80), nullable=False)
    part = db.Column(db.Integer, nullable=False)
    word = db.Column(db.Integer, nullable=False, default=0)
    words = db.Column(db.Integer, nullable=False, default=0)
    finished = db.Column(db.Boolean, nullable=False, default=False)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('user_id', 'lang', 'work', 'part', name='uq_reading_progress_part'),)

    def __repr__(self):
        return f"ReadingProgress('{self.lang}', '{self.work}', {self.part}, {self.word}/{self.words})"


class ReadingPair(db.Model):
    """Two people who read a work together (flaskblog/reader/pairs.py), or
    the invitation of ``user_id`` to do so: then it has the ``token`` of its
    link and no partner yet."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', name='fk_reading_pair_user', ondelete='CASCADE'),
                        nullable=False, index=True)
    partner_id = db.Column(db.Integer, db.ForeignKey('user.id', name='fk_reading_pair_partner', ondelete='CASCADE'),
                           nullable=True, index=True)
    lang = db.Column(db.String(5), nullable=False)
    work = db.Column(db.String(80), nullable=False)
    token = db.Column(db.String(43), nullable=True)
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    date_joined = db.Column(db.DateTime, nullable=True)

    __table_args__ = (db.UniqueConstraint('token', name='uq_reading_pair_token'),)

    def __repr__(self):
        return f"ReadingPair('{self.lang}', '{self.work}', {self.user_id}, {self.partner_id})"


class ReadingMessage(db.Model):
    """What one of two people who read a work together (ReadingPair) wrote to
    the other, ``partner_id``, under a ``part`` of it (flaskblog/reader/
    messages.py). ``read_at``: when the other one saw it."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', name='fk_reading_message_user', ondelete='CASCADE'),
                        nullable=False, index=True)
    partner_id = db.Column(db.Integer, db.ForeignKey('user.id', name='fk_reading_message_partner', ondelete='CASCADE'),
                           nullable=False, index=True)
    lang = db.Column(db.String(5), nullable=False)
    work = db.Column(db.String(80), nullable=False)
    part = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)

    author = db.relationship('User', foreign_keys=[user_id])

    def __repr__(self):
        return f"ReadingMessage('{self.lang}', '{self.work}', {self.part}, {self.user_id}, {self.partner_id})"


class ReadingReminder(db.Model):
    """When to remind someone to read (flaskblog/reminders/): one a person,
    or one for each language they learn (``study_lang``; empty: for all). Those
    of the way not chosen now are kept ``paused``. ``sent_at``: the last time.
    ``days``: the days of the week as digits, Monday 0; ``started``: the day
    "every other week" is counted from; ``time`` is that of ``timezone``,
    ``next_at`` UTC. ``book_lang`` and ``book_work`` are empty for the book read
    last. ``site`` is the key of the site it was set on (push.public_key):
    a copy of the database on another server reminds nobody."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    study_lang = db.Column(db.String(5), nullable=False, default='', server_default='')
    paused = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    frequency = db.Column(db.String(10), nullable=False)
    days = db.Column(db.String(7), nullable=True)
    month_day = db.Column(db.Integer, nullable=False, default=1)
    started = db.Column(db.Date, nullable=False)
    time = db.Column(db.String(5), nullable=False)
    timezone = db.Column(db.String(64), nullable=False)
    book_lang = db.Column(db.String(5), nullable=True)
    book_work = db.Column(db.String(80), nullable=True)
    telegram = db.Column(db.Boolean, nullable=False, default=False)
    lang = db.Column(db.String(5), nullable=False)
    site = db.Column(db.String(100), nullable=False)
    base_url = db.Column(db.String(200), nullable=False)
    next_at = db.Column(db.DateTime, nullable=False, index=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    failed = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (db.UniqueConstraint('user_id', 'study_lang', name='uq_reading_reminder_study'),)

    def weekdays(self):
        return [int(day) for day in self.days or '']

    def __repr__(self):
        return f"ReadingReminder('{self.frequency}', '{self.time}')"


class PushDevice(db.Model):
    """A browser that takes the site's notifications (flaskblog/reminders/push.py)."""

    ENDPOINT_LENGTH = 1000

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    endpoint = db.Column(db.String(ENDPOINT_LENGTH), nullable=False, unique=True)
    site = db.Column(db.String(100), nullable=False)
    date_created = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class UserAIKey(db.Model):
    """Someone's own API key for an AI provider (flaskblog/ai_keys): their
    photos of notes are read with it, and the
    passages they select in a text translated. The key is
    kept encrypted (``providers.seal``); only its last characters are shown."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False,
                        index=True)
    provider = db.Column(db.String(20), nullable=False)
    model = db.Column(db.String(100), nullable=False)
    sealed_key = db.Column(db.Text, nullable=False)
    key_end = db.Column(db.String(4), nullable=False)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_used = db.Column(db.DateTime, nullable=True)
    # Why the last request with it failed ("key", "credit", "model", "busy"), or None.
    last_error = db.Column(db.String(10), nullable=True)
    __table_args__ = (db.UniqueConstraint('user_id', 'provider', name='uq_user_ai_key_provider'),)

    def __repr__(self):
        return f"UserAIKey('{self.provider}', '{self.model}')"


class FeatureFlag(db.Model):
    """The editor's switch for a part of the site (flaskblog/features.py):
    on or off whatever its setting in config.py says. No row: the setting
    applies."""

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False)
    date_updated = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    updated_by = db.relationship('User', foreign_keys=[updated_by_id])

    def __repr__(self):
        return f"FeatureFlag('{self.key}', {self.enabled})"


class WordSuggestion(db.Model):
    """A word that people's notes and PDFs hold and the site's dictionaries do
    not: the candidates for adding to them, the commonest first. The editors
    decide at /suggestions/words."""

    OPEN, ACCEPTED, REJECTED = 'open', 'accepted', 'rejected'

    id = db.Column(db.Integer, primary_key=True)
    lang = db.Column(db.String(5), nullable=False)
    term = db.Column(db.String(100), nullable=False)
    translation = db.Column(db.String(255), nullable=True)
    count = db.Column(db.Integer, nullable=False, default=1)
    first_seen = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_seen = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column(db.String(10), nullable=False, default=OPEN, server_default=OPEN, index=True)

    __table_args__ = (db.UniqueConstraint('lang', 'term', name='uq_word_suggestion'),)

    def __repr__(self):
        return f"WordSuggestion('{self.lang}', '{self.term}', {self.count})"


class SiteSuggestion(db.Model):
    """A book, a video, a lesson or anything else someone proposes for the
    site (flaskblog/suggestions). Seen by its author and the editors only,
    and deleted with the author's account."""

    OPEN, ACCEPTED, REJECTED = 'open', 'accepted', 'rejected'
    TITLE_LENGTH = 500
    PAGE_LENGTH = 300
    LINK_LENGTH = 500
    DETAILS_LENGTH = 2000

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False,
                        index=True)
    kind = db.Column(db.String(10), nullable=False)  # suggestions.forms.KINDS
    lang = db.Column(db.String(5), nullable=True)  # None: the whole site
    title = db.Column(db.String(TITLE_LENGTH), nullable=False)
    link = db.Column(db.String(LINK_LENGTH), nullable=True)
    # The address on the site they wrote it from (partials/suggest_box.html).
    page = db.Column(db.String(PAGE_LENGTH), nullable=True)
    details = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(10), nullable=False, default=OPEN, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user = db.relationship('User')

    def __repr__(self):
        return f"SiteSuggestion('{self.kind}', '{self.title}', '{self.status}')"


class WordSuggestionView(PanelView):
    column_list = ['lang', 'term', 'translation', 'count', 'status', 'last_seen']
    column_filters = ['lang', 'status']
    column_searchable_list = ['term', 'translation']
    column_default_sort = ('count', True)
    can_create = False

    def is_accessible(self):
        return is_admin()


class WordView(PanelView):
    form_columns = [
        'term', 'part_of_speech', 'gender', 'pronunciation',
        'topic', 'level', 'example_ca', 'variety', 'variety_source',
    ]
    column_list = ['term', 'translation', 'translation_en', 'languages', 'part_of_speech', 'topic', 'level']
    column_searchable_list = ['term']
    column_filters = ['part_of_speech', 'topic', 'level', 'variety']
    column_default_sort = 'term'

    def is_accessible(self):
        return is_admin()

    def on_model_change(self, form, model, is_created):
        if not model.slug and model.term:
            model.slug = slugify(model.term)


class WordTranslationView(PanelView):
    """Translations of dictionary words, one row per language: add French,
    Polish... here (or in bulk with a CSV file)."""

    column_list = ['word.term', 'lang', 'translation', 'example', 'reviewed']
    column_filters = ['lang', 'reviewed']
    column_editable_list = ['reviewed']
    column_searchable_list = ['translation', 'word.term']
    column_default_sort = 'word_id'
    form_columns = ['word', 'lang', 'translation', 'example', 'notes', 'reviewed']
    form_ajax_refs = {'word': {'fields': ['term'], 'page_size': 20}}
    form_choices = {'lang': [(code, code) for code in LANGUAGE_CODES]}

    def is_accessible(self):
        return is_admin()

    def on_model_change(self, form, model, is_created):
        model.edited = True

    def after_model_change(self, form, model, is_created):
        self._resync(model.word_id, model.lang, model.reviewed)

    def after_model_delete(self, model):
        self._resync(model.word_id, model.lang)

    def _resync(self, word_id, lang, reviewed=None):
        # The word's meanings follow its translation string, and its
        # "reviewed" box, ticked or cleared here, applies to all of them.
        from flaskblog.vocabulary import senses
        word = db.session.get(Word, word_id)
        if word is not None:
            db.session.expire(word)
            senses.sync_from_flat(word, [lang])
            if reviewed is not None:
                for sense in word.senses:
                    if lang in sense.translations:
                        sense.translations[lang].reviewed = reviewed
            db.session.commit()


class TranslatorView(PanelView):
    """Who may translate and review which language on /translate
    ('*' for every language)."""

    column_list = ['user', 'lang']
    form_columns = ['user', 'lang']
    form_ajax_refs = {'user': {'fields': ['username'], 'page_size': 20}}
    form_choices = {'lang': [('*', '*')] + [(code, code) for code in LANGUAGE_CODES + (SOURCE,)]}

    def is_accessible(self):
        return is_admin()


class UserWordView(PanelView):
    column_list = ['display_term', 'display_translation', 'owner', 'lang', 'status', 'date_added']
    column_filters = ['status']
    column_default_sort = ('date_added', True)
    form_columns = ['owner', 'word', 'term', 'translation', 'example', 'note', 'lang', 'part_of_speech', 'status',
                    'box', 'due_at']
    form_ajax_refs = {'owner': {'fields': ['username'], 'page_size': 20},
                      'word': {'fields': ['term'], 'page_size': 20}}

    def is_accessible(self):
        return is_admin()


class GrammarUnit(db.Model):
    """One unit of the grammar course.

    Modelled on the layout of Raymond Murphy's grammar books: a short
    explanation with examples, then exercises whose answers the learner
    can check. Examples and exercises are kept as JSON, the way Post
    keeps its video links.
    """

    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, unique=True, nullable=False, index=True)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    title = db.Column(db.String(150), nullable=False)
    section = db.Column(db.String(80), nullable=False, index=True)
    level = db.Column(db.String(5), nullable=True, index=True)
    summary = db.Column(db.String(300), nullable=True)
    explanation = db.Column(db.Text, nullable=False)
    examples = db.Column(db.Text, nullable=True)
    exercises = db.Column(db.Text, nullable=True)
    # Versions for learners of other languages, as JSON:
    # {"en": {"title", "summary", "explanation", "examples", "exercises"}}.
    # Examples there are [{"ca": ..., "en": ...}].
    translations = db.Column(db.Text, nullable=True)
    date_added = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __init__(self, *args, **kwargs):
        super(GrammarUnit, self).__init__(*args, **kwargs)
        if not self.slug and self.title:
            self.slug = slugify(self.title)

    # -- examples: [{"ca": ..., "uk": ..., "note": ...}] ----------------
    def get_examples(self):
        return json.loads(self.examples) if self.examples else []

    def set_examples(self, examples):
        self.examples = json.dumps(examples, ensure_ascii=False)

    # -- exercises: [{"instruction": ..., "items": [{"q": ..., "a": ...}]}]
    def get_exercises(self):
        return json.loads(self.exercises) if self.exercises else []

    def set_exercises(self, exercises):
        self.exercises = json.dumps(exercises, ensure_ascii=False)

    @property
    def exercise_count(self):
        return sum(len(block.get('items', [])) for block in self.get_exercises())

    # -- other languages -------------------------------------------------
    def get_translations(self):
        return json.loads(self.translations) if self.translations else {}

    def set_translation(self, lang, version):
        translations = self.get_translations()
        translations[lang] = version
        self.translations = json.dumps(translations, ensure_ascii=False)

    def _version(self):
        """The adapted version for the content language, if there is one."""
        locale = content_language()
        if locale == 'uk':
            return None
        return self.get_translations().get(locale)

    def _pick(self, field, default):
        version = self._version()
        if version and version.get(field):
            return version[field]
        return default

    @property
    def l_title(self):
        return self._pick('title', self.title)

    @property
    def l_summary(self):
        return self._pick('summary', self.summary)

    @property
    def l_explanation(self):
        return self._pick('explanation', self.explanation)

    @property
    def l_section(self):
        return gettext(self.section)

    def l_examples(self):
        """Examples as [{"ca", "tr"}] with the translation in the interface language."""
        version = self._version()
        if version and version.get('examples'):
            lang = content_language()
            return [{'ca': e['ca'], 'tr': e.get(lang, '')} for e in version['examples']]
        return [{'ca': e['ca'], 'tr': e.get('uk', '')} for e in self.get_examples()]

    def l_exercises(self):
        return self._pick('exercises', self.get_exercises())

    def __repr__(self):
        return f"GrammarUnit({self.number}, '{self.title}')"

    def __str__(self):
        return f"{self.number}. {self.title}"


class GrammarUnitView(PanelView):
    form_columns = [
        'number', 'title', 'section', 'level', 'summary', 'explanation',
        'examples', 'exercises', 'translations',
    ]
    column_list = ['number', 'title', 'section', 'level']
    name_column = 'title'
    column_searchable_list = ['title', 'section']
    column_filters = ['section', 'level']
    column_default_sort = 'number'

    def is_accessible(self):
        return is_admin()

    def on_model_change(self, form, model, is_created):
        if not model.slug and model.title:
            model.slug = slugify(model.title)
