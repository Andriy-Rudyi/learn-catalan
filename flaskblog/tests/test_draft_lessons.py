"""scripts/draft_lessons.py: German and French drafts come in Catalan and
Spanish, with the words of the language the same in both."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'scripts'))
import draft_lessons  # noqa: E402

CATALAN = {'title': 'El genitiu', 'summary': 'Aprendràs el genitiu.',
           'paragraphs': ['El genitiu indica possessió: das Auto des Vaters.'],
           'table': {'head': ['Cas', 'Masculí'], 'rows': [['Genitiv', 'des Mannes']], 'lang_columns': [1]},
           'examples': [['Das ist das Auto meines Vaters.', 'És el cotxe del meu pare.'],
                        ['Wegen des Regens bleiben wir hier.', 'Per culpa de la pluja ens quedem aquí.'],
                        ['Der Name der Stadt ist lang.', 'El nom de la ciutat és llarg.']]}
SPANISH = {'title': 'El genitivo', 'summary': 'Aprenderás el genitivo.',
           'paragraphs': ['El genitivo indica posesión: das Auto des Vaters.'],
           'table': {'head': ['Caso', 'Masculino'], 'rows': [['Genitiv', 'des Mannes']]},
           'examples': [['Das ist das Auto meines Vaters.', 'Es el coche de mi padre.'],
                        ['Wegen des Regens bleiben wir hier.', 'Por la lluvia nos quedamos aquí.'],
                        ['Der Name der Stadt ist lang.', 'El nombre de la ciudad es largo.']]}


class DraftTests(unittest.TestCase):

    def test_german_is_drafted_in_catalan_then_spanish(self):
        answers = [(CATALAN, 'model'), (SPANISH, 'model')]
        with mock.patch.object(draft_lessons, 'ask', side_effect=answers) as ask:
            item, model, problems = draft_lessons.draft('de', 'grammar', 'The genitive case', 'B1',
                                                        draft_lessons.FIRST_LANGUAGES['de'])
        self.assertIn('Catalan', ask.call_args_list[0][0][0])
        self.assertIn('into\nSpanish', ask.call_args_list[1][0][0])
        self.assertEqual([], problems)
        self.assertEqual('B1', item['level'])
        self.assertNotIn('title', item)
        self.assertEqual('El genitiu', item['ca']['title'])
        self.assertEqual('El genitivo', item['es']['title'])
        self.assertEqual([1], item['es']['table']['lang_columns'])
        self.assertNotIn('level', item['es'])

    def test_a_translation_that_changes_the_german_is_reported(self):
        changed = dict(SPANISH, examples=[['Es el coche de mi padre.', 'Es el coche de mi padre.']] + SPANISH['examples'][1:])
        with mock.patch.object(draft_lessons, 'ask', side_effect=[(CATALAN, 'm'), (changed, 'm')]):
            _item, _model, problems = draft_lessons.draft('de', 'grammar', 'The genitive case', 'B1', ('ca', 'es'))
        self.assertEqual(['es: the examples differ between the translations'], problems)

    def test_other_sections_keep_their_language(self):
        with mock.patch.object(draft_lessons, 'ask', return_value=(dict(CATALAN, title='Genitive'), 'm')) as ask:
            item, _model, _problems = draft_lessons.draft('uk', 'grammar', 'The genitive case', 'A2', 'en')
        self.assertEqual(1, ask.call_count)
        self.assertEqual('Genitive', item['title'])
        self.assertNotIn('ca', item)


if __name__ == '__main__':
    unittest.main()
