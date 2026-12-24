import unittest

from gkeepapi.node import List, Note
from keep_exporter.export import build_markdown

TEXT = "Lorem ipsum dolor sit amet, consectetur"


class MarkdownTest(unittest.TestCase):
    def test_checkboxes_stay_on_one_line(self):
        note = List(id_="note-1")
        for _ in range(12):
            note.add(TEXT, False)
        lines = build_markdown(note, []).splitlines()
        self.assertEqual(lines.count(f"- [ ] {TEXT}"), 12)

    def test_long_line_is_not_wrapped(self):
        note = Note(id_="note-1")
        note.text = " ".join([TEXT] * 5)
        self.assertIn(note.text, build_markdown(note, []).splitlines())


if __name__ == "__main__":
    unittest.main()
