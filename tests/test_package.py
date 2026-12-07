"""Checks for the Coding Flow release package."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "package.py"
SPEC = spec_from_file_location("coding_flow_package", SCRIPT)
PACKAGE = module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)

BASE_ENTRY = "coding-flow/SKILL.md"


class ReleasePackageTests(unittest.TestCase):
    def test_build_packages_only_coding_flow(self):
        source = io.BytesIO()
        with ZipFile(source, "w") as archive:
            archive.writestr(f"skills/{BASE_ENTRY}", "Test entry")
            archive.writestr("skills/other/SKILL.md", "Another skill")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(PACKAGE, "ROOT", root), \
                 patch.object(PACKAGE.subprocess, "check_output", return_value=source.getvalue()) as git:
                with redirect_stdout(io.StringIO()):
                    PACKAGE.main()
            self.assertEqual(git.call_args.args[0][4:], ["skills/coding-flow/"])
            dist = root / "dist"
            self.assertEqual(
                {entry.name for entry in dist.iterdir()},
                {"coding-flow.zip", "coding-flow.skill", "package-manifest.json"},
            )
            manifest = json.loads((dist / "package-manifest.json").read_text())
            self.assertEqual(set(manifest["archives"]), {"coding-flow.zip", "coding-flow.skill"})
            self.assertEqual(set(manifest), {"skill", "archives", "files"})
            with ZipFile(dist / "coding-flow.zip") as archive:
                self.assertEqual(archive.namelist(), [BASE_ENTRY])
            self.assertEqual((dist / "coding-flow.zip").read_bytes(),
                             (dist / "coding-flow.skill").read_bytes())

if __name__ == "__main__":
    unittest.main()
