"""Build the release downloads from the committed installable skill."""
import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "skills/coding-flow/"


def main():
    # git archive excludes local files such as private footage and generated caches.
    source = subprocess.check_output(
        ["git", "archive", "--format=zip", "HEAD", PREFIX], cwd=ROOT
    )
    with zipfile.ZipFile(io.BytesIO(source)) as tracked:
        files = {name[len(PREFIX):]: tracked.read(name)
                 for name in sorted(tracked.namelist())
                 if name.startswith(PREFIX) and not name.endswith("/")}
    if "SKILL.md" not in files:
        raise ValueError("No committed skill to package")

    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    archive = out / "coding-flow.zip"
    with zipfile.ZipFile(archive, "w") as package:
        for name, data in files.items():
            entry = zipfile.ZipInfo("coding-flow/" + name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as package:
        for name, expected in files.items():
            if package.read("coding-flow/" + name) != expected:
                raise ValueError(f"Archive mismatch for {name}")
    payload = archive.read_bytes()
    (out / "coding-flow.skill").write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    manifest = {
        "skill": "coding-flow",
        "archives": {name: digest for name in ("coding-flow.zip", "coding-flow.skill")},
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    (out / "package-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Packaged {len(files)} files. SHA-256 {digest}")


if __name__ == "__main__":
    main()
