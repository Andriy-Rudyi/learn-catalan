"""The grammar course: an index of units and one page per unit."""

from flask import Blueprint, abort, render_template, request, url_for

from flaskblog import lesson_list
from flaskblog.grammar import service
from flaskblog.i18n import gettext as _
from flaskblog.models import GrammarUnit

grammar = Blueprint('grammar', __name__)

@grammar.route('/grammar')
def index():
    """The units, all or of a level, by number or by topic (flaskblog/lesson_list.py)."""
    units = GrammarUnit.query.order_by(GrammarUnit.number).all()
    rows = [lesson_list.row(unit.number, url_for('grammar.unit', slug=unit.slug), unit.l_title,
                            unit.l_summary, unit.section, unit.level) for unit in units]
    return render_template(
        'grammar_index.html',
        title=_('Граматика'),
        lessons=lesson_list.arrange(rows),
        total=len(units),
        pdf_choices=lesson_list.pdf_choices([unit.level for unit in units]),
    )


@grammar.route('/grammar/<string:slug>')
def unit(slug):
    unit = GrammarUnit.query.filter_by(slug=slug).first_or_404()
    previous, following = service.neighbours(unit)
    return render_template(
        'grammar_unit.html',
        title='{}. {}'.format(unit.number, unit.l_title),
        unit=unit,
        previous=previous,
        following=following,
        show_answers=request.args.get('answers') == '1',
    )


@grammar.route('/grammar/unit/<int:number>')
def unit_by_number(number):
    """Stable link by unit number, e.g. /grammar/unit/7."""
    unit = GrammarUnit.query.filter_by(number=number).first()
    if unit is None:
        abort(404)
    previous, following = service.neighbours(unit)
    return render_template(
        'grammar_unit.html',
        title='{}. {}'.format(unit.number, unit.l_title),
        unit=unit,
        previous=previous,
        following=following,
        show_answers=request.args.get('answers') == '1',
    )
