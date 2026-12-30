"""Standalone regression cases for scripted calls. Run with python3 -IB."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_loading


class CallChecks(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        folder = self.root / 'definitions'
        folder.mkdir()
        (folder / 'test.txt').write_text("""
empire = {
    has_[[!allow_invalid]valid_]civic = example
}
options = {
    [[mode] name = "$mode$"]
    amount = $AGE|0$
}
needs = {
    # $COMMENT$ is not a parameter
    amount = $amount$
    [[amount] value = $amount$ ]
    name = "$ROOM|no$"
}
plain = {
    always = yes
}
""", encoding='utf-8-sig')
        self.defs = check_loading.definitions(folder)

    def test_nested_column_one_is_not_a_definition(self):
        folder = self.root / 'definitions'
        test = folder / 'observer.txt'
        test.write_text('  hook = {\nif = { log = "}" } # {\nif = { x = $X$ }\n}\n')
        defs = check_loading.definitions(folder)
        self.assertNotIn('if', defs)
        self.assertEqual(check_loading.call_signature(defs['hook'][1])[0], {'X'})
        test.write_text('hook = {\n}\n   hook = { }\n')
        with self.assertRaisesRegex(ValueError, 'Duplicate definition hook'):
            check_loading.definitions(folder)

    def check_source(self, source):
        (self.root / 'caller.txt').write_text(
            'event = {\n' + source + '\n}\n', encoding='utf-8-sig')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check_loading.check_calls(self.root, self.defs)
        return output.getvalue()

    def test_valid_forms(self):
        logged = self.check_source(r"""
        empire = no
        empire = yes
        limit = { empire = { allow_invalid = yes } }
        options = no
        options = { AGE = $AGE|0$ mode = "a # b = { }" }
        needs = { amount = @\[( 90 * $PROGRESS$ )] }
        needs = { amount = 0 ROOM = yes }
        # needs = no
        log = "needs = yes"
        """)
        self.assertIn('7 calls', logged)

    def test_required_outside_guard(self):
        body = self.defs['needs'][1]
        self.assertEqual(check_loading.call_signature(body), ({'amount'}, {'ROOM'}))
        for source in ('needs = no', 'needs = yes', 'needs = {}', 'needs = { ROOM = yes }'):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, r'caller\.txt:2 .*amount'):
                self.check_source(source)

    def test_bad_arguments_still_fail(self):
        for source in (
            'empire = { allow_invald = yes }',
            'empire = { allow_invalid = no allow_invalid = yes }',
            'needs = { amount = 1 room = yes }',
            'needs = { AMOUNT = 1 }',
            'needs = { amount = 1 amount = 1 }',
            'needs = { amount = }',
            r'needs = { amount = @\[5 }',
            'needs = { amount = 1 extra }',
            'plain = { bogus = yes }',
        ):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, r'caller\.txt:2 '):
                self.check_source(source)

    def test_unbalanced_braces(self):
        for source in ('plain = {', '}'):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, 'brace'):
                self.check_source(source)


if __name__ == '__main__':
    unittest.main()
