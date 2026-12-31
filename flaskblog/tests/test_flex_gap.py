# flaskblog/tests/test_flex_gap.py

import importlib.util
import os
import re
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts', 'flex_gap_fallback.py')


class FlexGapFallbackTests(unittest.TestCase):
    """static/flex-gap.css follows the flex gaps of main.css and modern.css."""

    def test_up_to_date(self):
        spec = importlib.util.spec_from_file_location('flex_gap_fallback', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with open(module.OUTPUT, encoding='utf-8') as handle:
            self.assertEqual(module.fallback_css(), handle.read(),
                             'run: python scripts/flex_gap_fallback.py')

    def test_menu_link(self):
        with open(os.path.join(os.path.dirname(SCRIPT), '..', 'flaskblog', 'static', 'flex-gap.css')) as handle:
            css = handle.read()
        self.assertIn('html.no-flex-gap[data-design="modern"] .lc-menu-link > :not(:last-child)', css)
        self.assertNotIn('.lc-page >', css)

    def _css(self, name):
        with open(os.path.join(os.path.dirname(SCRIPT), '..', 'flaskblog', 'static', name), encoding='utf-8') as handle:
            return handle.read()

    def test_wrapped_rows_do_not_touch(self):
        self.assertIn('html.no-flex-gap .d-flex.flex-wrap.gap-2 > * { margin-bottom: .5rem; }', self._css('flex-gap.css'))

    def test_the_menu_button_has_lines(self):
        """Before Chrome 83 they were 0 wide, and an old tablet showed no menu."""
        self.assertRegex(self._css('main.css'), r'\.lc-burger span \{[^}]*\bwidth: 18px')

    def test_every_block_is_closed(self):
        for name in ('main.css', 'modern.css', 'flex-gap.css', 'admin.css'):
            depth = 0
            for letter in re.sub(r'/\*.*?\*/', '', self._css(name), flags=re.S):
                depth += {'{': 1, '}': -1}.get(letter, 0)
                self.assertIn(depth, (0, 1, 2), name)   # a rule, or a rule inside @media
            self.assertEqual(0, depth, name)
