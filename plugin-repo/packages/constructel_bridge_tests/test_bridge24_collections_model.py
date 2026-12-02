"""Bridge 2.4 (collections, PR A, tâche 4) : collections proposées, visibilité
lisible, choix ajout ou mise à jour."""
from __future__ import annotations

from dataclasses import astuple, replace

import pytest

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


# -- PR B, tâche 10 : droits, plans de membres, élargissement ----------------------------

@pytest.mark.parametrize("role,expected", [("owner", (True, True, True, True, False)),
                                           ("contributor", (False, False, False, False, True)),
                                           ("reader", (False, False, False, False, True)),
                                           (None, (False, False, False, False, False))])
def test_droits_par_role(role, expected):
    assert astuple(cm.permissions(f24.collection_row(my_role=role))) == expected


def test_plan_des_membres():
    before = [f24.member("a", "reader"), f24.member("b", "contributor")]
    plan = cm.plan_settings(f24.collection_row(), before,
                            cm.SettingsForm("Outils GoFiber", "", False, None, (("a", "contributor"), ("c", "reader"))))
    assert (plan.contributors, plan.readers, plan.remove) == ((("a",),), (("c",),), ("b",))
    assert plan.update is None and plan.share_project is None and plan.qgis_project is cm.UNCHANGED


def test_plan_logins_normalises_comme_la_base_et_paquets_de_20():
    before = [f24.member("jlemaire", "reader")]
    people = (("  JLemaire ", "reader"),) + tuple((f"u{i:02d}", "contributor") for i in range(25))
    plan = cm.plan_settings(f24.collection_row(), before, cm.SettingsForm("Outils GoFiber", "", False, None, people))
    assert plan.remove == () and plan.readers == ()
    assert [len(batch) for batch in plan.contributors] == [20, 5]


def test_plan_membres_illisibles_aucun_geste_sur_les_membres():
    plan = cm.plan_settings(f24.collection_row(), None, cm.SettingsForm("Outils GoFiber", "", False, None, None))
    assert (plan.contributors, plan.readers, plan.remove) == ((), (), ())


def test_plan_reglages_changes():
    before = f24.collection_row(name="C", description="", projet_id="p1", share_project=False,
                                attached_qgis_project="Tracé Ixelles")
    plan = cm.plan_settings(before, [], cm.SettingsForm(" C2 ", "desc", True, None, ()))
    assert plan.update == ("C2", "desc") and plan.share_project is True and plan.qgis_project is None
    same = cm.plan_settings(before, [], cm.SettingsForm("C", "", False, "Tracé Ixelles", ()))
    assert same.update is None and same.share_project is None and same.qgis_project is cm.UNCHANGED
    assert cm.plan_empty(same) and not cm.plan_empty(plan)


@pytest.mark.parametrize("change,widens", [
    (dict(share_project=True), True), (dict(members=(("a", "reader"), ("z", "reader"))), True),
    (dict(members=(("a", "contributor"),)), False), (dict(qgis_project="Tracé Ixelles"), True),
    (dict(name="Autre nom"), False), (dict(members=()), False)])
def test_elargissement_decision_19(change, widens):
    before = f24.collection_row(share_project=False, attached_qgis_project=None, name="C", projet_id="p1")
    form = replace(cm.SettingsForm("C", "", False, None, (("a", "reader"),)), **change)
    plan = cm.plan_settings(before, [f24.member("a", "reader")], form)
    assert cm.is_widening(before, [f24.member("a", "reader")], plan) is widens


def test_qgis_change_de_projet_elargit_detacher_non():
    before = f24.collection_row(attached_qgis_project="Tracé Ixelles")
    other = cm.plan_settings(before, [], cm.SettingsForm(before.name, "", False, "Tracé Uccle", ()))
    detach = cm.plan_settings(before, [], cm.SettingsForm(before.name, "", False, None, ()))
    assert cm.is_widening(before, [], other) is True
    assert cm.is_widening(before, [], detach) is False


def test_decocher_le_partage_n_elargit_pas():
    before = f24.collection_row(projet_id="p1", share_project=True)
    plan = cm.plan_settings(before, [], cm.SettingsForm(before.name, "", False, None, ()))
    assert plan.share_project is False and cm.is_widening(before, [], plan) is False


def test_auteurs_etrangers_nommes():
    snap = f24.snapshot(items=[f24.item_row(collection_id="c1", resource_owner="jlemaire", resource_owner_display="J. Lemaire"),
                               f24.item_row(collection_id="c1", resource_id="r2", resource_owner="jlemaire",
                                            resource_owner_display="J. Lemaire"),
                               f24.item_row(collection_id="c1", resource_id="r3", resource_owner="abel",
                                            resource_owner_display=None),
                               f24.item_row(collection_id="c1", resource_owner="moi"),
                               f24.item_row(collection_id="c2", resource_owner="x")])
    assert cm.foreign_authors(snap, "c1", "moi") == ["abel", "J. Lemaire"]
    assert cm.foreign_authors(None, "c1", "moi") == []


# -- PR B, tâche 11 : lignes du dialogue « Gérer » (sans Qt) ---------------------------

def test_collections_gerables_triees():
    snap = f24.snapshot(collections=[f24.collection_row(id="2", name="Écoles"), f24.collection_row(id="1", name="dépôt"),
                                     f24.collection_row(id="3", name="Lu", my_role="reader")])
    assert [c.id for c in cm.manageable(snap)] == ["1", "2", "3"] and cm.manageable(None) == []


def test_actions_d_une_ressource_selon_auteur_et_proprietaire():
    owner = f24.collection_row(my_role="owner")
    contributor = f24.collection_row(my_role="contributor")
    mine_widened = f24.item_row(is_mine=True, widened=True)
    others = f24.item_row(is_mine=False)
    assert cm.item_actions(mine_widened, contributor) == ("update", "remove", "ack")
    assert cm.item_actions(f24.item_row(is_mine=True, widened=False), contributor) == ("update", "remove")
    assert cm.item_actions(others, contributor) == ()
    assert cm.item_actions(others, owner) == ("remove",)
    assert cm.item_actions(others, f24.collection_row(my_role="reader")) == ()


def test_lignes_ressources_version_courante_seule():
    snap = f24.snapshot(collections=[f24.collection_row(id="c1")],
                        items=[f24.item_row(collection_id="c1", resource_id="r1", resource_owner_display="J. Lemaire",
                                            is_mine=False),
                               f24.item_row(collection_id="c1", resource_id="r9", resource_owner="abel",
                                            resource_owner_display=None, is_mine=False),
                               f24.item_row(collection_id="c2", resource_id="r1")],
                        resources=[f24.resource_row(id="r1", name="Export_B1", version=3, sha256="0123456789abcdef" * 4,
                                                    updated_at="2026-12-01T14:32:00")])
    rows = cm.manage_rows(snap, "c1")
    assert [(r.resource_id, r.name, r.author) for r in rows] == [("r1", "Export_B1", "J. Lemaire"), ("r9", None, "abel")]
    assert (rows[0].version, rows[0].date, rows[0].sha_short) == (3, "01/12/2026 14:32", "0123456789ab")
    assert (rows[1].version, rows[1].date, rows[1].sha_short) == (None, "", "")
