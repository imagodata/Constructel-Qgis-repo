"""Profil d'affichage Bridge pour les postes de 8 Go, sans changement de données.

À appeler explicitement depuis la console QGIS. L'état antérieur est conservé
dans les propriétés du projet pour permettre sa restauration après réouverture.
"""

from __future__ import annotations

import json

_STATE = "farois/low_memory/v1"
_OPERATORS = ("wyre", "orange", "proximus")
# Dénominateur maximal visible ; True = couche décochée lors de l'activation.
_DETAILS = {
    "structures": (25000, False),
    "zone_distribution": (25000, False),
    "zone_drop": (25000, False),
    "cables": (10000, False),
    "ducts": (10000, False),
    "trench_segments": (10000, False),
    "subducts": (2500, True),
    "demand_points": (2500, True),
    "trench_segment_unmatched_statuses": (10000, True),
    "v_trench_intervention_links": (10000, True),
}
_OSIRIS = {
    "v_frozen_zones_actives", "frozen_zones", "phases_in_progress",
    "chantiers_autorises", "hypercoordination_zones", "deviations", "events",
    "v_conflits_zones_gelees", "v_chantiers_proches", "worksites",
    "v_frozen_zones_communs", "v_events_communs", "v_deviations_communs",
    "v_hypercoordination_zones_communs",
}


class EditingLayerError(ValueError):
    def __init__(self, layer_name):
        self.layer_name = layer_name
        super().__init__(f"Terminer ou annuler l'édition de {layer_name} avant d'appliquer le profil.")


def capture_display(project):
    """État immédiat pour compensation d'erreur, sans lire d'objet métier."""
    if project is None:
        return None
    layers = [(layer, layer.hasScaleBasedVisibility(), layer.minimumScale(), layer.maximumScale(),
               layer.customProperty(_STATE, None)) for layer in project.mapLayers().values()]
    nodes = [(node, node.itemVisibilityChecked(), node.customProperty(_STATE, None))
             for node in project.layerTreeRoot().findLayers()]
    return layers, nodes, project.isDirty()


def restore_display(project, captured):
    if captured is None:
        return
    layers, nodes, dirty = captured
    for layer, enabled, minimum, maximum, saved in layers:
        layer.setMinimumScale(minimum)
        layer.setMaximumScale(maximum)
        layer.setScaleBasedVisibility(enabled)
        if saved is None:
            layer.removeCustomProperty(_STATE)
        else:
            layer.setCustomProperty(_STATE, saved)
        layer.triggerRepaint()
    for node, checked, saved in nodes:
        node.setItemVisibilityChecked(checked)
        if saved is None:
            node.removeCustomProperty(_STATE)
        else:
            node.setCustomProperty(_STATE, saved)
    project.setDirty(dirty)


def _project(project):
    if project is None:
        from qgis.core import QgsProject

        return QgsProject.instance()
    return project


def _saved_layer_state(layer):
    raw = layer.customProperty(_STATE, "")
    state = json.loads(raw) if raw else {
        "enabled": layer.hasScaleBasedVisibility(),
        "minimum": layer.minimumScale(), "maximum": layer.maximumScale(),
    }
    if (not isinstance(state["enabled"], bool)
            or not isinstance(state["minimum"], (int, float))
            or not isinstance(state["maximum"], (int, float))):
        raise ValueError(f"Instantané du profil invalide pour {layer.name()}.")
    return state


def _saved_node_checked(node):
    raw = node.customProperty(_STATE, "")
    checked = json.loads(raw)["checked"] if raw else node.itemVisibilityChecked()
    if not isinstance(checked, bool):
        raise ValueError("Instantané de visibilité du profil invalide.")
    return checked


def apply_low_memory_profile(project=None, *, operator_schemas=_OPERATORS, profile="light"):
    """Chaque palier part de l'affichage INITIAL, conservé jusqu'à Restaurer.

    Les changements manuels d'affichage depuis l'activation sont remplacés.
    Confort remet l'affichage initial des couches déjà suivies et ne touche
    pas aux couches nouvellement ajoutées. Les éditions restent intactes.
    """
    from qgis.core import QgsDataSourceUri, QgsVectorLayer

    project = _project(project)
    if profile not in ("light", "balanced", "comfort"):
        raise ValueError("Unknown performance profile")
    targets = []
    nodes = project.layerTreeRoot().findLayers()
    # Toute validation et tout refus d'édition précèdent les mutations.
    for layer in project.mapLayers().values():
        if not isinstance(layer, QgsVectorLayer) or layer.providerType() != "postgres":
            continue
        uri = QgsDataSourceUri(layer.source())
        if uri.schema() in operator_schemas and uri.table() in _DETAILS:
            scale, hide = _DETAILS[uri.table()]
            if profile == "balanced":
                scale = {2500: 5000, 10000: 25000, 25000: 50000}[scale]
                if uri.table() == "demand_points":
                    hide = False
        elif uri.schema() == "osiris" and uri.table() in _OSIRIS:
            scale, hide = (25000 if profile == "balanced" else 10000), True
        else:
            continue
        if profile == "comfort" and not layer.customProperty(_STATE, ""):
            continue
        if layer.isEditable():
            raise EditingLayerError(layer.name())
        state = _saved_layer_state(layer)
        checked = [(node, _saved_node_checked(node)) for node in nodes if node.layerId() == layer.id()]
        targets.append((layer, scale, hide, state, checked))

    result = {"layers": len(targets), "scale_limits": 0, "hidden_nodes": 0}
    for layer, scale, hide, state, checked in targets:
        if not layer.customProperty(_STATE, ""):
            layer.setCustomProperty(_STATE, json.dumps(state))
        layer.setMinimumScale(state["minimum"])
        layer.setMaximumScale(state["maximum"])
        layer.setScaleBasedVisibility(state["enabled"])
        if profile != "comfort":
            minimum = min(scale, state["minimum"] or scale) if state["enabled"] else scale
            maximum = state["maximum"] if state["enabled"] else 0
            # Une plage initiale incompatible reste telle quelle.
            if maximum == 0 or maximum < minimum:
                layer.setMinimumScale(minimum)
                layer.setMaximumScale(maximum)
                layer.setScaleBasedVisibility(True)
                result["scale_limits"] += 1
        for node, initially_checked in checked:
            if not node.customProperty(_STATE, ""):
                node.setCustomProperty(_STATE, json.dumps({"checked": initially_checked}))
            node.setItemVisibilityChecked(False if hide and profile != "comfort" else initially_checked)
            if hide and profile != "comfort":
                result["hidden_nodes"] += 1
        layer.triggerRepaint()
    if targets:
        project.setDirty(True)
    return result


def restore_low_memory_profile(project=None):
    """Restaure échelles et cases cochées de l'instantané, puis le retire.

    Les changements manuels d'affichage intervenus depuis l'activation seront
    remplacés par cet état antérieur. Aucune sauvegarde de fichier implicite.
    """
    project = _project(project)
    # Lire tous les instantanés avant d'agir : un état illisible ne doit pas
    # produire une restauration partielle.
    layers = []
    for layer in project.mapLayers().values():
        raw = layer.customProperty(_STATE, "")
        if raw:
            if layer.isEditable():
                raise EditingLayerError(layer.name())
            state = _saved_layer_state(layer)
            layers.append((layer, state))
    nodes = []
    for node in project.layerTreeRoot().findLayers():
        raw = node.customProperty(_STATE, "")
        if raw:
            checked = _saved_node_checked(node)
            nodes.append((node, checked))

    for layer, state in layers:
        layer.setMinimumScale(state["minimum"])
        layer.setMaximumScale(state["maximum"])
        layer.setScaleBasedVisibility(state["enabled"])
        layer.removeCustomProperty(_STATE)
        layer.triggerRepaint()
    for node, checked in nodes:
        node.setItemVisibilityChecked(checked)
        node.removeCustomProperty(_STATE)
    if layers or nodes:
        project.setDirty(True)
    return {"layers": len(layers), "visibility_nodes": len(nodes)}
