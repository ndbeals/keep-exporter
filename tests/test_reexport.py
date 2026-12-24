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


if __name__ == "__main__":
    unittest.main()
