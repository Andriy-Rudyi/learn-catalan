"""/teachers: people who teach sign up with a page about themselves, an
editor approves it, and learners find them and ask for a lesson.

The site only introduces them: times and payment are agreed between the two
(no booking, no money on the site; /terms says so). The moderation page is
here and not in the admin panel, which the main site does not have.
"""

from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from flaskblog import db, features
from flaskblog.i18n import get_locale, gettext as _
from flaskblog.models import LessonRequest, TeacherProfile
from flaskblog.permissions import is_admin
from flaskblog.teachers import letters
from flaskblog.teachers.constants import KINDS, LABELS, LESSON_TYPES, SPEAKS, TEACHES
from flaskblog.teachers.forms import AnswerForm, LessonRequestForm, TeacherForm, video_id
from flaskblog.users.utils import save_picture
from flaskblog.vocabulary.forms import ActionForm

teachers = Blueprint('teachers', __name__, url_prefix='/teachers')

PER_PAGE = 20
REQUESTS_A_DAY = 10  # one learner's; more is spam
SORTS = {'new': (TeacherProfile.date_created.desc(),),
         'cheap': (TeacherProfile.price, TeacherProfile.date_created.desc())}
_LISTS = ('teaches', 'speaks', 'lesson_types')


@teachers.before_request
def switched_on():
    if not features.enabled('teachers'):
        abort(404)


@teachers.app_template_global()
def teacher_labels(profile, field):
    """The names of a page's codes: ["Каталанська", ...]."""
    return [LABELS[field][code] for code in TeacherProfile.unpack(getattr(profile, field))
            if code in LABELS[field]]


@teachers.app_template_global()
def waiting_requests(user):
    """How many learners wait for this teacher's answer."""
    return (LessonRequest.query.join(TeacherProfile)
            .filter(TeacherProfile.user_id == user.id, LessonRequest.status == LessonRequest.NEW).count())


@teachers.route('')
def index():
    query = TeacherProfile.query.filter_by(status=TeacherProfile.APPROVED)
    chosen = {}
    for name, column, known in (('language', TeacherProfile.teaches, TEACHES),
                                ('speaks', TeacherProfile.speaks, SPEAKS),
                                ('type', TeacherProfile.lesson_types, LESSON_TYPES)):
        code = request.args.get(name)
        if code in dict(known):
            chosen[name] = code
            query = query.filter(column.contains(',{},'.format(code)))
    if request.args.get('kind') in dict(KINDS):
        chosen['kind'] = request.args['kind']
        query = query.filter_by(kind=chosen['kind'])
    top = request.args.get('price', type=int)
    if top is not None and 0 <= top <= 10000:
        chosen['price'] = top
        query = query.filter(TeacherProfile.price <= top)
    sort = request.args.get('sort') if request.args.get('sort') in SORTS else 'new'
    # Those who take new learners first, whatever the order.
    found = query.order_by(TeacherProfile.accepting.desc(), *SORTS[sort], TeacherProfile.id).paginate(
        page=request.args.get('page', 1, type=int), per_page=PER_PAGE, error_out=False)
    if sort != 'new':
        chosen['sort'] = sort
    return render_template('teachers.html', title=_('Викладачі'), found=found, chosen=chosen,
                           languages=TEACHES, speaks=SPEAKS, kinds=KINDS, types=LESSON_TYPES)


@teachers.route('/join')
def join():
    """What a teacher gets here, and the way in: with or without an account."""
    return render_template('teacher_join.html', title=_('Стати викладачем'))


@teachers.route('/me', methods=['GET', 'POST'])
@login_required
def me():
    profile = current_user.teacher_profile
    form = TeacherForm(obj=profile)
    if request.method == 'GET':
        if profile is None:
            form.name.data = current_user.username
        else:
            for name in _LISTS:
                getattr(form, name).data = TeacherProfile.unpack(getattr(profile, name))
            form.video.data = 'https://youtu.be/' + profile.video_id if profile.video_id else ''
            form.agree.data = True
    if form.validate_on_submit():
        _save(form, profile)
        return redirect(url_for('teachers.me'))
    return render_template('teacher_form.html', title=_('Анкета викладача'), form=form,
                           profile=profile, action_form=ActionForm())


def _save(form, profile):
    """Write the form into the teacher's page. What an editor reads sends it
    to them (again); a price or the languages change at once."""
    if profile is None:
        profile = TeacherProfile(user=current_user._get_current_object(), status=None)
    values = {name: getattr(form, name).data for name in
              ('name', 'kind', 'headline', 'about', 'experience', 'availability', 'price',
               'trial_price', 'accepting')}
    values['experience'] = values['experience'] or None
    values['availability'] = values['availability'] or None
    values['video_id'] = video_id(form.video.data)
    # A browser sends line breaks as \r\n: not a change of the text.
    for name in ('about', 'experience'):
        values[name] = values[name] and values[name].replace('\r\n', '\n')
    for name in _LISTS:
        values[name] = TeacherProfile.pack(getattr(form, name).data)
    changed = (bool(form.picture.data)
               or any(getattr(profile, name) != values[name] for name in TeacherProfile.REVIEWED))
    for name, value in values.items():
        setattr(profile, name, value)
    if form.picture.data:
        current_user.image_file = save_picture(form.picture.data)
    asked = changed or profile.status == TeacherProfile.REJECTED
    waiting = profile.status == TeacherProfile.PENDING
    if asked:
        profile.status = TeacherProfile.PENDING
    profile.locale = get_locale()
    profile.date_updated = datetime.utcnow()
    db.session.add(profile)
    db.session.commit()
    if asked and not waiting:
        letters.new_profile()
    if profile.approved:
        flash(_('Анкету оновлено.'), 'success')
    else:
        flash(_('Дякуємо! Анкету надіслано на перевірку. Коли редактор її схвалить, вона з’явиться в каталозі.'),
              'success')


@teachers.route('/me/delete', methods=['POST'])
@login_required
def delete():
    """Stop being a teacher here: the page and the requests to it go, the
    account stays."""
    profile = current_user.teacher_profile
    if profile is not None and ActionForm().validate_on_submit():
        db.session.delete(profile)
        db.session.commit()
        flash(_('Анкету викладача видалено.'), 'success')
    return redirect(url_for('users.account'))


def _visible(number):
    """A teacher's page: approved, or one's own, or for an editor."""
    profile = db.get_or_404(TeacherProfile, number)
    own = current_user.is_authenticated and profile.user_id == current_user.id
    if not (profile.approved or own or is_admin()):
        abort(404)
    return profile, own


def _request_form(profile):
    form = LessonRequestForm()
    form.lang.choices = [(code, LABELS['teaches'][code]) for code in TeacherProfile.unpack(profile.teaches)
                         if code in LABELS['teaches']]
    return form


@teachers.route('/<int:number>', methods=['GET', 'POST'])
def profile(number):
    """The teacher's page; the form under it (POST) asks for a lesson."""
    teacher, own = _visible(number)
    form = waiting = None
    if current_user.is_authenticated and not own and teacher.approved:
        waiting = LessonRequest.query.filter_by(teacher_id=teacher.id, student_id=current_user.id,
                                                status=LessonRequest.NEW).first()
        if teacher.accepting and waiting is None:
            form = _request_form(teacher)
            if request.method == 'GET' and current_user.has_email:
                form.contact.data = current_user.email
    if request.method == 'POST':
        if form is None:
            return redirect(url_for('teachers.profile', number=number))
        if form.validate_on_submit():
            today = LessonRequest.query.filter(
                LessonRequest.student_id == current_user.id,
                LessonRequest.date_created > datetime.utcnow() - timedelta(days=1)).count()
            if today >= REQUESTS_A_DAY:
                flash(_('Забагато запитів за один день. Спробуйте завтра.'), 'warning')
                return redirect(url_for('teachers.profile', number=number))
            lesson = LessonRequest(
                teacher=teacher, student=current_user._get_current_object(), lang=form.lang.data,
                trial=bool(form.trial.data and teacher.trial_price is not None),
                message=form.message.data, contact=form.contact.data, locale=get_locale())
            db.session.add(lesson)
            db.session.commit()
            letters.requested(lesson)
            flash(_('Запит надіслано. Відповідь викладача з’явиться на цій сторінці.'), 'success')
            return redirect(url_for('teachers.requests_page'))
    return render_template('teacher.html', title=teacher.name, teacher=teacher, own=own, form=form,
                           waiting=waiting)


@teachers.route('/requests')
@login_required
def requests_page():
    """Lesson requests: to me as a teacher, and mine to teachers."""
    profile = current_user.teacher_profile
    newest = LessonRequest.date_created.desc()
    received = (LessonRequest.query.filter_by(teacher_id=profile.id).order_by(newest).all()
                if profile else [])
    sent = LessonRequest.query.filter_by(student_id=current_user.id).order_by(newest).all()
    return render_template('teacher_requests.html', title=_('Запити на уроки'), profile=profile,
                           received=received, sent=sent, form=AnswerForm(formdata=None),
                           languages=LABELS['teaches'])


@teachers.route('/requests/<int:number>', methods=['POST'])
@login_required
def answer(number):
    """The teacher accepts or declines; the learner takes a request back."""
    lesson = db.get_or_404(LessonRequest, number)
    action = request.form.get('action')
    if action == 'cancel' and lesson.student_id == current_user.id:
        if ActionForm().validate_on_submit():
            db.session.delete(lesson)
            db.session.commit()
            flash(_('Запит видалено.'), 'success')
        return redirect(url_for('teachers.requests_page'))
    if lesson.teacher.user_id != current_user.id:
        abort(404)
    if action not in (LessonRequest.ACCEPTED, LessonRequest.DECLINED):
        abort(400)
    form = AnswerForm()
    if lesson.status != LessonRequest.NEW:
        flash(_('На цей запит ви вже відповіли.'), 'info')
    elif form.validate_on_submit():
        if action == LessonRequest.ACCEPTED and not form.reply.data:
            flash(_('Напишіть учневі, як і коли ви з ним зв’яжетеся.'), 'warning')
            return redirect(url_for('teachers.requests_page'))
        lesson.status, lesson.reply = action, form.reply.data or None
        lesson.date_answered = datetime.utcnow()
        db.session.commit()
        letters.answered(lesson)
        flash(_('Відповідь надіслано.'), 'success')
    else:
        flash(_('Відповідь не надіслано: вона задовга або сторінка була відкрита задовго.'), 'warning')
    return redirect(url_for('teachers.requests_page'))


@teachers.route('/review', methods=['GET', 'POST'])
@login_required
def review():
    """An editor approves teachers' pages, sends them back with a reason, or
    takes a published one out of the catalogue."""
    if not is_admin():
        abort(403)
    if request.method == 'POST':
        profile = db.get_or_404(TeacherProfile, request.form.get('id', type=int) or 0)
        action = request.form.get('action')
        note = (request.form.get('note') or '').strip()[:500]
        if action not in (TeacherProfile.APPROVED, TeacherProfile.REJECTED):
            abort(400)
        if not ActionForm().validate_on_submit():
            flash(_('Сторінка була відкрита задовго, і форма застаріла. Спробуйте ще раз.'), 'warning')
        elif request.form.get('seen') != profile.date_updated.isoformat():
            flash(_('Викладач щойно змінив анкету. Прочитайте її ще раз.'), 'warning')
        elif action == TeacherProfile.REJECTED and not note:
            flash(_('Напишіть викладачу, що треба виправити.'), 'warning')
        else:
            profile.status = action
            profile.review_note = note if action == TeacherProfile.REJECTED else None
            db.session.commit()
            letters.decided(profile)
            flash(_('Анкету опубліковано.') if profile.approved else _('Анкету повернуто викладачу.'), 'success')
        return redirect(url_for('teachers.review'))
    by_status = {status: TeacherProfile.query.filter_by(status=status)
                 .order_by(TeacherProfile.date_updated).all()
                 for status in (TeacherProfile.PENDING, TeacherProfile.APPROVED)}
    return render_template('teacher_review.html', title=_('Перевірка анкет'), form=ActionForm(),
                           pending=by_status[TeacherProfile.PENDING],
                           approved=by_status[TeacherProfile.APPROVED])
