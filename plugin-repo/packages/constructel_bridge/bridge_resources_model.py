"""Modèle du dock « Ressources Constructel » (panneau Ressources, lot 2).

Module SANS Qt ni qgis : groupes ordonnés, lignes, états, doublons Resource
Sharing, filtre ``projets=``, recherche et ligne d'état. Il rend des CLÉS de
traduction ; la vue (bridge_resources_dock) traduit.

Le dock est rendu à partir d'une liste ordonnée de groupes (``GROUP_ORDER``,
spec § 8.2) : les lots suivants y ajoutent leurs groupes sans toucher à la vue.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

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
]

GROUP_ORDER = ("catalogue", "qgis_project", "projet", "shared", "mine")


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


@dataclass(frozen=True)
class DockGroup:
    key: str
    title_param: str
    rows: tuple


@dataclass(frozen=True)
class GroupInput:
    key: str
    title_param: str
    rows: tuple


def build_groups(inputs: Sequence[GroupInput]) -> list:
    """Groupes dans l'ordre de GROUP_ORDER (tri stable : plusieurs groupes
    « projet » gardent leur ordre) ; une ligne déjà vue disparaît des groupes
    suivants ; un groupe vide est retiré."""
    ordered = sorted(inputs, key=lambda g: GROUP_ORDER.index(g.key) if g.key in GROUP_ORDER else len(GROUP_ORDER))
    seen = set()
    groups = []
    for group in ordered:
        rows = []
        for row in group.rows:
            if row.key in seen:
                continue
            seen.add(row.key)
            rows.append(row)
        if rows:
            groups.append(DockGroup(group.key, group.title_param, tuple(rows)))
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


def _matches(row: ResourceRow, needle: str) -> bool:
    haystack = (row.name, row.description) + tuple(row.algorithm_names) + tuple(row.algorithm_ids)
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
            result.append(DockGroup(group.key, group.title_param, rows))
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
