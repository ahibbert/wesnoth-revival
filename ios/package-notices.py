#!/usr/bin/env python3
"""Copy iOS vcpkg copyright texts into a bundle with a SHA-256 manifest."""
from pathlib import Path
import argparse
import hashlib
import json


def collect(dependencies: Path):
    share = dependencies / "share"
    paths = sorted(share.glob("*/copyright"))
    if not paths:
        raise ValueError(f"no vcpkg copyright files under {share}")
    docs = {}
    for path in paths:
        name = path.parent.name
        data = path.read_bytes()
        if not data.strip():
            raise ValueError(f"empty copyright file: {path}")
        docs[f"{name}.txt"] = data
    return docs


def write_notices(dependencies: Path, destination: Path, replace=False):
    docs = collect(dependencies)
    if destination.exists():
        if not replace:
            raise FileExistsError(f"notice destination exists: {destination}")
        for path in destination.iterdir():
            if path.is_file() or path.is_symlink():
                path.unlink()
            else:
                raise ValueError(f"unexpected directory in notice destination: {path}")
    else:
        destination.mkdir(parents=True)
    manifest = {}
    for name, data in sorted(docs.items()):
        target = destination / name
        target.write_bytes(data)
        if target.read_bytes() != data:
            raise IOError(f"notice readback mismatch: {target}")
        manifest[name] = hashlib.sha256(data).hexdigest()
    (destination / "SHA256.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dependencies", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--replace", action="store_true",
                        help="refresh files in a destination owned by the caller")
    args = parser.parse_args()
    manifest = write_notices(args.dependencies, args.destination, args.replace)
    print(f"verified {len(manifest)} vcpkg copyright notices in {args.destination}")


if __name__ == "__main__":
    main()
