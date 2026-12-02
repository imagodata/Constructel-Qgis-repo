"""Publier un script ou un modèle de l'utilisateur dans une collection
(Bridge 2.4, spec Collections § 6.3, § 6.4), sans Qt ni QGIS.

- Source publiable : un fichier ``.py`` n'est JAMAIS importé ni exécuté
  (analyse ``ast`` seulement) ; sa taille est lue par ``os.stat`` avant toute
  lecture (un fichier de 50 Mo ne fige pas QGIS au clic droit).
- Règles de la base (628) reprises côté Bridge : plafonds, chemins des joints,
  noms réservés, unicité casse ignorée, empreinte identique.
- Liens fichier local -> ressource publiée : ``<profil>/constructel_bridge/
  resources/links.json`` (écriture atomique), pour proposer « Mettre à jour ».
"""
from __future__ import annotations

import ast
import json
import os
import re
import stat as _stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping, Optional, Sequence

from .bridge_resources_catalog import _digest

MAX_FILE_BYTES = 1048576
MAX_ATTACHMENTS = 20
MAX_PATH_CHARS = 200
MAX_NAME_CHARS = 100
ATTACHMENT_RE = re.compile(
    r"^([a-z0-9_-]+(\.[a-z0-9_-]+)*/){0,3}[a-z0-9_-]+(\.[a-z0-9_-]+)*\.(svg|qml|png|txt|md|json|csv)$",
    re.IGNORECASE)
RESERVED_RE = re.compile(r"(^|/)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|/|$)", re.IGNORECASE)
ELIGIBLE_PROVIDERS = ("script", "model", "project")
MAIN_FILE = {"script": "script.py", "model": "model.model3"}
_EXTENSIONS = {".py": "script", ".model3": "model"}
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")


@dataclass(frozen=True)
class PublishSource:
    kind: str
    display_name: str
    path: Optional[str]
    content: Optional[bytes]
    provider_id: str = ""
    algorithm_name: str = ""


# -- Analyse sans import ----------------------------------------------------------------------

_ALGORITHM_BASE_RE = re.compile(r"^QgsProcessing\w*Algorithm$")


def _ends_with(node, name: str) -> bool:
    if isinstance(node, ast.Name):
        return node.id == name
    if isinstance(node, ast.Attribute):
        return node.attr == name
    return False


def _algorithm_base(node) -> bool:
    """``QgsProcessingAlgorithm`` ou une de ses dérivées de QGIS
    (``QgsProcessingFeatureBasedAlgorithm``…), par nom ou attribut."""
    name = node.id if isinstance(node, ast.Name) else (node.attr if isinstance(node, ast.Attribute) else "")
    return bool(_ALGORITHM_BASE_RE.match(name))


def script_defines_algorithm(text: str) -> bool:
    """Une classe dont une base est ``QgsProcessing…Algorithm``, ou
    une fonction décorée par ``alg`` / ``alg(...)`` (nom ou attribut)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if any(_algorithm_base(base) for base in node.bases):
                return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                target = decorator.func if isinstance(decorator, ast.Call) else decorator
                if _ends_with(target, "alg"):
                    return True
    return False


def main_file_problem(kind: str, content: bytes) -> str:
    if not content:
        return "empty"
    if len(content) > MAX_FILE_BYTES:
        return "too_large"
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return "not_utf8"
    if kind == "model" and not text.lstrip("﻿").lstrip().startswith("<"):
        return "not_model"
    return ""


def read_limited(path: str) -> Optional[bytes]:
    """Octets d'un fichier régulier de MAX_FILE_BYTES au plus (taille lue par
    ``stat`` AVANT toute ouverture) ; None sinon. Ne lève jamais."""
    try:
        info = os.stat(path)
        if not _stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
            return None
        with open(path, "rb") as handle:
            data = handle.read(MAX_FILE_BYTES + 1)
    except (OSError, ValueError):
        return None
    return data if len(data) <= MAX_FILE_BYTES else None


def source_from_file(path: str, require_algorithm: bool = True) -> Optional[PublishSource]:
    """Source publiable depuis un fichier ``.py`` (qui définit un algorithme,
    sauf *require_algorithm* faux : algorithme déjà chargé par la boîte à
    outils) ou ``.model3`` ; None sinon. Ne lève jamais, n'importe jamais."""
    try:
        stem, ext = os.path.splitext(os.path.basename(str(path)))
    except Exception:  # noqa: BLE001
        return None
    kind = _EXTENSIONS.get(ext.lower())
    if kind is None or not stem:
        return None
    data = read_limited(path)
    if data is None or main_file_problem(kind, data):
        return None
    if kind == "script" and require_algorithm:
        try:
            defines = script_defines_algorithm(data.decode("utf-8-sig"))
        except Exception:  # noqa: BLE001 - MemoryError, RecursionError
            defines = False
        if not defines:
            return None
    return PublishSource(kind=kind, display_name=stem, path=str(path), content=None)


# -- Joints ------------------------------------------------------------------------------------

def attachment_paths(main_path: Optional[str], files: Sequence[str]) -> list:
    """(chemin relatif POSIX, chemin absolu) : relatif au dossier du fichier
    principal s'il y est, sinon nom de base."""
    base = os.path.dirname(os.path.abspath(main_path)) if main_path else None
    pairs = []
    for file in files:
        absolute = os.path.abspath(file)
        rel = None
        if base is not None:
            try:
                candidate = os.path.relpath(absolute, base)
            except ValueError:   # autre lecteur (Windows)
                candidate = None
            if candidate and not candidate.startswith(os.pardir) and not os.path.isabs(candidate):
                rel = PurePosixPath(*Path(candidate).parts).as_posix()
        pairs.append((rel or os.path.basename(absolute), str(file)))
    return pairs


def _path_ok(path: str) -> bool:
    return (len(path) <= MAX_PATH_CHARS and ATTACHMENT_RE.fullmatch(path) is not None
            and RESERVED_RE.search(path) is None)


def attachments_problem(pairs: Sequence[tuple], sizes: Sequence[int]) -> tuple:
    """("", "") ou (clé, chemin) : ``too_many``, ``bad_path``, ``too_large``,
    ``duplicate``, ``file_dir_clash`` (règles de la 628)."""
    if len(pairs) > MAX_ATTACHMENTS:
        return ("too_many", "")
    for (rel, _abs), size in zip(pairs, sizes):
        if not _path_ok(rel):
            return ("bad_path", rel)
        if size > MAX_FILE_BYTES:
            return ("too_large", rel)
    seen = {}
    for rel, _abs in pairs:
        key = rel.casefold()
        if key in seen:
            return ("duplicate", rel)
        seen[key] = rel
    files = set(seen)
    reserved_dirs = {name.casefold() for name in MAIN_FILE.values()}
    for key, rel in seen.items():
        parts = key.split("/")
        for depth in range(1, len(parts)):
            folder = "/".join(parts[:depth])
            if folder in files or (depth == 1 and folder in reserved_dirs):
                return ("file_dir_clash", rel)
    return ("", "")


def resource_digest(files: Mapping[str, bytes]) -> str:
    """Empreinte de la base : chemin UTF-8 \\0 taille \\0 contenu, chemins triés
    par point de code."""
    return _digest((path, bytes(files[path])) for path in sorted(files))


def default_name(source: PublishSource) -> str:
    return _CONTROL_RE.sub("", source.display_name or "").strip()[:MAX_NAME_CHARS].strip()


# -- Éligibilité -------------------------------------------------------------------------------

def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def is_excluded_path(path: str, profile_dir: str) -> bool:
    """Copie locale du Bridge ou collections Resource Sharing : jamais publiées."""
    if not path or not profile_dir:
        return False
    target = _norm(path)
    for root in (os.path.join(profile_dir, "constructel_bridge", "resources"),
                 os.path.join(profile_dir, "resource_sharing")):
        prefix = _norm(root)
        if target == prefix or target.startswith(prefix.rstrip(os.sep) + os.sep):
            return True
    return False


def algorithm_eligible(provider_id: str, algorithm_name: str, catalogue_names: frozenset,
                       source_path: Optional[str], profile_dir: str) -> bool:
    if provider_id not in ELIGIBLE_PROVIDERS:
        return False
    if algorithm_name in (catalogue_names or frozenset()):
        return False
    return not (source_path and is_excluded_path(source_path, profile_dir))


# -- Liens fichier -> ressource ----------------------------------------------------------------

@dataclass(frozen=True)
class Link:
    resource_id: str
    attachments: tuple


class LinkStore:
    FORMAT = 1

    def __init__(self, path):
        self.path = Path(path)
        self._links = self._load()

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            links = data.get("links") if isinstance(data, dict) and data.get("format") == self.FORMAT else None
            if not isinstance(links, dict):
                return {}
            return {str(k): v for k, v in links.items()
                    if isinstance(v, dict) and isinstance(v.get("resource_id"), str)}
        except (OSError, ValueError, AttributeError):
            return {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps({"format": self.FORMAT, "links": self._links}, ensure_ascii=False,
                                      indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    def get(self, file_path: str) -> Optional[Link]:
        entry = self._links.get(_norm(file_path))
        if entry is None:
            return None
        return Link(entry["resource_id"], tuple(str(a) for a in entry.get("attachments") or ()))

    def record(self, file_path: str, resource_id: str, attachments: Sequence[str]) -> None:
        self._links[_norm(file_path)] = {"resource_id": str(resource_id), "attachments": list(attachments),
                                         "path": str(file_path)}
        self._save()

    def forget(self, resource_id: str) -> None:
        kept = {k: v for k, v in self._links.items() if v.get("resource_id") != resource_id}
        if len(kept) != len(self._links):
            self._links = kept
            self._save()

    def path_of(self, resource_id: str) -> Optional[str]:
        for entry in self._links.values():
            if entry.get("resource_id") == resource_id:
                return entry.get("path")
        return None


def find_published(source: PublishSource, mine: Sequence, links: LinkStore):
    """Ressource déjà publiée par l'utilisateur pour *source* : lien local vers
    une ressource encore à lui, sinon même nom et même type parmi les siennes."""
    owned = [r for r in mine or () if getattr(r, "is_owner", False)]
    if source.path:
        link = links.get(source.path)
        if link is not None:
            for row in owned:
                if row.id == link.resource_id:
                    return row
    name = default_name(source)
    for row in owned:
        if row.name == name and row.kind == source.kind:
            return row
    return None
