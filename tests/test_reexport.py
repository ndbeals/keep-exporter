import contextlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from gkeepapi.node import Note
from keep_exporter.export import index_existing_files, naive_utc, write_note


class ReexportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name)
        self.note = Note(id_="note-1")
        write_note(self.directory / "note.md", True, self.note, "\u0410 \u2611")

    def test_index_ignores_locale_encoding(self):
        # an ASCII locale stands in for Windows, where the default is cp1252
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import pathlib, sys\n"
                "from keep_exporter.export import index_existing_files\n"
                "assert 'note-1' in index_existing_files(pathlib.Path(sys.argv[1]))",
                str(self.directory),
            ],
            env={
                **os.environ,
                "LC_ALL": "C",
                "PYTHONUTF8": "0",
                "PYTHONCOERCECLOCALE": "0",
            },
            check=True,
        )

    def test_index_skips_files_that_are_not_utf8(self):
        (self.directory / "other.md").write_bytes(b"caf\xe9")
        index = index_existing_files(self.directory)
        self.assertEqual(list(index), ["note-1"])
        self.assertEqual(
            index["note-1"].timestamp_updated,
            naive_utc(self.note.timestamps.updated),
        )

    def test_index_skips_files_with_unreadable_frontmatter(self):
        headers = ("{{title}}: [", "date: 2021-13-45", "2021: a number as key")
        for number, header in enumerate(headers):
            path = self.directory / f"other-{number}.md"
            path.write_text(f"---\n{header}\n---\ntext")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            index = index_existing_files(self.directory)
        self.assertEqual(list(index), ["note-1"])
        self.assertIn("3 errors", log.getvalue())

    def test_note_without_valid_timestamp_counts_as_changed(self):
        for timestamps in ("", "timestamps:", "timestamps: {updated: 2021-09-27}"):
            with self.subTest(timestamps=timestamps):
                (self.directory / "note.md").write_text(
                    f"---\ngoogle_keep_id: note-1\n{timestamps}\n---\ntext"
                )
                note = index_existing_files(self.directory)["note-1"]
                self.assertEqual(note.path, self.directory / "note.md")
                self.assertIsNone(note.timestamp_updated)


if __name__ == "__main__":
    unittest.main()
