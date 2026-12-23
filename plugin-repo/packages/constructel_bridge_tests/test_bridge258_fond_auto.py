"""Bridge 2.5.8 : fond de plan automatique par defaut.

Decision de Simon du 23/12/2026 : NGI Topo gris (IGN belge) en vue eloignee,
bascule sur UrbIS FR gris a partir du 1:5 000 inclus ; hors Bruxelles UrbIS
n'a rien a dessiner, donc le NGI reste dessous a TOUTES les echelles. Ce fond
est pre-coche dans l'ecran de choix ; les autres restent proposes, decoches.

Regles testees : deux couches (UrbIS au-dessus, NGI dessous), visibilite par
echelle posee sur les couches (minScale 5001 : borne QGIS exclusive),
idempotence (jamais de doublon, couche presente non retouchee, couche
manquante rajoutee a sa place), detection et comptage, traductions. Doublures
fakes19, aucun QGIS : les echelles reelles sont controlees en QGIS 3.44
headless (note de version)."""
from __future__ import annotations

from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (pi = fixture ; stubs qgis d'abord)
from constructel_bridge_tests.fakes19 import FakeRasterLayer, install_fake_project  # noqa: E402
from constructel_bridge_tests.test_bridge19_names import project, sk  # noqa: E402,F401
from constructel_bridge_tests.test_bridge1b_wiring import qgis_stub_path  # noqa: E402,F401
from constructel_bridge_tests.test_bridge20_selection import sel  # noqa: E402,F401

AUTO = {"auto_gray"}


def _names(group):
    return [child.name() for child in group.children()]


def _layer(project, name):
    return next(ly for ly in project.mapLayers().values() if ly.name() == name)


# --- catalogue ---------------------------------------------------------------------------


def test_auto_basemap_is_the_only_default_and_has_two_layers_top_to_bottom(pi):  # noqa: F811
    assert {bm["key"] for bm in pi.BASEMAPS if bm["default"]} == AUTO
    auto = next(bm for bm in pi.BASEMAPS if bm["key"] == "auto_gray")
    urbis, ngi = auto["layers"]
    assert (urbis["name"], ngi["name"]) == ("UrbIS FR Gray (1:5 000)", "NGI Topo Gray")
    assert "&layers=UrbISFrenchLabeledGray&" in urbis["source"]
    assert "geoservices-basemap.irisnet.be" in urbis["source"] and "tileMatrixSet=EPSG:31370" in urbis["source"]


def test_ngi_source_is_the_grey_style_never_the_404_layer(pi):  # noqa: F811
    ngi = next(bm for bm in pi.BASEMAPS if bm["key"] == "auto_gray")["layers"][1]
    assert "/1.0.0/topo/default_bw/3857/{z}/{y}/{x}.png" in ngi["source"]
    assert "topo_grey" not in ngi["source"]
    assert "zmax=17" in ngi["source"] and "zmin=7" in ngi["source"]
    assert "min_scale" not in ngi and "max_scale" not in ngi    # NGI : aucune borne, toutes echelles


def test_layer_names_are_unique_across_the_catalog(pi):  # noqa: F811
    names = [spec["name"] for bm in pi.BASEMAPS for spec in pi.basemap_layers(bm)]
    assert len(names) == len(set(names))
    assert "UrbIS FR Gray" in names and "UrbIS FR Gray (1:5 000)" in names    # l'ancien fond reste un choix a part


# --- chargement ---------------------------------------------------------------------------


def test_add_basemaps_adds_both_layers_urbis_above_ngi_with_scale_limits(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    group = pi._add_basemaps(project.layerTreeRoot(), AUTO)
    assert _names(group) == ["UrbIS FR Gray (1:5 000)", "NGI Topo Gray"]
    urbis, ngi = _layer(project, "UrbIS FR Gray (1:5 000)"), _layer(project, "NGI Topo Gray")
    # minimumScale 5001 = borne exclusive de QGIS 3.44 : visible au 1:5 000, masquee au 1:5 100.
    assert (urbis.scale_visibility, urbis.min_scale, urbis.max_scale) == (True, 5001.0, 1.0)
    assert ngi.scale_visibility is False and ngi.min_scale == 0.0     # NGI : sans plafond
    assert "URBIS" in urbis.attribution and "NGI" in ngi.attribution


def test_add_basemaps_is_idempotent_and_never_touches_a_present_layer(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    root = project.layerTreeRoot()
    pi._add_basemaps(root, AUTO)
    urbis = _layer(project, "UrbIS FR Gray (1:5 000)")
    urbis.setMinimumScale(12345.0)           # reglage de la personne
    group = pi._add_basemaps(root, AUTO)
    assert _names(group) == ["UrbIS FR Gray (1:5 000)", "NGI Topo Gray"]
    assert len(project.mapLayers()) == 2 and urbis.min_scale == 12345.0


def test_a_missing_layer_is_added_in_its_place(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    root = project.layerTreeRoot()
    pi._add_basemaps(root, AUTO)
    group = root.findGroup("Basemaps")
    group.removeChildNode(group.findLayer(_layer(project, "UrbIS FR Gray (1:5 000)")))
    project.removeMapLayer(_layer(project, "UrbIS FR Gray (1:5 000)").id())
    assert pi._detect_existing_basemaps() == set()        # fond incomplet : de nouveau propose
    pi._add_basemaps(root, AUTO)
    assert _names(root.findGroup("Basemaps")) == ["UrbIS FR Gray (1:5 000)", "NGI Topo Gray"]
    assert len(project.mapLayers()) == 2


def test_existing_old_urbis_gray_does_not_block_the_automatic_basemap(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    project.addMapLayer(FakeRasterLayer("type=xyz", "UrbIS FR Gray", "wms"))
    assert pi._detect_existing_basemaps() == {"urbis_fr_gray"}
    pi._add_basemaps(project.layerTreeRoot(), AUTO)
    assert len(project.mapLayers()) == 3


def test_detect_and_count_see_the_automatic_basemap_once(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)
    pi._add_basemaps(project.layerTreeRoot(), AUTO | {"osm"})
    assert pi._detect_existing_basemaps() == AUTO | {"osm"}
    assert pi.count_loaded_layers(project).basemaps == 2


def test_one_invalid_layer_does_not_block_the_other(pi, monkeypatch):  # noqa: F811
    project = install_fake_project(pi, monkeypatch)

    class Invalid(FakeRasterLayer):
        def __init__(self, source="", name="", provider="wms"):
            super().__init__(source, name, provider)
            self.valid = "NGI" not in name

    monkeypatch.setattr(pi, "QgsRasterLayer", Invalid)
    group = pi._add_basemaps(project.layerTreeRoot(), AUTO)
    assert _names(group) == ["UrbIS FR Gray (1:5 000)"]


# --- ecran de choix ---------------------------------------------------------------------


def test_screen_prechecks_only_the_automatic_basemap_and_translates_it(sel):  # noqa: F811
    widget = sel.LayerSelectionWidget()
    assert widget.selected_basemaps() == AUTO
    item = widget._basemap_items["auto_gray"]
    assert item.text(0) == sel.tr("init.basemap_auto")
    assert item.parent.text(0) == sel.tr("init.basemap_group_auto")


def test_a_choice_made_in_the_window_wins_over_the_default(sel):  # noqa: F811
    widget = sel.LayerSelectionWidget()
    widget.set_basemaps({"osm"})      # options gardees d'un redessin a l'autre
    assert widget.selected_basemaps() == {"osm"}
    widget.set_basemaps(set())
    assert widget.selected_basemaps() == set() and widget.want_basemap() is False


def test_new_texts_exist_in_the_three_languages():
    from constructel_bridge.i18n import translations as tr_mod

    for lang, table in tr_mod.TRANSLATIONS.items():
        for key in ("init.basemap_auto", "init.basemap_group_auto", "init.basemap_auto_tip"):
            assert table.get(key), (lang, key)


# --- legende (styles Farois 691) ---------------------------------------------------------


def test_ducts_691_parent_rule_labels_are_translated(sk):  # noqa: F811
    from constructel_bridge_tests.test_bridge257_legend_labels import lt

    assert lt.translate_legend_label("ducts", "Réseau", "en") == "Network"
    assert lt.translate_legend_label("ducts", "Réseau", "pt") == "Rede"
    assert lt.translate_legend_label("ducts", "Drops (jusqu'au 1:1 000)", "en") == "Drops (up to 1:1,000)"
    assert lt.translate_legend_label("ducts", "Drops (jusqu'au 1:1 000)", "pt") == "Drops (até 1:1 000)"
    # retour au francais depuis EN et PT
    assert lt.translate_legend_label("ducts", "Network", "fr") == "Réseau"
    assert lt.translate_legend_label("ducts", "Drops (até 1:1 000)", "fr") == "Drops (jusqu'au 1:1 000)"


def test_single_symbol_renderer_does_not_break_the_translation(sk):  # noqa: F811
    class SingleSymbol:      # ni rootRule, ni categories (zone_mro, zone_distribution depuis la 691)
        def embeddedRenderer(self):
            return None

    assert sk._translate_renderer(SingleSymbol(), "zone_mro", "en") == 0
    assert sk._translate_renderer(SingleSymbol(), "zone_distribution", "pt") == 0
