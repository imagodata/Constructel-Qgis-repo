"""Bridge 2.5 : filtre OSIRIS sur l'emprise du projet (spec
docs/superpowers/specs/2026-12-07-bridge-filtre-osiris-emprise-design.md).

Logique pure (bridge_osiris_filter), controleur (bridge_osiris_filter_controller)
et cablage du plugin (lecture du catalogue et de la vue a la connexion,
reparation, menus). Doublures seulement ; la fumee Qt reel (smoke_real_qt.py,
smoke_osiris_filter) couvre la QAction et le geste de reparation.

Regles de la revue du 07/12 : A (jamais coince, reparation), B (pas de retrait
implicite pour une raison d'emprise), C (messages), D (filtre vide a la main),
E (couche en edition), F (robustesse), G (menus, tests).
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
ALL_TABLES = frozenset(of.OSIRIS_FILTER_TABLES)
WYRE_FP = of.FootprintStatus("WYRE", "wyre", True, 200.0, "2026-12-07 06:00:00+01")
WYRE_NO_FP = of.FootprintStatus("WYRE", "wyre", False)
ORANGE_NO_FP = of.FootprintStatus("ORANGE", "orange", False, 200.0, None)
ORANGE_FP = of.FootprintStatus("ORANGE", "orange", True, 200.0, "2026-12-07 06:00:00+01")
F_WYRE = '"operator_codes" && ARRAY[\'WYRE\']::text[]'
F_BOTH = '"operator_codes" && ARRAY[\'WYRE\',\'ORANGE\']::text[]'
USER = "\"status\" = 'OPEN'"
# Vues de repli des logins communs (CATALOG_FALLBACKS) : table -> vue sans
# operator_codes. frozen_zones depuis la 2.1.1, les trois autres depuis la
# 2.5.0 (decision Simon du 08/12, Farois PR #1655).
COMMUNS_VIEWS = {"frozen_zones": "v_frozen_zones_communs",
                 "hypercoordination_zones": "v_hypercoordination_zones_communs",
                 "deviations": "v_deviations_communs", "events": "v_events_communs"}


class Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def disconnect(self, slot):
        self.slots.remove(slot)

    def emit(self):
        for slot in list(self.slots):
            slot()


class Layer(FakeLayer):
    """Couche OSIRIS fidele a QGIS sur le filtre : en edition ou invalide,
    setSubsetString rend False et ne change rien ; editingStopped."""

    editing = False
    refuse = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.editingStopped = Signal()
        self.subset_calls = []

    def isEditable(self):
        return self.editing

    def setSubsetString(self, subset):
        self.subset_calls.append(subset)
        if self.editing or self.refuse:
            return False
        return super().setSubsetString(subset)

    def stop_editing(self):
        self.editing = False
        self.editingStopped.emit()


def osiris(table="worksites", fields=CODES, name=None, subset="", mark=None):
    layer = Layer.pg("osiris", table, name, key="ogc_fid", fields=fields)
    layer._subset = subset
    if mark is not None:
        layer.setCustomProperty(of.LAYER_MARK_PROPERTY, mark)
    return layer


def bridge_filtered(table="worksites", expression=F_WYRE, **kw):
    return osiris(table, subset=expression, mark=expression, **kw)


def invalid_bridge_filtered(table="worksites", expression=F_WYRE):
    """Couche invalide (colonne absente) : QGIS garde le filtre dans le sql=
    de sa source et ne fournit pas de champs fiables."""
    layer = osiris(table, fields=(), mark=expression)
    layer._source += f" sql={expression}"
    layer._subset = ""
    layer.valid = False
    return layer


class Project:
    def __init__(self, operators="wyre", labels='{"orange": "Orange", "wyre": "Wyre"}', layers=()):
        self.entries = {("bridge", "operator_labels"): labels}
        if operators is not None:
            self.entries[("bridge", "operator")] = operators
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

    def enabled_flag(self):
        return self.entries.get(("bridge", "osiris_footprint_filter"))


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


class Menu:
    tips = None

    def setToolTipsVisible(self, v):
        self.tips = v


def remove_source_sql(layer):
    layer.setDataSource(of.source_without_sql(layer.source()), layer.name(), layer.providerType())
    return True


class Ctl:
    """Controleur sur un projet de doublure ; base connectee par defaut, avec
    la colonne sur les sept tables."""

    def __init__(self, project, statuses=None, *, columns=ALL_TABLES, connected=True, same_base=None,
                 reload_base=None, defer=None):
        self.project = project
        self.state = {"statuses": statuses, "columns": columns, "connected": connected}
        self.messages, self.logs = [], []
        self.ctrl = OsirisFilterController(
            lambda: project, self._base, lambda level, text: self.messages.append((level, text)),
            self.logs.append, reload_base=reload_base, same_base=same_base, remove_source_sql=remove_source_sql,
            defer=defer)
        self.action = Action()
        self.ctrl.bind_action(self.action)

    def _base(self):
        if not self.state["connected"]:
            return None
        return of.BaseInfo(self.state["statuses"], self.state["columns"])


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


# --- requetes (F8, F12) -------------------------------------------------------------------

def test_detection_reads_the_catalog_only_never_to_regclass():
    for query in (of.FOOTPRINT_DETECT_QUERY, of.COLUMN_TABLES_QUERY):
        assert "to_regclass" not in query and "pg_catalog.pg_class" in query and "pg_catalog.pg_namespace" in query
    assert "has_schema_privilege(n.oid, 'USAGE')" in of.FOOTPRINT_DETECT_QUERY
    assert "has_table_privilege(c.oid, 'SELECT')" in of.FOOTPRINT_DETECT_QUERY
    assert "pg_catalog.pg_attribute" in of.COLUMN_TABLES_QUERY and "attisdropped" in of.COLUMN_TABLES_QUERY
    assert of.column_tables_params() == (sorted(of.OSIRIS_FILTER_TABLES),)


def test_footprint_query_is_ordered():
    assert of.FOOTPRINT_QUERY.endswith("ORDER BY operator_code, schema_name")


def test_parse_column_tables_keeps_the_seven_tables_only():
    rows = [("worksites",), ("events",), ()] + [(view,) for view in COMMUNS_VIEWS.values()]
    assert of.parse_column_tables(rows) == {"worksites", "events"}


# --- expression, lignes de la vue, plan ---------------------------------------------------

def test_filter_expression_matches_the_contract():
    assert of.filter_expression(["WYRE"]) == F_WYRE
    assert of.filter_expression(["WYRE", "ORANGE", "WYRE"]) == F_BOTH


@pytest.mark.parametrize("codes", [[], ["WY'RE"], ["WYRE; DROP"], [None]])
def test_filter_expression_refuses_unsafe_codes(codes):
    with pytest.raises(ValueError):
        of.filter_expression(codes)


def test_parse_footprint_rows_keeps_valid_rows_only_and_logs_the_others():
    rows = [
        ("WYRE", "wyre", True, 200, "2026-12-07"),
        ("ORANGE", "orange", False, None, None),
        ("BAD'", "bad", True, 200, None),
        ("BE-ONE", "beone", True, 200, None),
        ("PROXIMUS", "Proximus-schema", True, 200, None),
        ("WYRE2", "wyre", True, 200, None),       # schema deja vu : premiere ligne gardee
        ("NULLFP", "nullfp", None, None, None),   # has_footprint NULL -> sans emprise
        ("SHORT",),
    ]
    logs = []
    statuses = of.parse_footprint_rows(rows, log=logs.append)
    assert set(statuses) == {"wyre", "orange", "nullfp"}
    assert statuses["wyre"] == of.FootprintStatus("WYRE", "wyre", True, 200.0, "2026-12-07")
    assert statuses["orange"].has_footprint is False
    assert statuses["nullfp"].has_footprint is False
    assert len(logs) == 3 and any("BE-ONE" in line for line in logs)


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
    none = of.plan_for(["wyre", "orange"], {"wyre": WYRE_NO_FP, "orange": ORANGE_NO_FP}, labels)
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


def test_codes_of_reads_the_bridge_expression():
    assert of.codes_of(F_BOTH) == {"WYRE", "ORANGE"}
    assert of.codes_of(USER) is None


# --- sources et couches ---------------------------------------------------------------------

def test_osiris_layers_are_recognised_by_their_source_not_their_name():
    assert of.osiris_table_of(osiris("worksites", name="Chantiers OSIRIS")) == "worksites"
    assert of.osiris_table_of(osiris("events")) == "events"
    for view in COMMUNS_VIEWS.values():
        assert of.osiris_table_of(osiris(view)) is None                   # repli : jamais filtre
    assert of.osiris_table_of(Layer.pg("wyre", "cables")) is None
    assert of.osiris_table_of(Layer.pg("osiris", "permits")) is None      # hors des sept
    wfs = Layer("typename=urbisvector:Buildings", "Batiments", "WFS")
    assert of.osiris_table_of(wfs) is None


def test_osiris_layer_with_a_saved_filter_is_still_recognised():
    layer = osiris()
    layer._source += f" sql={F_WYRE}"
    assert of.osiris_table_of(layer) == "worksites"


def test_source_sql_and_source_without_sql():
    base = "dbname='farois_ftth' key='ogc_fid' table=\"osiris\".\"worksites\" (geom)"
    assert of.source_sql(f"{base} sql={F_WYRE}") == F_WYRE
    assert of.source_without_sql(f"{base} sql={F_WYRE}") == base
    assert of.source_sql(base) == "" and of.source_without_sql(base) == base


def test_invalid_layer_filter_is_read_from_its_source():
    layer = invalid_bridge_filtered()
    assert of.current_filter(layer) == F_WYRE and of.has_bridge_filter(layer)


def test_mark_comparison_ignores_whitespace_differences():
    # Aller-retour du texte par l'enregistrement du projet (a recetter en vrai QGIS).
    layer = osiris(subset='"operator_codes"  &&  ARRAY[\'WYRE\']::text[] ', mark=F_WYRE)
    assert of.has_bridge_filter(layer)
    assert of.apply_to_layer(layer, F_WYRE) == of.ALREADY


# --- pose, retrait, filtre de la personne ------------------------------------------------------

def test_apply_sets_the_filter_and_the_mark_then_is_idempotent():
    layer = osiris()
    assert of.apply_to_layer(layer, F_WYRE) == of.APPLIED
    assert layer.subsetString() == F_WYRE
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) == F_WYRE
    assert of.apply_to_layer(layer, F_WYRE) == of.ALREADY


def test_explicit_apply_updates_the_bridge_filter_when_operators_change():
    layer = osiris()
    of.apply_to_layer(layer, F_WYRE)
    assert of.apply_to_layer(layer, F_BOTH) == of.APPLIED
    assert layer.subsetString() == F_BOTH == layer.customProperty(of.LAYER_MARK_PROPERTY)


def test_a_user_filter_is_never_overwritten_nor_removed():
    layer = osiris(subset=USER)
    assert of.apply_to_layer(layer, F_WYRE) == of.USER_FILTER
    assert of.apply_to_layer(layer, None) == of.UNTOUCHED
    assert layer.subsetString() == USER and layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_a_bridge_filter_edited_by_hand_becomes_the_users():
    layer = bridge_filtered()
    layer._subset = F_WYRE + " AND " + USER
    assert of.apply_to_layer(layer, None) == of.UNTOUCHED
    assert layer.subsetString().endswith("'OPEN'")
    assert layer.customProperty(of.LAYER_MARK_PROPERTY) is None
    assert of.apply_to_layer(layer, F_WYRE) == of.USER_FILTER


def test_layer_without_the_column_is_left_whole():
    layer = osiris(fields=["ogc_fid", "geom"])
    assert of.apply_to_layer(layer, F_WYRE) == of.NO_COLUMN
    assert layer.subsetString() == ""


def test_invalid_layer_never_gets_a_filter():
    layer = osiris()
    layer.valid = False
    assert of.apply_to_layer(layer, F_WYRE) == of.INVALID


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


def test_explicit_remove_restores_the_whole_layer():
    layer = bridge_filtered()
    assert of.apply_to_layer(layer, None) == of.REMOVED
    assert layer.subsetString() == "" and layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_fake_layer_refuses_a_subset_when_invalid_like_qgis():
    layer = FakeLayer.pg("osiris", "worksites")
    layer.valid = False
    assert layer.setSubsetString(F_WYRE) is False and layer.subsetString() == ""


# --- A : reparation -------------------------------------------------------------------------

def test_repair_removes_a_bridge_filter_on_a_table_without_the_column_even_implicitly():
    for explicit, wanted in ((False, F_WYRE), (False, None), (True, F_WYRE)):
        layer = bridge_filtered(fields=["ogc_fid"])
        outcome = of.apply_to_layer(layer, wanted, explicit=explicit, column=False, repair=True)
        assert outcome == of.REPAIRED and layer.subsetString() == ""
        assert layer.customProperty(of.LAYER_MARK_PROPERTY) is None


def test_no_repair_without_a_connected_base():
    # Probe 1 du relecteur : sans catalogue lu, on ne distingue pas une base
    # injoignable d'une base sans colonne -> rien n'est retire.
    layer = bridge_filtered(fields=["ogc_fid"])
    assert of.apply_to_layer(layer, F_WYRE, explicit=False) == of.NO_COLUMN
    assert layer.subsetString() == F_WYRE


def test_repair_of_an_invalid_layer_rebuilds_its_source_without_sql():
    layer = invalid_bridge_filtered()
    layer.revalidate = lambda source: "sql=" not in source
    outcome = of.apply_to_layer(layer, None, explicit=False, column=False, repair=True,
                                remove_source_sql=remove_source_sql)
    assert outcome == of.REPAIRED
    assert "sql=" not in layer.source() and layer.isValid()
    assert layer.subset_calls == []     # jamais setSubsetString sur une couche invalide


def test_explicit_remove_on_an_invalid_layer_without_remover_is_refused():
    # Probe 2 du relecteur, sans le chemin de reconstruction : refus signale.
    layer = invalid_bridge_filtered()
    assert of.apply_to_layer(layer, None) == of.REFUSED
    assert of.apply_to_layer(layer, None, remove_source_sql=remove_source_sql) == of.REMOVED


# --- B : jamais de retrait implicite pour une raison d'emprise ----------------------------------

def test_implicit_pass_never_removes_for_a_footprint_reason():
    layer = bridge_filtered()
    assert of.apply_to_layer(layer, None, explicit=False, column=True, repair=True) == of.UNTOUCHED
    assert layer.subsetString() == F_WYRE


def test_implicit_pass_widens_but_never_narrows():
    layer = bridge_filtered()
    assert of.apply_to_layer(layer, F_BOTH, explicit=False) == of.APPLIED
    assert layer.subsetString() == F_BOTH
    assert of.apply_to_layer(layer, F_WYRE, explicit=False) == of.KEPT
    assert layer.subsetString() == F_BOTH


# --- D : filtre vide a la main -------------------------------------------------------------

def test_a_bridge_filter_cleared_by_hand_stays_cleared_until_an_explicit_activation():
    layer = bridge_filtered()
    layer._subset = ""
    assert of.apply_to_layer(layer, F_WYRE, explicit=False) == of.EXCLUDED
    assert layer.subsetString() == "" and of.is_excluded(layer)
    assert of.apply_to_layer(layer, F_WYRE, explicit=False) == of.EXCLUDED
    assert of.apply_to_layer(layer, F_WYRE, explicit=True) == of.APPLIED
    assert layer.subsetString() == F_WYRE and not of.is_excluded(layer)


def test_apply_to_layers_ignores_non_osiris_layers_and_survives_a_broken_one():
    class Broken(Layer):
        def subsetString(self):
            raise RuntimeError("couche detruite")

    cables = Layer.pg("wyre", "cables", fields=["id", "operator_codes"])
    broken = Broken.pg("osiris", "deviations", key="ogc_fid", fields=CODES)
    report = of.apply_to_layers([cables, osiris(), broken], lambda _ly: of.LayerContext(F_WYRE, True))
    assert report.by_outcome == {of.APPLIED: ["worksites"], of.REFUSED: ["deviations"]}
    assert cables.subsetString() == ""


# --- controleur : etat de la bascule ------------------------------------------------------

def test_action_hidden_and_layers_untouched_without_the_view_or_a_bridge_filter():
    layer = osiris(subset=USER)
    c = Ctl(Project(layers=[layer]), None)
    assert c.action.visible is False
    c.ctrl.sync()
    assert layer.subsetString() == USER and c.messages == []


def test_new_project_starts_unchecked_and_enabled():
    c = Ctl(Project(layers=[osiris()]), {"wyre": WYRE_FP})
    assert (c.action.visible, c.action.enabled, c.action.checked) == (True, True, False)
    assert c.action.text == tr("osiris_filter.action")
    assert c.ctrl.sync() is not None and c.messages == []


@pytest.mark.parametrize("connected,statuses", [(True, None), (False, None), (True, {"wyre": WYRE_NO_FP})])
def test_a_bridge_filter_keeps_the_toggle_visible_checked_and_uncheckable(connected, statuses):
    # A.3 : vue absente, hors connexion, ou plus d'emprise : jamais coince.
    layer = bridge_filtered()
    project = Project(layers=[layer])
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    c = Ctl(project, statuses, connected=connected)
    assert (c.action.visible, c.action.enabled, c.action.checked) == (True, True, True)
    if statuses is None:
        assert c.action.text == tr("osiris_filter.action_unavailable")
    assert c.action.tooltip == tr("osiris_filter.tooltip_uncheck")
    c.ctrl.on_toggled(False)
    assert layer.subsetString() == "" and project.enabled_flag() == "0"
    assert c.messages[-1] == ("success", tr("osiris_filter.disabled", count=1))
    assert c.action.checked is False and c.action.enabled is False


def test_greyed_only_when_no_bridge_filter_is_present():
    layer = osiris()
    c = Ctl(Project(operators="wyre,orange", layers=[layer]), {"wyre": WYRE_NO_FP, "orange": ORANGE_NO_FP})
    assert (c.action.visible, c.action.enabled, c.action.checked) == (True, False, False)
    assert c.action.text == tr("osiris_filter.action_no_footprint", operators="Wyre, Orange")
    assert c.action.tooltip == tr("osiris_filter.tooltip_no_footprint", operators="Wyre, Orange")


def test_project_without_operator_is_greyed():
    c = Ctl(Project(operators=""), {"wyre": WYRE_FP})
    assert (c.action.visible, c.action.enabled) == (True, False)
    assert c.action.text == tr("osiris_filter.action_no_operator")


def test_menu_tooltips_follow_the_toggle_visibility():
    c = Ctl(Project(layers=[osiris()]), None)
    menu = Menu()
    c.ctrl.bind_menu(menu)
    assert menu.tips is False
    c.state["statuses"] = {"wyre": WYRE_FP}
    c.ctrl.refresh_action()
    assert menu.tips is True


# --- controleur : clics -------------------------------------------------------------------

def test_toggle_on_then_off():
    layers = [osiris(t) for t in sorted(of.OSIRIS_FILTER_TABLES)]
    project = Project(layers=layers)
    c = Ctl(project, {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    assert project.enabled_flag() == "1"
    assert all(ly.subsetString() == F_WYRE for ly in layers)
    assert c.action.checked is True
    assert c.messages[-1] == ("success", tr("osiris_filter.enabled", operators="Wyre", count=7))
    c.ctrl.on_toggled(False)
    assert project.enabled_flag() == "0"
    assert all(ly.subsetString() == "" for ly in layers)
    assert c.messages[-1] == ("success", tr("osiris_filter.disabled", count=7))
    assert c.action.checked is False


def test_multi_operator_with_orange_without_footprint_then_none_with_footprint():
    # Decision de Simon (07/12) : projet wyre,orange, Orange sans emprise ->
    # filtre sur Wyre, message qui nomme Orange ; puis aucun des deux -> grisee
    # (une fois le filtre retire par un clic : regle A.3).
    layer = osiris()
    project = Project(operators="wyre,orange", layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP, "orange": ORANGE_NO_FP})
    assert c.action.enabled is True and c.action.visible is True
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE
    assert c.messages[-1] == ("success", " ".join((tr("osiris_filter.enabled", operators="Wyre", count=1),
                                                   tr("osiris_filter.without_footprint", operators="Orange"))))
    c.state["statuses"] = {"wyre": WYRE_NO_FP, "orange": ORANGE_NO_FP}
    c.ctrl.sync()
    assert layer.subsetString() == F_WYRE           # regle B : pas de retrait implicite
    assert (c.action.enabled, c.action.checked) == (True, True)
    assert c.action.text == tr("osiris_filter.action_no_footprint", operators="Wyre, Orange")
    c.ctrl.on_toggled(False)
    assert layer.subsetString() == ""
    assert (c.action.visible, c.action.enabled, c.action.checked) == (True, False, False)


def test_orange_alone_without_footprint_click_does_nothing_but_explain():
    layer = osiris()
    project = Project(operators="orange", layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP, "orange": ORANGE_NO_FP})
    assert (c.action.visible, c.action.enabled) == (True, False)
    c.ctrl.on_toggled(True)
    assert project.enabled_flag() is None and layer.subsetString() == ""
    assert c.messages == [("info", tr("osiris_filter.tooltip_no_footprint", operators="Orange"))]


def test_explicit_activation_rereads_the_view_first():
    layer = osiris()
    holder = {}

    def reload_base():
        holder["c"].state["statuses"] = {"wyre": WYRE_FP}   # emprise apparue depuis la connexion

    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_NO_FP}, reload_base=reload_base)
    holder["c"] = c
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE


def test_user_filter_and_editing_layers_are_reported_on_click():
    mine = osiris("events", subset="\"kind\" = 'X'")
    busy = osiris("deviations")
    busy.editing = True
    free = osiris("worksites")
    c = Ctl(Project(layers=[mine, busy, free]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    level, text = c.messages[-1]
    assert level == "warning"
    assert tr("osiris_filter.user_filter", names="events") in text
    assert tr("osiris_filter.editing", names="deviations") in text
    assert mine.subsetString() == "\"kind\" = 'X'" and busy.subsetString() == "" and free.subsetString() == F_WYRE


def test_layer_without_column_named_in_the_explicit_message_only():
    no_column = osiris("frozen_zones", fields=["ogc_fid", "geom"])
    c = Ctl(Project(layers=[no_column]), {"wyre": WYRE_FP}, columns=ALL_TABLES - {"frozen_zones"})
    c.ctrl.on_toggled(True)
    assert c.messages[-1][1] == " ".join((tr("osiris_filter.enabled_none", operators="Wyre"),
                                          tr("osiris_filter.no_column", names="frozen_zones")))
    count = len(c.messages)
    c.ctrl.sync()
    assert len(c.messages) == count    # passage implicite : journal seulement


def test_communs_fallback_views_match_the_catalog_fallbacks():
    from constructel_bridge.bridge_operators import CATALOG_FALLBACKS

    assert {table: view for (_s, table), (_v, view) in CATALOG_FALLBACKS.values()} == COMMUNS_VIEWS
    assert set(COMMUNS_VIEWS) <= set(of.OSIRIS_FILTER_TABLES)


@pytest.mark.parametrize("table,view", sorted(COMMUNS_VIEWS.items()))
def test_fallback_views_are_never_touched_nor_named(table, view):
    # Comme le chargement (bridge_project_init) : nom de la TABLE, source = la vue.
    fallback = osiris(view, name=table, fields=["ogc_fid", "geom"])
    c = Ctl(Project(layers=[fallback, osiris()]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    assert fallback.subsetString() == "" and fallback.customProperty(of.LAYER_MARK_PROPERTY) is None
    assert view not in c.messages[-1][1] and table not in c.messages[-1][1]
    c.ctrl.sync()
    c.ctrl.on_layers_added([fallback])
    c.ctrl.on_toggled(False)
    assert fallback.subset_calls == [] and fallback.customProperty(of.LAYER_EXCLUDED_PROPERTY) is None


def test_communs_login_project_with_the_fallback_views_has_no_usable_toggle():
    # Login communs (projet seul, sans operateur) : quatre vues + trois tables.
    views = [osiris(view, name=table, fields=["ogc_fid", "geom"]) for table, view in COMMUNS_VIEWS.items()]
    tables = [osiris(t) for t in ("worksites", "chantiers_autorises", "phases_in_progress")]
    project = Project(operators=None, layers=views + tables)
    project.writeEntry("bridge", "version", "2.5.0")
    c = Ctl(project, {"wyre": WYRE_FP})
    assert (c.action.enabled, c.action.checked) == (False, False)
    assert c.action.text == tr("osiris_filter.action_no_operator")
    c.ctrl.sync()
    c.ctrl.on_toggled(True)
    assert all(ly.subset_calls == [] for ly in views + tables)


# --- A : reparation par le controleur ----------------------------------------------------------

def test_implicit_repair_on_a_base_without_the_column_with_one_message():
    layers = [bridge_filtered("worksites", fields=["ogc_fid"]), bridge_filtered("events", fields=["ogc_fid"])]
    project = Project(layers=layers)
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    c = Ctl(project, {"wyre": WYRE_FP}, columns=frozenset())
    c.ctrl.sync()
    assert all(ly.subsetString() == "" for ly in layers)
    assert c.messages == [("warning", tr("osiris_filter.repaired", names="worksites, events"))]
    assert project.enabled_flag() == "1"        # A.4 : la propriete n'est pas modifiee
    c.ctrl.sync()
    assert len(c.messages) == 1                  # une fois


def test_implicit_repair_when_the_view_is_missing_too():
    layer = bridge_filtered(fields=["ogc_fid"])
    c = Ctl(Project(layers=[layer]), None, columns=frozenset())
    c.ctrl.sync()
    assert layer.subsetString() == "" and c.messages[0][0] == "warning"
    assert c.action.visible is False             # plus de filtre du Bridge, plus de vue


def test_repair_of_an_invalid_layer_through_the_controller():
    layer = invalid_bridge_filtered()
    layer.revalidate = lambda source: "sql=" not in source
    c = Ctl(Project(layers=[layer]), None, columns=frozenset())
    assert c.action.checked is True              # filtre du Bridge lu dans la source
    c.ctrl.sync()
    assert "sql=" not in layer.source() and layer.isValid()


def test_no_repair_offline_nor_on_another_base():
    layer = bridge_filtered(fields=["ogc_fid"])
    offline = Ctl(Project(layers=[layer]), None, columns=frozenset(), connected=False)
    offline.ctrl.sync()
    assert layer.subsetString() == F_WYRE
    other = Ctl(Project(layers=[layer]), None, columns=frozenset(), same_base=lambda _ly: False)
    other.ctrl.sync()
    assert layer.subsetString() == F_WYRE


def test_on_layers_added_repairs_too():
    layer = bridge_filtered(fields=["ogc_fid"])
    project = Project(layers=[])
    c = Ctl(project, {"wyre": WYRE_FP}, columns=frozenset())
    project.layers.append(layer)
    c.ctrl.on_layers_added([layer])
    assert layer.subsetString() == ""


# --- B : passages implicites (probe2 B et C) ---------------------------------------------------

@pytest.mark.parametrize("statuses", [{"wyre": WYRE_NO_FP}, {}])
def test_transient_loss_of_footprint_never_removes_a_filter_implicitly(statuses):
    layer = osiris()
    project = Project(layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    c.state["statuses"] = statuses
    c.ctrl.sync()
    assert layer.subsetString() == F_WYRE and project.enabled_flag() == "1"
    assert (c.action.visible, c.action.enabled, c.action.checked) == (True, True, True)


def test_new_footprint_widens_the_filter_implicitly():
    layer = osiris()
    project = Project(operators="wyre,orange", layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP, "orange": ORANGE_NO_FP})
    c.ctrl.on_toggled(True)
    c.state["statuses"] = {"wyre": WYRE_FP, "orange": ORANGE_FP}
    c.ctrl.sync()
    assert layer.subsetString() == F_BOTH


def test_operators_change_reapplies_the_union():
    layer = osiris()
    project = Project(layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP, "orange": ORANGE_FP})
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE
    project.entries[("bridge", "operator")] = "wyre,orange"
    c.ctrl.sync()
    assert layer.subsetString() == F_BOTH


def test_project_read_with_filter_off_keeps_a_leftover_bridge_filter_and_lets_it_be_unchecked():
    layer = bridge_filtered()
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.sync()
    assert layer.subsetString() == F_WYRE and c.action.checked is True
    c.ctrl.on_toggled(False)
    assert layer.subsetString() == ""


# --- C : messages ------------------------------------------------------------------------

def test_implicit_passes_only_log_user_filters_editing_and_refusals():
    # probe2 cas A : trois synchronisations, aucun message.
    mine = osiris("events", subset=USER)
    busy = osiris("deviations")
    refused = osiris("phases_in_progress")
    c = Ctl(Project(layers=[mine, busy, refused, osiris()]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    busy.editing = True
    refused.refuse = True
    busy._subset, refused._subset = "", ""
    busy.removeCustomProperty(of.LAYER_EXCLUDED_PROPERTY)
    refused.removeCustomProperty(of.LAYER_EXCLUDED_PROPERTY)
    count = len(c.messages)
    for _ in range(3):
        c.ctrl.sync()
    assert len(c.messages) == count
    assert any(tr("osiris_filter.user_filter", names="events") in line for line in c.logs)


# --- D : filtre vide a la main --------------------------------------------------------------

def test_filter_cleared_by_hand_is_not_reapplied_implicitly_but_is_on_click():
    layer = osiris()
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    layer._subset = ""                    # la personne vide le filtre
    c.ctrl.sync()
    c.ctrl.on_layers_added([layer])
    assert layer.subsetString() == ""
    c.ctrl.on_toggled(False)
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == F_WYRE and not of.is_excluded(layer)


# --- E : couche en edition ------------------------------------------------------------------

def test_unchecking_during_editing_removes_the_filter_when_editing_stops():
    layer = osiris()
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    layer.editing = True
    c.ctrl.on_toggled(False)
    assert layer.subsetString() == F_WYRE
    assert c.messages[-1][0] == "warning" and tr("osiris_filter.editing", names="worksites") in c.messages[-1][1]
    assert len(layer.editingStopped.slots) == 1
    layer.stop_editing()
    assert layer.subsetString() == "" and layer.editingStopped.slots == []
    assert c.action.checked is False


def test_checking_during_editing_applies_the_filter_when_editing_stops():
    layer = osiris()
    layer.editing = True
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == ""
    c.ctrl.sync()                                 # implicite : pas de second branchement
    assert len(layer.editingStopped.slots) == 1
    layer.stop_editing()
    assert layer.subsetString() == F_WYRE


def test_edit_end_follows_the_current_state_of_the_toggle():
    layer = osiris()
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    layer.editing = True
    c.ctrl.on_toggled(False)                      # en attente : retrait
    layer.editing = False
    c.ctrl.on_toggled(True)                       # reactive avant la fin d'edition
    layer.editingStopped.emit()
    assert layer.subsetString() == F_WYRE


def test_unload_disconnects_pending_edit_watchers():
    layer = osiris()
    layer.editing = True
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    assert len(layer.editingStopped.slots) == 1
    c.ctrl.unload()
    assert layer.editingStopped.slots == []


def test_a_reloaded_layer_with_the_same_id_is_watched_again():
    # N1 (probe3 cas e) : projet rouvert, couche recreee avec le meme id.
    old = osiris(name="worksites")
    old.editing = True
    project = Project(layers=[old])
    c = Ctl(project, {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    assert len(old.editingStopped.slots) == 1
    new = osiris(name="worksites")
    new._id = old.id()
    new.editing = True
    project.layers = [new]
    c.ctrl.on_toggled(False)
    c.ctrl.on_toggled(True)
    assert len(new.editingStopped.slots) == 1 and old.editingStopped.slots == []
    new.stop_editing()
    assert new.subsetString() == F_WYRE and new.editingStopped.slots == []


def test_a_stale_watcher_never_acts_on_another_object():
    old = osiris()
    old.editing = True
    c = Ctl(Project(layers=[old]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    stale_slot = old.editingStopped.slots[0]
    new = osiris()
    new._id = old.id()
    new.editing = True
    c.project.layers = [new]
    c.ctrl.on_toggled(True)                         # remplace l'attente
    stale_slot()                                    # ancien objet : ignore
    assert len(new.editingStopped.slots) == 1 and old.id() in c.ctrl._watched


def test_forget_watched_disconnects_everything():
    layer = osiris()
    layer.editing = True
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP})
    c.ctrl.on_toggled(True)
    c.ctrl.forget_watched()
    assert layer.editingStopped.slots == [] and c.ctrl._watched == {}
    layer.stop_editing()                            # plus rien ne se declenche
    assert layer.subsetString() == ""


# --- N2 : un seul avertissement de reparation par lecture de projet ----------------------------

def test_repair_warnings_of_a_project_read_are_grouped_in_one_message():
    pending = []
    tables = ["frozen_zones", "worksites", "events"]
    layers = [bridge_filtered(t, fields=["ogc_fid"]) for t in tables]
    project = Project(layers=[])
    c = Ctl(project, {"wyre": WYRE_FP}, columns=frozenset(), defer=pending.append)
    for layer in layers:                            # layersAdded couche par couche
        project.layers.append(layer)
        c.ctrl.on_layers_added([layer])
    assert c.messages == [] and len(pending) == 1   # un seul rappel differe
    c.ctrl.sync()                                   # readProject : sync regroupe
    assert c.messages == [("warning", tr("osiris_filter.repaired", names=", ".join(tables)))]
    pending[0]()                                    # le rappel ne redit rien
    assert len(c.messages) == 1


def test_repair_warnings_of_layers_added_alone_are_grouped_by_the_deferred_call():
    pending = []
    layers = [bridge_filtered(t, fields=["ogc_fid"]) for t in ("worksites", "events")]
    project = Project(layers=[])
    c = Ctl(project, {"wyre": WYRE_FP}, columns=frozenset(), defer=pending.append)
    for layer in layers:
        project.layers.append(layer)
        c.ctrl.on_layers_added([layer])
    pending.pop()()
    assert c.messages == [("warning", tr("osiris_filter.repaired", names="worksites, events"))]


def test_a_failing_defer_still_warns_once():
    def broken(_fn):
        raise RuntimeError("pas de boucle Qt")

    layer = bridge_filtered(fields=["ogc_fid"])
    c = Ctl(Project(layers=[layer]), {"wyre": WYRE_FP}, columns=frozenset(), defer=broken)
    c.ctrl.on_layers_added([layer])
    assert [m[0] for m in c.messages] == ["warning"]


# --- N3 : filtre garde journalise -------------------------------------------------------------

def test_kept_filter_is_logged_with_old_and_new_codes_never_pushed():
    layer = osiris()
    project = Project(operators="wyre,orange", layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP, "orange": ORANGE_FP})
    c.ctrl.on_toggled(True)
    assert layer.subsetString() == F_BOTH
    c.state["statuses"] = {"wyre": WYRE_FP, "orange": ORANGE_NO_FP}
    count = len(c.messages)
    c.logs.clear()
    report = c.ctrl.sync()
    assert report.names(of.KEPT) == ["worksites"]
    assert report.kept == [("worksites", ("ORANGE", "WYRE"), ("WYRE",))]
    assert layer.subsetString() == F_BOTH and len(c.messages) == count
    assert any("filtre garde sur worksites" in line and "ORANGE, WYRE" in line and "codes voulus WYRE" in line
               for line in c.logs)


# --- F : robustesse -------------------------------------------------------------------------

def test_destroyed_qt_action_never_escapes_sync():
    class Dead(Action):
        def setVisible(self, v):
            raise RuntimeError("wrapped C/C++ object of type QAction has been deleted")

    c = Ctl(Project(layers=[osiris()]), {"wyre": WYRE_FP})
    c.ctrl.bind_action(Dead())
    assert c.ctrl.sync() is not None
    c.ctrl.on_toggled(True)
    c.ctrl.on_layers_added([osiris("events")])


def test_non_bridge_project_is_never_touched_implicitly():
    layer = bridge_filtered(fields=["ogc_fid"])
    project = Project(operators=None, layers=[layer])
    c = Ctl(project, {"wyre": WYRE_FP}, columns=frozenset())
    assert c.ctrl.sync() is None
    c.ctrl.on_layers_added([layer])
    assert layer.subsetString() == F_WYRE


def test_layers_added_later_are_filtered_only_when_enabled():
    project = Project(layers=[])
    c = Ctl(project, {"wyre": WYRE_FP})
    late = osiris("phases_in_progress")
    c.ctrl.on_layers_added([late])
    assert late.subsetString() == ""
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    c.ctrl.on_layers_added([late, Layer.pg("wyre", "cables")])
    assert late.subsetString() == F_WYRE
    assert c.messages == []


def test_unchanged_project_is_not_touched_on_reopen():
    layer = bridge_filtered()
    project = Project(layers=[layer])
    project.writeEntry("bridge", "osiris_footprint_filter", "1")
    c = Ctl(project, {"wyre": WYRE_FP})
    c.ctrl.sync()
    assert layer.subset_calls == [] and c.messages == [] and c.action.checked is True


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
    ctrl.on_toggled(False)


# --- cablage du plugin -----------------------------------------------------------------

class _Cursor:
    def __init__(self, conn):
        self.conn = conn
        self._result = None

    def execute(self, sql, params=None):
        self.conn.executed.append(sql)
        if self.conn.fail_on and self.conn.fail_on in sql:
            raise RuntimeError("erreur")
        if sql == of.FOOTPRINT_DETECT_QUERY:
            self._result = [(self.conn.view_readable,)]
        elif sql == of.COLUMN_TABLES_QUERY:
            assert params == of.column_tables_params()
            self._result = [(t,) for t in self.conn.columns]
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

    def __init__(self, view_readable=True, rows=(), columns=sorted(ALL_TABLES), fail_on=None):
        self.view_readable = view_readable
        self.rows = rows
        self.columns = columns
        self.fail_on = fail_on
        self.executed = []

    def cursor(self):
        return _Cursor(self)


def _plugin(bp18):
    from constructel_bridge_tests.test_bridge18_layers import _FakeIface

    return bp18.ConstructelBridgePlugin(_FakeIface())


def test_plugin_reads_the_catalog_then_the_view(bp18):
    plugin = _plugin(bp18)
    plugin._connected = True
    plugin._conn = _Conn(rows=[("WYRE", "wyre", True, 200, "2026-12-07"), ("ORANGE", "orange", False, 200, None)])
    plugin._load_osiris_footprints()
    assert set(plugin._osiris_footprints) == {"wyre", "orange"}
    assert plugin._osiris_column_tables == ALL_TABLES
    assert plugin._osiris_base() == of.BaseInfo(plugin._osiris_footprints, ALL_TABLES)


def test_plugin_base_without_the_view_or_the_column_still_knows_its_catalog(bp18):
    plugin = _plugin(bp18)
    plugin._connected = True
    plugin._conn = conn = _Conn(view_readable=False, columns=[])
    plugin._load_osiris_footprints()
    assert plugin._osiris_footprints is None and plugin._osiris_column_tables == frozenset()
    assert conn.executed == [of.COLUMN_TABLES_QUERY, of.FOOTPRINT_DETECT_QUERY]   # jamais la vue
    assert plugin._osiris_base() == of.BaseInfo(None, frozenset())


def test_plugin_read_error_means_nothing_known_and_no_repair(bp18):
    plugin = _plugin(bp18)
    plugin._connected = True
    plugin._conn = _Conn(fail_on="pg_attribute")
    plugin._load_osiris_footprints()
    assert plugin._osiris_footprints is None and plugin._osiris_column_tables is None
    assert plugin._osiris_base() is None


def test_plugin_offline_has_no_base(bp18):
    plugin = _plugin(bp18)
    plugin._connected = False
    plugin._osiris_column_tables = ALL_TABLES
    assert plugin._osiris_base() is None


def test_plugin_reload_keeps_the_previous_state_on_failure(bp18, monkeypatch):
    plugin = _plugin(bp18)
    plugin._connected = True
    plugin._osiris_footprints, plugin._osiris_column_tables = {"wyre": WYRE_FP}, ALL_TABLES
    monkeypatch.setattr(plugin, "_db_read", lambda read, default=None: default)
    plugin._reload_osiris_base()
    assert plugin._osiris_footprints == {"wyre": WYRE_FP}
    monkeypatch.setattr(plugin, "_db_read", lambda read, default=None: read(_Conn(rows=[("WYRE", "wyre", False)])))
    plugin._reload_osiris_base()
    assert plugin._osiris_footprints["wyre"].has_footprint is False


def test_plugin_forgets_the_base_on_reset(bp18):
    plugin = _plugin(bp18)
    plugin._osiris_footprints, plugin._osiris_column_tables = {"wyre": WYRE_FP}, ALL_TABLES
    plugin._reset_projet_registry()
    assert plugin._osiris_footprints is None and plugin._osiris_column_tables is None


def test_plugin_restores_the_base_after_a_degraded_reconnect(bp18, monkeypatch):
    plugin = _plugin(bp18)
    assert {"_osiris_footprints", "_osiris_column_tables"} <= set(plugin._SESSION_STATE)
    plugin._osiris_footprints, plugin._osiris_column_tables = {"wyre": WYRE_FP}, ALL_TABLES
    saved = {name: getattr(plugin, name, None) for name in plugin._SESSION_STATE}
    plugin._osiris_footprints, plugin._osiris_column_tables = None, None
    monkeypatch.setattr(plugin, "_apply_scope_to_layers", lambda *a: 0)
    monkeypatch.setattr(plugin, "_notify_resources_connected", lambda: None)
    plugin._restore_session_state(saved)
    assert plugin._osiris_footprints == {"wyre": WYRE_FP} and plugin._osiris_column_tables == ALL_TABLES


def test_plugin_same_base_matches_host_and_database(bp18):
    plugin = _plugin(bp18)
    ours = osiris()
    ours._source = ours._source.replace("host=test-host.invalid", f"host={bp18.DEFAULT_HOST}").replace(
        "dbname='farois_ftth'", f"dbname='{bp18.DEFAULT_DBNAME}'").replace(
        "port=5432", f"port={bp18.DEFAULT_PORT}")
    assert plugin._osiris_same_base(ours)
    other_db = osiris()
    other_db._source = ours._source.replace(f"dbname='{bp18.DEFAULT_DBNAME}'", "dbname='copie_locale'")
    assert not plugin._osiris_same_base(other_db)
    other_host = osiris()
    other_host._source = ours._source.replace(f"host={bp18.DEFAULT_HOST}", "host=elsewhere.invalid")
    assert not plugin._osiris_same_base(other_host)


def test_plugin_same_base_compares_the_port_too(bp18, monkeypatch):
    # Choix 3 (seconde revue) : meme hote et meme base sur un autre port =
    # autre serveur (tunnel, copie locale) : jamais repare.
    monkeypatch.setattr(bp18, "DEFAULT_HOST", "db.example.invalid")
    monkeypatch.setattr(bp18, "DEFAULT_PORT", 5433)
    monkeypatch.setattr(bp18, "BE_HOST", "")
    plugin = _plugin(bp18)

    def layer(port_part):
        ly = osiris()
        ly._source = (f"dbname='{bp18.DEFAULT_DBNAME}' host=db.example.invalid {port_part}"
                      "key='ogc_fid' table=\"osiris\".\"worksites\" (geom)")
        return ly

    assert plugin._osiris_same_base(layer("port=5433 "))
    assert not plugin._osiris_same_base(layer("port=6543 "))
    assert not plugin._osiris_same_base(layer(""))       # sans port : 5432 (defaut libpq)
    monkeypatch.setattr(bp18, "DEFAULT_PORT", 5432)
    assert plugin._osiris_same_base(layer(""))


def test_plugin_project_cleared_forgets_pending_edit_watchers(bp18):
    plugin = _plugin(bp18)
    layer = osiris()
    layer.editing = True
    report = of.apply_to_layers([layer], lambda _ly: of.LayerContext(F_WYRE, True))
    plugin._osiris_filter._watch(report, explicit=True)
    assert len(layer.editingStopped.slots) == 1
    plugin._on_project_cleared()
    assert layer.editingStopped.slots == [] and plugin._osiris_filter._watched == {}


def test_plugin_defers_the_repair_warning_through_a_zero_timer(bp18, monkeypatch):
    plugin = _plugin(bp18)
    calls = []
    monkeypatch.setattr(bp18.QTimer, "singleShot", staticmethod(lambda ms, fn: calls.append((ms, fn))))
    plugin._osiris_filter._defer(print)
    assert calls == [(0, print)]


def test_plugin_remove_source_sql_rebuilds_an_invalid_layer(bp18):
    plugin = _plugin(bp18)
    layer = invalid_bridge_filtered()
    before = layer.source()
    assert plugin._osiris_remove_source_sql(layer) is True
    assert layer.data_sources == [of.source_without_sql(before)]
    assert layer.providerType() == "postgres" and layer.name() == "worksites"


def test_plugin_project_read_offline_never_touches_osiris_layers(bp18):
    from qgis.core import QgsProject

    plugin = _plugin(bp18)
    plugin._connected = False
    layer = bridge_filtered(fields=["ogc_fid"])
    project = QgsProject.instance()
    project.writeEntry("bridge", "operator", "wyre")
    project.addMapLayer(layer)
    try:
        plugin._on_project_read(None)
    finally:
        project._layers.pop(layer.id(), None)
        project._project_entries().clear()
    assert layer.subsetString() == F_WYRE


def test_plugin_osiris_layer_added_while_enabled_gets_the_filter(bp18):
    from qgis.core import QgsProject

    plugin = _plugin(bp18)
    plugin._connected = True
    plugin._osiris_footprints, plugin._osiris_column_tables = {"wyre": WYRE_FP}, ALL_TABLES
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
    plugin._connected = True
    plugin._osiris_footprints, plugin._osiris_column_tables = {"wyre": WYRE_FP}, ALL_TABLES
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


def test_database_menu_places_the_toggle_right_after_home_load(bp18, monkeypatch):
    # G14 : Base de donnees > Constructel Bridge, apres « Accueil · charger
    # les couches », avant « Langue » (spec § 5).
    from constructel_bridge_tests.test_bridge18_connect import _initgui_ready

    iface = _initgui_ready(bp18, monkeypatch)
    added, removed = [], []
    iface.addPluginToDatabaseMenu = lambda _menu, action: added.append(action)
    iface.removePluginDatabaseMenu = lambda _menu, action: removed.append(action)
    plugin = bp18.ConstructelBridgePlugin(iface)
    plugin.initGui()
    texts = [a.text() for a in added]
    toggle = plugin._osiris_filter_action
    assert toggle is not None and toggle.isCheckable()
    position = added.index(toggle)
    assert texts[position - 1] == tr("menu.init_project") and texts[position + 1] == tr("menu.language")
    deleted = []
    toggle.deleteLater = lambda: deleted.append(True)
    plugin.unload()
    assert toggle in removed and deleted == [True]
    assert plugin._osiris_filter_action is None
