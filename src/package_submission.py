from __future__ import annotations

import argparse
import fnmatch
import hashlib
import zipfile
from pathlib import Path


EXCLUDED_PARTS = {
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "temp",
    "venv",
}
EXCLUDED_SUFFIXES = {
    ".key",
    ".pem",
    ".pyc",
    ".pyo",
}
EXCLUDED_NAMES = {
    ".DS_Store",
    ".env",
    "Thumbs.db",
}


def should_include(relative: Path) -> bool:
    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return False
    if relative.name in EXCLUDED_NAMES:
        return False
    if relative.name == ".env.example":
        return True
    if fnmatch.fnmatch(relative.name, ".env.*"):
        return False
    return relative.suffix.lower() not in EXCLUDED_SUFFIXES


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_archive(project_root: Path, student_id: str, destination: Path) -> dict:
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()

    files = [
        path
        for path in project_root.rglob("*")
        if path.is_file() and should_include(path.relative_to(project_root))
    ]
    files.sort(key=lambda path: str(path.relative_to(project_root)).lower())

    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            relative = path.relative_to(project_root)
            archive.write(path, arcname=str(Path(project_root.name) / relative))

    with zipfile.ZipFile(destination, "r") as archive:
        names = set(archive.namelist())
        required = {
            f"{project_root.name}/.git/HEAD",
            f"{project_root.name}/README.md",
            f"{project_root.name}/output/runs/demo-baseline/brief.pdf",
        }
        missing = sorted(required - names)
        if missing:
            raise RuntimeError(f"Submission archive missing required files: {missing}")

    expected_prefix = f"{student_id}-aic.zip"
    if destination.name != expected_prefix:
        raise ValueError(
            f"Destination must be named {expected_prefix}; got {destination.name}"
        )

    return {
        "archive": str(destination),
        "file_count": len(files),
        "size_bytes": destination.stat().st_size,
        "sha256": sha256_file(destination),
        "contains_git_history": f"{project_root.name}/.git/HEAD" in names,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the Northstar submission.")
    parser.add_argument("--student-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[1]
    destination = Path(args.output)
    if not destination.is_absolute():
        destination = project_root / destination

    result = build_archive(project_root, args.student_id, destination)
    print(
        f"Archive: {result['archive']}\n"
        f"Files: {result['file_count']}\n"
        f"Size: {result['size_bytes']} bytes\n"
        f"SHA-256: {result['sha256']}\n"
        f"Includes .git: {result['contains_git_history']}"
    )


if __name__ == "__main__":
    main()
