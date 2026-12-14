"""Language boundaries for direct cell requests; the parser never executes a cell."""
import unittest

from wb_jupyter.comments import instructions
from wb_jupyter.editing import InterfaceError


def read(source, cell_type='code', language='python'):
    return instructions(dict(source=source, cell_type=cell_type, language=language))


class CommentRequests(unittest.TestCase):
    def test_explicit_blocks_and_editor_ranges(self):
        text = 's = """\n# request: quoted example\n"""\n# request: Plot Y\n# first panel\n#\n# second panel\nx = 2\n# request: Explain X'
        self.assertEqual(read(text)['blocks'], [
            {'start': 3, 'end': 6, 'instruction': 'Plot Y\nfirst panel\n\nsecond panel'},
            {'start': 8, 'end': 8, 'instruction': 'Explain X'}])

    def test_histogram_comments_and_empty_inputs(self):
        lines = '# dat is [N,2] array\n# dat[:,0] is X\n# dat[:,1] is Y\n# make histogram based on Y'
        self.assertIn('make histogram based on Y', read(lines)['ordinary'])
        for source in ('', '#!/usr/bin/env python', '# SPDX-License-Identifier: MIT', "x = '# request: quoted'"):
            self.assertEqual(read(source), {'blocks': [], 'ordinary': ''})

    def test_shell_heredoc_quotes_and_real_block(self):
        text = "%%bash\ncat <<-'SAMPLE'\n# request: embedded\n\tSAMPLE\necho 'quoted\n# request: example'\n# request: Explain velocity\n# Keep units"
        self.assertEqual(read(text)['blocks'], [{'start': 6, 'end': 7, 'instruction': 'Explain velocity\nKeep units'}])

    def test_markdown_excludes_fences_and_indented_examples(self):
        text = '~~~md\n<!-- # request: Displayed example -->\n~~~\n    <!-- # request: Example -->\n<!-- # request: Explain\nY -->'
        self.assertEqual(read(text, 'markdown')['blocks'], [{'start': 4, 'end': 5, 'instruction': 'Explain\nY'}])
        with self.assertRaises(InterfaceError):
            read('<!-- # request: Unclosed', 'markdown')
