"""Catalogue Constructel (panneau Ressources, lot 2) : lecture de metadata.ini,
empreinte de contenu, copie locale vérifiée, index et synchronisation.

Module SANS Qt ni qgis : testable hors de QGIS, appelé depuis une QgsTask.

Empreinte de contenu, recalculée à l'identique de
``resource-repo/package_collection.content_sha256`` :

1. Fichiers = toutes les entrées du zip dont ``is_dir()`` est faux (les
   entrées de répertoire, nom finissant par ``/``, sont exclues).
2. Chemin = ``ZipInfo.filename`` tel que décodé par ``zipfile`` (UTF-8 si le
   drapeau 0x800 est posé, cp437 sinon), sans normalisation Unicode, sans
   changement de casse, sans retrait de ``./``.
3. Tri = ``sorted()`` sur ``str`` (ordre des points de code, sensible à la casse).
4. Pour chaque fichier : ``chemin UTF-8 \\0 taille \\0`` puis les octets
   décompressés ; taille = ``len(octets)``.
5. Empreinte = ``hexdigest()`` minuscule, comparée par égalité de chaînes à
   ``sha256=`` de metadata.ini.
6. Un zip contenant deux entrées de même nom est refusé avant tout calcul
   (``duplicate_entry``).

Copie locale : même calcul sur l'arborescence extraite (chemins POSIX
relatifs), en ignorant tout chemin dont une composante est ``__pycache__``.
"""
from __future__ import annotations

import configparser
import hashlib
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

CATALOGUE_URL = os.environ.get("CONSTRUCTEL_RESOURCE_REPO_URL", "http://192.168.160.31:9080/")
if not CATALOGUE_URL.endswith("/"):
    CATALOGUE_URL += "/"

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
SHA_RE = re.compile(r"[0-9a-f]{64}")

_IGNORED_TREE_PARTS = {"__pycache__"}


class CatalogueError(Exception):
    """Erreur du catalogue ; ``code`` est une clé stable (``bad_zip``,
    ``too_large``, ``unsafe_path``, ``duplicate_entry``, ``hash_mismatch``,
    ``bad_metadata``)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


@dataclass(frozen=True)
class CatalogueEntry:
    id: str
    name: str
    version: str
    sha256: str
    projets: tuple
    description: str


def _is_safe_id(value: str) -> bool:
    return SAFE_ID.fullmatch(value) is not None and value not in (".", "..")


def parse_metadata(text: str):
    """(entrées, écartées) : entrées dans l'ordre de ``[general] collections``,
    puis ``(id, raison)`` écartés (``unsafe_id``, ``bad_sha``,
    ``missing_section``). Seules les sections portant ``sha256=`` sont des
    collections pour le Bridge ; les autres (SVG, styles) sont ignorées.
    Lève ``CatalogueError("bad_metadata")`` si le fichier ne se lit pas ou n'a
    pas de ``[general]``."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise CatalogueError("bad_metadata", str(exc)) from exc
    if not parser.has_section("general"):
        raise CatalogueError("bad_metadata", "[general] missing")
    entries = []
    rejected = []
    seen = set()
    for raw in parser["general"].get("collections", "").split(","):
        entry_id = raw.strip()
        if not entry_id or entry_id in seen:
            continue
        seen.add(entry_id)
        if not _is_safe_id(entry_id):
            rejected.append((entry_id, "unsafe_id"))
            continue
        if not parser.has_section(entry_id):
            rejected.append((entry_id, "missing_section"))
            continue
        section = parser[entry_id]
        if "sha256" not in section:
            continue
        sha = section.get("sha256", "").strip()
        if SHA_RE.fullmatch(sha) is None:
            rejected.append((entry_id, "bad_sha"))
            continue
        projets = tuple(p.strip() for p in section.get("projets", "").split(",") if p.strip())
        entries.append(CatalogueEntry(
            id=entry_id,
            name=section.get("name", "").strip() or entry_id,
            version=section.get("version", "").strip(),
            sha256=sha,
            projets=projets,
            description=section.get("description", "").strip(),
        ))
    return entries, rejected


def _digest(items) -> str:
    """items : (chemin, octets) dans l'ordre trié."""
    digest = hashlib.sha256()
    for rel, data in items:
        digest.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return digest.hexdigest()


def _file_infos(archive: zipfile.ZipFile):
    infos = [info for info in archive.infolist() if not info.is_dir()]
    names = [info.filename for info in infos]
    if len(set(names)) != len(names):
        raise CatalogueError("duplicate_entry")
    return sorted(infos, key=lambda info: info.filename)


def zip_content_sha256(archive: zipfile.ZipFile) -> str:
    """Empreinte de contenu d'un zip (règles 1-6 du module)."""
    infos = _file_infos(archive)
    return _digest((info.filename, archive.read(info)) for info in infos)


def tree_content_sha256(root: Path) -> str:
    """Empreinte de contenu d'une copie extraite (``__pycache__`` ignoré)."""
    root = Path(root)
    files = []
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if _IGNORED_TREE_PARTS.intersection(rel.parts) or not path.is_file():
            continue
        files.append(rel.as_posix())
    return _digest((rel, (root / rel).read_bytes()) for rel in sorted(files))
