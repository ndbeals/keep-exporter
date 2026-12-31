import os
import pathlib
import tempfile
import unittest
from unittest import mock

from click.testing import CliRunner
from keep_exporter import cli


@unittest.skipUnless(os.name == "posix", "Windows has no file modes")
class SaveTokenTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = pathlib.Path(tmp.name) / "config"

    def save_token(self):
        """Saves a fake token, returns the mode of the config file"""
        keep = mock.Mock(**{"getMasterToken.return_value": "aas_et/fake"})
        args = ["--config", str(self.config), "-u", "user", "-p", "password"]
        with mock.patch.object(cli, "login", return_value=keep):
            CliRunner().invoke(cli.main, [*args, "savetoken"], catch_exceptions=False)
        self.assertIn("token = 'aas_et/fake'", self.config.read_text())
        return self.config.stat().st_mode & 0o777

    def test_new_config_is_private(self):
        self.assertEqual(self.save_token(), 0o600)

    def test_existing_config_becomes_private(self):
        for content in ('user = "user"\n', "token = 'aas_et/fake'\n"):
            with self.subTest(content=content):
                self.config.write_text(content)
                self.config.chmod(0o644)
                self.assertEqual(self.save_token(), 0o600)
                self.assertIn(content.split()[0], self.config.read_text())


if __name__ == "__main__":
    unittest.main()
