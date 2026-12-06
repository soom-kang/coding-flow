"""Checks for the base and combined release packages."""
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
WORK_ENTRY = "coding-flow-for-work/SKILL.md"


class ReleasePackageTests(unittest.TestCase):
    def build(self, directory, entries, *, base_only=False):
        source = io.BytesIO()
        with ZipFile(source, "w") as archive:
            for entry in entries:
                archive.writestr(f"skills/{entry}", entry)
        with patch.object(PACKAGE, "ROOT", directory), \
             patch.object(PACKAGE.subprocess, "check_output", return_value=source.getvalue()) as git:
            with redirect_stdout(io.StringIO()):
                PACKAGE.main(base_only=base_only)
        return directory / "dist", git.call_args.args[0]

    def test_base_only_packages_only_the_base_skill(self):
        with tempfile.TemporaryDirectory() as directory:
            dist, command = self.build(Path(directory), (BASE_ENTRY,), base_only=True)
            self.assertEqual(command[4:], ["skills/coding-flow/"])
            self.assertEqual(
                {entry.name for entry in dist.iterdir()},
                {"coding-flow.zip", "coding-flow.skill", "package-manifest.json"},
            )
            manifest = json.loads((dist / "package-manifest.json").read_text())
            self.assertEqual(set(manifest["archives"]), {"coding-flow.zip", "coding-flow.skill"})
            self.assertNotIn("work_bundle_files", manifest)
            with ZipFile(dist / "coding-flow.zip") as archive:
                self.assertEqual(archive.namelist(), [BASE_ENTRY])
            self.assertEqual((dist / "coding-flow.zip").read_bytes(),
                             (dist / "coding-flow.skill").read_bytes())

    def test_default_package_still_includes_both_skills(self):
        with tempfile.TemporaryDirectory() as directory:
            entries = (BASE_ENTRY, WORK_ENTRY)
            dist, command = self.build(Path(directory), entries)
            self.assertEqual(command[4:], ["skills/coding-flow/", "skills/coding-flow-for-work/"])
            manifest = json.loads((dist / "package-manifest.json").read_text())
            self.assertIn("coding-flow-work-bundle.zip", manifest["archives"])
            self.assertEqual(set(manifest["work_bundle_files"]), set(entries))
            with ZipFile(dist / "coding-flow-work-bundle.zip") as archive:
                self.assertEqual(set(archive.namelist()), set(entries))


if __name__ == "__main__":
    unittest.main()
