"""Bridge 2.2.1 : couche « Avancement des fourreaux » retiree (cle catalogue
duct_progress, vue wyre.v_duct_progress supprimee cote Farois, mig 627).

Le Bridge ne la propose plus nulle part ; une ancienne sauvegarde qui la cite
encore (preset « Mes presets », dernier choix du poste, projet QGIS enregistre
avec la couche) s'ouvre sans erreur : la cle inconnue est ignoree, le reste
de la selection ou du projet est traite normalement. Doublures T/fakes19.py,
aucun QGIS ni aucune base."""
from __future__ import annotations

from pathlib import Path

from constructel_bridge import bridge_operators as bo
from constructel_bridge import bridge_presets as bpr
from constructel_bridge.bridge_presets import (
    LAST_SELECTION_KEY,
    USER_PRESETS_KEY,
    LayerSelection,
    UserPreset,
    presets_from_json,
    tile_keys,
)
from constructel_bridge_tests.fakes19 import WYRE, install_fake_project
from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (pi = fixture)
from constructel_bridge_tests.test_bridge19_names import project, sk, stamp  # noqa: F401
from constructel_bridge_tests.test_bridge1b_wiring import qgis_stub_path  # noqa: F401
from constructel_bridge_tests.test_bridge20_load_page import _last, _open, load  # noqa: F401
from constructel_bridge_tests.test_bridge20_selection import _two, sel  # noqa: F401

PLUGIN_DIR = Path(bo.__file__).resolve().parent
GENIE_CIVIL_220 = frozenset({"structures", "ducts", "trench_segments", "duct_progress"})  # tuile 2.2.0

# JSON tel qu'un Bridge 2.2.0 l'ecrivait (presets_to_json) : tuile Genie civil
# cochee, duct_progress compris.
SAVED_220 = (
    '[{"name": "Chantier GC", "schemas": ["wyre"], '
    '"per_operator": {"wyre": ["ducts", "duct_progress", "structures", "trench_segments"]}, '
    '"common": ["interventions"]}]'
)


# --- plus proposee nulle part ----------------------------------------------------------


def test_duct_progress_is_offered_nowhere(pi):  # noqa: F811
    from constructel_bridge.i18n import layer_translations as lt

    assert "duct_progress" not in {e[0] for e in pi.LAYER_CATALOG}
    assert "v_duct_progress" not in {e[3] for e in pi.LAYER_CATALOG}
    assert "duct_progress" not in pi.EMBEDDED_STYLES
    assert not any("duct_progress" in (parent, child, name) for parent, child, _fk, name in pi.RELATION_DEFS)
    assert all("duct_progress" not in keys for keys in bpr.TILE_LAYERS.values())
    assert tile_keys("genie_civil") == frozenset({"structures", "ducts", "trench_segments"})
    assert "duct_progress" not in bo.OPERATOR_KEYS and "v_duct_progress" not in bo.OPERATOR_TABLES
    assert "v_duct_progress" not in lt.FIELD_ALIASES and "v_duct_progress" not in lt.LAYER_DISPLAY_NAMES
    assert "duct_progress" not in lt.LAYER_TREE_LABELS
    assert not (PLUGIN_DIR / "styles" / "duct_progress.qml").exists()


# --- presets et dernier choix enregistres en 2.2.0 -----------------------------------------


def test_saved_preset_with_duct_progress_still_reads():
    (preset,) = presets_from_json(SAVED_220)
    # Lu tel quel (pas de preset perdu) : la cle inconnue est ignoree plus loin.
    assert preset.name == "Chantier GC" and preset.selection.per_operator["wyre"] == GENIE_CIVIL_220


def test_selection_widget_ignores_the_unknown_key(sel):  # noqa: F811
    widget = _two(sel)
    (preset,) = presets_from_json(SAVED_220)

    widget.apply_selection(preset.selection)

    assert ("wyre", "duct_progress") not in widget._items
    assert widget.selection() == LayerSelection({"wyre": tile_keys("genie_civil")}, frozenset({"interventions"}))
    assert widget.tile_states()["genie_civil"] == "partial"   # coche pour wyre, pas pour orange


def test_last_choice_with_duct_progress_is_restored_without_it(load):  # noqa: F811
    last = _last(("wyre",), {"wyre": GENIE_CIVIL_220}, {"interventions"})
    page = _open(load, last_selection=last)

    states = page._selection.tile_states()
    assert states["genie_civil"] == "on" and states["chantier"] == "partial"
    # Le choix courant (reecrit comme dernier choix apres un chargement) ne la porte plus.
    assert page.current_choice() == UserPreset("", ("wyre",), LayerSelection(
        {"wyre": tile_keys("genie_civil")}, frozenset({"interventions"})))


def test_user_preset_with_duct_progress_applies_without_it(load):  # noqa: F811
    (mine,) = presets_from_json(SAVED_220)
    page = _open(load, user_presets=(mine,), last_selection=_last(("wyre",)))

    page._presets_menu.actions[0].triggered.emit(False)

    assert page._selection.selection() == LayerSelection(
        {"wyre": tile_keys("genie_civil")}, frozenset({"interventions"}))


def test_plugin_snapshot_reads_220_settings(bp18, pi, monkeypatch, tmp_path):  # noqa: F811
    # Reglages du poste ecrits par la 2.2.0 : dernier choix et « Mes presets »
    # relus par le plugin sans erreur, aucun preset perdu.
    from qgis.core import QgsSettings

    from constructel_bridge_tests.test_bridge19_home import _nominal_plugin

    plugin = _nominal_plugin(bp18, monkeypatch, tmp_path)
    plugin._operators = [WYRE]
    plugin._operator_registry = {"wyre": WYRE}
    QgsSettings().setValue(LAST_SELECTION_KEY, SAVED_220.replace("Chantier GC", "__last__"))
    QgsSettings().setValue(USER_PRESETS_KEY, SAVED_220)

    snapshot = plugin.home_snapshot()

    assert snapshot.last_selection.selection.per_operator == {"wyre": GENIE_CIVIL_220}
    assert [p.name for p in snapshot.user_presets] == ["Chantier GC"]


def test_init_project_skips_the_unknown_key(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)

    added = pi.init_project({}, "", {"ducts", "duct_progress"}, operator=WYRE)

    assert added == 1 and project.count_pg("wyre", "ducts") == 1
    assert project.count_pg("wyre", "v_duct_progress") == 0


# --- projet enregistre qui contient encore la couche -----------------------------------------


def test_saved_project_with_the_view_layer_opens_cleanly(pi, monkeypatch):  # noqa: F811
    # Projet 2.2.0 rouvert : la couche est toujours dans l'arbre (source
    # cassee une fois la vue supprimee). Ni la decouverte, ni le compte de
    # l'accueil, ni les relations ne la prennent en compte, et rien ne leve.
    project = install_fake_project(pi, monkeypatch)
    project.writeEntry("bridge", "operator", "wyre")
    zone_pop = project.add_pg("wyre", "zone_pop")
    ducts = project.add_pg("wyre", "ducts")
    project.add_pg("wyre", "v_duct_progress", "Avancement des fourreaux")

    assert pi._detect_existing_layers("wyre") >= {"zone_pop", "ducts"}
    assert "duct_progress" not in pi._detect_existing_layers("wyre")
    assert pi.count_loaded_layers(project, {"wyre"}).per_operator == {"wyre": 2}

    pi.ensure_relations()

    rels = project.relationManager().relations()
    assert rels["ducts_to_pop"].referencingLayerId() == ducts.id()
    assert rels["ducts_to_pop"].referencedLayerId() == zone_pop.id()
    assert not any("duct_progress" in rel_id for rel_id in rels)


def test_saved_project_layer_name_is_left_alone(sk, project):  # noqa: F811
    stamp(project, ["wyre"], {"wyre": "Wyre"})
    cables = project.add_pg("wyre", "cables")
    legacy = project.add_pg("wyre", "v_duct_progress", "Avancement des fourreaux")

    sk.apply_all_translations("en")

    assert cables.name() == "Cables"
    assert legacy.name() == "Avancement des fourreaux"   # plus traduite, jamais en erreur
