"""Modèle des collections Processing (Bridge 2.4, spec Collections § 6.1,
§ 6.4), sans Qt ni QGIS : collections proposées à l'ajout, visibilité lisible
(clés de traduction, la vue traduit), choix ajout ou mise à jour."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

from .bridge_projets import sort_key
from .bridge_resources_publish import LinkStore, PublishSource, find_published


@dataclass(frozen=True)
class PublishForm:
    """Saisie du dialogue « Ajouter à une collection » (joints : chemins absolus)."""
    collection_id: Optional[str]
    name: str
    description: str
    attachments: tuple


@dataclass(frozen=True)
class NewCollectionRequest:
    """Saisie du dialogue « Nouvelle collection »."""
    name: str
    description: str
    projet_id: Optional[str]
    share_project: bool
    qgis_project: Optional[str]
    readers: tuple
    contributors: tuple


def addable(collections: Sequence) -> list:
    """Collections où l'utilisateur peut ajouter (propriétaire ou
    contributeur), triées par nom (casse et accents ignorés) puis id."""
    return sorted((c for c in collections or () if c.can_add), key=lambda c: (sort_key(c.name), c.id))


def visibility_parts(c) -> Tuple[Tuple[str, dict], ...]:
    """Qui voit la collection, en clés ``coll.vis_*`` et paramètres."""
    parts = []
    if c.projet_id:
        code = c.projet_code or c.projet_label or ""
        parts.append(("coll.vis_projet_all" if c.share_project else "coll.vis_projet_restricted", {"code": code}))
    if c.attached_qgis_project:
        parts.append(("coll.vis_qgis", {"name": c.attached_qgis_project}))
    if c.reader_count is None or c.contributor_count is None:
        parts.append(("coll.vis_members_unknown", {}))
    else:
        if c.reader_count > 0:
            parts.append(("coll.vis_readers", {"count": c.reader_count}))
        if c.contributor_count > 0:
            parts.append(("coll.vis_contributors", {"count": c.contributor_count}))
    return tuple(parts) or (("coll.vis_private", {}),)


def publish_choice(source: PublishSource, snapshot, links: LinkStore) -> Tuple[str, Optional[object]]:
    """("update", ressource) si *source* est déjà publiée par l'utilisateur,
    sinon ("add", None) ; sans instantané : ("add", None)."""
    if snapshot is None:
        return ("add", None)
    row = find_published(source, [r for r in snapshot.resources if r.is_owner], links)
    return ("update", row) if row is not None else ("add", None)


def collection_names(snapshot, resource_id: str) -> list:
    """Noms des collections visibles qui contiennent la ressource, triés."""
    if snapshot is None:
        return []
    by_id = {c.id: c.name for c in snapshot.collections}
    for resource in snapshot.resources:
        if resource.id == resource_id:
            return sorted((by_id[c] for c in resource.collection_ids if c in by_id), key=sort_key)
    return []
