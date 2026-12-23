from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from wtforms.validators import Email, Optional

from flaskblog import bcrypt, db, security
from flaskblog.i18n import gettext as _
from flaskblog.models import Post, User
from flaskblog.users.forms import (LoginForm, RegistrationForm,
                                   RequestResetForm, ResetPasswordForm,
                                   UpdateAccountForm)
from flaskblog.users import google_login, oidc, telegram_login
from flaskblog.users.utils import save_picture, send_reset_email
from flaskblog.vocabulary.forms import ActionForm
from flaskblog.vocabulary.service import user_word_counts

users = Blueprint('users', __name__)


def _google():
    """What the Google Sign-In button needs, and a fresh nonce."""
    if not google_login.enabled():
        return None
    session['google_nonce'] = nonce = telegram_login.new_nonce()
    return {'client_id': google_login.client_id(), 'nonce': nonce}


def _telegram():
    """What the "Log in with Telegram" button needs, and a fresh nonce
    that the ID token must carry back."""
    if not telegram_login.enabled():
        return None
    session['telegram_nonce'] = nonce = telegram_login.new_nonce()
    return {'client_id': telegram_login.bot_id(), 'nonce': nonce}


@users.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(
            form.password.data).decode('utf-8')
        user = User(username=form.username.data,
                    email=form.email.data, password=hashed_password)
        db.session.add(user)
        db.session.commit()
        flash(_('Акаунт створено! Тепер можна увійти.'), 'success')
        return redirect(url_for('users.login'))
    return render_template('register.html', title=_('Реєстрація'), form=form, telegram=_telegram(), google=_google())


@users.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    form = LoginForm()
    if form.validate_on_submit():
        address, email = request.remote_addr, form.email.data
        wait = security.login_blocked(current_app, address, email)
        if wait:
            flash(_('Забагато невдалих спроб входу. Спробуйте знову за {minutes} хв.',
                    minutes=max(1, (wait + 59) // 60)), 'danger')
            return render_template('login.html', title=_('Вхід'), form=form, telegram=_telegram(), google=_google()), 429
        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password, form.password.data):
            security.login_succeeded(address, email)
            login_user(user, remember=form.remember.data)
            next_page = security.safe_next(request.args.get('next'))
            return redirect(next_page) if next_page else redirect(url_for('main.home'))
        else:
            security.login_failed(current_app, address, email)
            flash(_('Не вдалося увійти. Перевірте email і пароль.'), 'danger')
    return render_template('login.html', title=_('Вхід'), form=form, telegram=_telegram(), google=_google())


@users.route('/login/telegram', methods=['POST'])
def telegram():
    """Log in (or connect, when logged in) with Telegram: an ID token from the
    Login library, or the Mini App's initData. Only fetch() from the site's
    own pages: a cross-site form cannot set X-Requested-With."""
    if not telegram_login.enabled():
        abort(404)
    if request.headers.get('X-Requested-With') != 'fetch':
        abort(400)
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    try:
        if 'init_data' in data:
            person = telegram_login.init_data_user(str(data['init_data']))
        else:
            # The nonce goes only with a login that works: a failed try (a
            # window closed, a slow network) can be repeated on the same page.
            person = telegram_login.id_token_user(str(data.get('id_token', '')),
                                                  session.get('telegram_nonce'))
            session.pop('telegram_nonce', None)
    except telegram_login.LoginError as error:
        # The reason (a check's name, never the data) goes to the log and,
        # shortly, to the page: it is what tells a refused token from a
        # Telegram window that did not answer.
        reason = str(error)[:60]
        current_app.logger.warning('Telegram login refused: %s', reason)
        return jsonify(ok=False, reason=reason,
                       error=_('Не вдалося увійти через Telegram. Спробуйте ще раз.') + ' (' + reason + ')'), 400
    if current_user.is_authenticated:
        if oidc.editor(current_user):
            return jsonify(ok=False, error=_('Акаунт редактора входить лише паролем.')), 403
        owner = User.query.filter_by(telegram_id=person['id']).first()
        if owner is not None and owner.id != current_user.id:
            # The visitor holds both accounts (the password of this one, the
            # Telegram of that one): an empty account made with Telegram gives
            # its Telegram up and goes; one with anything in it stays.
            if owner.has_email or oidc.editor(owner) or oidc.has_own_data(owner):
                return jsonify(ok=False, error=_('Цей Telegram уже підключено до іншого акаунта.')), 409
            db.session.delete(owner)
            db.session.flush()
            current_user.telegram_id = person['id']
            db.session.commit()
            flash(_('Telegram перенесено сюди з порожнього акаунта, створеного через Telegram.'), 'success')
            return jsonify(ok=True, next=url_for('users.account'))
        current_user.telegram_id = person['id']
        db.session.commit()
        flash(_('Telegram підключено.'), 'success')
        return jsonify(ok=True, next=url_for('users.account'))
    # The Mini App asks on its own (create false) and makes an account only
    # when the visitor presses the button; the Login library always asks.
    user = telegram_login.account_for(person, create=bool(data.get('create', 'id_token' in data)))
    if user is None:
        return jsonify(ok=False, known=False)
    if oidc.editor(user):
        return jsonify(ok=False, known=False, error=_('Акаунт редактора входить лише паролем.')), 403
    login_user(user, remember=True)
    return jsonify(ok=True, next=security.safe_next(data.get('next')) or url_for('main.home'))


@users.route('/login/google', methods=['POST'])
def google():
    """Log in (or connect, when logged in) with Google: the ID token of
    Google's Sign-In button. Only fetch() from the site's own pages."""
    if not google_login.enabled():
        abort(404)
    if request.headers.get('X-Requested-With') != 'fetch':
        abort(400)
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    try:
        person = google_login.id_token_user(str(data.get('credential', '')), session.get('google_nonce'))
    except google_login.LoginError as error:
        reason = str(error)[:60]
        current_app.logger.warning('Google login refused: %s', reason)
        return jsonify(ok=False, reason=reason,
                       error=_('Не вдалося увійти через Google. Спробуйте ще раз.') + ' (' + reason + ')'), 400
    session.pop('google_nonce', None)
    if current_user.is_authenticated:
        if oidc.editor(current_user):
            return jsonify(ok=False, error=_('Акаунт редактора входить лише паролем.')), 403
        owner = User.query.filter_by(google_id=person['sub']).first()
        if owner is not None and owner.id != current_user.id:
            return jsonify(ok=False, error=_('Цей акаунт Google уже підключено до іншого акаунта.')), 409
        current_user.google_id = person['sub']
        if not current_user.has_email and not User.query.filter(
                db.func.lower(User.email) == person['email'].lower()).first():
            current_user.email = person['email']  # a Telegram account gets its address
        db.session.commit()
        flash(_('Google підключено.'), 'success')
        return jsonify(ok=True, next=url_for('users.account'))
    try:
        user = google_login.account_for(person)
    except google_login.EmailTaken:
        return jsonify(ok=False, error=_('Акаунт з цим email уже є. Увійдіть паролем (або через «Забули пароль?») '
                                         'і підключіть Google на сторінці акаунта.')), 409
    if oidc.editor(user):
        return jsonify(ok=False, error=_('Акаунт редактора входить лише паролем.')), 403
    login_user(user, remember=True)
    return jsonify(ok=True, next=security.safe_next(data.get('next')) or url_for('main.home'))


@users.route('/account/google/disconnect', methods=['POST'])
@login_required
def google_disconnect():
    if ActionForm().validate_on_submit():
        if not current_user.has_email:
            flash(_('Щоб відключити Google, спершу вкажіть email: інакше ви не зможете увійти.'), 'danger')
        else:
            current_user.google_id = None
            db.session.commit()
            flash(_('Google відключено.'), 'success')
    return redirect(url_for('users.account'))


@users.route('/account/telegram/disconnect', methods=['POST'])
@login_required
def telegram_disconnect():
    if ActionForm().validate_on_submit():
        if not current_user.has_email:
            flash(_('Щоб відключити Telegram, спершу вкажіть email: інакше ви не зможете увійти.'), 'danger')
        else:
            current_user.telegram_id = None
            db.session.commit()
            flash(_('Telegram відключено.'), 'success')
    return redirect(url_for('users.account'))


@users.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('main.home'))


@users.route("/account", methods=['GET', 'POST'])
@login_required
def account():
    form = UpdateAccountForm()
    if not current_user.has_email:
        # An account made with Telegram may stay without an email.
        form.email.validators = [Optional(), Email()]
    if form.validate_on_submit():
        if form.picture.data:
            picture_file = save_picture(form.picture.data)
            current_user.image_file = picture_file
        current_user.username = form.username.data
        current_user.email = form.email.data or current_user.email
        db.session.commit()
        flash(_('Акаунт оновлено!'), 'success')
        return redirect(url_for('users.account'))
    elif request.method == 'GET':
        form.username.data = current_user.username
        form.email.data = current_user.email if current_user.has_email else ''
    image_file = url_for(
        'static', filename='profile_pics/' + current_user.image_file)
    return render_template('account.html', title=_('Моя сторінка'),
                           image_file=image_file, form=form,
                           counts=user_word_counts(current_user.id),
                           telegram=_telegram(), google=_google(), disconnect_form=ActionForm())


@users.route("/user/<string:username>")
def user_posts(username):
    page = request.args.get('page', 1, type=int)
    user = User.query.filter_by(username=username).first_or_404()
    # posts = Post.query.filter_by(author=user)\
    #     .order_by(Post.date_posted.desc())\
    #     .paginate(page=page, per_page=5)
    posts = Post.query.filter_by(author=user)\
        .paginate(page=page, per_page=5)
    return render_template('user_posts.html', posts=posts, user=user)


@users.route("/reset_password", methods=['GET', 'POST'])
def reset_request():
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    form = RequestResetForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        send_reset_email(user)
        flash(_('Ми надіслали лист з інструкцією, як змінити пароль.'), 'info')
        return redirect(url_for('users.login'))
    return render_template('reset_request.html', title=_('Зміна пароля'), form=form)


@users.route("/reset_password/<token>", methods=['GET', 'POST'])
def reset_token(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    user = User.verify_reset_token(token)
    if user is None:
        flash(_('Посилання недійсне або застаріло.'), 'warning')
        return redirect(url_for('users.reset_request'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(
            form.password.data).decode('utf-8')
        user.password = hashed_password
        db.session.commit()
        flash(_('Пароль змінено! Тепер можна увійти.'), 'success')
        return redirect(url_for('users.login'))
    return render_template('reset_token.html', title=_('Зміна пароля'), form=form)
