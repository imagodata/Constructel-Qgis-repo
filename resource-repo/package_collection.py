"""Validate and package ONE Resource Sharing collection, without rebuilding the others.

Usage:
    python3 package_collection.py                         # layers_to_atlas
    python3 package_collection.py asbuilt_depth_geocoder
    python3 package_collection.py --update-sha asbuilt_depth_geocoder

Each packaged collection has an explicit allowlist (no caches, no secrets, no
stray files): the ZIP must contain exactly those files.

A Processing collection (a processing/*.py or models/*.model3 in its
allowlist) carries in metadata.ini a sha256= content fingerprint (see
content_sha256, recomputed identically by Constructel Bridge) that must match
its files; --update-sha rewrites that line.
"""

import configparser
import hashlib
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
DEFAULT_COLLECTION = "layers_to_atlas"
COLLECTION = ROOT / "collections" / DEFAULT_COLLECTION

ALLOWLISTS = {
    "layers_to_atlas": [
        "processing/layers_to_atlas.py",
        "svg/constructel.svg",
        "README.txt",
    ],
    # 1.3.0 : plus de style/*.qml, les styles As-Built viennent de Farois.
    "asbuilt_depth_geocoder": [
        "processing/geocode_asbuilt_depth.py",
        "README.txt",
    ],
    "merge_gpkg_by_jms": [
        "processing/merge_gpkg_by_jms.py",
        "style/measured_branch_enclosure.qml",
        "style/measured_duct_segment.qml",
        "style/measured_manhole.qml",
    ],
}

IGNORED_DIRS = {"__pycache__"}
IGNORED_FILES = {".gitkeep"}


def content_sha256(collection: Path, files: list) -> str:
    """Content fingerprint: POSIX relative paths sorted; for each file,
    ``path UTF-8 \\0 size \\0 bytes``. Independent of ZIP timestamps (the
    server's post-receive hook rebuilds the ZIPs)."""
    digest = hashlib.sha256()
    for rel in sorted(files):
        data = (collection / rel).read_bytes()
        digest.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return digest.hexdigest()


def collection_files(collection: Path) -> list:
    """Every file of the collection directory, as sorted POSIX relative paths,
    without caches (__pycache__/, *.pyc) or .gitkeep."""
    files = []
    for path in collection.rglob("*"):
        rel = path.relative_to(collection)
        if not path.is_file() or IGNORED_DIRS.intersection(rel.parts[:-1]):
            continue
        if path.name in IGNORED_FILES or path.suffix == ".pyc":
            continue
        files.append(rel.as_posix())
    return sorted(files)


def is_processing(files: list) -> bool:
    return any(
        (rel.startswith("processing/") and rel.endswith(".py"))
        or (rel.startswith("models/") and rel.endswith(".model3"))
        for rel in files
    )


def set_metadata_key(text: str, section: str, key: str, value: str) -> str:
    """Set ``key=value`` in ``[section]`` line by line (comments and layout of
    metadata.ini are kept): replace the existing line, or add one after the
    section's last non-blank line."""
    lines = text.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.strip() == f"[{section}]")
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")),
        len(lines),
    )
    for i in range(start + 1, end):
        if lines[i].split("=", 1)[0].strip() == key and "=" in lines[i]:
            lines[i] = f"{key}={value}\n"
            return "".join(lines)
    last = max(i for i in range(start, end) if lines[i].strip())
    if not lines[last].endswith("\n"):
        lines[last] += "\n"
    lines.insert(last + 1, f"{key}={value}\n")
    return "".join(lines)


def main(name: str = DEFAULT_COLLECTION, update_sha: bool = False):
    if name not in ALLOWLISTS:
        sys.exit(f"ERROR: unknown collection '{name}' (known: {', '.join(sorted(ALLOWLISTS))})")
    collection = COLLECTION if name == DEFAULT_COLLECTION else ROOT / "collections" / name
    metadata = configparser.ConfigParser(interpolation=None)
    metadata.read(ROOT / "metadata.ini", encoding="utf-8")
    registered = [
        entry.strip() for entry in metadata["general"]["collections"].split(",")
    ]
    assert registered.count(name) == 1
    for entry in registered:
        assert entry in metadata
    for key in (
        "name",
        "author",
        "tags",
        "description",
        "version",
        "qgis_minimum_version",
        "qgis_maximum_version",
    ):
        assert metadata[name][key]
    files = ALLOWLISTS[name]
    if is_processing(files):
        expected = content_sha256(collection, files)
        if update_sha:
            path = ROOT / "metadata.ini"
            text = path.read_text(encoding="utf-8")
            path.write_text(set_metadata_key(text, name, "sha256", expected), encoding="utf-8")
            metadata.read(path, encoding="utf-8")
        if metadata[name].get("sha256") != expected:
            sys.exit(
                f"ERROR: sha256 périmé pour {name} (attendu {expected}) ; "
                f"lancer : python3 package_collection.py --update-sha {name}"
            )
    for rel in files:
        if rel.endswith(".py"):
            compile((collection / rel).read_text(encoding="utf-8"), rel, "exec")
    output = ROOT / "collections" / f"{name}.zip"
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel in files:
            archive.write(collection / rel, rel)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(files)
    print(f"Metadata, syntax and ZIP OK: {output} (version {metadata[name]['version']})")


if __name__ == "__main__":
    args = sys.argv[1:]
    update = "--update-sha" in args
    args = [arg for arg in args if arg != "--update-sha"]
    if len(args) > 1:
        sys.exit(f"Usage: {sys.argv[0]} [--update-sha] [collection]")
    main(*args, update_sha=update)
