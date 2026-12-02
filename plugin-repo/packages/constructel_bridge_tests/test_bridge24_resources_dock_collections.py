"""Bridge 2.4 (collections, PR C, tâche 15) : dock « Ressources Constructel »
groupé par collection (spec Collections § 6.6) — modèle sans Qt (groupes,
lignes, actions) et vue sur les doublures (en-tête ⚙, menu contextuel, badge
« visibilité élargie », « + Nouvelle collection »)."""
from __future__ import annotations

from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_resources_model as rm
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.fakes_widgets import _ToolButton
from constructel_bridge_tests.test_bridge23_resources_dock import dock  # noqa: F401 -- fixture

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

CATALOGUE = rm.GroupInput("catalogue", "", (rm.ResourceRow(
    key="catalogue:atlas", kind="script", name="Atlas", detail="1.0", state="ok", reason="", kept_version="",
    duplicate_of=(), algorithm_ids=("constructel:atlas",), algorithm_names=("Atlas",), description="",
    source_id="atlas", sha256="0" * 64, path=""),))


def index_with(r1_in=()):
    return index(entries=[entry("r1", collection_ids=r1_in)],
                 collections=[coll(c, f"Collection {c}") for c in r1_in],
                 items=[it(c, "r1") for c in r1_in])


def shared(idx, loads=None, pending=frozenset(), altered=None, opened=None, root=""):
    return rm.shared_groups(idx, loads or {}, pending, altered or {}, opened, root)


def test_ordre_rattachee_au_projet_ouvert_en_tete():
    groups = rm.build_groups([CATALOGUE] + shared(INDEX_3_COLLECTIONS, opened="Tracé Ixelles"))
    assert [(g.key, g.title_param) for g in groups][:3] == [("catalogue", ""), ("collection_attached", "Tracé Ixelles"),
                                                          ("collection", "Mes brouillons")]
    assert [g.title_param for g in groups] == ["", "Tracé Ixelles", "Mes brouillons", "Outils GoFiber"]
    assert rm.GROUP_ORDER == ("catalogue", "collection_attached", "collection", "mine")


def test_rattachee_mais_projet_non_ouvert_triee_par_nom():
    groups = rm.build_groups(shared(INDEX_3_COLLECTIONS, opened=None))
    assert [(g.key, g.title_param) for g in groups] == [
        ("collection", "Mes brouillons"), ("collection", "Outils GoFiber"), ("collection", "Tracé Ixelles")]


def test_meme_ressource_dans_deux_collections():
    groups = rm.build_groups(shared(index_with(r1_in=("c1", "c2"))))
    assert [g.collection_id for g in groups if any(r.resource_id == "r1" for r in g.rows)] == ["c1", "c2"]
    rows = [r for g in groups for r in g.rows]
    assert {r.key for r in rows} == {"shared:r1"} and {r.collection_id for r in rows} == {"c1", "c2"}


def test_parts_et_identifiant_de_collection():
    groups = rm.build_groups(shared(index(entries=[entry("r1")], collections=[coll("c1", "GoFiber",
                                                                                    projet_id="p", projet_code="GOFIBER", share_project=True)],
                                          items=[it("c1", "r1")])))
    assert groups[0].collection_id == "c1" and groups[0].parts == (("coll.vis_projet_all", {"code": "GOFIBER"}),)
    assert groups[0].role == "reader"


def test_collection_vide_proprietaire_gardee_lecteur_masquee():
    idx = index(collections=[coll("c1", "A moi", role="owner"), coll("c2", "Contrib", role="contributor"),
                             coll("c3", "Lue", role="reader"), coll("c4", "Projet", role=None)])
    assert [g.title_param for g in rm.build_groups(shared(idx))] == ["A moi", "Contrib"]


def test_item_non_operant_d_autrui_masque_le_mien_garde():
    idx = index(entries=[entry("r1"), entry("r2", is_owner=True)], collections=[coll("c1", "C")],
                items=[it("c1", "r1", operant=False), it("c1", "r2", operant=False, is_mine=True)])
    groups = rm.build_groups(shared(idx))
    assert [r.resource_id for g in groups for r in g.rows] == ["r2"]


def test_mes_ressources_hors_collection():
    idx = index(entries=[entry("r1", is_owner=True), entry("r2", is_owner=True, collection_ids=["c1"]),
                         entry("r3", is_owner=False), entry("r4", is_owner=True, collection_ids=["c-invisible"])],
                collections=[coll("c1", "C")], items=[it("c1", "r2", is_mine=True)])
    groups = rm.build_groups(shared(idx))
    mine = [g for g in groups if g.key == "mine"]
    assert len(mine) == 1 and [r.resource_id for r in mine[0].rows] == ["r1", "r4"]
    assert all(r.is_mine and r.origin == "shared" for r in mine[0].rows)


def test_ligne_partagee_detail_et_chemin(tmp_path):
    idx = index(entries=[entry("r1", owner_display="J. Lemaire", version=3)], collections=[coll("c1", "C")],
                items=[it("c1", "r1")])
    loads = {"shared:r1": cat.CollectionLoad(("constructel:rabc_x",), ("X",), ())}
    group = rm.build_groups(shared(idx, loads=loads, root=str(tmp_path)))[0]
    row = group.rows[0]
    assert (row.detail, row.algorithm_ids, row.algorithm_names) == ("v3 · J. Lemaire", ("constructel:rabc_x",), ("X",))
    assert row.path == str(tmp_path / "r1" / SHA[:16]) and row.trust == "trusted" and row.state == "ok"
    assert row.owner_display == "J. Lemaire" and row.origin == "shared" and row.source_id == "r1"


def test_etat_a_approuver_et_badge_elargi_pour_moi_seulement():
    idx = index(entries=[entry("r1"), entry("r2", is_owner=True), entry("r3")], collections=[coll("c1", "C")],
                items=[it("c1", "r1", widened=True), it("c1", "r2", is_mine=True, widened=True),
                       it("c1", "r3")])
    rows = {r.resource_id: r for r in rm.build_groups(shared(idx, pending=frozenset({"r1"})))[0].rows}
    assert (rows["r1"].state, rows["r1"].trust, rows["r1"].widened) == ("pending", "pending", False)
    assert (rows["r2"].widened, rows["r2"].is_mine) == (True, True)
    assert rows["r3"].widened is False


def test_etats_indisponibles():
    idx = index(entries=[entry("r1"), entry("r2", state="unavailable", reason="offline_missing", local_sha=""),
                         entry("r3", state="unavailable", reason="hash", local_sha=""),
                         entry("r4"), entry("r5", reason="hash")],
                collections=[coll("c1", "C")], items=[it("c1", r) for r in ("r1", "r2", "r3", "r4", "r5")])
    loads = {"shared:r4": cat.CollectionLoad((), (), ("boom",))}
    rows = {r.resource_id: r for r in rm.build_groups(shared(idx, loads=loads, altered={"r1": "altered"}))[0].rows}
    assert (rows["r1"].state, rows["r1"].reason) == ("unavailable", "altered")
    assert (rows["r2"].state, rows["r2"].reason) == ("unavailable", "offline_missing")
    assert (rows["r3"].state, rows["r3"].reason) == ("unavailable", "hash")
    assert (rows["r4"].state, rows["r4"].reason) == ("unavailable", "load_error")
    assert (rows["r5"].state, rows["r5"].reason, rows["r5"].kept_version) == ("kept_previous", "hash", "v3")


def test_sans_index_aucun_groupe():
    assert shared(None) == []


def row(origin="shared", is_mine=False, widened=False, collection_id="", trust=""):
    return rm.ResourceRow(key="shared:r1", kind="script", name="R1", detail="", state="ok", reason="",
                          kept_version="", duplicate_of=(), algorithm_ids=(), algorithm_names=(), description="",
                          source_id="r1", sha256=SHA, path="", origin=origin, resource_id="r1",
                          collection_id=collection_id, is_mine=is_mine, widened=widened, trust=trust)


def group(key, role="", collection_id="c1"):
    return rm.DockGroup(key, "G", (), collection_id=collection_id if key.startswith("collection") else "",
                        role=role)


def test_actions_de_ligne_et_d_en_tete():
    assert rm.row_actions(row(origin="shared", is_mine=True, widened=True, collection_id="c1"), group("collection")) == \
        ("run", "view_code", "details", "update", "add_to_collection", "delete_resource", "remove_from_collection",
         "acknowledge")
    assert rm.group_actions(group("mine")) == ("add_file", "new_collection")
    assert rm.group_actions(group("collection")) == ("manage", "new_collection")
    assert rm.group_actions(group("collection_attached")) == ("manage", "new_collection")
    assert rm.group_actions(group("catalogue")) == ()


def test_actions_selon_le_role():
    assert rm.row_actions(row(origin="catalogue"), group("catalogue")) == ("run", "view_code", "details")
    assert rm.row_actions(row(collection_id="c1"), group("collection", role="reader")) == ("run", "view_code", "details")
    assert rm.row_actions(row(collection_id="c1"), group("collection", role="owner")) == \
        ("run", "view_code", "details", "remove_from_collection")
    assert rm.row_actions(row(is_mine=True), group("mine")) == \
        ("run", "view_code", "details", "update", "add_to_collection", "delete_resource")


def test_recherche_traverse_les_collections():
    idx = index(entries=[entry("r1", name="Export B1", owner_display="J. Lemaire"), entry("r2", name="Contrôle")],
                collections=[coll("c1", "A"), coll("c2", "B")],
                items=[it("c1", "r1"), it("c2", "r1"), it("c2", "r2")])
    groups = rm.build_groups(shared(idx))
    found = rm.filter_rows(groups, "export")
    assert [(g.title_param, [r.resource_id for r in g.rows]) for g in found] == [("A", ["r1"]), ("B", ["r1"])]
    assert found[0].collection_id == "c1" and found[0].parts == groups[0].parts
    assert [g.title_param for g in rm.filter_rows(groups, "lemaire")] == ["A", "B"]


# -- vue ------------------------------------------------------------------------------------

def make(dock):
    calls = []
    d = dock.ResourcesDock(None, lambda: calls.append("refresh"), lambda r, alg: calls.append(("run", r.key, alg)),
                           lambda key, r, g: calls.append((key, r.key if r is not None else None,
                                                           g.collection_id if g is not None else None)))
    return d, calls


def view(dock, groups, can_create=True):
    return dock.DockView(groups=tuple(groups), status_key="res.status_read", status_params={"date": "x"},
                         syncing=False, rs_available=False, can_create=can_create)


def coll_group(rows=(), key="collection", role="owner", cid="c1"):
    return rm.DockGroup(key, "Outils GoFiber", tuple(rows), collection_id=cid,
                        parts=(("coll.vis_projet_all", {"code": "GOFIBER"}),), role=role)


def test_vue_menu_contextuel_et_engrenage(dock):
    d, calls = make(dock)
    mine_row = row(is_mine=True, widened=True, collection_id="c1")
    g = coll_group([mine_row])
    d.render(view(dock, [g]))
    top = d._tree.topLevelItem(0)
    assert top.text(0) == "Outils GoFiber · " + dock.tr("coll.vis_projet_all", code="GOFIBER")
    gear = d._tree.itemWidget(top, 3)
    assert isinstance(gear, _ToolButton) and gear.toolTip() == dock.tr("res.manage_collection")
    gear.clicked.emit()
    assert calls[-1] == ("manage", None, "c1")
    menu = d.context_menu_for(top)
    assert [a.text for a in menu.actions] == [dock.tr("menu.coll_manage"), dock.tr("menu.coll_new")]
    menu.actions[1].triggered.emit(False)
    assert calls[-1] == ("new_collection", None, "c1")
    menu = d.context_menu_for(top.child(0))
    assert [a.text for a in menu.actions] == [
        dock.tr("res.run"), dock.tr("res.view_code"), dock.tr("res.details"), dock.tr("menu.coll_update"),
        dock.tr("menu.coll_add"), dock.tr("res.delete_resource"), dock.tr("res.remove_from_collection"),
        dock.tr("res.acknowledge")]
    menu.actions[6].triggered.emit(False)
    menu.actions[7].triggered.emit(False)
    assert calls[-2:] == [("remove_from_collection", "shared:r1", "c1"), ("acknowledge", "shared:r1", "c1")]
    assert dock.tr("res.badge_widened") in top.child(0).text(2)


def test_vue_charge_utile_par_cle_chaine(dock):
    d, _ = make(dock)
    d.render(view(dock, [coll_group([row(collection_id="c1")])]))
    top = d._tree.topLevelItem(0)
    assert isinstance(top.data(0, 0), str) and isinstance(top.child(0).data(0, 0), str)
    assert d.context_menu_for(None) is None


def test_vue_menu_plus_reprend_les_actions_sans_executer(dock):
    d, calls = make(dock)
    d.render(view(dock, [coll_group([row(is_mine=True, collection_id="c1")])]))
    cell = d._tree.itemWidget(d._tree.topLevelItem(0).child(0), 3)
    more = [w for w in cell.layout.items if isinstance(w, _ToolButton)][1]
    assert dock.tr("res.run") not in [a.text for a in more.menu.actions]
    assert dock.tr("menu.coll_update") in [a.text for a in more.menu.actions]


def test_vue_ligne_a_approuver_executable(dock):
    d, calls = make(dock)
    pending = rm.ResourceRow(**{**row(collection_id="c1").__dict__, "state": "pending", "trust": "pending"})
    d.render(view(dock, [coll_group([pending])]))
    item = d._tree.topLevelItem(0).child(0)
    run = [w for w in d._tree.itemWidget(item, 3).layout.items if isinstance(w, _ToolButton)][0]
    assert run.isEnabled() and item.text(2) == dock.tr("res.state_pending")
    run.clicked.emit()
    assert calls[-1] == ("run", "shared:r1", None)


def test_vue_mes_ressources_et_bouton_nouvelle_collection(dock):
    d, calls = make(dock)
    d.render(view(dock, [rm.DockGroup("mine", "", (row(is_mine=True),))], can_create=True))
    top = d._tree.topLevelItem(0)
    assert top.text(0) == dock.tr("res.group_mine") and d._tree.itemWidget(top, 3) is None
    assert d._new_collection.isVisible() and d._new_collection.text() == dock.tr("res.new_collection")
    d._new_collection.clicked.emit()
    assert calls[-1] == ("new_collection", None, None)
    menu = d.context_menu_for(top)
    assert [a.text for a in menu.actions] == [dock.tr("res.add_file"), dock.tr("menu.coll_new")]
    d.render(view(dock, [], can_create=False))
    assert not d._new_collection.isVisible()


def test_vue_engrenage_absent_du_catalogue(dock):
    d, _ = make(dock)
    d.render(view(dock, [rm.DockGroup("catalogue", "", (row(origin="catalogue"),))]))
    top = d._tree.topLevelItem(0)
    assert d._tree.itemWidget(top, 3) is None and d.context_menu_for(top) is None


def test_details_d_une_ressource_partagee_source_auteur_et_script(dock, tmp_path):
    (tmp_path / "script.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "styles").mkdir()
    (tmp_path / "styles" / "a.qml").write_text("<qgis/>", encoding="utf-8")
    shared_row = rm.ResourceRow(**{**row(collection_id="c1").__dict__, "path": str(tmp_path),
                                   "owner_display": "J. Lemaire"})
    dialog = dock.ResourceDetailsDialog(None, shared_row, source="Outils GoFiber", author="J. Lemaire")
    assert (dialog._source_label.text(), dialog._author_label.text()) == ("Outils GoFiber", "J. Lemaire")
    assert dialog._code.toPlainText() == "x = 1\n"
