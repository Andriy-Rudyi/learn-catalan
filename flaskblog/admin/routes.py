from flask import Blueprint
from flask_admin import Admin

from flaskblog.i18n import lazy_gettext as _l

admin_bp = Blueprint('admin_routes', __name__)

# The groups of the panel's menu, translated where they are shown
# (templates/admin/master.html): Flask-Admin finds a group by its plain name.
POSTS, LESSONS, PEOPLE, SITE = GROUPS = ('Дописи й новини', 'Уроки й словник', 'Люди', 'Сайт')


def init_admin(app):
    """Attach the admin panel to *app*.

    The Admin object and its views are built per application: a single
    module-level instance accumulated views and tried to register its
    blueprints again whenever a second application was created, which
    made the admin panel unusable outside the first one.
    """
    # Imported inside the function to avoid circular imports
    from flaskblog import db
    from flaskblog.models import (Announcement, AnnouncementView, Comment,
                                  CommentView, GrammarUnit, GrammarUnitView,
                                  Post, PostView, Translator, TranslatorView,
                                  Update, UpdateView, User,
                                  UserView, UserWord, UserWordView, Word,
                                  WordSuggestion, WordSuggestionView,
                                  WordTranslation, WordTranslationView, WordView)

    from flaskblog.admin.home_view import HomeView

    # The forms below name relations made by a backref (Post.author).
    db.configure_mappers()

    def place(group, icon):
        return {'category': group, 'menu_icon_type': 'fa', 'menu_icon_value': 'fa-' + icon}

    admin = Admin(
        name=_l('Адмінка'),
        index_view=HomeView(menu_icon_type='fa', menu_icon_value='fa-home'),
        template_mode='bootstrap4',
    )

    admin.add_view(PostView(Post, db.session, name=_l('Дописи'), **place(POSTS, 'file-text-o')))
    admin.add_view(CommentView(Comment, db.session, name=_l('Коментарі'), **place(POSTS, 'comments-o')))
    admin.add_view(UpdateView(Update, db.session, name=_l('Новини'), **place(POSTS, 'newspaper-o')))
    admin.add_view(AnnouncementView(Announcement, db.session, name=_l('Оголошення'), **place(POSTS, 'bullhorn')))
    admin.add_view(GrammarUnitView(GrammarUnit, db.session, name=_l('Уроки граматики'),
                                   **place(LESSONS, 'graduation-cap')))
    admin.add_view(WordView(Word, db.session, name=_l('Слова'), **place(LESSONS, 'book')))
    admin.add_view(WordTranslationView(WordTranslation, db.session, name=_l('Переклади слів'),
                                       **place(LESSONS, 'language')))
    admin.add_view(WordSuggestionView(WordSuggestion, db.session, name=_l('Запропоновані слова'),
                                      **place(LESSONS, 'lightbulb-o')))
    admin.add_view(UserView(User, db.session, name=_l('Користувачі'), **place(PEOPLE, 'users')))
    # Its own endpoint: 'translator' is the /translator page.
    admin.add_view(TranslatorView(Translator, db.session, name=_l('Перекладачі'), endpoint='translator_admin',
                                  url='translator', **place(PEOPLE, 'pencil-square-o')))
    admin.add_view(UserWordView(UserWord, db.session, name=_l('Слова користувачів'), **place(PEOPLE, 'bookmark-o')))
    from flaskblog.admin.features_view import FeaturesView
    admin.add_view(FeaturesView(name=_l('Перемикачі'), endpoint='features', url='features',
                                **place(SITE, 'toggle-on')))
    from flaskblog.admin.map_view import MapView
    admin.add_view(MapView(name=_l('Карта мов'), endpoint='language_map', url='map', **place(SITE, 'globe')))
    if app.config.get('TEST_SITE'):
        # Never on the main site, whatever ADMIN_PANEL says.
        from flaskblog.admin.shelf_view import ShelfView
        admin.add_view(ShelfView(name=_l('Закрита полиця'), endpoint='shelf', url='shelf', **place(SITE, 'lock')))
        from flaskblog.admin.books_view import BooksView
        admin.add_view(BooksView(name=_l('Список книжок'), endpoint='books', url='books',
                                 **place(SITE, 'list-ul')))
    admin.init_app(app)
    return admin
