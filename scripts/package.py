"""Build the base and work bundle downloads from committed skill files."""
import argparse
import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "coding-flow"
WORK = "coding-flow-for-work"
BASE_ARCHIVE = "coding-flow.zip"
WORK_ARCHIVE = "coding-flow-work-bundle.zip"


def write_archive(archive, files):
    with zipfile.ZipFile(archive, "w") as package:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as package:
        for name, expected in files.items():
            if package.read(name) != expected:
                raise ValueError(f"Archive mismatch for {name}")


def main(base_only=False):
    # Package the committed tree so local work and generated files stay out of releases.
    skills = (BASE,) if base_only else (BASE, WORK)
    prefixes = tuple(f"skills/{skill}/" for skill in skills)
    source = subprocess.check_output(
        ["git", "archive", "--format=zip", "HEAD", *prefixes],
        cwd=ROOT,
    )
    with zipfile.ZipFile(io.BytesIO(source)) as tracked:
        files = {name[len("skills/"):]: tracked.read(name)
                 for name in sorted(tracked.namelist())
                 if name.startswith(prefixes) and not name.endswith("/")}
    for skill in skills:
        if f"{skill}/SKILL.md" not in files:
            raise ValueError(f"No committed {skill} entry to package")

    base_files = {name: data for name, data in files.items() if name.startswith(f"{BASE}/")}
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    write_archive(out / BASE_ARCHIVE, base_files)
    payload = (out / BASE_ARCHIVE).read_bytes()
    (out / "coding-flow.skill").write_bytes(payload)
    archives = [BASE_ARCHIVE, "coding-flow.skill"]
    if not base_only:
        write_archive(out / WORK_ARCHIVE, files)
        archives.append(WORK_ARCHIVE)

    manifest = {
        "skill": BASE,
        "archives": {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
                     for name in archives},
        "files": {name[len(BASE) + 1:]: hashlib.sha256(data).hexdigest()
                  for name, data in base_files.items()},
    }
    if not base_only:
        manifest["work_bundle_files"] = {
            name: hashlib.sha256(data).hexdigest() for name, data in files.items()
        }
    (out / "package-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if base_only:
        print(f"Packaged {len(base_files)} base files.")
    else:
        print(f"Packaged {len(base_files)} base files and {len(files)} work bundle files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-only", action="store_true", help="Build the base downloads and manifest.")
    main(base_only=parser.parse_args().base_only)
