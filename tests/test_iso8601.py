import datetime
import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

import frontmatter
from click.testing import CliRunner
from gkeepapi.node import Note
from keep_exporter import cli

UPDATED = datetime.datetime(
    2021, 9, 27, 15, 59, 16, 123000, tzinfo=datetime.timezone.utc
)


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
        self.assertEqual(
            timestamps["updated"], UPDATED.replace(tzinfo=None).timestamp()
        )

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

    @unittest.skipUnless(hasattr(time, "tzset"), "can't change the timezone")
    def test_exports_match_older_versions_in_other_timezones(self):
        self.addCleanup(time.tzset)
        environ = mock.patch.dict(os.environ, TZ="America/New_York")
        environ.start()
        self.addCleanup(environ.stop)
        time.tzset()
        # epochs as written by 2.0.1, which reads the UTC time as local time
        for utc, epoch in (
            ("2021-01-15T23:30:00", 1610771400.0),
            ("2021-07-15T23:30:00", 1626406200.0),
            ("2021-03-14T02:30:00", 1615707000.0),  # skipped by DST
            ("2021-11-07T01:30:00", 1636263000.0),  # repeated by DST
        ):
            for flags, expected in (([], epoch), (["--iso8601"], utc)):
                with self.subTest(utc=utc, flags=flags):
                    value = datetime.datetime.fromisoformat(utc + "+00:00")
                    self.note.timestamps.created = value
                    self.note.timestamps.updated = value
                    _, path, timestamps = self.export(*flags)
                    self.assertEqual(timestamps["created"], expected)
                    self.assertEqual(timestamps["updated"], expected)
                    log, _, _ = self.export(*flags)
                    self.assertIn("1 unchanged, 0 updated, 0 new", log)
                    path.unlink()

    def test_filename_date_has_no_timezone(self):
        _, path, _ = self.export("--date-format=%Y-%m-%d%z")
        self.assertEqual(path.name, "2021-09-27 - untitled.md")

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
