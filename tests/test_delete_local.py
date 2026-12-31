import pathlib
import tempfile
import unittest

from gkeepapi.node import Blob, Note
from keep_exporter.export import (
    delete_local_only_files,
    index_existing_files,
    write_note,
)


def media(note, id_, type_="IMAGE", mimetype="image/png"):
    """Attaches a fake media file to a note"""
    raw = Blob(parent_id=note.id).save()
    raw["id"] = id_
    raw["blob"] = {"type": type_, "mimetype": mimetype, "byte_size": 4}
    blob = Blob(parent_id=note.id)
    blob.load(raw)
    note.append(blob)


class DeleteLocalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = pathlib.Path(tmp.name)
        self.note = Note(id_="note-1")
        write_note(self.directory / "note.md", True, self.note, "")

    def add(self, name):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"data")
        return path

    def delete_local(self, *keep_notes):
        return delete_local_only_files(
            index_existing_files(self.directory),
            {note.id: note for note in keep_notes},
            True,
        )

    def test_files_that_are_not_from_keep_are_kept(self):
        names = (".git/config", "photo.jpg", "docs/a.pdf", "media/a.jpg", "media/me/b")
        paths = [self.add(name) for name in names]
        self.assertEqual(self.delete_local(self.note), (0, 0))
        self.assertEqual([path for path in paths if not path.exists()], [])

    def test_media_still_in_keep_is_kept(self):
        # no known extension for the mimetype, and an ID without a dot
        media(self.note, "1a.2b", mimetype="image/unknown")
        media(self.note, "3c")
        paths = [self.add("media/note-1/1a.2bNone"), self.add("media/note-1/3c.png")]
        self.assertEqual(self.delete_local(self.note), (0, 0))
        self.assertEqual([path for path in paths if not path.exists()], [])

    def test_media_removed_from_a_note_is_deleted(self):
        media(self.note, "1a.2b")
        kept = self.add("media/note-1/1a.2b.png")
        removed = self.add("media/note-1/3c.4d.png")
        self.assertEqual(self.delete_local(self.note), (0, 1))
        self.assertTrue(kept.exists())
        self.assertFalse(removed.exists())

    def test_deleted_note_is_deleted_with_its_media(self):
        path = self.add("media/note-1/1a.2b.png")
        self.assertEqual(self.delete_local(), (1, 1))
        self.assertFalse(path.exists())
        self.assertFalse((self.directory / "note.md").exists())


if __name__ == "__main__":
    unittest.main()
