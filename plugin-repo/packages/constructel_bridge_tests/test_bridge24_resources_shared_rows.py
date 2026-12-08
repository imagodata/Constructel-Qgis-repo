"""Bridge 2.4 (collections, PR C, tâche 15) : lignes des ressources partagées
par collection (spec Collections § 6.6), modèle sans Qt. 2.4.2 : le dock est
retiré ; ces lignes servent aux annonces (à approuver, visibilité élargie) et
au journal des états. Groupes ordonnés, recherche et actions du dock sont
retirés avec lui."""
from __future__ import annotations

from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_resources_model as rm
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24

SHA = "b" * 64


def entry(rid, name=None, kind="script", is_owner=False, collection_ids=(), owner_display="J. Lemaire",
          version=3, state="ok", reason="", local_sha=SHA):
    row = f24.resource_row(id=rid, name=name or rid.upper(), kind=kind, is_owner=is_owner,
                           collection_ids=list(collection_ids), owner_display=owner_display, version=version,
                           sha256=SHA)
    return sh.SharedEntry(row, local_sha, False, state, reason)


def coll(cid, name, role="reader", attached=None, **kw):
    return f24.collection_row(id=cid, name=name, my_role=role, attached_qgis_project=attached, **kw)


def it(cid, rid, operant=True, is_mine=False, widened=None):
    return f24.item_row(collection_id=cid, resource_id=rid, operant=operant, is_mine=is_mine, widened=widened)


def index(entries=(), collections=(), items=()):
    return sh.SharedIndex("2026-12-02T10:00:00+01:00", "moi", tuple(entries), tuple(collections), tuple(items))


INDEX_3_COLLECTIONS = index(
    entries=[entry("r1", collection_ids=["c1"]), entry("r2", collection_ids=["c2"]),
             entry("r3", collection_ids=["c3"])],
    collections=[coll("c3", "Outils GoFiber"), coll("c2", "Mes brouillons"),
                 coll("c1", "Tracé Ixelles", attached="Tracé Ixelles")],
    items=[it("c1", "r1"), it("c2", "r2"), it("c3", "r3")])

def index_with(r1_in=()):
    return index(entries=[entry("r1", collection_ids=r1_in)],
                 collections=[coll(c, f"Collection {c}") for c in r1_in],
                 items=[it(c, "r1") for c in r1_in])


def shared(idx, loads=None, pending=frozenset(), altered=None, root=""):
    return rm.shared_groups(idx, loads or {}, pending, altered or {}, root)


def filled(groups):
    """Groupes non vides (le groupe « mine » est toujours rendu, même vide)."""
    return [g for g in groups if g.rows]


def test_collections_triees_par_nom_sans_groupe_rattache():
    groups = shared(INDEX_3_COLLECTIONS)
    assert [(g.key, g.title_param) for g in groups] == [
        ("collection", "Mes brouillons"), ("collection", "Outils GoFiber"), ("collection", "Tracé Ixelles"),
        ("mine", "")]


def test_meme_ressource_dans_deux_collections():
    groups = filled(shared(index_with(r1_in=("c1", "c2"))))
    assert [g.collection_id for g in groups if any(r.resource_id == "r1" for r in g.rows)] == ["c1", "c2"]
    rows = [r for g in groups for r in g.rows]
    assert {r.key for r in rows} == {"shared:r1"} and {r.collection_id for r in rows} == {"c1", "c2"}


def test_parts_et_identifiant_de_collection():
    groups = shared(index(entries=[entry("r1")], collections=[coll("c1", "GoFiber", projet_id="p",
                                                                   projet_code="GOFIBER", share_project=True)],
                          items=[it("c1", "r1")]))
    assert groups[0].collection_id == "c1" and groups[0].parts == (("coll.vis_projet_all", {"code": "GOFIBER"}),)
    assert groups[0].role == "reader"


def test_item_non_operant_d_autrui_masque_le_mien_garde():
    idx = index(entries=[entry("r1"), entry("r2", is_owner=True)], collections=[coll("c1", "C")],
                items=[it("c1", "r1", operant=False), it("c1", "r2", operant=False, is_mine=True)])
    assert [r.resource_id for g in shared(idx) for r in g.rows] == ["r2"]


def test_mes_ressources_hors_collection():
    idx = index(entries=[entry("r1", is_owner=True), entry("r2", is_owner=True, collection_ids=["c1"]),
                         entry("r3", is_owner=False), entry("r4", is_owner=True, collection_ids=["c-invisible"])],
                collections=[coll("c1", "C")], items=[it("c1", "r2", is_mine=True)])
    mine = [g for g in shared(idx) if g.key == "mine"]
    assert len(mine) == 1 and [r.resource_id for r in mine[0].rows] == ["r1", "r4"]
    assert all(r.is_mine and r.origin == "shared" for r in mine[0].rows)


def test_ligne_partagee_detail_et_chemin(tmp_path):
    idx = index(entries=[entry("r1", owner_display="J. Lemaire", version=3)], collections=[coll("c1", "C")],
                items=[it("c1", "r1")])
    loads = {"shared:r1": cat.CollectionLoad(("constructel:rabc_x",), ("X",), ())}
    row = shared(idx, loads=loads, root=str(tmp_path))[0].rows[0]
    assert (row.detail, row.algorithm_ids, row.algorithm_names) == ("v3 · J. Lemaire", ("constructel:rabc_x",), ("X",))
    assert row.path == str(tmp_path / "r1" / SHA[:16]) and row.trust == "trusted" and row.state == "ok"
    assert row.owner_display == "J. Lemaire" and row.origin == "shared" and row.source_id == "r1"


def test_etat_a_approuver_et_badge_elargi_pour_moi_seulement():
    idx = index(entries=[entry("r1"), entry("r2", is_owner=True), entry("r3")], collections=[coll("c1", "C")],
                items=[it("c1", "r1", widened=True), it("c1", "r2", is_mine=True, widened=True),
                       it("c1", "r3")])
    rows = {r.resource_id: r for r in shared(idx, pending=frozenset({"r1"}))[0].rows}
    assert (rows["r1"].state, rows["r1"].trust, rows["r1"].widened) == ("pending", "pending", False)
    assert (rows["r2"].widened, rows["r2"].is_mine) == (True, True)
    assert rows["r3"].widened is False


def test_etats_indisponibles():
    idx = index(entries=[entry("r1"), entry("r2", state="unavailable", reason="offline_missing", local_sha=""),
                         entry("r3", state="unavailable", reason="hash", local_sha=""),
                         entry("r4"), entry("r5", reason="hash")],
                collections=[coll("c1", "C")], items=[it("c1", r) for r in ("r1", "r2", "r3", "r4", "r5")])
    loads = {"shared:r4": cat.CollectionLoad((), (), ("boom",))}
    rows = {r.resource_id: r for r in shared(idx, loads=loads, altered={"r1": "altered"})[0].rows}
    assert (rows["r1"].state, rows["r1"].reason) == ("unavailable", "altered")
    assert (rows["r2"].state, rows["r2"].reason) == ("unavailable", "offline_missing")
    assert (rows["r3"].state, rows["r3"].reason) == ("unavailable", "hash")
    assert (rows["r4"].state, rows["r4"].reason) == ("unavailable", "load_error")
    assert (rows["r5"].state, rows["r5"].reason, rows["r5"].kept_version) == ("kept_previous", "hash", "v3")


def test_sans_index_aucun_groupe():
    assert shared(None) == []
