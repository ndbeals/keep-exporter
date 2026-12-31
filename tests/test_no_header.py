import pathlib
import tempfile
import unittest
from unittest import mock

from click.testing import CliRunner
from gkeepapi.node import Note
from keep_exporter import cli


class NoHeaderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name) / "export"
        self.config = pathlib.Path(tmp.name) / "config"
        self.notes = [Note(id_="note-1"), Note(id_="note-2")]
        for note in self.notes:
            note.title = "same title"
            note.text = f"text of {note.id}"

    def export(self):
        """Runs an export without headers, returns the content of all files"""
        keep = mock.Mock(**{"all.return_value": self.notes})
        args = ["-u", "user", "-t", "token", "-d", str(self.directory), "--no-header"]
        with mock.patch.object(cli, "login", return_value=keep):
            CliRunner().invoke(
                cli.main, ["--config", str(self.config), *args], catch_exceptions=False
            )
        return {path.name: path.read_text() for path in self.directory.glob("*.md")}

    def test_unchanged_notes_are_not_duplicated(self):
        first = self.export()
        self.assertEqual(len(first), 2)
        self.assertEqual(self.export(), first)

    def test_changed_note_does_not_overwrite_anything(self):
        first = self.export()
        self.notes[0].text = "new text"
        second = self.export()
        self.assertEqual(len(second), 3)
        self.assertLessEqual(first.items(), second.items())
        self.assertEqual(self.export(), second)


if __name__ == "__main__":
    unittest.main()
