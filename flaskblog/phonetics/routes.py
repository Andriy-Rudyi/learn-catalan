from flask import Blueprint, abort, render_template, request, url_for

from flaskblog import features, lesson_list
from flaskblog.i18n import content_language, gettext as _
from flaskblog.phonetics import service, speech, trainer, twisters

phonetics = Blueprint('phonetics', __name__)
phonetics.add_app_template_global(speech.page_config, 'speech_config')


@phonetics.route('/phonetics')
def index():
    lessons = service.load_lessons()
    rows = [lesson_list.row(lesson['number'], url_for('phonetics.lesson', slug=lesson['slug']), lesson['title'],
                            lesson.get('summary'), lesson['section'], lesson['level']) for lesson in lessons]
    return render_template(
        'phonetics_index.html',
        title=_('Фонетика'),
        lessons=lesson_list.arrange(rows, service.SECTION_ORDER),
        total=len(lessons),
        pdf_choices=lesson_list.pdf_choices([lesson['level'] for lesson in lessons]),
    )


@phonetics.route('/phonetics/trainer')
def trainer_page():
    if not features.enabled('phonetics_trainer'):
        abort(404)
    lang = content_language()
    units = trainer.units(lang)
    return render_template(
        'phonetics_trainer.html',
        title=_('Тренажер вимови'),
        units=units,
        lesson_urls={unit['slug']: url_for('phonetics.lesson', slug=unit['slug']) for unit in units},
        per_round=trainer.QUESTIONS_PER_ROUND,
        setup=trainer.setup(),
    )


@phonetics.route('/tongue-twisters')
def tongue_twisters():
    if not features.enabled('tongue_twisters'):
        abort(404)
    return render_template(
        'tongue_twisters.html',
        title=_('Скоромовки'),
        **twisters.page('ca', {lesson['slug']: (lesson['title'], url_for('phonetics.lesson', slug=lesson['slug']))
                               for lesson in service.load_lessons()}),
    )


@phonetics.route('/phonetics/<string:slug>')
def lesson(slug):
    lesson = service.get_lesson(slug)
    if lesson is None:
        abort(404)
    previous, following = service.neighbours(lesson)
    return render_template(
        'phonetics_lesson.html',
        title='{}. {}'.format(lesson['number'], lesson['title']),
        lesson=lesson,
        previous=previous,
        following=following,
        twisters=twisters.of_lesson(slug) if features.enabled('tongue_twisters') else [],
        show_answers=request.args.get('answers') == '1',
    )
