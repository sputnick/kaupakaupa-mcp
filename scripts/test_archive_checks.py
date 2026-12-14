"""Adversarial ZIP fixtures must not escape the extraction directory."""

import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from test_package import extract_package


class ArchiveChecksTest(unittest.TestCase):
    def test_rejects_unsafe_members(self):
        for name, mode in [("../outside", stat.S_IFREG), ("/outside", stat.S_IFREG),
                           ("dir\\outside", stat.S_IFREG), ("link", stat.S_IFLNK),
                           ("dir//file", stat.S_IFREG), ("dir/./file", stat.S_IFREG)]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                archive = Path(directory) / "bad.zip"
                with zipfile.ZipFile(archive, "w") as bundle:
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = (mode | 0o644) << 16
                    bundle.writestr(entry, "payload")
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    extract_package(archive, Path(directory) / "target")
                self.assertFalse((Path(directory) / "outside").exists())

    def test_duplicate_paths_fail_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "bad.zip"
            with warnings.catch_warnings(), zipfile.ZipFile(archive, "w") as bundle:
                warnings.simplefilter("ignore", UserWarning)
                for data in ["first", "replacement"]:
                    entry = zipfile.ZipInfo("plugin.json")
                    entry.external_attr = 0o100644 << 16
                    bundle.writestr(entry, data)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                extract_package(archive, Path(directory) / "target")

    def test_regular_nested_member_is_usable(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "good.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                entry = zipfile.ZipInfo("skills/example/SKILL.md")
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, "A skill")
            target = Path(directory) / "target"
            extract_package(archive, target)
            self.assertEqual((target / "skills/example/SKILL.md").read_text(), "A skill")


if __name__ == "__main__":
    unittest.main()
