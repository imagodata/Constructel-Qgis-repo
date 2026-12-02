"""Modèle des collections Processing (Bridge 2.4, spec Collections § 6.1,
§ 6.4, § 6.5), sans Qt ni QGIS : collections proposées à l'ajout, visibilité
lisible (clés de traduction, la vue traduit), choix ajout ou mise à jour ;
droits par rôle, plan des réglages et des membres, élargissement (décision 19)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional, Sequence, Tuple

from .bridge_collections_sql import MAX_LOGINS_PER_CALL, ROLE_CONTRIBUTOR, ROLE_OWNER, ROLE_READER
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


# -- Gestion d'une collection (PR B) --------------------------------------------------------

class _Unchanged:
    """Sentinelle : réglage inchangé (distincte de None = « aucun »)."""

    def __repr__(self) -> str:
        return "UNCHANGED"


UNCHANGED = _Unchanged()


@dataclass(frozen=True)
class Permissions:
    edit_settings: bool
    manage_members: bool
    remove_any_item: bool
    delete: bool
    leave: bool


def permissions(c) -> Permissions:
    """Propriétaire : tout sauf quitter ; lecteur ou contributeur : quitter ;
    sans rôle (ayant droit du projet métier, lecteur du projet QGIS) : rien
    (la base refuse le départ d'un non-membre)."""
    if c.my_role == ROLE_OWNER:
        return Permissions(True, True, True, True, False)
    if c.my_role in (ROLE_CONTRIBUTOR, ROLE_READER):
        return Permissions(False, False, False, False, True)
    return Permissions(False, False, False, False, False)


@dataclass(frozen=True)
class SettingsForm:
    """Saisie du dialogue « Gérer » ; ``members`` = ((login, rôle), …), ou None
    quand la liste des membres n'a pas pu être lue (aucun geste sur eux)."""
    name: str
    description: str
    share_project: bool
    qgis_project: Optional[str]
    members: Optional[tuple]


@dataclass
class ManageCallbacks:
    """Gestes du dialogue « Gérer » (le contrôleur écrit, puis rappelle reload)."""
    save: Callable[[str, SettingsForm], None]
    delete: Callable[[str], None]
    leave: Callable[[str], None]
    remove_item: Callable[[str, str], None]
    acknowledge: Callable[[str, str], None]
    update_resource: Callable[[str], None]
    members: Callable[[str], Optional[list]]
    search: Callable


@dataclass(frozen=True)
class SettingsPlan:
    update: Optional[tuple]        # (nom, description) si changés
    share_project: Optional[bool]  # nouvelle valeur si changée
    qgis_project: object           # UNCHANGED ou nouvelle valeur (None = détacher)
    remove: tuple                  # logins retirés
    contributors: tuple            # paquets de logins (ajoutés ou changés de rôle)
    readers: tuple


def _login(value) -> str:
    """Login normalisé comme la base (minuscules, sans blancs autour)."""
    return str(value or "").strip().lower()


def _batches(logins: Sequence[str]) -> tuple:
    logins = list(logins)
    return tuple(tuple(logins[i:i + MAX_LOGINS_PER_CALL]) for i in range(0, len(logins), MAX_LOGINS_PER_CALL))


def plan_settings(before, members_before: Optional[Sequence], form: SettingsForm) -> SettingsPlan:
    """Écritures nécessaires pour passer de *before* (et de ses membres) à *form*."""
    name = (form.name or "").strip()
    description = (form.description or "").strip()
    update = None
    if name != (before.name or "") or description != (before.description or ""):
        update = (name, description)
    share = bool(form.share_project) and bool(before.projet_id)
    share_project = share if share != bool(before.share_project) else None
    qgis = form.qgis_project or None
    qgis_project = UNCHANGED if qgis == (before.attached_qgis_project or None) else qgis
    remove, contributors, readers = (), (), ()
    if form.members is not None and members_before is not None:
        old = {_login(m.username): m.role for m in members_before}
        new = {}
        for login, role in form.members:
            key = _login(login)
            if key:
                new[key] = ROLE_CONTRIBUTOR if role == ROLE_CONTRIBUTOR else ROLE_READER
        remove = tuple(sorted(login for login in old if login not in new))
        changed = sorted(login for login, role in new.items() if old.get(login) != role)
        contributors = _batches([login for login in changed if new[login] == ROLE_CONTRIBUTOR])
        readers = _batches([login for login in changed if new[login] == ROLE_READER])
    return SettingsPlan(update, share_project, qgis_project, remove, contributors, readers)


def plan_empty(plan: SettingsPlan) -> bool:
    return (plan.update is None and plan.share_project is None and plan.qgis_project is UNCHANGED
            and not plan.remove and not plan.contributors and not plan.readers)


def is_widening(before, members_before: Optional[Sequence], plan: SettingsPlan) -> bool:
    """Décision 19 : cocher « Partager avec tous les ayants droit », ajouter
    une personne nouvelle (lecteur ou contributeur), rattacher un autre
    projet QGIS. Changer un rôle, retirer, détacher, renommer : non."""
    if plan.share_project is True and not before.share_project:
        return True
    known = {_login(m.username) for m in members_before or ()}
    for batch in plan.contributors + plan.readers:
        if any(_login(login) not in known for login in batch):
            return True
    return (plan.qgis_project is not UNCHANGED and plan.qgis_project is not None
            and plan.qgis_project != before.attached_qgis_project)


def foreign_authors(snapshot, collection_id: str, owner: str) -> list:
    """Auteurs (nom affiché, à défaut login) des ressources de la collection
    autres que le propriétaire, uniques, triés."""
    if snapshot is None:
        return []
    names = {}
    for item in snapshot.items:
        if item.collection_id != collection_id or _login(item.resource_owner) == _login(owner):
            continue
        names.setdefault(_login(item.resource_owner), item.resource_owner_display or item.resource_owner)
    return sorted(set(names.values()), key=sort_key)


# -- Lignes du dialogue « Gérer » ------------------------------------------------------------

ACTION_UPDATE, ACTION_REMOVE, ACTION_ACK = "update", "remove", "ack"
SHA_SHORT = 12


@dataclass(frozen=True)
class ManageRow:
    """Ressource d'une collection, version courante seule (la base ne garde
    pas d'historique) ; ``name`` None si la ressource n'est pas lisible."""
    resource_id: str
    name: Optional[str]
    author: str
    version: Optional[int]
    date: str
    sha_short: str
    widened: bool
    actions: tuple


def manageable(snapshot) -> list:
    """Collections visibles, triées par nom (casse et accents ignorés) puis id."""
    if snapshot is None:
        return []
    return sorted(snapshot.collections, key=lambda c: (sort_key(c.name), c.id))


def item_actions(item, collection) -> tuple:
    """Auteur : mettre à jour, retirer, « J'ai vu » (si visibilité élargie) ;
    propriétaire de la collection : retirer toute ressource."""
    if item.is_mine:
        actions = [ACTION_UPDATE, ACTION_REMOVE]
        if item.widened:
            actions.append(ACTION_ACK)
        return tuple(actions)
    if permissions(collection).remove_any_item:
        return (ACTION_REMOVE,)
    return ()


def format_version_date(iso: str) -> str:
    """« 01/12/2026 14:32 » (heure locale si l'horodatage porte un fuseau) ;
    vide ou illisible → tel quel."""
    if not iso:
        return ""
    try:
        moment = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    if moment.tzinfo is not None:
        moment = moment.astimezone()
    return moment.strftime("%d/%m/%Y %H:%M")


def manage_rows(snapshot, collection_id: str) -> list:
    if snapshot is None:
        return []
    collection = next((c for c in snapshot.collections if c.id == collection_id), None)
    if collection is None:
        return []
    resources = {r.id: r for r in snapshot.resources}
    rows = []
    for item in snapshot.items:
        if item.collection_id != collection_id:
            continue
        resource = resources.get(item.resource_id)
        rows.append(ManageRow(
            resource_id=item.resource_id,
            name=resource.name if resource is not None else None,
            author=item.resource_owner_display or item.resource_owner,
            version=resource.version if resource is not None else None,
            date=format_version_date(resource.updated_at) if resource is not None else "",
            sha_short=(resource.sha256 or "")[:SHA_SHORT] if resource is not None else "",
            widened=bool(item.widened),
            actions=item_actions(item, collection)))
    return sorted(rows, key=lambda r: (r.name is None, sort_key(r.name or ""), r.resource_id))
