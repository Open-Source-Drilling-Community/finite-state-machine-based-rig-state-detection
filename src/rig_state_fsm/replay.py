"""Verify a saved workbench run and replay its input and settings."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
from importlib.metadata import version
from pathlib import Path

from . import __version__

MANIFEST = "run-manifest.json"
PACKAGE_DIR = Path(__file__).resolve().parent


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def implementation():
    return {
        "version": __version__,
        "python": platform.python_version(),
        "dependencies": {name: version(name) for name in ("numpy", "pandas", "plotly")},
        "source_sha256": {
            path.relative_to(PACKAGE_DIR).as_posix(): file_hash(path)
            for path in sorted(PACKAGE_DIR.rglob("*.py"))
        },
    }


def write_manifest(run_dir, input_path, settings, result):
    labels = run_dir / "fsm" / "fsm_labeled_compact_corrected.csv"
    manifest = {
        "schema_version": 1,
        "input": {"bytes": input_path.stat().st_size, "sha256": file_hash(input_path)},
        "implementation": implementation(),
        "settings": settings,
        "result": result,
        "labels_sha256": file_hash(labels) if labels.is_file() else None,
    }
    (run_dir / MANIFEST).write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def replay(manifest_path, input_path, output_dir):
    from .web import analyze

    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported run manifest version.")
    expected = manifest["implementation"]
    current = implementation()
    if current != expected:
        mismatch = ", ".join(key for key in current if current[key] != expected.get(key))
        raise ValueError(f"Replay requires the saved implementation and environment. Differences: {mismatch}.")
    input_path = Path(input_path)
    if file_hash(input_path) != manifest["input"]["sha256"]:
        raise ValueError("This CSV does not match the input SHA-256 in the run manifest.")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True)
    shutil.copyfile(input_path, output_dir / "input.csv")
    result = analyze(manifest["settings"], output_dir)
    regenerated = json.loads((output_dir / MANIFEST).read_text(encoding="utf-8"))
    if regenerated["result"] != manifest["result"] or regenerated["labels_sha256"] != manifest["labels_sha256"]:
        raise ValueError(f"Replay outputs differ from the saved run. Inspect {output_dir}.")
    return result


def main():
    parser = argparse.ArgumentParser(description="Replay a dataset using a verified workbench manifest.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New directory for this replay")
    args = parser.parse_args()
    try:
        result = replay(args.manifest, args.csv, args.output)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Replay failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
