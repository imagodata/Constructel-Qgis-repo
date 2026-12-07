"""Bridge 2.5 : filtre OSIRIS sur l'emprise du projet (spec
docs/superpowers/specs/2026-12-07-bridge-filtre-osiris-emprise-design.md).

Logique pure (bridge_osiris_filter), controleur (bridge_osiris_filter_controller)
et cablage du plugin (lecture de la vue a la connexion). Doublures seulement ;
la fumee Qt reel (smoke_real_qt.py, smoke_osiris_filter) couvre la QAction.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from constructel_bridge import bridge_osiris_filter as of
from constructel_bridge.bridge_operators import OPERATOR_TABLES
from constructel_bridge_tests.fakes19 import FakeLayer

# Le controleur lit i18n (qgis.core) : importe sous les stubs par bp18.
OsirisFilterController = None
tr = None


@pytest.fixture(autouse=True)
def _qgis_stubs(bp18):
    global OsirisFilterController, tr
    import importlib

    OsirisFilterController = importlib.import_module(
        "constructel_bridge.bridge_osiris_filter_controller").OsirisFilterController
    tr = importlib.import_module("constructel_bridge.i18n").tr

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "constructel_bridge"
CODES = ["ogc_fid", "geom", "operator_codes"]
WYRE_FP = of.FootprintStatus("WYRE", "wyre", True, 200.0, "2026-12-07 06:00:00+01")
ORANGE_NO_FP = of.FootprintStatus("ORANGE", "orange", False, 200.0, None)
ORANGE_FP = of.FootprintStatus("ORANGE", "orange", True, 200.0, "2026-12-07 06:00:00+01")
F_WYRE = '"operator_codes" && ARRAY[\'WYRE\']::text[]'
F_BOTH = '"operator_codes" && ARRAY[\'WYRE\',\'ORANGE\']::text[]'


class Layer(FakeLayer):
    """Couche OSIRIS fidele a QGIS sur le filtre : en edition,
    setSubsetString rend False et ne change rien."""

    editing = False
    refuse = False

    def isEditable(self):
        return self.editing

    def setSubsetString(self, subset):
        if self.editing or self.refuse:
            return False
        return super().setSubsetString(subset)


def osiris(table="worksites", fields=CODES, name=None, subset=""):
    layer = Layer.pg("osiris", table, name, key="ogc_fid", fields=fields)
    layer._subset = subset
    return layer


class Project:
    def __init__(self, operators="wyre", labels='{"orange": "Orange", "wyre": "Wyre"}', layers=()):
        self.entries = {("bridge", "operator"): operators, ("bridge", "operator_labels"): labels}
        self.layers = list(layers)

    def readEntry(self, scope, key, default=""):
        if (scope, key) in self.entries:
            return self.entries[(scope, key)], True
        return default, False

    def writeEntry(self, scope, key, value):
        self.entries[(scope, key)] = str(value)
        return True

    def mapLayers(self):
        return {layer.id(): layer for layer in self.layers}


class Action:
    def __init__(self):
        self.visible = self.enabled = self.checked = None
        self.text = self.tooltip = ""

    def setVisible(self, v):
        self.visible = v

    def setEnabled(self, v):
        self.enabled = v

    def setChecked(self, v):
        self.checked = v

    def setText(self, t):
        self.text = t

    def setToolTip(self, t):
        self.tooltip = t


def controller(project, statuses):
    messages, logs = [], []
    state = {"statuses": statuses}
    ctrl = OsirisFilterController(lambda: project, lambda: state["statuses"],
                                  lambda level, text: messages.append((level, text)), logs.append)
    action = Action()
    ctrl.bind_action(action)
    return ctrl, action, messages, state


# --- catalogue et sketcher ---------------------------------------------------------------

def _catalog():
    tree = ast.parse((PLUGIN_DIR / "bridge_project_init.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "LAYER_CATALOG" for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("LAYER_CATALOG introuvable")


def test_the_seven_osiris_tables_of_the_catalog_are_the_filtered_ones():
    tables = {e[3] for e in _catalog() if e[2] == "osiris"}
    assert tables == of.OSIRIS_FILTER_TABLES and len(tables) == 7


def test_osiris_tables_never_enter_the_sketcher_target_choice():
    # Le sketcher classe les couches filtrees apres les autres, mais seulement
    # pour les tables operateur : un filtre OSIRIS ne change aucune cible.
    assert not of.OSIRIS_FILTER_TABLES & OPERATOR_TABLES


# --- expression, lignes de la vue, plan ---------------------------------------------------

def test_filter_expression_matches_the_contract():
    assert of.filter_expression(["WYRE"]) == F_WYRE
    assert of.filter_expression(["WYRE", "ORANGE", "WYRE"]) == F_BOTH


@pytest.mark.parametrize("codes", [[], ["WY'RE"], ["WYRE; DROP"], [None]])
def test_filter_expression_refuses_unsafe_codes(codes):
    with pytest.raises(ValueError):
        of.filter_expression(codes)


def test_parse_footprint_rows_keeps_valid_rows_only():
    rows = [
        ("WYRE", "wyre", True, 200, "2026-12-07"),
        ("ORANGE", "orange", False, None, None),
        ("BAD'", "bad", True, 200, None),
        ("PROXIMUS", "Proximus-schema", True, 200, None),
        ("WYRE2", "wyre", True, 200, None),       # schema deja vu : premiere ligne gardee
        ("NULLFP", "nullfp", None, None, None),   # has_footprint NULL -> sans emprise
        ("SHORT",),
    ]
    statuses = of.parse_footprint_rows(rows)
    assert set(statuses) == {"wyre", "orange", "nullfp"}
    assert statuses["wyre"] == of.FootprintStatus("WYRE", "wyre", True, 200.0, "2026-12-07")
    assert statuses["orange"].has_footprint is False
    assert statuses["nullfp"].has_footprint is False


def test_plan_unavailable_without_the_view():
    assert of.plan_for(["wyre"], None).state == of.PLAN_UNAVAILABLE


def test_plan_without_operator():
    assert of.plan_for([], {"wyre": WYRE_FP}).state == of.PLAN_NO_OPERATOR


def test_plan_single_operator_with_footprint():
    plan = of.plan_for(["wyre"], {"wyre": WYRE_FP}, {"wyre": "Wyre"})
    assert (plan.state, plan.codes, plan.with_footprint, plan.without_footprint) == (
        of.PLAN_READY, ("WYRE",), ("Wyre",), ())
    assert plan.expression == F_WYRE


def test_plan_multi_operator_filters_on_those_with_a_footprint_and_names_the_others():
    # Decision de Simon (07/12) : union des operateurs avec emprise ; ceux
    # sans emprise sont nommes ; aucun n'en a -> grisee.
    labels = {"wyre": "Wyre", "orange": "Orange"}
    plan = of.plan_for(["wyre", "orange"], {"wyre": WYRE_FP, "orange": ORANGE_NO_FP}, labels)
    assert (plan.state, plan.codes, plan.without_footprint) == (of.PLAN_READY, ("WYRE",), ("Orange",))
    wyre_without = of.FootprintStatus("WYRE", "wyre", False)
    none = of.plan_for(["wyre", "orange"], {"wyre": wyre_without, "orange": ORANGE_NO_FP}, labels)
    assert (none.state, none.codes, none.without_footprint) == (of.PLAN_NO_FOOTPRINT, (), ("Wyre", "Orange"))
    assert none.expression is None


def test_plan_operator_missing_from_the_view_counts_as_without_footprint():
    plan = of.plan_for(["wyre", "proximus"], {"wyre": WYRE_FP})
    assert plan.codes == ("WYRE",) and plan.without_footprint == ("proximus",)


def test_plan_union_of_two_operators_with_footprint():
    plan = of.plan_for(["wyre", "orange"], {"wyre": WYRE_FP, "orange": ORANGE_FP})
    assert plan.expression == F_BOTH


@pytest.mark.parametrize("raw,expected", [("1", True), ("true", True), ("0", False), ("", False), (None, False)])
def test_parse_enabled(raw, expected):
    assert of.parse_enabled(raw) is expected


# --- couches ------------------------------------------------------------------------------

def test_osiris_layers_are_recognised_by_their_source_not_their_name():
    assert of.osiris_table_of(osiris("worksites", name="Chantiers OSIRIS")) == "worksites"
    assert of.osiris_table_of(osiris("events")) == "events"
    assert of.osiris_table_of(osiris("v_frozen_zones_communs")) is None   # repli : jamais filtre
    assert of.osiris_table_of(Layer.pg("wyre", "cables")) is None
    assert of.osiris_table_of(Layer.pg("osiris", "permits")) is None      # hors des sept
    wfs = Layer("typename=urbisvector:Buildings", "Batiments", "WFS")
    assert of.osiris_table_of(wfs) is None


def test_osiris_layer_with_a_saved_filter_is_still_recognised():
    layer = osiris()
    layer._source += f" sql={F_WYRE}"
    assert of.osiris_table_of(layer) == "worksites"


def test_apply_sets_the_filter_and_the_mark_then_is_idempotent():
    layer = osiris()
    assert of.apply_to_layer(layer, F_WYRE) == of.APPLIED
    assert layer.subsetString() == F_WYRE
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) == F_WYRE
    assert of.apply_to_layer(layer, F_WYRE) == of.ALREADY


def test_apply_updates_the_bridge_filter_when_operators_change():
    layer = osiris()
    of.apply_to_layer(layer, F_WYRE)
    assert of.apply_to_layer(layer, F_BOTH) == of.APPLIED
    assert layer.subsetString() == F_BOTH == layer.customProperty(of.LAYER_MARK_PROPERTY)


def test_a_user_filter_is_never_overwritten_nor_removed():
    layer = osiris(subset="\"status\" = 'OPEN'")
    assert of.apply_to_layer(layer, F_WYRE) == of.USER_FILTER
    assert layer.subsetString() == "\"status\" = 'OPEN'"
    assert of.apply_to_layer(layer, None) == of.UNTOUCHED
    assert layer.subsetString() == "\"status\" = 'OPEN'"
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_a_bridge_filter_edited_by_hand_becomes_the_users():
    layer = osiris()
    of.apply_to_layer(layer, F_WYRE)
    layer._subset = F_WYRE + " AND \"status\" = 'OPEN'"
    assert of.apply_to_layer(layer, None) == of.UNTOUCHED
    assert layer.subsetString().endswith("'OPEN'")
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) is None
    assert of.apply_to_layer(layer, F_WYRE) == of.USER_FILTER


def test_a_bridge_filter_cleared_by_hand_is_forgotten_then_reapplied():
    layer = osiris()
    of.apply_to_layer(layer, F_WYRE)
    layer._subset = ""
    assert of.apply_to_layer(layer, F_WYRE) == of.APPLIED


def test_layer_without_the_column_is_left_whole():
    layer = osiris(fields=["ogc_fid", "geom"])
    assert of.apply_to_layer(layer, F_WYRE) == of.NO_COLUMN
    assert layer.subsetString() == ""


def test_invalid_layer_counts_as_without_the_column():
    layer = osiris()
    layer.valid = False
    assert of.apply_to_layer(layer, F_WYRE) == of.NO_COLUMN


def test_layer_being_edited_is_skipped_without_error():
    layer = osiris()
    layer.editing = True
    assert of.apply_to_layer(layer, F_WYRE) == of.EDITING
    assert layer.subsetString() == "" and layer.customProperty(of.LAYER_MARK_PROPERTY) is None
    layer.editing = False
    of.apply_to_layer(layer, F_WYRE)
    layer.editing = True
    assert of.apply_to_layer(layer, None) == of.EDITING
    assert layer.subsetString() == F_WYRE


def test_refused_filter_is_reported_and_not_marked():
    layer = osiris()
    layer.refuse = True
    assert of.apply_to_layer(layer, F_WYRE) == of.REFUSED
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_remove_restores_the_whole_layer():
    layer = osiris()
    of.apply_to_layer(layer, F_WYRE)
    assert of.apply_to_layer(layer, None) == of.REMOVED
    assert layer.subsetString() == "" and layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_apply_to_layers_ignores_non_osiris_layers_and_survives_a_broken_one():
    class Broken(Layer):
        def subsetString(self):
            raise RuntimeError("couche detruite")

    cables = Layer.pg("wyre", "cables", fields=["id", "operator_codes"])
    broken = Broken.pg("osiris", "deviations", key="ogc_fid", fields=CODES)
    report = of.apply_to_layers([cables, osiris(), broken], F_WYRE)
    assert report.by_outcome == {of.APPLIED: ["worksites"], of.REFUSED: ["deviations"]}
    assert cables.subsetString() == ""


# --- controleur -------------------------------------------------------------------------

def test_action_hidden_and_layers_untouched_without_the_view():
    layer = osiris(subset=F_WYRE)
    layer.setCustomProperty(of.LAYER_MARK_PROPERTY, F_WYRE)
    project = Project(layers=[layer])
    project.writeEntry("bridge", "osiris_footprint_filter", "0")
    ctrl, action, messages, _ = controller(project, None)
    assert action.visible is False
    assert ctrl.sync() is None
    assert layer.subsetString() == F_WYRE and messages == []


def test_new_project_starts_unchecked_and_enabled():
    ctrl, action, messages, _ = controller(Project(layers=[osiris()]), {"wyre": WYRE_FP})
    assert (action.visible, action.enabled, action.checked) == (True, True, False)
    assert action.text == tr("osiris_filter.action")
    assert ctrl.sync() is not None
    assert messages == []


def test_toggle_on_then_off():
    layers = [osiris(t) for t in sorted(of.OSIRIS_FILTER_TABLES)]
    project = Project(layers=layers)
    ctrl, action, messages, _ = controller(project, {"wyre": WYRE_FP})
    ctrl.on_toggled(True)
    assert project.entries[("bridge", "osiris_footprint_filter")] == "1"
    assert all(ly.subsetString() == F_WYRE for ly in layers)
    assert action.checked is True
    assert messages[-1] == ("success", tr("osiris_filter.enabled", operators="Wyre", count=7))
    ctrl.on_toggled(False)
    assert project.entries[("bridge", "osiris_footprint_filter")] == "0"
    assert all(ly.subsetString() == "" for ly in layers)
    assert messages[-1] == ("success", tr("osiris_filter.disabled", count=7))
    assert action.checked is False


def test_multi_operator_with_orange_without_footprint_then_none_with_footprint():
    # Decision de Simon (07/12) : projet wyre,orange, Orange sans emprise ->
    # filtre sur Wyre, message qui nomme Orange ; puis aucun des deux -> grisee.
    layer = osiris()
    project = Project(operators="wyre,orange", layers=[layer])
    ctrl, action, messages, state = controller(project, {"wyre": WYRE_FP, "orange": ORANGE_NO_FP})
    assert action.enabled is True and action.visible is True
    ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE
    level, text = messages[-1]
    assert level == "success"
    assert text == " ".join((tr("osiris_filter.enabled", operators="Wyre", count=1),
                             tr("osiris_filter.without_footprint", operators="Orange")))

    state["statuses"] = {"wyre": of.FootprintStatus("WYRE", "wyre", False), "orange": ORANGE_NO_FP}
    ctrl.sync()
    assert (action.visible, action.enabled, action.checked) == (True, False, False)
    assert action.text == tr("osiris_filter.action_no_footprint", operators="Wyre, Orange")
    assert action.tooltip == tr("osiris_filter.tooltip_no_footprint", operators="Wyre, Orange")
    assert layer.subsetString() == ""        # tout reste affiche


def test_orange_alone_without_footprint_is_greyed_and_click_does_nothing():
    layer = osiris()
    project = Project(operators="orange", layers=[layer])
    ctrl, action, messages, _ = controller(project, {"wyre": WYRE_FP, "orange": ORANGE_NO_FP})
    assert (action.visible, action.enabled) == (True, False)
    assert action.text == tr("osiris_filter.action_no_footprint", operators="Orange")
    ctrl.on_toggled(True)
    assert ("bridge", "osiris_footprint_filter") not in project.entries
    assert layer.subsetString() == "" and messages == []


def test_project_without_operator_is_greyed():
    ctrl, action, _messages, _ = controller(Project(operators=""), {"wyre": WYRE_FP})
    assert (action.visible, action.enabled) == (True, False)
    assert action.text == tr("osiris_filter.action_no_operator")


def test_operators_change_reapplies_the_union():
    layer = osiris()
    project = Project(layers=[layer])
    ctrl, _action, _messages, _ = controller(project, {"wyre": WYRE_FP, "orange": ORANGE_FP})
    ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE
    project.entries[("bridge", "operator")] = "wyre,orange"
    ctrl.sync()
    assert layer.subsetString() == F_BOTH


def test_user_filter_and_editing_layers_are_reported():
    mine = osiris("events", subset="\"kind\" = 'X'")
    busy = osiris("deviations")
    busy.editing = True
    free = osiris("worksites")
    project = Project(layers=[mine, busy, free])
    ctrl, _action, messages, _ = controller(project, {"wyre": WYRE_FP})
    ctrl.on_toggled(True)
    level, text = messages[-1]
    assert level == "warning"
    assert tr("osiris_filter.user_filter", names="events") in text
    assert tr("osiris_filter.editing", names="deviations") in text
    assert mine.subsetString() == "\"kind\" = 'X'" and busy.subsetString() == "" and free.subsetString() == F_WYRE


def test_fallback_layer_named_in_the_explicit_message_only():
    fallback = osiris("frozen_zones", fields=["ogc_fid", "geom"], name="frozen_zones")
    project = Project(layers=[fallback])
    ctrl, _action, messages, _ = controller(project, {"wyre": WYRE_FP})
    ctrl.on_toggled(True)
    assert messages[-1][1] == " ".join((tr("osiris_filter.enabled_none", operators="Wyre"),
                                        tr("osiris_filter.no_column", names="frozen_zones")))
    count = len(messages)
    ctrl.sync()
    assert len(messages) == count    # passage implicite : journal seulement


def test_layers_added_later_are_filtered_only_when_enabled():
    project = Project(layers=[])
    ctrl, _action, messages, _ = controller(project, {"wyre": WYRE_FP})
    late = osiris("phases_in_progress")
    ctrl.on_layers_added([late])
    assert late.subsetString() == ""
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    ctrl.on_layers_added([late, Layer.pg("wyre", "cables")])
    assert late.subsetString() == F_WYRE
    assert messages == []


def test_layers_added_never_remove_a_bridge_filter():
    layer = osiris(subset=F_WYRE)
    layer.setCustomProperty(of.LAYER_MARK_PROPERTY, F_WYRE)
    ctrl, _action, _messages, _ = controller(Project(), {"wyre": WYRE_FP})
    ctrl.on_layers_added([layer])        # bascule desactivee : rien de retire ici
    assert layer.subsetString() == F_WYRE


def test_project_read_with_filter_off_removes_a_leftover_bridge_filter():
    layer = osiris(subset=F_WYRE)
    layer.setCustomProperty(of.LAYER_MARK_PROPERTY, F_WYRE)
    ctrl, _action, _messages, _ = controller(Project(layers=[layer]), {"wyre": WYRE_FP})
    ctrl.sync()
    assert layer.subsetString() == ""


def test_unchanged_project_is_not_touched_on_reopen():
    calls = []

    class Counting(Layer):
        def setSubsetString(self, subset):
            calls.append(subset)
            return super().setSubsetString(subset)

    layer = Counting.pg("osiris", "worksites", key="ogc_fid", fields=CODES)
    layer._subset = F_WYRE
    layer.setCustomProperty(of.LAYER_MARK_PROPERTY, F_WYRE)
    project = Project(layers=[layer])
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    ctrl, action, messages, _ = controller(project, {"wyre": WYRE_FP})
    ctrl.sync()
    assert calls == [] and messages == [] and action.checked is True


def test_controller_never_raises():
    def boom():
        raise RuntimeError("vue cassee")

    ctrl = OsirisFilterController(lambda: Project(layers=[osiris()]), boom, lambda *_: None, lambda *_: None)
    action = Action()
    ctrl.bind_action(action)
    assert action.visible is False
    assert ctrl.sync() is None
    ctrl.on_layers_added([osiris()])
    ctrl.on_toggled(True)


# --- cablage du plugin -----------------------------------------------------------------

class _Cursor:
    def __init__(self, conn):
        self.conn = conn
        self._result = None

    def execute(self, sql, params=None):
        self.conn.executed.append(sql)
        if self.conn.fail_on and self.conn.fail_on in sql:
            raise RuntimeError("relation inexistante")
        if sql == of.FOOTPRINT_DETECT_QUERY:
            self._result = [(self.conn.view_readable,)]
        else:
            self._result = list(self.conn.rows)

    def fetchone(self):
        return self._result[0] if self._result else None

    def fetchall(self):
        return list(self._result or [])

    def close(self):
        pass


class _Conn:
    closed = 0

    def __init__(self, view_readable=True, rows=(), fail_on=None):
        self.view_readable = view_readable
        self.rows = rows
        self.fail_on = fail_on
        self.executed = []

    def cursor(self):
        return _Cursor(self)


def _plugin(bp18):
    from constructel_bridge_tests.test_bridge18_layers import _FakeIface

    return bp18.ConstructelBridgePlugin(_FakeIface())


def test_plugin_reads_the_footprints_when_the_view_is_readable(bp18):
    plugin = _plugin(bp18)
    plugin._conn = _Conn(rows=[("WYRE", "wyre", True, 200, "2026-12-07"), ("ORANGE", "orange", False, 200, None)])
    plugin._load_osiris_footprints()
    assert set(plugin._osiris_footprints) == {"wyre", "orange"}
    assert plugin._osiris_footprints["wyre"].has_footprint is True


def test_plugin_base_without_the_view_runs_no_failing_query(bp18):
    plugin = _plugin(bp18)
    plugin._conn = conn = _Conn(view_readable=False)
    plugin._load_osiris_footprints()
    assert plugin._osiris_footprints is None
    assert conn.executed == [of.FOOTPRINT_DETECT_QUERY]


def test_plugin_view_read_error_is_never_blocking(bp18):
    plugin = _plugin(bp18)
    plugin._conn = _Conn(fail_on="v_operator_footprint_status")
    plugin._load_osiris_footprints()
    assert plugin._osiris_footprints is None


def test_plugin_forgets_the_footprints_on_reset_and_restores_them_after_a_degraded_reconnect(bp18):
    plugin = _plugin(bp18)
    plugin._osiris_footprints = {"wyre": WYRE_FP}
    assert "_osiris_footprints" in plugin._SESSION_STATE
    plugin._reset_projet_registry()
    assert plugin._osiris_footprints is None


def test_plugin_project_read_offline_never_touches_osiris_layers(bp18):
    from qgis.core import QgsProject

    plugin = _plugin(bp18)
    plugin._connected = False
    layer = osiris(subset=F_WYRE)
    layer.setCustomProperty(of.LAYER_MARK_PROPERTY, F_WYRE)
    QgsProject.instance().addMapLayer(layer)
    try:
        plugin._on_project_read(None)
    finally:
        QgsProject.instance()._layers.pop(layer.id(), None)
    assert layer.subsetString() == F_WYRE


def test_plugin_osiris_layer_added_while_enabled_gets_the_filter(bp18):
    from qgis.core import QgsProject

    plugin = _plugin(bp18)
    plugin._osiris_footprints = {"wyre": WYRE_FP}
    project = QgsProject.instance()
    project.writeEntry("bridge", "operator", "wyre")
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    layer = osiris("events")
    try:
        plugin._on_layers_added_osiris([layer])
    finally:
        project._project_entries().clear()
    assert layer.subsetString() == F_WYRE


def test_language_change_relabels_the_toggle(bp18, monkeypatch):
    from qgis.core import QgsProject

    plugin = _plugin(bp18)
    action = Action()
    plugin._osiris_footprints = {"wyre": WYRE_FP}
    project = QgsProject.instance()
    project.writeEntry("bridge", "operator", "wyre")
    try:
        plugin._osiris_filter.bind_action(action)
        action.text = ""
        monkeypatch.setattr(plugin, "_update_mode_indicator", lambda: None)
        monkeypatch.setattr(plugin, "_show_banner", lambda: None)
        monkeypatch.setattr(plugin, "_show_blocking_error", lambda: None)
        plugin._refresh_action_labels()
    finally:
        project._project_entries().clear()
    assert action.text == tr("osiris_filter.action")
