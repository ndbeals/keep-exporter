import datetime
import pathlib
import tempfile
import unittest
from unittest import mock

import frontmatter
from click.testing import CliRunner
from gkeepapi.node import Note
from keep_exporter import cli

UPDATED = datetime.datetime(2021, 9, 27, 15, 59, 16, 123000)


class Iso8601Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name) / "export"
        self.config = pathlib.Path(tmp.name) / "config"
        self.note = Note(id_="note-1")
        for field in ("created", "edited", "updated", "trashed"):
            setattr(self.note.timestamps, field, UPDATED)

    def export(self, *flags):
        """Runs an export of one note, returns the log, the exported file and its timestamps"""
        keep = mock.Mock(**{"all.return_value": [self.note]})
        args = ["-u", "user", "-t", "token", "-d", str(self.directory)]
        with mock.patch.object(cli, "login", return_value=keep):
            result = CliRunner().invoke(
                cli.main,
                ["--config", str(self.config), *args, *flags],
                catch_exceptions=False,
            )
        (path,) = self.directory.glob("*.md")  # exactly one, never a duplicate
        return result.output, path, frontmatter.load(str(path))["timestamps"]

    def test_header_uses_iso8601(self):
        _, _, timestamps = self.export("--iso8601")
        fields = ("created", "edited", "updated", "trashed")
        self.assertEqual(timestamps, dict.fromkeys(fields, "2021-09-27T15:59:16"))

    def test_header_defaults_to_epoch(self):
        _, _, timestamps = self.export()
        self.assertEqual(timestamps["updated"], UPDATED.timestamp())

    def test_unchanged_note_is_skipped_whichever_format_it_has(self):
        for first, second in (
            (["--iso8601"], ["--iso8601"]),
            (["--iso8601"], []),
            ([], ["--iso8601"]),
        ):
            with self.subTest(first=first, second=second):
                _, path, _ = self.export(*first)
                before = path.read_bytes()
                log, path, _ = self.export(*second)
                self.assertIn("1 unchanged, 0 updated, 0 new", log)
                self.assertEqual(path.read_bytes(), before)
                path.unlink()

    def test_unquoted_timestamps_are_read(self):
        _, path, _ = self.export("--iso8601")
        path.write_text(
            path.read_text().replace("'2021-09-27T15:59:16'", "2021-09-27T15:59:16")
        )
        log, _, _ = self.export("--iso8601")
        self.assertIn("1 unchanged, 0 updated, 0 new", log)

    def test_changed_note_is_updated(self):
        self.export("--iso8601")
        self.note.timestamps.updated = UPDATED + datetime.timedelta(seconds=1)
        log, _, timestamps = self.export("--iso8601")
        self.assertIn("0 unchanged, 1 updated, 0 new", log)
        self.assertEqual(timestamps["updated"], "2021-09-27T15:59:17")


if __name__ == "__main__":
    unittest.main()
