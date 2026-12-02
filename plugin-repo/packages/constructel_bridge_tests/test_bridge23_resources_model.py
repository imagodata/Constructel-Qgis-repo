"""Bridge 2.3 (panneau Ressources, lot 2) : modèle du dock sans Qt — groupes
ordonnés, lignes du catalogue, états, doublons Resource Sharing, filtre
projets=, recherche, ligne d'état."""
from __future__ import annotations

from pathlib import Path

import pytest

from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_resources_model as rm
CollectionLoad = cat.CollectionLoad


def row(key, name="", description="", algorithm_ids=(), algorithm_names=()):
    return rm.ResourceRow(key=key, kind="script", name=name or key, detail="1.0", state="ok", reason="",
                          kept_version="", duplicate_of=(), algorithm_ids=tuple(algorithm_ids),
                          algorithm_names=tuple(algorithm_names), description=description,
                          source_id=key, sha256="0" * 64, path="")


def gi(key, rows, title=""):
    return rm.GroupInput(key=key, title_param=title, rows=tuple(rows))


def entry(entry_id="geo", projets=(), version="1.5.0", sha="1" * 64, name="", description=""):
    return cat.CatalogueEntry(id=entry_id, name=name or entry_id, version=version, sha256=sha,
                              projets=tuple(projets), description=description)


def item(entry_id, state="ok", reason="", local_sha="1" * 64, local_version="1.0.0", **kw):
    return cat.IndexEntry(entry(entry_id, **kw), state, reason, local_sha, local_version)


def idx(read_at="2026-12-01T14:32:00+01:00", *items):
    return cat.CatalogueIndex(read_at=read_at, source_url="http://x/", entries=tuple(items))


def keys(groups):
    return [r.key for g in groups for r in g.rows]


def test_groupes_dans_l_ordre_de_la_spec_et_vides_masques():
    groups = rm.build_groups([gi("mine", [row("x")]), gi("catalogue", [row("a")]), gi("collection", [])])
    assert [g.key for g in groups] == ["catalogue", "mine"]
    # 2.4 (spec Collections § 6.6) : groupes par collection
    assert rm.GROUP_ORDER == ("catalogue", "collection_attached", "collection", "mine")


def test_ligne_dedoublonnee_dans_son_groupe_seulement():
    # 2.4 : une ressource présente dans deux collections apparaît dans chacune
    groups = rm.build_groups([gi("collection", [row("k"), row("k")], "B"), gi("collection", [row("k")], "A")])
    assert [(g.title_param, [r.key for r in g.rows]) for g in groups] == [("B", ["k"]), ("A", ["k"])]


def test_plusieurs_groupes_collection_gardent_leur_ordre():
    groups = rm.build_groups([gi("collection", [row("a")], "ORFEO"), gi("catalogue", [row("c")]),
                              gi("collection", [row("b")], "GOFIBER")])
    assert [(g.key, g.title_param) for g in groups] == [("catalogue", ""), ("collection", "ORFEO"),
                                                        ("collection", "GOFIBER")]


@pytest.mark.parametrize("codes, visible", [(None, True), (frozenset(), False),
                                            (frozenset({"GOFIBER"}), True), (frozenset({"ORFEO"}), False)])
def test_filtre_projets_affichage_ignore_sans_identite(codes, visible):
    assert rm.visible_for(entry(projets=("GOFIBER",)), codes) is visible
    assert rm.visible_for(entry(projets=()), codes) is True
    assert rm.visible_for is cat.visible_for


def test_ligne_catalogue_etats(tmp_path):
    index = idx("2026-12-01T14:32:00+01:00",
                item("a"), item("b", "kept_previous", "hash", local_version="1.4.0"),
                item("c", "unavailable", "download", local_sha=None, local_version=""),
                item("d"), item("e"))
    loads = {"a": CollectionLoad(("constructel:a",), ("A",), ()),
             "e": CollectionLoad((), (), ("boum",))}
    group = rm.catalogue_rows(index, str(tmp_path), loads, {"d": "altered"}, frozenset(), None)
    assert group.key == "catalogue"
    states = {r.source_id: (r.state, r.reason) for r in group.rows}
    assert states == {"a": ("ok", ""), "b": ("kept_previous", "hash"), "c": ("unavailable", "download"),
                      "d": ("unavailable", "altered"), "e": ("unavailable", "load_error")}
    rows = {r.source_id: r for r in group.rows}
    assert rows["b"].kept_version == "1.4.0" and rows["a"].kept_version == ""
    assert rows["a"].key == "catalogue:a" and rows["a"].algorithm_ids == ("constructel:a",)
    assert rows["a"].path == str(tmp_path / "a" / ("1" * 16))
    assert rows["c"].path == "" and rows["d"].path == ""
    assert rows["a"].detail == "1.0.0" and rows["c"].detail == "1.5.0"


def test_ligne_catalogue_filtre_projets(tmp_path):
    index = idx("2026-12-01T14:32:00+01:00", item("geo", projets=("GOFIBER",)), item("tous"))
    sources = lambda codes: [r.source_id for r in rm.catalogue_rows(index, str(tmp_path), {}, {}, frozenset(),
                                                                    codes).rows]
    assert sources(frozenset()) == ["tous"] and sources(None) == ["geo", "tous"]


def test_ligne_catalogue_sans_index():
    group = rm.catalogue_rows(None, "/x", {}, {}, frozenset(), None)
    assert group.key == "catalogue" and group.rows == ()


def test_type_de_ligne_selon_la_copie(tmp_path):
    for rel in ("s/" + "1" * 16 + "/processing/a.py", "m/" + "1" * 16 + "/models/m.model3",
                "x/" + "1" * 16 + "/processing/a.py", "x/" + "1" * 16 + "/models/m.model3"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("")
    index = idx("2026-12-01T14:32:00+01:00", item("s"), item("m"), item("x"))
    kinds = {r.source_id: r.kind for r in rm.catalogue_rows(index, str(tmp_path), {}, {}, frozenset(), None).rows}
    assert kinds == {"s": "script", "m": "model", "x": "mixed"}


def test_doublon_resource_sharing_signale(tmp_path):
    index = idx("2026-12-01T14:32:00+01:00", item("atlas"))
    loads = {"atlas": CollectionLoad(("constructel:layers_to_atlas", "constructel:autre"), ("L", "A"), ())}
    group = rm.catalogue_rows(index, str(tmp_path), loads, {},
                              frozenset({"script:layers_to_atlas", "native:buffer"}), None)
    assert group.rows[0].duplicate_of == ("script:layers_to_atlas",)


def test_recherche_insensible_a_la_casse_et_par_nom_d_algorithme():
    groups = rm.build_groups([gi("catalogue", [
        row("catalogue:layers_to_atlas", "Layers to Atlas", algorithm_ids=["constructel:layers_to_atlas"]),
        row("catalogue:asbuilt_depth_geocoder", "Géocodeur As-Built",
            algorithm_ids=["constructel:geocode_asbuilt_depth"], algorithm_names=["Géocodeur"]),
        row("catalogue:merge", "Fusion", description="GPKG par JMS"),
    ])])
    assert keys(rm.filter_rows(groups, "ATLAS")) == ["catalogue:layers_to_atlas"]
    assert keys(rm.filter_rows(groups, "geocode_asbuilt")) == ["catalogue:asbuilt_depth_geocoder"]
    assert keys(rm.filter_rows(groups, "jms")) == ["catalogue:merge"]
    assert keys(rm.filter_rows(groups, "  ")) == keys(groups)
    assert rm.filter_rows(groups, "zzz") == []


def test_ligne_d_etat():
    assert rm.status(None, False, True) == ("res.status_never", {})
    assert rm.status(None, False, False) == ("res.status_never", {})
    assert rm.status(idx("2026-12-01T14:32:00+01:00"), False, True) == ("res.status_offline", {"date": "01/12 14:32"})
    assert rm.status(idx("2026-12-01T14:32:00+01:00"), False, False) == ("res.status_read", {"date": "01/12 14:32"})
    assert rm.status(idx("2026-12-01T14:32:00+01:00"), True, False)[0] == "res.status_syncing"
    assert rm.status(None, True, False) == ("res.status_syncing", {})


def test_date_illisible_rendue_telle_quelle():
    assert rm.format_copy_date("hier") == "hier"
    assert rm.format_copy_date("2026-01-05T08:03:00+00:00") == "05/01 08:03"


def test_modele_qui_appelle_un_algorithme_absent():
    assert rm.missing_algorithms(["constructel:x", "native:buffer", "constructel:x"],
                                 frozenset({"native:buffer"})) == ["constructel:x"]
    assert rm.missing_algorithms([], frozenset()) == []


def test_ligne_catalogue_hors_plage_qgis(tmp_path):
    e = cat.CatalogueEntry("atlas", "Atlas", "1.2.0", "1" * 64, (), "", "3.44", "4.99")
    index = idx("2026-12-01T14:32:00+01:00", cat.IndexEntry(e, "ok", "", "1" * 64, "1.2.0"))
    (row_,) = rm.catalogue_rows(index, str(tmp_path), {}, {}, frozenset(), None, 32800).rows
    assert (row_.state, row_.reason, row_.required_qgis) == ("unavailable", "qgis_version", "3.44 – 4.99")
    (ok,) = rm.catalogue_rows(index, str(tmp_path), {}, {}, frozenset(), None, 34400).rows
    assert ok.state == "ok"
