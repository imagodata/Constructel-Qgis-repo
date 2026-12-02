"""Textes traduits de la visibilité d'une collection (Bridge 2.4), sans
widget : partagés par les dialogues des collections et le dock Ressources
(K11 : un appel tr littéral par clé)."""
from __future__ import annotations

from .bridge_collections_model import visibility_parts
from .i18n import tr


def vis_text(key: str, params: dict) -> str:
    """Partie de visibilité traduite."""
    if key == "coll.vis_projet_all":
        return tr("coll.vis_projet_all", **params)
    if key == "coll.vis_projet_restricted":
        return tr("coll.vis_projet_restricted", **params)
    if key == "coll.vis_qgis":
        return tr("coll.vis_qgis", **params)
    if key == "coll.vis_readers":
        return tr("coll.vis_readers", **params)
    if key == "coll.vis_contributors":
        return tr("coll.vis_contributors", **params)
    if key == "coll.vis_members_unknown":
        return tr("coll.vis_members_unknown")
    return tr("coll.vis_private")


def parts_text(parts) -> str:
    """« ayants droit GOFIBER · 2 contributeur(s) »."""
    return " · ".join(vis_text(key, params) for key, params in parts)


def visibility_text(collection) -> str:
    return parts_text(visibility_parts(collection))
