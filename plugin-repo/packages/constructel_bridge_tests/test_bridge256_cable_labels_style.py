"""Bridge 2.5.6 (Farois mig 690) : l'etiquette groupee des cables est portee
par le style de la couche cables ; la couche « Étiquettes câbles »
(``<op>.v_cable_labels``, ajoutee au groupe Reference par la 2.5.5) n'est
plus ajoutee, a aucun chargement (sinon etiquettes en double jusqu'au
1:1 000).

Une couche v_cable_labels deja enregistree dans un projet n'est ni retiree ni
modifiee (ni renommee, ni comptee, ni decochee, ni rendue editable par le
rechargement des styles). Une cle cable_labels d'un preset ou d'un dernier
choix est ignoree sans erreur, comme duct_progress en 2.2.1. Le groupe
Reference reste replie et decoche a sa creation seulement (2.5.5).
Doublures fakes19, aucun QGIS ni aucune base."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (pi = fixture ; stubs qgis d'abord)
from constructel_bridge import bridge_operators as bo  # noqa: E402
from constructel_bridge import bridge_presets as bpr  # noqa: E402
from constructel_bridge.bridge_presets import LayerSelection, presets_from_json, tile_keys  # noqa: E402
from constructel_bridge_tests.fakes19 import ORANGE, WYRE, install_fake_project  # noqa: E402
from constructel_bridge_tests.test_bridge19_names import project, sk, stamp  # noqa: E402,F401
from constructel_bridge_tests.test_bridge1b_wiring import qgis_stub_path  # noqa: E402,F401
from constructel_bridge_tests.test_bridge20_load_page import _last, _open, load  # noqa: E402,F401
from constructel_bridge_tests.test_bridge20_selection import _two, sel  # noqa: E402,F401

STYLES = Path(bo.__file__).resolve().parent / "styles"

# JSON au format presets_to_json, avec une cle cable_labels (2.5.5 ne
# l'ecrivait pas : cle technique ; garde-fou pour un reglage edite a la main).
SAVED_WITH_LABELS = (
    '[{"name": "Cables", "schemas": ["wyre"], '
    '"per_operator": {"wyre": ["cable_labels", "cables"]}, '
    '"common": ["interventions"]}]'
)


# --- plus proposee nulle part ----------------------------------------------------------


def test_cable_labels_is_offered_nowhere(pi):  # noqa: F811
    from constructel_bridge.i18n import layer_translations as lt

    assert "cable_labels" not in {e[0] for e in pi.LAYER_CATALOG}
    assert "v_cable_labels" not in {e[3] for e in pi.LAYER_CATALOG}
    assert "cable_labels" not in {e[0] for e in pi.catalog_for("orange")}
    assert "cable_labels" not in pi.EMBEDDED_STYLES and "cable_labels" not in pi._TECHNICAL_KEYS
    assert "cable_labels" not in bpr.OPERATOR_AUTO_KEYS
    assert all("cable_labels" not in keys for keys in bpr.TILE_LAYERS.values())
    assert "cable_labels" not in bo.OPERATOR_KEYS and "v_cable_labels" not in bo.OPERATOR_TABLES
    assert bo.layer_key("cable_labels", "orange") == "cable_labels"   # plus de cle par operateur
    assert bo.style_sources("orange", "v_cable_labels") == [("orange", "v_cable_labels")]
    assert "v_cable_labels" not in lt.FIELD_ALIASES and "v_cable_labels" not in lt.LAYER_DISPLAY_NAMES
    assert "cable_labels" not in lt.LAYER_TREE_LABELS
    assert not (STYLES / "v_cable_labels.qml").exists()


def test_load_plan_never_adds_it():
    plan = dict(LayerSelection({"wyre": frozenset({"cables"}), "orange": frozenset({"zone_pop"})},
                               frozenset()).load_plan())
    assert "cable_labels" not in plan["wyre"] and "cable_labels" not in plan["orange"]
    assert plan["wyre"] >= {"cables", "docs_elements"}


# --- chargement -------------------------------------------------------------------------


def test_init_project_with_cables_adds_no_label_layer(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    keys = {"cables", "zone_pop", "docs_elements", "cable_labels"} | set(bpr.ALWAYS_KEYS)
    assert pi.init_project({}, "", keys, operator=WYRE) == 4
    assert project.count_pg("wyre", "cables") == 1
    assert project.count_pg("wyre", "v_cable_labels") == 0
    ref = project.layerTreeRoot().findGroup("Référence")
    assert [n.layer().name() for n in ref.findLayers()] == ["v_element_documents_list", "v_form_lists"]
    # Groupe cree replie et decoche (2.5.5, garde).
    assert ref.itemVisibilityChecked() is False and ref.isExpanded() is False
    for operator in (WYRE, ORANGE):
        pi.init_project({}, "", {"cables", "cable_labels"}, operator=operator)
    assert project.count_pg("wyre", "v_cable_labels") == 0 and project.count_pg("orange", "v_cable_labels") == 0


def test_reference_group_checked_by_the_user_stays_checked(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    pi.init_project({}, "", {"cables", "docs_elements"}, operator=WYRE)
    ref = project.layerTreeRoot().findGroup("Référence")
    ref.setItemVisibilityChecked(True)
    ref.setExpanded(True)
    pi.init_project({}, "", {"zone_pop", "docs_elements"}, operator=ORANGE)
    assert ref.itemVisibilityChecked() is True and ref.isExpanded() is True


def test_load_selection_with_the_cables_tile(bp18, pi, monkeypatch, tmp_path):  # noqa: F811
    """Chemin complet de l'ecran d'accueil : tuile Cables -> plan -> init_project."""
    from constructel_bridge_tests.test_bridge20_load import _quiet_plugin

    project = install_fake_project(pi, monkeypatch)
    plugin = _quiet_plugin(bp18, monkeypatch, tmp_path)
    selection = bpr.selection_from_tiles({"cables"}, ["wyre"], {})
    assert plugin._load_selection([WYRE], selection, set(), False) == 3   # cables, docs, listes
    assert project.count_pg("wyre", "v_cable_labels") == 0


# --- presets et dernier choix ----------------------------------------------------------------


def test_preset_with_cable_labels_applies_without_it(sel):  # noqa: F811
    (preset,) = presets_from_json(SAVED_WITH_LABELS)
    assert preset.selection.per_operator["wyre"] == frozenset({"cable_labels", "cables"})   # lu tel quel
    widget = _two(sel)
    widget.apply_selection(preset.selection)
    assert ("wyre", "cable_labels") not in widget._items
    assert widget.selection() == LayerSelection({"wyre": tile_keys("cables")}, frozenset({"interventions"}))


def test_last_choice_with_cable_labels_is_restored_without_it(load):  # noqa: F811
    last = _last(("wyre",), {"wyre": frozenset({"cables", "cable_labels"})}, {"interventions"})
    page = _open(load, last_selection=last)
    assert page.current_choice().selection == LayerSelection(
        {"wyre": tile_keys("cables")}, frozenset({"interventions"}))


# --- projet enregistre qui contient deja la couche (2.5.5) -----------------------------------


def test_saved_project_with_the_label_layer_is_left_alone(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    project.writeEntry("bridge", "operator", "wyre")
    root = project.layerTreeRoot()
    ref = root.addGroup("Référence")
    project.add_pg("wyre", "cables")
    labels = project.add_pg("wyre", "v_cable_labels", "Étiquettes câbles", group=ref, key="fid")
    node = ref.findLayer(labels.id())
    node.setItemVisibilityChecked(True)

    assert "cable_labels" not in pi._detect_existing_layers("wyre")
    assert pi.count_loaded_layers(project, {"wyre"}).per_operator == {"wyre": 1}
    assert not any(key.startswith("cable_labels") for key in pi._discover_catalog_layers(project))

    pi.init_project({}, "", {"zone_pop", "docs_elements", "cable_labels"}, operator=WYRE)

    assert project.count_pg("wyre", "v_cable_labels") == 1          # ni retiree ni doublee
    assert root.findLayer(labels.id()) is node and node.itemVisibilityChecked() is True
    assert labels.name() == "Étiquettes câbles"


def test_saved_project_label_layer_name_is_left_alone(sk, project):  # noqa: F811
    stamp(project, ["wyre", "orange"], {"wyre": "Wyre", "orange": "Orange"})
    legacy = project.add_pg("orange", "v_cable_labels", "Étiquettes câbles · Orange", key="fid")
    sk.apply_all_translations("en")
    assert legacy.name() == "Étiquettes câbles · Orange"   # plus traduite, jamais en erreur


def test_db_default_style_keeps_the_label_view_read_only(bp18, monkeypatch):
    # Le rechargement des styles de la base (ouverture du projet) ignore un
    # readOnly="1" de style (revue 2, I-2) ; sauf pour v_cable_labels, vue en
    # lecture seule par son style : la couche d'un projet 2.5.5 reste telle quelle.
    from qgis.core import QgsProject

    from constructel_bridge_tests.test_bridge18_scope import DESIGNER, _layer, _plugin, _src

    assert bo.STYLE_READ_ONLY_TABLES == frozenset({"v_cable_labels"})
    plugin = _plugin(bp18, monkeypatch, DESIGNER)
    labels = _layer(_src("wyre", "v_cable_labels"))
    ducts = _layer(_src("wyre", "ducts"))
    for layer in (labels, ducts):
        layer.loadNamedStyle = (lambda lyr: lambda path: setattr(lyr, "read_only", True) or ("", True))(layer)
        layer.triggerRepaint = lambda: None
        QgsProject.instance().addMapLayer(layer)
    cursor = SimpleNamespace(execute=lambda *a: None, fetchone=lambda: ('<qgis readOnly="1"/>',),
                             close=lambda: None)
    plugin._conn = SimpleNamespace(cursor=lambda: cursor)
    monkeypatch.setattr(plugin, "_ensure_ref_layers", lambda: None)

    plugin._apply_db_default_styles()

    assert labels.read_only is True and ducts.read_only is False


# --- style embarque (repli) -------------------------------------------------------------------


def test_embedded_cables_style_carries_the_grouped_label():
    cables = (STYLES / "cables.qml").read_text(encoding="utf-8")
    root = cables.split("\n", 2)[1]
    assert 'labelsEnabled="1"' in root and 'minScale="6000"' in root and 'hasScaleBasedVisibilityFlag="1"' in root
    assert '<labeling type="rule-based">' in cables and 'scalemaxdenom="1001"' in cables
    assert "overlay_nearest(@layer," in cables and "limit:=1000" in cables and "max_distance:=1.5" in cables
