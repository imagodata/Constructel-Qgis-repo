"""Bridge 2.4 (collections, PR A, tâche 4) : collections proposées, visibilité
lisible, choix ajout ou mise à jour."""
from __future__ import annotations

from constructel_bridge import bridge_collections_model as cm
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge_tests import fakes24 as f24


def test_visibilite_projet_restreint_et_effectifs():
    c = f24.collection_row(projet_id="p1", projet_code="GOFIBER", share_project=False, reader_count=1, contributor_count=2)
    assert cm.visibility_parts(c) == (("coll.vis_projet_restricted", {"code": "GOFIBER"}),
                                      ("coll.vis_readers", {"count": 1}), ("coll.vis_contributors", {"count": 2}))


def test_visibilite_ayants_droit_projet_qgis_et_membres_inconnus():
    c = f24.collection_row(projet_id="p1", projet_code="GOFIBER", share_project=True, attached_qgis_project="Tracé Ixelles",
                           my_role="contributor", reader_count=None, contributor_count=None)
    assert cm.visibility_parts(c) == (("coll.vis_projet_all", {"code": "GOFIBER"}), ("coll.vis_qgis", {"name": "Tracé Ixelles"}),
                                      ("coll.vis_members_unknown", {}))


def test_collection_privee():
    assert cm.visibility_parts(f24.collection_row(reader_count=0, contributor_count=0)) == (("coll.vis_private", {}),)


def test_collections_proposees_triees_sans_accents():
    rows = [f24.collection_row(id="2", name="Écoles", can_add=True), f24.collection_row(id="1", name="dépôt", can_add=True),
            f24.collection_row(id="3", name="Lu seulement", can_add=False)]
    assert [c.id for c in cm.addable(rows)] == ["1", "2"]


def test_choix_ajout_ou_mise_a_jour(tmp_path):
    links = pub.LinkStore(tmp_path / "l.json")
    src = pub.PublishSource("script", "Export_B1", str(tmp_path / "e.py"), None)
    assert cm.publish_choice(src, None, links) == ("add", None)
    snap = f24.snapshot(resources=[f24.resource_row(id="r1", name="Export_B1", is_owner=True)])
    choice, row = cm.publish_choice(src, snap, links)
    assert choice == "update" and row.id == "r1"
    other = f24.snapshot(resources=[f24.resource_row(id="r1", name="Export_B1", is_owner=False)])
    assert cm.publish_choice(src, other, links) == ("add", None)


def test_noms_des_collections_d_une_ressource():
    snap = f24.snapshot(collections=[f24.collection_row(id="c1", name="Zèbre"), f24.collection_row(id="c2", name="alpha"),
                                     f24.collection_row(id="c3", name="Autre")],
                        resources=[f24.resource_row(id="r1", collection_ids=["c1", "c2", "c9"])])
    assert cm.collection_names(snap, "r1") == ["alpha", "Zèbre"]
    assert cm.collection_names(snap, "rX") == [] and cm.collection_names(None, "r1") == []
