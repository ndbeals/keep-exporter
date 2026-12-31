import datetime
import pathlib
import tempfile
import unittest

from gkeepapi.node import Note
from keep_exporter.export import build_note_unique_path

CREATED = datetime.datetime(2021, 9, 27, tzinfo=datetime.timezone.utc)


class FilenameTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name)

    def create(self, title):
        note = Note(id_="17a1b2c3d4e.abcdef0123456789")
        note.title = title
        note.timestamps.created = CREATED
        path = build_note_unique_path(self.directory, note, "%Y-%m-%d", {})
        path.touch()  # fails if the name is too long
        return path.name

    def test_long_titles(self):
        for char in "a\u00e9\u6f22\U0001f600":
            with self.subTest(char=char):
                first, second = self.create(char * 200), self.create(char * 200)
                self.assertTrue(first.startswith(f"2021-09-27 - {char * 50}"))
                self.assertTrue(second.endswith(".17a1b2c3d4e.abcdef0123456789.1.md"))

    def test_names_that_fit_are_not_cut(self):
        self.assertEqual(self.create("a" * 200), f"2021-09-27 - {'a' * 122}.md")
        self.assertEqual(
            self.create("\u6f22" * 79), f"2021-09-27 - {chr(0x6f22) * 79}.md"
        )


if __name__ == "__main__":
    unittest.main()
