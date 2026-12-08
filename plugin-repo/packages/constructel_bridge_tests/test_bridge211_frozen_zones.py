"""Bridge 2.1.1 : zones gelees OSIRIS servies par la vue
osiris.v_frozen_zones_communs aux logins qui n'ont pas le SELECT sur
osiris.frozen_zones (scope PROJET seul, groupe ftth_reader_communs, Farois
mig 573). Decision prise une fois par connexion ; cle, libelle, groupe, style
et detection « deja chargee » inchanges."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from constructel_bridge import bridge_operators as bo
from constructel_bridge_tests.fakes19 import WYRE, install_fake_project
from constructel_bridge_tests.test_bridge18_connect import _FakeCursor, _logs, _make_plugin
from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (fixture)
from constructel_bridge_tests.test_bridge20_load import _quiet_plugin, _spy_init_project
from constructel_bridge.bridge_presets import LayerSelection

VIEW = ("osiris", "v_frozen_zones_communs")
# 2.5.0 (decision Simon du 08/12, Farois PR #1655) : meme patron pour trois
# couches dont operator_codes revelerait l'emprise des operateurs.
COMMUNS = {
    "osiris_frozen": (("osiris", "frozen_zones"), VIEW),
    "osiris_hypercoord": (("osiris", "hypercoordination_zones"), ("osiris", "v_hypercoordination_zones_communs")),
    "osiris_deviations": (("osiris", "deviations"), ("osiris", "v_deviations_communs")),
    "osiris_events": (("osiris", "events"), ("osiris", "v_events_communs")),
}
STYLE_FILES = {"osiris_frozen": "osiris_frozen_zones.qml", "osiris_hypercoord": "osiris_hypercoordination.qml",
               "osiris_deviations": "osiris_deviations.qml", "osiris_events": "osiris_events.qml"}


# --- module pur : requete et decision -----------------------------------------------------

def test_fallback_table_is_small_and_names_the_views():
    assert bo.CATALOG_FALLBACKS == COMMUNS


def test_query_reads_the_catalog_with_to_regclass_and_parameters():
    q = bo.CATALOG_SOURCES_QUERY
    assert "has_table_privilege" in q and "to_regclass" in q and "COALESCE" in q and "%s" in q
    assert bo.catalog_sources_params() == (
        ["osiris_deviations", "osiris_events", "osiris_frozen", "osiris_hypercoord"],
        ["osiris.deviations", "osiris.events", "osiris.frozen_zones", "osiris.hypercoordination_zones"],
        ["osiris.v_deviations_communs", "osiris.v_events_communs", "osiris.v_frozen_zones_communs",
         "osiris.v_hypercoordination_zones_communs"])


@pytest.mark.parametrize("key", sorted(COMMUNS))
def test_each_fallback_is_decided_on_its_own_row(key):
    # Base actuelle (vues absentes : to_regclass NULL -> false) : les tables.
    rows = [(k, True, False) for k in sorted(COMMUNS)]
    assert bo.parse_catalog_sources(rows) == frozenset()
    rows = [(k, k != key, k == key) for k in sorted(COMMUNS)]
    assert bo.parse_catalog_sources(rows) == frozenset({key})


@pytest.mark.parametrize("table_ok,view_ok,fallback", [
    (True, True, False),     # login ordinaire : la table
    (True, False, False),    # base sans la mig 573 (pas de vue) : la table
    (False, True, True),     # externe (scope PROJET seul) : la vue
    (False, False, False),   # ni l'une ni l'autre : la table, en erreur de droits comme aujourd'hui
    (None, None, False),
])
def test_parse_catalog_sources(table_ok, view_ok, fallback):
    keys = bo.parse_catalog_sources([("osiris_frozen", table_ok, view_ok)])
    assert keys == (frozenset({"osiris_frozen"}) if fallback else frozenset())


def test_unknown_key_in_rows_is_ignored():
    assert bo.parse_catalog_sources([("autre", False, True), "pas une ligne"]) == frozenset()


# --- catalogue : chargement et « deja chargee » ---------------------------------------------

@pytest.mark.parametrize("key", sorted(COMMUNS))
def test_fallback_entry_matches_the_catalog(pi, key):  # noqa: F811
    entry = next(e for e in pi.LAYER_CATALOG if e[0] == key)
    (table, view) = COMMUNS[key]
    assert (entry[2], entry[3]) == table and (entry[4], entry[5]) == ("geom", "ogc_fid")
    assert pi.catalog_table_ids(entry) == [".".join(table), ".".join(view)]
    assert pi.EMBEDDED_STYLES[key] == STYLE_FILES[key]            # style de la cle, quelle que soit la source


def test_ordinary_login_loads_the_table(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    assert pi.init_project({}, "", {"osiris_frozen"}, operator=None) == 1
    assert project.count_pg("osiris", "frozen_zones") == 1 and project.count_pg(*VIEW) == 0


@pytest.mark.parametrize("key", sorted(COMMUNS))
def test_external_login_loads_the_view_with_same_name_key_and_style(pi, monkeypatch, key):  # noqa: F811
    (table, view) = COMMUNS[key]
    project = install_fake_project(pi, monkeypatch)
    styled = []
    monkeypatch.setattr(pi, "_apply_embedded_styles", lambda loaded: styled.append(set(loaded)))
    assert pi.init_project({}, "", {key}, operator=None, fallback_keys={key}) == 1
    (layer,) = project.pg_layers(*view)
    assert project.count_pg(*table) == 0
    assert layer.name() == table[1]                             # meme nom que la table (traductions, listes)
    source = layer.dataProvider().uri()
    assert source.param("key") == "ogc_fid" and source.geometryColumn() == "geom"   # cle de l'URI : une vue n'en declare pas
    assert styled == [{key}]                                   # style embarque de la cle (STYLE_FILES)
    group = project.layerTreeRoot().children()[0]
    assert group.name() == "Commun" and group.children()[0].name() == "OSIRIS"


def test_external_login_loads_the_four_views_and_the_other_osiris_tables(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    osiris = {e[0] for e in pi.LAYER_CATALOG if e[2] == "osiris"}
    assert pi.init_project({}, "", osiris, operator=None, fallback_keys=frozenset(COMMUNS)) == 7
    for table, view in COMMUNS.values():
        assert project.count_pg(*view) == 1 and project.count_pg(*table) == 0
    for table in ("worksites", "chantiers_autorises", "phases_in_progress"):
        assert project.count_pg("osiris", table) == 1


def test_a_base_without_the_new_views_keeps_the_tables(pi, monkeypatch):  # noqa: F811
    # Toutes les bases actuelles : seule la vue des zones gelees existe.
    project = install_fake_project(pi, monkeypatch)
    keys = frozenset(COMMUNS)
    fallback = bo.parse_catalog_sources([(k, False, k == "osiris_frozen") for k in sorted(keys)])
    assert fallback == frozenset({"osiris_frozen"})
    assert pi.init_project({}, "", keys, operator=None, fallback_keys=fallback) == 4
    assert project.count_pg(*VIEW) == 1
    for key in ("osiris_hypercoord", "osiris_deviations", "osiris_events"):
        assert project.count_pg(*COMMUNS[key][0]) == 1


@pytest.mark.parametrize("key,which", [(k, w) for k in sorted(COMMUNS) for w in (0, 1)])
def test_layer_loaded_from_either_source_is_recognized(pi, monkeypatch, key, which):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    project.add_pg(*COMMUNS[key][which])
    assert key in pi._detect_existing_layers(None)
    assert pi.count_loaded_layers(project).common == 1
    for fallback in (frozenset(), frozenset({key})):
        assert pi.init_project({}, "", {key}, operator=None, fallback_keys=fallback) == 0
    assert len(project.mapLayers()) == 1


def test_existing_by_schema_marks_the_view_layer_as_loaded(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    project.add_pg(*VIEW)
    assert "osiris_frozen" in pi.existing_by_schema(["wyre"])[None]


# --- plugin : decision a la connexion et passage au chargement ----------------------------------

class _SourcesCursor(_FakeCursor):
    def __init__(self, sources=(("osiris_frozen", True, True),), **kw):
        super().__init__(**kw)
        self.sources = sources

    def execute(self, sql, params=None):
        if sql == bo.CATALOG_SOURCES_QUERY:
            self.executed.append((sql, params))
            self._one, self._all = None, []
            if isinstance(self.sources, Exception):
                raise self.sources
            self._all = list(self.sources)
            return
        super().execute(sql, params)


def _connected(bp18, monkeypatch, tmp_path, **kw):
    cur = _SourcesCursor(**kw)
    plugin, *_ = _make_plugin(bp18, monkeypatch, tmp_path, [None], cursor=cur, stored_ad_pw="ad-pw")
    plugin._auto_connect()
    assert plugin._connected
    return plugin, cur


def test_ordinary_login_keeps_the_table(bp18, monkeypatch, tmp_path):
    plugin, cur = _connected(bp18, monkeypatch, tmp_path)
    assert plugin._catalog_fallbacks == frozenset()
    assert [s for s in cur.sql() if s == bo.CATALOG_SOURCES_QUERY] == [bo.CATALOG_SOURCES_QUERY]   # une fois


def test_external_login_reads_the_view(bp18, monkeypatch, tmp_path):
    plugin, _cur = _connected(bp18, monkeypatch, tmp_path, sources=(("osiris_frozen", False, True),))
    assert plugin._catalog_fallbacks == frozenset({"osiris_frozen"})
    assert any("osiris.v_frozen_zones_communs" in m for m in _logs())


def test_unreadable_capability_query_keeps_the_table_without_error(bp18, monkeypatch, tmp_path):
    from constructel_bridge_tests.test_bridge18_connect import _PgErr

    plugin, _cur = _connected(bp18, monkeypatch, tmp_path, sources=_PgErr("function to_regclass(text) does not exist"))
    assert plugin._connected and plugin._catalog_fallbacks == frozenset()


def test_load_selection_passes_the_fallback_keys(bp18, pi, monkeypatch, tmp_path):  # noqa: F811
    calls = _spy_init_project(pi, monkeypatch)
    plugin = _quiet_plugin(bp18, monkeypatch, tmp_path)
    plugin._catalog_fallbacks = frozenset({"osiris_frozen"})
    plugin._load_selection([WYRE], LayerSelection({"wyre": frozenset({"cables"})}, frozenset({"osiris_frozen"})),
                           set(), True)
    assert calls[0]["fallback_keys"] == frozenset({"osiris_frozen"})


def test_offline_or_reset_forgets_the_fallbacks(bp18, monkeypatch, tmp_path):
    plugin, _cur = _connected(bp18, monkeypatch, tmp_path, sources=(("osiris_frozen", False, True),))
    plugin._reset_projet_registry()
    assert plugin._catalog_fallbacks == frozenset()


def test_view_layer_is_never_locked_nor_filtered_by_mro(bp18, monkeypatch, tmp_path):
    from constructel_bridge.bridge_nominatif import should_lock_layer

    scope = SimpleNamespace(network_write=False)
    assert should_lock_layer("osiris", scope, ("wyre",)) is False


def test_embedded_style_and_catalog_never_depend_on_zone_mro_id(pi):  # noqa: F811
    from pathlib import Path

    styles = Path(pi.__file__).resolve().parent / "styles"
    assert pi.EMBEDDED_STYLES["osiris_frozen"] == "osiris_frozen_zones.qml"
    assert "zone_mro_id" not in (styles / "osiris_frozen_zones.qml").read_text(encoding="utf-8")
    assert not [r for r in pi.RELATION_DEFS if "osiris_frozen" in r[:2]]      # aucune relation, aucun formulaire lie
