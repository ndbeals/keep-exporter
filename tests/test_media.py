import pathlib
import tempfile
import unittest
from unittest import mock

import requests
from click.testing import CliRunner
from gkeepapi.node import Blob, Note
from keep_exporter import cli


def media(note, id_, type_="IMAGE", mimetype="image/png"):
    """Attaches a fake media file to a note"""
    raw = Blob(parent_id=note.id).save()
    raw["id"] = id_
    raw["blob"] = {"type": type_, "mimetype": mimetype, "byte_size": 4}
    blob = Blob(parent_id=note.id)
    blob.load(raw)
    note.append(blob)


def response(status, content):
    ret = requests.Response()
    ret.status_code = status
    ret._content = content
    ret.url = "https://example.com/private-link"
    return ret


class MediaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name) / "export"
        self.config = pathlib.Path(tmp.name) / "config"
        self.note = Note(id_="note-1")
        media(self.note, "1a.2b")
        self.media_file = self.directory / "media" / "note-1" / "1a.2b.png"
        self.keep = mock.Mock(**{"all.return_value": [self.note, Note(id_="note-2")]})
        self.download = self.keep._media_api._session.get

    def export(self):
        args = ["-u", "user", "-t", "token", "-d", str(self.directory)]
        with mock.patch.object(cli, "login", return_value=self.keep):
            return CliRunner().invoke(
                cli.main, ["--config", str(self.config), *args], catch_exceptions=False
            )

    def test_failed_download_is_reported_and_retried(self):
        for failure in (
            {"return_value": response(500, b"<html>")},
            {"side_effect": requests.ConnectionError("private-link")},
        ):
            with self.subTest(failure=failure):
                self.download.configure_mock(**failure)
                result = self.export()
                self.assertEqual(result.exit_code, 1)
                self.assertIn("1 failed", result.output)
                self.assertNotIn("private-link", result.output)
                self.assertFalse(self.media_file.exists())
                # the notes themselves are still exported
                notes = list(self.directory.glob("*.md"))
                self.assertEqual(len(notes), 2)
                for path in notes:
                    path.write_text(path.read_text() + "local edit")

                self.download.configure_mock(
                    side_effect=None, return_value=response(200, b"data")
                )
                result = self.export()
                self.assertEqual(result.exit_code, 0)
                self.assertIn("2 unchanged, 0 updated, 0 new", result.output)
                self.assertEqual(self.media_file.read_bytes(), b"data")
                for path in notes:
                    self.assertTrue(path.read_text().endswith("local edit"))
                    path.unlink()
                self.media_file.unlink()

    def test_reply_without_a_link_to_the_file(self):
        self.keep._media_api.get.side_effect = KeyError("location")
        self.assertEqual(self.export().exit_code, 1)
        self.assertEqual(len(list(self.directory.glob("*.md"))), 2)

    def test_failed_download_keeps_the_old_copy(self):
        self.media_file.parent.mkdir(parents=True)
        self.media_file.write_bytes(b"old")
        self.download.return_value = response(500, b"<html>")
        self.assertEqual(self.export().exit_code, 1)
        self.assertEqual(self.media_file.read_bytes(), b"old")

    def test_failed_write_leaves_no_file(self):
        self.download.return_value = response(200, "text can't be written as bytes")
        with self.assertRaises(TypeError):
            self.export()
        self.assertFalse(self.media_file.exists())

    def test_downloaded_media_is_not_downloaded_again(self):
        self.download.return_value = response(200, b"data")
        self.export()
        self.assertIn("0 downloaded, 0 deleted, 0 failed", self.export().output)


if __name__ == "__main__":
    unittest.main()
