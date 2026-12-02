"""Modèle du dock « Ressources Constructel » (panneau Ressources, lot 2).

Module SANS Qt ni qgis : groupes ordonnés, lignes, états, doublons Resource
Sharing, filtre ``projets=``, recherche et ligne d'état. Il rend des CLÉS de
traduction ; la vue (bridge_resources_dock) traduit.

Le dock est rendu à partir d'une liste ordonnée de groupes (``GROUP_ORDER``,
spec § 8.2) : les lots suivants y ajoutent leurs groupes sans toucher à la vue.

2.4 (lot 4, spec Collections § 6.6) : un groupe par collection visible (celle
rattachée au projet QGIS ouvert en tête, sous le catalogue), puis « Mes
ressources hors collection » ; une ressource présente dans plusieurs
collections apparaît dans chacune ; actions de ligne et d'en-tête en clés.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Sequence

from .bridge_collections_model import visibility_parts
from .bridge_collections_sql import ROLE_CONTRIBUTOR, ROLE_OWNER
from .bridge_projets import sort_key

from .bridge_resources_catalog import (
    STATE_KEPT,
    STATE_UNAVAILABLE,
    collection_sources,
    copy_dir,
    qgis_range_text,
    qgis_version_supported,
    visible_for,
)

__all__ = [
    "GROUP_ORDER", "ResourceRow", "DockGroup", "GroupInput", "build_groups", "visible_for",
    "catalogue_rows", "filter_rows", "status", "format_copy_date", "missing_algorithms",
    "shared_groups", "row_actions", "group_actions",
]

GROUP_ORDER = ("catalogue", "collection_attached", "collection", "mine")
COLLECTION_GROUPS = ("collection_attached", "collection")


@dataclass(frozen=True)
class ResourceRow:
    key: str
    kind: str
    name: str
    detail: str
    state: str
    reason: str
    kept_version: str
    duplicate_of: tuple
    algorithm_ids: tuple
    algorithm_names: tuple
    description: str
    source_id: str
    sha256: str
    path: str
    required_qgis: str = ""   # plage de versions QGIS exigée, si celle du poste n'y est pas
    # 2.4 : ressources partagées des collections
    origin: str = "catalogue"     # catalogue | shared
    resource_id: str = ""
    collection_id: str = ""       # collection du groupe où la ligne est montrée
    owner_display: str = ""
    is_mine: bool = False         # ressource dont je suis l'auteur
    widened: bool = False         # visibilité élargie après mon ajout (badge, pour moi seul)
    trust: str = ""               # trusted | pending ("" : catalogue)


@dataclass(frozen=True)
class DockGroup:
    key: str
    title_param: str
    rows: tuple
    collection_id: str = ""
    parts: tuple = ()             # visibilité lisible (clés coll.vis_*)
    role: str = ""                # mon rôle dans la collection (owner, contributor, reader, "")


@dataclass(frozen=True)
class GroupInput:
    key: str
    title_param: str
    rows: tuple
    collection_id: str = ""
    parts: tuple = ()
    role: str = ""
    keep_empty: bool = False      # collection du propriétaire ou d'un contributeur


def _order(key: str) -> int:
    return GROUP_ORDER.index(key) if key in GROUP_ORDER else len(GROUP_ORDER)


def build_groups(inputs: Sequence[GroupInput]) -> list:
    """Groupes dans l'ordre de GROUP_ORDER (tri stable : plusieurs groupes
    « collection » gardent leur ordre) ; une ligne n'est dédoublonnée qu'à
    l'intérieur d'un groupe (spec Collections § 6.6) ; un groupe vide est
    retiré, sauf une collection que je peux alimenter (``keep_empty``)."""
    groups = []
    for group in sorted(inputs, key=lambda g: _order(g.key)):
        seen = set()
        rows = []
        for row in group.rows:
            if row.key in seen:
                continue
            seen.add(row.key)
            rows.append(row)
        if rows or group.keep_empty:
            groups.append(DockGroup(group.key, group.title_param, tuple(rows), group.collection_id,
                                    tuple(group.parts), group.role or ""))
    return groups


def _kind(path: Path) -> str:
    try:
        scripts, models = collection_sources(path)
    except OSError:
        return "script"
    if models and not scripts:
        return "model"
    if models and scripts:
        return "mixed"
    return "script"


def catalogue_rows(index, root: str, loads: dict, altered: dict, registry_ids: frozenset, projet_codes,
                   qgis_version=None) -> GroupInput:
    """Une ligne par collection visible du catalogue (filtre ``projets=``) ;
    une collection hors de sa plage de versions QGIS est indisponible."""
    rows = []
    if index is not None:
        for item in index.entries:
            entry = item.entry
            if not visible_for(entry, projet_codes):
                continue
            load = loads.get(entry.id)
            algorithm_ids = tuple(load.algorithm_ids) if load is not None else ()
            algorithm_names = tuple(load.display_names) if load is not None else ()
            state, reason = item.state, item.reason
            path = ""
            required = ""
            if not qgis_version_supported(entry, qgis_version):
                state, reason = STATE_UNAVAILABLE, "qgis_version"
                algorithm_ids, algorithm_names = (), ()
                required = qgis_range_text(entry)
            elif entry.id in altered:
                state, reason = STATE_UNAVAILABLE, "altered"
                algorithm_ids, algorithm_names = (), ()
            else:
                if item.local_sha:
                    path = str(copy_dir(Path(root), entry.id, item.local_sha))
                if load is not None and load.errors and not load.algorithm_ids:
                    state, reason = STATE_UNAVAILABLE, "load_error"
            duplicates = []
            for alg_id in algorithm_ids:
                twin = "script:" + alg_id.partition(":")[2]
                if twin in registry_ids and twin not in duplicates:
                    duplicates.append(twin)
            rows.append(ResourceRow(
                key=f"catalogue:{entry.id}",
                kind=_kind(Path(path)) if path else "script",
                name=entry.name,
                detail=item.local_version if item.local_sha else entry.version,
                state=state,
                reason=reason,
                kept_version=item.local_version if item.state == STATE_KEPT else "",
                duplicate_of=tuple(duplicates),
                algorithm_ids=algorithm_ids,
                algorithm_names=algorithm_names,
                description=entry.description,
                source_id=entry.id,
                sha256=item.local_sha or entry.sha256,
                path=path,
                required_qgis=required,
            ))
    return GroupInput(key="catalogue", title_param="", rows=tuple(rows))


def _shared_row(entry, group_collection: str, item, loads: dict, pending: frozenset, altered: dict,
                root: str) -> ResourceRow:
    resource = entry.row
    rid = resource.id
    load = loads.get(f"shared:{rid}")
    algorithm_ids = tuple(load.algorithm_ids) if load is not None else ()
    algorithm_names = tuple(load.display_names) if load is not None else ()
    state, reason, kept, trust = entry.state, entry.reason, "", ""
    path = str(copy_dir(Path(root), rid, entry.local_sha)) if (root and entry.local_sha) else ""
    if entry.state != STATE_UNAVAILABLE:
        if rid in altered:
            state, reason, path = STATE_UNAVAILABLE, "altered", ""
        elif rid in pending:
            state, reason, trust = "pending", "", "pending"
        elif load is not None and load.errors and not load.algorithm_ids:
            state, reason, trust = STATE_UNAVAILABLE, "load_error", "trusted"
        else:
            trust = "trusted"
            if entry.reason:
                state, kept = STATE_KEPT, f"v{resource.version}"
            else:
                state, reason = "ok", ""
    else:
        reason = reason if reason == "hash" else "offline_missing"
    if state in ("pending", STATE_UNAVAILABLE):
        algorithm_ids, algorithm_names = (), ()
    owner = resource.owner_display or resource.owner
    return ResourceRow(
        key=f"shared:{rid}", kind=resource.kind, name=resource.name,
        detail=f"v{resource.version} · {owner}", state=state, reason=reason, kept_version=kept,
        duplicate_of=(), algorithm_ids=algorithm_ids, algorithm_names=algorithm_names,
        description=resource.description, source_id=rid, sha256=entry.local_sha or resource.sha256, path=path,
        origin="shared", resource_id=rid, collection_id=group_collection, owner_display=owner,
        is_mine=bool(resource.is_owner),
        widened=bool(item is not None and item.is_mine and item.widened), trust=trust)


def shared_groups(index, loads: dict, pending: frozenset, altered: dict, opened_qgis_project: Optional[str],
                  root: str = "") -> list:
    """Un groupe par collection visible de l'index (rattachée au projet QGIS
    ouvert : ``collection_attached``), triés par nom ; lignes = items opérants
    ou à moi dont la ressource est dans l'index ; puis « Mes ressources hors
    collection » = mes ressources montrées dans aucune collection."""
    if index is None:
        return []
    entries = {e.row.id: e for e in index.entries}
    items_by_collection: dict = {}
    for item in index.items:
        items_by_collection.setdefault(item.collection_id, []).append(item)
    placed = set()
    groups = []
    for c in sorted(index.collections, key=lambda c: (sort_key(c.name), c.id)):
        rows = []
        for item in items_by_collection.get(c.id, ()):
            entry = entries.get(item.resource_id)
            if entry is None or not (item.operant or item.is_mine):
                continue
            rows.append(_shared_row(entry, c.id, item, loads, pending, altered, root))
            placed.add(item.resource_id)
        rows.sort(key=lambda r: (sort_key(r.name), r.resource_id))
        attached = bool(c.attached_qgis_project) and c.attached_qgis_project == opened_qgis_project
        groups.append(GroupInput(
            key="collection_attached" if attached else "collection", title_param=c.name, rows=tuple(rows),
            collection_id=c.id, parts=visibility_parts(c), role=c.my_role or "",
            keep_empty=c.my_role in (ROLE_OWNER, ROLE_CONTRIBUTOR)))
    mine = [_shared_row(e, "", None, loads, pending, altered, root) for e in index.entries
            if e.row.is_owner and e.row.id not in placed]
    mine.sort(key=lambda r: (sort_key(r.name), r.resource_id))
    groups.append(GroupInput(key="mine", title_param="", rows=tuple(mine)))
    return groups


def row_actions(row: ResourceRow, group: DockGroup) -> tuple:
    """Clés des actions d'une ligne (menu contextuel et ⋯)."""
    actions = ["run", "view_code", "details"]
    if row.origin != "shared":
        return tuple(actions)
    in_collection = group.key in COLLECTION_GROUPS and bool(group.collection_id)
    if row.is_mine:
        actions += ["update", "add_to_collection", "delete_resource"]
    if in_collection and (row.is_mine or group.role == ROLE_OWNER):
        actions.append("remove_from_collection")
    if in_collection and row.is_mine and row.widened:
        actions.append("acknowledge")
    return tuple(actions)


def group_actions(group: DockGroup) -> tuple:
    """Clés des actions d'un en-tête de groupe."""
    if group.key in COLLECTION_GROUPS:
        return ("manage", "new_collection")
    if group.key == "mine":
        return ("add_file", "new_collection")
    return ()


def _matches(row: ResourceRow, needle: str) -> bool:
    haystack = ((row.name, row.description, row.owner_display) + tuple(row.algorithm_names)
                + tuple(row.algorithm_ids))
    return any(needle in text.casefold() for text in haystack)


def filter_rows(groups: list, text: str) -> list:
    """Recherche insensible à la casse sur nom, description, noms et
    identifiants d'algorithme ; groupes vidés retirés."""
    needle = text.strip().casefold()
    if not needle:
        return list(groups)
    result = []
    for group in groups:
        rows = tuple(row for row in group.rows if _matches(row, needle))
        if rows:
            result.append(replace(group, rows=rows))
    return result


def format_copy_date(iso: str) -> str:
    """« 01/12 14:32 » : jour, mois et heure de l'horodatage tel qu'écrit
    (heure locale du poste au moment de la lecture) ; illisible → tel quel."""
    try:
        moment = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    return moment.strftime("%d/%m %H:%M")


def status(index, syncing: bool, offline: bool):
    """(clé, paramètres) de la ligne d'état du dock."""
    if syncing:
        return "res.status_syncing", {}
    if index is None:
        return "res.status_never", {}
    date = format_copy_date(index.read_at)
    if offline:
        return "res.status_offline", {"date": date}
    return "res.status_read", {"date": date}


def missing_algorithms(child_ids: Iterable[str], available_ids: frozenset) -> list:
    """Algorithmes appelés par un modèle et absents du registre (triés, sans doublon)."""
    return sorted({alg_id for alg_id in child_ids if alg_id not in available_ids})
