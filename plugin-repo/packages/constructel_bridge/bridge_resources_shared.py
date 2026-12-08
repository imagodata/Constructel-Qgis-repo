"""Ressources partagées des collections (Bridge 2.4, lot 4) : copie locale
vérifiée, index de la dernière lecture réussie, purge, confiance par version,
identifiants d'algorithme stables et plan de chargement du fournisseur.

Module SANS Qt ni qgis (spec Ressources § 8.5, § 8.6 ; spec Collections § 6.6).

  * Copie : ``<profil>/constructel_bridge/resources/shared/<id>/<sha256[:16]>/``
    (décision 12), fichier principal ``script.py`` ou ``model.model3`` (noms de
    l'empreinte de la base), joints à côté. Écrite dans ``.staging/`` puis
    renommée seulement si l'empreinte recalculée sur le disque est celle que la
    base a rendue avec le contenu (fonction de récupération de la 629).
  * Confiance : catalogue et modèles de confiance d'office ; un script est de
    confiance si SA version a été écrite par la session
    (``updated_by_user_id == session_user_id``, contrat 629) ou si son
    empreinte a été acceptée sur ce profil. La version retenue est toujours
    celle des fichiers RÉCUPÉRÉS : une version changée entre la liste et la
    récupération redevient « à approuver ».
"""
from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Callable, Optional

from .bridge_collections_store import CollectionRow, ItemRow, SharedResourceRow
from .bridge_resources_catalog import (
    SAFE_ID,
    SHA_RE,
    STAGING,
    CatalogueError,
    copy_dir,
    remove_tree,
    safe_member_path,
    staging_dir,
    tree_content_sha256,
    verified_copy,
)

__all__ = [
    "INDEX_NAME", "TRUST_PREFIX", "SharedEntry", "SharedIndex", "SharedSyncResult", "LoadableShared",
    "shared_root", "main_name", "write_copy", "read_shared_index", "write_shared_index", "sync_shared",
    "purge_shared", "trust_state", "shared_algorithm_name", "shared_resource_id", "plan_shared",
    "linked_in_processing", "MINE_GROUP_ID",
]

INDEX_NAME = "index.json"
INDEX_FORMAT = 1
TRUST_PREFIX = "constructel_bridge/resources/trust/"

STATE_OK = "ok"
STATE_UNAVAILABLE = "unavailable"
STATES = (STATE_OK, STATE_UNAVAILABLE)
REASONS = ("", "hash", "unsafe", "vanished", "altered", "offline_missing")

_MAIN = {"script": "script.py", "model": "model.model3"}
_SLUG_RE = re.compile(r"[^a-z0-9_]")
_SHARED_NAME_RE = re.compile(r"r([0-9a-f]{32})_")
MINE_GROUP_ID = "bridge_mine"


def shared_root(profile_dir) -> Path:
    """<profil QGIS>/constructel_bridge/resources/shared"""
    return Path(profile_dir) / "constructel_bridge" / "resources" / "shared"


def main_name(kind: str) -> str:
    return _MAIN.get(kind, "script.py")


def _safe_id(value) -> bool:
    return isinstance(value, str) and SAFE_ID.fullmatch(value) is not None and value not in (".", "..")


# -- Copie locale -----------------------------------------------------------------------------

def _checked_files(files) -> list:
    """[(chemin sûr, octets)] ; chemin piège, doublon (casse ignorée) ou nom à
    la fois fichier et dossier : CatalogueError("unsafe")."""
    checked = []
    for name, data in files:
        rel = safe_member_path(name) if isinstance(name, str) else None
        if rel is None:
            raise CatalogueError("unsafe", str(name))
        checked.append((rel, bytes(data)))
    folded = [rel.as_posix().casefold() for rel, _ in checked]
    if len(set(folded)) != len(folded):
        raise CatalogueError("unsafe", "duplicate path")
    parents = {parent.as_posix().casefold() for rel, _ in checked for parent in rel.parents}
    if set(folded) & parents:
        raise CatalogueError("unsafe", "file and folder share a name")
    return checked


def write_copy(root: Path, resource_id: str, fetched) -> Path:
    """Écrit la version récupérée dans ``.staging/<uuid>``, vérifie son
    empreinte recalculée sur le disque, puis la renomme en
    ``copy_dir(root, id, sha)`` ; rend ce chemin. Rien n'est gardé si un
    contrôle échoue (``CatalogueError`` ``unsafe`` ou ``hash_mismatch``)."""
    root = Path(root)
    sha = getattr(fetched, "sha256", "")
    if not _safe_id(resource_id) or not isinstance(sha, str) or SHA_RE.fullmatch(sha) is None:
        raise CatalogueError("unsafe", f"{resource_id!r}")
    files = _checked_files(fetched.files)
    existing = verified_copy(root, resource_id, sha)
    if existing is not None:
        return existing
    target = copy_dir(root, resource_id, sha)
    staging = staging_dir(root)
    try:
        staging.mkdir(parents=True, exist_ok=True)
        for rel, data in files:
            path = staging.joinpath(*rel.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(data)
        if tree_content_sha256(staging) != sha:
            raise CatalogueError("hash_mismatch")
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging, target)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return target


# -- Index ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SharedEntry:
    row: SharedResourceRow
    local_sha: str        # empreinte de la copie vérifiée ("" : aucune)
    trusted_self: bool    # version écrite par la session
    state: str            # ok | unavailable
    reason: str           # "", hash, unsafe, vanished, altered, offline_missing


@dataclass(frozen=True)
class SharedIndex:
    read_at: str
    login: str
    entries: tuple
    collections: tuple
    items: tuple


@dataclass(frozen=True)
class SharedSyncResult:
    index: SharedIndex
    keep: dict


def _build(cls, data):
    if not isinstance(data, dict):
        raise ValueError(cls.__name__)
    names = [f.name for f in fields(cls)]
    if set(data) != set(names):
        raise ValueError(cls.__name__)
    return cls(**{name: data[name] for name in names})


def _resource_row(data) -> SharedResourceRow:
    row = _build(SharedResourceRow, data)
    ids = row.collection_ids
    if not isinstance(ids, list) or not all(isinstance(c, str) for c in ids):
        raise ValueError("collection_ids")
    if not _safe_id(row.id) or not isinstance(row.name, str) or row.kind not in _MAIN:
        raise ValueError("resource")
    return replace(row, collection_ids=tuple(ids))


def _entry(data) -> SharedEntry:
    if not isinstance(data, dict):
        raise ValueError("entry")
    entry = SharedEntry(_resource_row(data.get("row")), data.get("local_sha"), data.get("trusted_self"),
                        data.get("state"), data.get("reason"))
    if not isinstance(entry.local_sha, str) or (entry.local_sha and SHA_RE.fullmatch(entry.local_sha) is None):
        raise ValueError("local_sha")
    if not isinstance(entry.trusted_self, bool) or entry.state not in STATES or entry.reason not in REASONS:
        raise ValueError("state")
    return entry


def read_shared_index(root: Path) -> Optional[SharedIndex]:
    """Index de la dernière lecture réussie, ou None (absent, illisible, autre
    format). Ne lève jamais."""
    try:
        data = json.loads((Path(root) / INDEX_NAME).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != INDEX_FORMAT:
            return None
        if not isinstance(data.get("read_at"), str) or not isinstance(data.get("login"), str):
            return None
        for key in ("entries", "collections", "items"):
            if not isinstance(data.get(key), list):
                return None
        entries = tuple(_entry(item) for item in data["entries"])
        if len({e.row.id for e in entries}) != len(entries):
            return None
        return SharedIndex(read_at=data["read_at"], login=data["login"], entries=entries,
                           collections=tuple(_build(CollectionRow, c) for c in data["collections"]),
                           items=tuple(_build(ItemRow, i) for i in data["items"]))
    except Exception:  # noqa: BLE001 -- un index illisible vaut « jamais lu »
        return None


def _row_json(row: SharedResourceRow) -> dict:
    data = asdict(row)
    data["collection_ids"] = list(row.collection_ids)
    return data


def write_shared_index(root: Path, index: SharedIndex) -> None:
    """index.json écrit dans index.json.tmp puis renommé."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    data = {
        "format": INDEX_FORMAT,
        "read_at": index.read_at,
        "login": index.login,
        "entries": [{"row": _row_json(e.row), "local_sha": e.local_sha, "trusted_self": e.trusted_self,
                     "state": e.state, "reason": e.reason} for e in index.entries],
        "collections": [asdict(c) for c in index.collections],
        "items": [asdict(i) for i in index.items],
    }
    tmp = root / (INDEX_NAME + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, root / INDEX_NAME)


# -- Synchronisation --------------------------------------------------------------------------

def _written_by_session(row: SharedResourceRow) -> bool:
    return row.updated_by_user_id is not None and row.updated_by_user_id == row.session_user_id


def _failure_reason(exc: BaseException) -> str:
    if isinstance(exc, CatalogueError):
        return "hash" if exc.code == "hash_mismatch" else "unsafe"
    return "offline_missing"


def sync_shared(root: Path, snapshot, fetch: Callable, previous: Optional[SharedIndex], now: str,
                login: str) -> SharedSyncResult:
    """Copie vérifiée de chaque ressource visible : déjà présente pour
    l'empreinte listée → aucun fetch ; sinon *fetch(id)* → ``FetchResult`` ou
    None (ressource disparue entre la liste et la récupération : retirée).
    Une version récupérée différente de la version listée est retenue telle
    qu'elle (version et empreinte récupérées) et n'est jamais de confiance
    d'office. Un échec garde la copie précédente vérifiée, sinon l'entrée est
    indisponible. L'index est écrit à la fin ; rien n'est purgé."""
    root = Path(root)
    previous_by_id = {e.row.id: e for e in previous.entries} if previous is not None else {}
    entries = []
    for row in snapshot.resources:
        if not _safe_id(row.id):
            continue
        if verified_copy(root, row.id, row.sha256) is not None:
            entries.append(SharedEntry(row, row.sha256, _written_by_session(row), STATE_OK, ""))
            continue
        try:
            result = fetch(row.id)
        except Exception as exc:  # noqa: BLE001 -- une ressource n'arrête pas les autres
            result, reason = None, _failure_reason(exc)
        else:
            if result is None:
                continue
            reason = ""
        if result is not None:
            current = row
            trusted = _written_by_session(row)
            if result.sha256 != row.sha256:
                current = replace(row, version=result.version, sha256=result.sha256)
                trusted = False
            try:
                write_copy(root, row.id, result)
                entries.append(SharedEntry(current, current.sha256, trusted, STATE_OK, ""))
                continue
            except Exception as exc:  # noqa: BLE001
                reason = _failure_reason(exc)
        prev = previous_by_id.get(row.id)
        if prev is not None and prev.local_sha and verified_copy(root, row.id, prev.local_sha) is not None:
            kept = replace(row, version=prev.row.version, sha256=prev.local_sha,
                           updated_by_user_id=prev.row.updated_by_user_id,
                           updated_by_display=prev.row.updated_by_display, updated_at=prev.row.updated_at)
            entries.append(SharedEntry(kept, prev.local_sha, prev.trusted_self, STATE_OK, reason))
        else:
            entries.append(SharedEntry(row, "", False, STATE_UNAVAILABLE, reason))
    index = SharedIndex(read_at=now, login=login or "", entries=tuple(entries),
                        collections=tuple(snapshot.collections), items=tuple(snapshot.items))
    try:
        write_shared_index(root, index)
    except OSError:
        pass  # disque plein ou verrouillé : l'index en mémoire reste valable
    return SharedSyncResult(index, {e.row.id: e.local_sha for e in entries if e.local_sha})


def purge_shared(root: Path, keep: dict) -> None:
    """Supprime les ressources absentes de *keep* (``{id: sha}``) et leurs
    anciennes versions ; vide ``.staging/`` ; ne touche pas à index.json.
    Erreurs ignorées (fichier verrouillé : repris à la purge suivante)."""
    root = Path(root)
    try:
        children = list(root.iterdir())
    except OSError:
        return
    for child in children:
        try:
            if child.is_symlink() or not child.is_dir():
                continue
            if child.name == STAGING:
                for leftover in list(child.iterdir()):
                    remove_tree(leftover)
                continue
            sha = keep.get(child.name)
            if not sha:
                remove_tree(child)
                continue
            for version in list(child.iterdir()):
                if version.name != sha[:16]:
                    remove_tree(version)
        except OSError:
            continue


# -- Confiance et chargement ------------------------------------------------------------------

def trust_state(entry: SharedEntry, accepted_sha: Optional[str]) -> str:
    """« trusted » : modèle (pas de Python), version écrite par la session, ou
    empreinte de la copie acceptée sur ce profil ; sinon « pending »."""
    if entry.row.kind == "model" or entry.trusted_self:
        return "trusted"
    if entry.local_sha and accepted_sha == entry.local_sha:
        return "trusted"
    return "pending"


def shared_algorithm_name(resource_id: str, name: str) -> str:
    """``r<uuid sur 32 hexadécimaux>_<slug du nom>`` : stable d'un poste à
    l'autre, indépendant du propriétaire et du login."""
    slug = _SLUG_RE.sub("_", (name or "").lower()).strip("_") or "alg"
    return "r" + uuid.UUID(str(resource_id)).hex + "_" + slug


def shared_resource_id(algorithm_name: str) -> Optional[str]:
    """Identifiant de la ressource d'un algorithme partagé
    (``r<uuid>_<slug>``, cf. ``shared_algorithm_name``), ou None."""
    match = _SHARED_NAME_RE.match(algorithm_name or "")
    return str(uuid.UUID(match.group(1))) if match else None


@dataclass(frozen=True)
class LoadableShared:
    entry: SharedEntry
    path: Path
    kind: str
    group_id: str = MINE_GROUP_ID   # groupe Processing : « bridge_<collection> » ou « bridge_mine »
    group_name: str = ""            # nom de la collection ("" : mes ressources hors collection)


def _group_of(index: SharedIndex, resource_id: str) -> tuple:
    """(groupId, nom) Processing d'une ressource : la première de ses
    collections visibles par nom (casse ignorée, puis id) où elle est montrée
    (item opérant ou à moi), sinon « mes ressources hors collection »."""
    shown = {i.collection_id for i in index.items
             if i.resource_id == resource_id and (i.operant or i.is_mine)}
    names = sorted(((c.name or "").casefold(), c.id, c.name or "") for c in index.collections if c.id in shown)
    if not names:
        return MINE_GROUP_ID, ""
    _key, collection_id, name = names[0]
    return "bridge_" + collection_id.replace("-", ""), name


def _norm_path(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _inside(path: str, folders) -> bool:
    target = _norm_path(path)
    for folder in folders or ():
        if not folder:
            continue
        base = _norm_path(folder)
        try:
            if os.path.commonpath([target, base]) == base:
                return True
        except ValueError:     # autre lecteur (Windows)
            continue
    return False


def linked_in_processing(index: Optional[SharedIndex], linked_path: Callable[[str], Optional[str]],
                         script_folders, model_folders) -> frozenset:
    """Ressources dont JE suis l'auteur et dont la source liée sur ce poste
    (``links.json``) existe dans un dossier de scripts (ou de modèles)
    Processing : Processing la charge déjà (``script:`` / ``model:``), la
    copie Constructel ferait doublon (décision du 07/12). Une source hors de
    ces dossiers, disparue, ou une ressource d'autrui n'est jamais écartée."""
    if index is None:
        return frozenset()
    skipped = set()
    for entry in index.entries:
        row = entry.row
        if not row.is_owner:
            continue
        try:
            path = linked_path(row.id)
        except Exception:  # noqa: BLE001 -- lien illisible : rien d'écarté
            path = None
        if not path or not os.path.isfile(path):
            continue
        folders = model_folders if row.kind == "model" else script_folders
        if _inside(path, folders):
            skipped.add(row.id)
    return frozenset(skipped)


def plan_shared(index: Optional[SharedIndex], root: Path, accepted: Callable[[str], Optional[str]],
                skip: frozenset = frozenset()):
    """(chargeables, identifiants à approuver, ``{id: "altered"}``) : modèles et
    scripts de confiance dont la copie vérifie encore ; un script en attente
    d'accord n'est jamais chargeable. *skip* : ressources dont la source est
    déjà chargée par Processing (``linked_in_processing``), jamais chargées."""
    loadable, pending, altered = [], set(), {}
    if index is None:
        return loadable, frozenset(), altered
    for entry in index.entries:
        if entry.state != STATE_OK or not entry.local_sha or entry.row.id in skip:
            continue
        path = verified_copy(root, entry.row.id, entry.local_sha)
        if path is None:
            altered[entry.row.id] = "altered"
            continue
        try:
            accepted_sha = accepted(entry.row.id)
        except Exception:  # noqa: BLE001 -- réglage illisible : rien d'accepté
            accepted_sha = None
        if trust_state(entry, accepted_sha) != "trusted":
            pending.add(entry.row.id)
            continue
        group_id, group_name = _group_of(index, entry.row.id)
        loadable.append(LoadableShared(entry, path, entry.row.kind, group_id, group_name))
    return loadable, frozenset(pending), altered
