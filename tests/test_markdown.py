import pathlib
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

    def test_note_migrated_from_assistant(self):
        url = "https://support.google.com/keep/?p=migrated_from_assistant"
        raw = Note(id_="note-1").save()
        # the link has no title or description
        link = {"kind": "notes#webLink", "url": url, "provenanceUrl": url}
        raw["annotationsGroup"]["annotations"] = [{"id": "link-1", "webLink": link}]
        note = Note()
        note.load(raw)
        self.assertIn(f"({url})", build_markdown(note, []))

    def test_media_links_are_relative_to_the_note(self):
        path = pathlib.Path("/export/media/note-1/1a.2b.png")
        markdown = build_markdown(Note(id_="note-1"), [path])
        self.assertIn("![](media/note-1/1a.2b.png)", markdown)


if __name__ == "__main__":
    unittest.main()
