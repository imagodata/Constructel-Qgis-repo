"""Bridge 2.5.5 (Farois mig 685) : couche d'etiquettes des cables
``<op>.v_cable_labels`` rangee dans le groupe « Référence ».

Lue dans le schema de chaque operateur, ajoutee avec la couche cables de
l'operateur (choisie ou deja presente), jamais un choix de l'ecran, jamais
comptee comme couche de travail ; cochee dans le groupe Reference decoche.
Doublures fakes19, aucun QGIS ni aucune base."""
from __future__ import annotations

from pathlib import Path

from constructel_bridge_tests.test_bridge18_layers import (  # noqa: F401  (pi = fixture ; stubs qgis d'abord)
    _FakeIface,
    _shared_plugin,
    pi,
)
from constructel_bridge import bridge_operators as bo  # noqa: E402
from constructel_bridge import bridge_presets as bp  # noqa: E402
from constructel_bridge_tests.fakes19 import ORANGE, WYRE, install_fake_project  # noqa: E402

STYLES = Path(__file__).resolve().parent.parent / "constructel_bridge" / "styles"


def _names(group):
    return [c.name() for c in group.children()]


def _labels(project, schema):
    return project.layer(schema, "v_cable_labels")


# --- catalogue -----------------------------------------------------------------------


def test_catalog_entry_is_read_in_the_operator_schema_but_filed_in_reference(pi):
    entry = {e[0]: e for e in pi.LAYER_CATALOG}["cable_labels"]
    assert entry == ("cable_labels", "Référence", "wyre", "v_cable_labels", "geom", "fid", "Etiquettes cables")
    orange = {e[0]: e for e in pi.catalog_for("orange")}["cable_labels"]
    assert orange[1:4] == ("Référence", "orange", "v_cable_labels")
    # Jamais lue sans operateur ; les autres entrees Reference restent communes.
    assert "cable_labels" not in {e[0] for e in pi._common_catalog()}
    assert {"docs_elements", "v_form_lists"} <= {e[0] for e in pi._common_catalog()}
    assert {e[0] for e in pi.catalog_for("orange") if e[1] == "Référence"} == {
        "docs_elements", "v_form_lists", "cable_labels"}


def test_keys_and_sets():
    assert bo.layer_key("cable_labels", "orange") == "cable_labels@orange"
    assert bo.base_key("cable_labels@orange") == "cable_labels"
    assert bo.OPERATOR_REFERENCE_COMPANIONS == {"cable_labels": "cables"}
    # Ni cle operateur (tuiles, identite, comptage) ni table operateur.
    assert "cable_labels" not in bo.OPERATOR_KEYS and "v_cable_labels" not in bo.OPERATOR_TABLES
    assert "v_cable_labels" in bo.OPERATOR_SCOPED_TABLES


def test_style_falls_back_to_the_wyre_row_for_other_operators():
    assert bo.style_sources("orange", "v_cable_labels") == [("orange", "v_cable_labels"), ("wyre", "v_cable_labels")]
    assert bo.style_sources("wyre", "v_cable_labels") == [("wyre", "v_cable_labels")]


def test_never_a_choice_of_the_selection_screen():
    assert "cable_labels" in bp.OPERATOR_AUTO_KEYS
    assert not any("cable_labels" in keys for keys in bp.TILE_LAYERS.values())
    sel = bp.LayerSelection({"wyre": frozenset({"cables"}), "orange": frozenset({"zone_pop"})}, frozenset())
    assert sel.layer_count() == 2
    plan = dict(sel.load_plan())
    assert "cable_labels" in plan["wyre"] and "cable_labels" in plan["orange"]
    assert "cable_labels" not in dict(bp.LayerSelection({}, frozenset({"interventions"})).load_plan())[None]


def test_technical_layer(pi):
    assert "cable_labels" in pi._TECHNICAL_KEYS


# --- chargement --------------------------------------------------------------------------


def test_loaded_with_cables_checked_inside_the_unchecked_reference_group(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    keys = {"cables", "zone_pop", "docs_elements", "cable_labels"} | set(bp.ALWAYS_KEYS)
    assert pi.init_project({}, "", keys, operator=WYRE) == 5
    root = project.layerTreeRoot()
    assert _names(root) == ["Wyre", "Référence"]
    ref = root.findGroup("Référence")
    labels = _labels(project, "wyre")
    assert labels is not None and labels.name() == "v_cable_labels"
    uri = labels.dataProvider().uri()
    assert (uri.schema(), uri.table(), uri.geometryColumn()) == ("wyre", "v_cable_labels", "geom")
    assert "key=fid" in labels.source()
    node = root.findLayer(labels.id())
    assert node.parent() is ref
    assert ref.itemVisibilityChecked() is False and ref.isExpanded() is False
    assert node.itemVisibilityChecked() is True          # cocher le groupe suffit
    assert [n.layer().name() for n in ref.findLayers()] == ["v_element_documents_list", "v_form_lists", "v_cable_labels"]
    # Jamais dans le groupe de l'operateur.
    assert root.findGroup("Wyre").findLayer(labels.id()) is None


def test_not_loaded_without_cables(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    pi.init_project({}, "", {"zone_pop", "docs_elements", "cable_labels"}, operator=WYRE)
    assert project.count_pg("wyre", "v_cable_labels") == 0
    # Sans operateur : jamais, meme demandee.
    pi.init_project({}, "", {"interventions", "cable_labels"}, operator=None)
    assert project.count_pg("wyre", "v_cable_labels") == 0


def test_added_when_cables_is_already_in_the_project(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    project.add_pg("wyre", "cables")
    pi.init_project({}, "", {"zone_pop", "docs_elements", "cable_labels"}, operator=WYRE)
    assert project.count_pg("wyre", "v_cable_labels") == 1
    # Un second chargement ne la double pas.
    pi.init_project({}, "", {"zone_mro", "cable_labels"}, operator=WYRE)
    assert project.count_pg("wyre", "v_cable_labels") == 1
    # Les cables d'un AUTRE operateur ne suffisent pas.
    pi.init_project({}, "", {"zone_pop", "cable_labels"}, operator=ORANGE)
    assert project.count_pg("orange", "v_cable_labels") == 0


def test_one_layer_per_operator(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    for operator in (WYRE, ORANGE):
        pi.init_project({}, "", {"cables", "cable_labels"}, operator=operator)
    root = project.layerTreeRoot()
    ref = root.findGroup("Référence")
    wyre, orange = _labels(project, "wyre"), _labels(project, "orange")
    assert wyre is not None and orange is not None and wyre.id() != orange.id()
    assert {n.layer().id() for n in ref.findLayers()} == {wyre.id(), orange.id()}
    assert _names(root) == ["Wyre", "Orange", "Référence"]


def test_reference_group_checked_by_the_user_stays_checked(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    pi.init_project({}, "", {"cables", "docs_elements", "cable_labels"}, operator=WYRE)
    ref = project.layerTreeRoot().findGroup("Référence")
    ref.setItemVisibilityChecked(True)
    ref.setExpanded(True)
    labels_node = ref.findLayer(_labels(project, "wyre").id())
    labels_node.setItemVisibilityChecked(False)        # choix de la personne
    pi.init_project({}, "", {"zone_pop", "docs_elements", "cable_labels"}, operator=WYRE)
    assert ref.itemVisibilityChecked() is True and ref.isExpanded() is True
    assert labels_node.itemVisibilityChecked() is False   # deja la : jamais recochee (T9-c2b)


def test_not_counted_as_a_working_layer(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    pi.init_project({}, "", {"cables", "docs_elements", "cable_labels"}, operator=WYRE)
    counts = pi.count_loaded_layers(project)
    assert counts.per_operator == {"wyre": 1} and counts.common == 0


def test_existing_layers_detection_ignores_it(pi, monkeypatch):
    install_fake_project(pi, monkeypatch)
    pi.init_project({}, "", {"cables", "cable_labels"}, operator=WYRE)
    existing = pi.existing_by_schema(["wyre"])
    assert existing["wyre"] == {"cables"} and "cable_labels" not in existing[None]


def test_discovered_under_its_operator_key(pi, monkeypatch):
    project = install_fake_project(pi, monkeypatch)
    project.add_pg("orange", "v_cable_labels", key="fid")
    project.add_pg("wyre", "v_cable_labels", key="fid")
    assert {"cable_labels@orange", "cable_labels@wyre"} <= set(pi._discover_catalog_layers(project))


def test_load_selection_adds_it_with_the_cables_tile(bp18, pi, monkeypatch, tmp_path):
    """Chemin complet de l'ecran d'accueil : tuile Cables -> plan -> init_project."""
    from constructel_bridge_tests.test_bridge20_load import _quiet_plugin

    project = install_fake_project(pi, monkeypatch)
    plugin = _quiet_plugin(bp18, monkeypatch, tmp_path)
    selection = bp.selection_from_tiles({"cables"}, ["wyre"], {})
    assert plugin._load_selection([WYRE], selection, set(), False) == 4   # cables, docs, listes, etiquettes
    labels = _labels(project, "wyre")
    assert project.layerTreeRoot().findGroup("Référence").findLayer(labels.id()) is not None


# --- traductions et styles ------------------------------------------------------------------


def test_translations():
    from constructel_bridge.i18n.layer_translations import FIELD_ALIASES, LAYER_DISPLAY_NAMES, LAYER_TREE_LABELS

    assert LAYER_DISPLAY_NAMES["v_cable_labels"]["fr"] == "Étiquettes câbles"
    assert set(LAYER_DISPLAY_NAMES["v_cable_labels"]) == {"fr", "en", "pt"}
    assert set(FIELD_ALIASES["v_cable_labels"]) == {
        "fid", "label_kind", "trench_segment_id", "cable_id", "cable_count", "label"}
    assert LAYER_TREE_LABELS["cable_labels"]["fr"] == "Étiquettes câbles"


def test_embedded_styles():
    labels = (STYLES / "v_cable_labels.qml").read_text(encoding="utf-8")
    assert 'labelsEnabled="1"' in labels and 'type="nullSymbol"' in labels
    assert 'minScale="2000"' in labels and 'fieldName="label"' in labels
    assert pi_embedded("cable_labels") == "v_cable_labels.qml"
    cables = (STYLES / "cables.qml").read_text(encoding="utf-8")
    assert 'labelsEnabled="0"' in cables.split("\n", 2)[1]


def pi_embedded(key):
    import ast

    module = STYLES.parent / "bridge_project_init.py"
    for node in ast.parse(module.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "EMBEDDED_STYLES" for t in node.targets):
            return ast.literal_eval(node.value).get(key)
    raise AssertionError("EMBEDDED_STYLES introuvable")
