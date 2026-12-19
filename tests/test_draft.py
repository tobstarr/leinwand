import unittest
from pathlib import Path
from unittest import mock

from leinwand import draft
from tests.test_leinwand import Base

MAIL = "To: a@example.com\nSubject: Plan\n\nHello Robin,\n\nsee you on Saturday at ten.\n\nBest\nAlex\n"


class DraftTest(Base):
    def test_parse(self):
        self.assertEqual(draft.parse("to: a@example.com,\n  b@example.com\r\nSUBJECT: x: y\n\n\n\none\n \n\ntwo\n"),
                         ([("To", "a@example.com, b@example.com"), ("Subject", "x: y")], "one\n\ntwo"))
        for bad in "", "Hello\n\nTo: x", "From: x\n\nHello", "To: x\nHello\n\nx":
            with self.assertRaises(ValueError, msg=bad):
                draft.parse(bad)

    def test_marked(self):
        for old, new, want in (
                (None, "a b", ["a b"]), ("a b", "a b", ["a b"]), ("", "a b", ["<mark>a b</mark>"]),
                ("a b c", "a x y c", ["a <mark>x y</mark> c"]), ("a b c", "a c", ['a <i class="cut"></i>c']),
                ("a b", "a", ['a<i class="cut"></i>']), ("a\n\nb", "a\n\nnew\n\nb", ["a", "<mark>new</mark>", "b"]),
                ("a", "a\nb", ["a\n<mark>b</mark>"]), ("a", "<b>&", ["<mark>&lt;b&gt;&amp;</mark>"]), ("a", "", [])):
            self.assertEqual(draft.marked(new, old), want, (old, new))

    def test_page_marks_changes_but_not_another_mail(self):
        self.assertNotIn("<mark>", draft.page(MAIL))
        self.assertNotIn("<mark>", draft.page(MAIL, MAIL))
        changed = MAIL.replace("ten", "eleven").replace("a@ex", "b@ex").replace("\n\nHello", "\nAttachment: x.pdf\n\nHello")
        page = draft.page(changed, MAIL)
        for text in "<mark>eleven.</mark>", "<dd><mark>b@example.com</mark>", "<dt>Attachment<dd><mark>x.pdf</mark>":
            self.assertIn(text, page)
        self.assertNotIn("<mark>", draft.page("To: c@example.org\nSubject: Offer\n\nSomething else entirely.", MAIL))

    def test_command_remembers_what_was_shown(self):
        f = self.tmp / "mail.txt"
        f.write_text(MAIL)

        def shown():
            return (self.store.folder(self.store.overlay()) / "index.html").read_text()
        self.assertEqual(self.run_cli("draft", str(f))[0], 0)
        self.assertNotIn("<mark>", shown())
        f.write_text(MAIL.replace("ten", "eleven"))
        self.assertIn("<mark>eleven.</mark>", self.run_cli("draft", "--print", str(f))[1])
        self.run_cli("draft", str(f))
        self.assertIn("<mark>eleven.</mark>", shown())
        self.run_cli("draft", str(f))  # nothing new since then
        self.assertNotIn("<mark>", shown())
        f.write_text(MAIL)
        self.run_cli("draft", "--fresh", str(f))
        self.assertNotIn("<mark>", shown())
        page = self.store.overlay()
        self.assertEqual(self.run_cli("draft", "-", stdin="no header")[0], 1)
        self.assertEqual(self.run_cli("draft", str(self.tmp / "missing"))[0], 1)
        self.assertEqual(self.store.overlay(), page)

    def test_old_versions_are_deleted(self):
        with mock.patch.object(draft, "KEEP", 3):
            for i in range(6):
                draft.Memory(self.tmp / "d", str(i)).write(MAIL)
        self.assertEqual(len(list((self.tmp / "d").iterdir())), 3)

    def test_example(self):
        draft.parse((Path(__file__).parent.parent / "examples" / "mail.txt").read_text())


if __name__ == "__main__":
    unittest.main()
