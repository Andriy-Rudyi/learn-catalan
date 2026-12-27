"""The site's own stylesheets parse: one brace left open (a merge can drop
one) makes the browser drop every rule after it."""

import os
import re
import unittest

STATIC = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')


class StylesheetTests(unittest.TestCase):

    def test_braces_are_closed(self):
        for name in sorted(os.listdir(STATIC)):
            if not name.endswith('.css'):
                continue
            with open(os.path.join(STATIC, name), encoding='utf-8') as handle:
                text = re.sub(r'/\*.*?\*/', '', handle.read(), flags=re.S)
            depth = 0
            for number, line in enumerate(text.split('\n'), 1):
                depth += line.count('{') - line.count('}')
                self.assertGreaterEqual(depth, 0, '{}: a brace closed twice by line {}'.format(name, number))
            self.assertEqual(0, depth, '{}: a brace left open'.format(name))
