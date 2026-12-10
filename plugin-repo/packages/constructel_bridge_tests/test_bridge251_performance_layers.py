"""Le profil agit sur le rendu seul et permet un retour fidèle à l'état initial."""

import sys
from types import ModuleType, SimpleNamespace

import pytest
from constructel_bridge.bridge_performance_layers import _STATE, apply_low_memory_profile, restore_low_memory_profile


class Properties:
    def __init__(self):
        self.props = {}

    def customProperty(self, key, default=None):
        return self.props.get(key, default)

    def setCustomProperty(self, key, value):
        self.props[key] = value

    def removeCustomProperty(self, key):
        self.props.pop(key, None)


class Layer(Properties):
    def __init__(self, schema="wyre", table="subducts", *, enabled=False, minimum=0, maximum=0, editing=False):
        super().__init__()
        self.schema, self.table = schema, table
        self.enabled, self.minimum, self.maximum = enabled, minimum, maximum
        self.editing = editing

    def source(self):
        return self.schema, self.table

    def providerType(self):
        return "postgres"

    def id(self):
        return str(id(self))

    def name(self):
        return self.table

    def isEditable(self):
        return self.editing

    def hasScaleBasedVisibility(self):
        return self.enabled

    def minimumScale(self):
        return self.minimum

    def maximumScale(self):
        return self.maximum

    def setScaleBasedVisibility(self, value):
        self.enabled = value

    def setMinimumScale(self, value):
        self.minimum = value

    def setMaximumScale(self, value):
        self.maximum = value

    def triggerRepaint(self):
        pass


class Node(Properties):
    def __init__(self, layer, checked=True):
        super().__init__()
        self.layer, self.checked = layer, checked

    def layerId(self):
        return self.layer.id()

    def itemVisibilityChecked(self):
        return self.checked

    def setItemVisibilityChecked(self, value):
        self.checked = value


@pytest.fixture(autouse=True)
def qgis_api(monkeypatch):
    core = ModuleType("qgis.core")
    core.QgsVectorLayer = Layer
    core.QgsDataSourceUri = lambda source: SimpleNamespace(schema=lambda: source[0], table=lambda: source[1])
    monkeypatch.setitem(sys.modules, "qgis", ModuleType("qgis"))
    monkeypatch.setitem(sys.modules, "qgis.core", core)


def project(*layers, nodes=None):
    return SimpleNamespace(
        mapLayers=lambda: {layer.id(): layer for layer in layers},
        layerTreeRoot=lambda: SimpleNamespace(findLayers=lambda: nodes or []),
        setDirty=lambda dirty: None,
    )


def test_apply_restore_is_repeatable_and_keeps_each_duplicate_node_visibility():
    layer = Layer(enabled=False, minimum=9000, maximum=10)
    a, b = Node(layer), Node(layer, False)
    p = project(layer, nodes=[a, b])
    original_source = layer.source()
    apply_low_memory_profile(p)
    assert (layer.enabled, layer.minimum, layer.maximum) == (True, 2500, 0)
    assert not a.checked and not b.checked
    snapshot = layer.props.copy()
    apply_low_memory_profile(p)
    assert layer.props == snapshot
    assert restore_low_memory_profile(p) == {"layers": 1, "visibility_nodes": 2}
    assert (layer.enabled, layer.minimum, layer.maximum) == (False, 9000, 10)
    assert a.checked and not b.checked
    assert not layer.props and not a.props and not b.props
    assert layer.source() == original_source
    assert restore_low_memory_profile(p)["layers"] == 0


@pytest.mark.parametrize("minimum,maximum,expected", [(1200, 100, 1200), (10000, 3000, 10000)])
def test_existing_restrictive_or_incompatible_scale_range_is_kept(minimum, maximum, expected):
    layer = Layer(enabled=True, minimum=minimum, maximum=maximum)
    apply_low_memory_profile(project(layer))
    assert layer.minimum == expected
    assert layer.maximum == maximum


def test_edition_refuses_before_changing_any_layer():
    first, editing = Layer(), Layer(table="ducts", editing=True)
    p = project(first, editing)
    with pytest.raises(ValueError, match="Terminer ou annuler"):
        apply_low_memory_profile(p)
    assert not first.props and not first.enabled
    assert not editing.props


def test_only_known_postgres_operator_and_osiris_layers_are_changed():
    dense = Layer("orange", "demand_points")
    overview = Layer(table="zone_mro")
    external = Layer("other", "subducts")
    osiris = Layer("osiris", "worksites")
    assert apply_low_memory_profile(project(dense, overview, external, osiris))["layers"] == 2
    assert not overview.props and not external.props
    assert dense.minimum == 2500 and osiris.minimum == 10000


def test_additional_operator_requires_explicit_schema():
    layer = Layer("another_operator")
    assert apply_low_memory_profile(project(layer))["layers"] == 0
    assert apply_low_memory_profile(project(layer), operator_schemas=("another_operator",))["layers"] == 1


def test_corrupt_snapshot_cannot_cause_partial_restore():
    first, second = Layer(), Layer()
    p = project(first, second)
    apply_low_memory_profile(p)
    second.setCustomProperty(_STATE, '{"enabled":"wrong","minimum":0,"maximum":0}')
    with pytest.raises(ValueError, match="invalide"):
        restore_low_memory_profile(p)
    assert first.minimum == 2500 and first.props


def test_tier_transitions_recompute_from_initial_display_and_do_not_enable_initially_hidden_layers():
    point = Layer(table="demand_points", enabled=True, minimum=15000, maximum=100)
    subduct = Layer(table="subducts")
    a, b = Node(point), Node(subduct, False)
    p = project(point, subduct, nodes=[a, b])
    apply_low_memory_profile(p, profile="light")
    assert point.minimum == subduct.minimum == 2500 and not a.checked and not b.checked
    original = point.props.copy()
    apply_low_memory_profile(p, profile="balanced")
    assert point.minimum == subduct.minimum == 5000 and a.checked and not b.checked
    point.minimum = 750  # Modification manuelle explicitement remplacée au changement.
    apply_low_memory_profile(p, profile="comfort")
    assert point.minimum == 15000 and point.maximum == 100 and point.enabled
    assert a.checked and not b.checked and not subduct.enabled
    assert point.props == original
    # Une couche ajoutée en Confort n'est pas touchée ni suivie automatiquement.
    added = Layer(table="cables", enabled=True, minimum=12345)
    p2 = project(point, subduct, added, nodes=[a, b])
    apply_low_memory_profile(p2, profile="comfort")
    assert added.minimum == 12345 and not added.props
    apply_low_memory_profile(p, profile="light")
    assert point.minimum == 2500 and point.props == original
    restore_low_memory_profile(p)
    assert point.minimum == 15000 and a.checked and not b.checked


def test_restore_refuses_edited_tracked_layer_before_any_mutation():
    first, editing = Layer(), Layer(table="ducts")
    p = project(first, editing)
    apply_low_memory_profile(p)
    editing.editing = True
    original = first.props.copy()
    with pytest.raises(ValueError):
        restore_low_memory_profile(p)
    assert first.minimum == 2500 and first.props == original
