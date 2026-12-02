"""Bridge 2.4 (collections, PR A, tâche 2) : lecture et écriture des
collections Processing (migration 629), refus classés par HINT."""
from __future__ import annotations

import pytest

from constructel_bridge import bridge_collections_sql as sql
from constructel_bridge import bridge_collections_store as store
from constructel_bridge_tests import fakes24 as f24


def test_snapshot_lu_par_nom_de_colonne_dans_n_importe_quel_ordre():
    row = dict(reversed(list(f24.collection(id="c1", name="Outils GoFiber", reader_count=None).items())))
    conn = f24.FakeConn({sql.FN["collections_visible"]: [row], sql.FN["collection_items"]: [],
                         sql.FN["resources_visible"]: [f24.resource(id="r1", collection_ids=["c1"])]})
    snap = store.read_snapshot(conn)
    assert snap.collections[0].name == "Outils GoFiber" and snap.collections[0].reader_count is None
    assert snap.resources[0].collection_ids == ("c1",)
    assert snap.items == ()


def test_types_des_lignes():
    c = f24.collection_row(version="3", share_project=1, item_count=None)
    assert (c.version, c.share_project, c.item_count) == (3, True, 0)
    r = f24.resource_row(collection_ids=None, updated_by_user_id=None)
    assert r.collection_ids == () and r.updated_by_user_id is None
    i = f24.item_row(widened=None)
    assert i.widened is None and i.operant is True


def test_colonne_absente_lecture_neutre():
    row = f24.collection()
    row.pop("can_add")
    logs = []
    conn = f24.FakeConn({sql.FN["collections_visible"]: [row]})
    assert store.read_snapshot(conn, log=logs.append) is None
    assert any("can_add" in m for m in logs)


def test_connexion_perdue_relevee_erreur_sql_neutre():
    with pytest.raises(f24.LostError):
        store.read_snapshot(f24.FakeConn({sql.FN["collections_visible"]: f24.LostError()}))
    assert store.read_snapshot(f24.FakeConn({sql.FN["collections_visible"]: f24.PgError("42883")})) is None


def test_capacites_lues_par_la_requete_de_detection():
    rows = [("s", "signature", True)] + [("f", n, True) for n in sql.FN.values()]
    conn = f24.FakeConn({"bridge:collections_caps": rows})
    assert store.read_caps(conn).manage
    assert conn.calls[0][1] == sql.detect_params()
    assert store.read_caps(f24.FakeConn({"bridge:collections_caps": f24.PgError("42501")})) == sql.NO_COLLECTION_CAPS
    with pytest.raises(f24.LostError):
        store.read_caps(f24.FakeConn({"bridge:collections_caps": f24.LostError()}))


def test_fetch_principal_en_tete_et_octets():
    conn = f24.FakeConn({sql.FN["resource_fetch"]: [
        {"version": 3, "sha256": "a" * 64, "path": "style/b1.qml", "content": b"<qml/>"},
        {"version": 3, "sha256": "a" * 64, "path": "script.py", "content": memoryview(b"x = 1\n")}]})
    assert store.fetch_resource(conn, "r1") == store.FetchResult(3, "a" * 64,
        (("script.py", b"x = 1\n"), ("style/b1.qml", b"<qml/>")))
    assert store.fetch_resource(f24.FakeConn({}), "r1") is None


def test_membres():
    conn = f24.FakeConn({sql.FN["members_list"]: [
        {"username": "jlemaire", "display_name": "J. Lemaire", "unit": "SIG", "role": "contributor", "operant": True}]})
    assert store.members_list(conn, "c1") == [store.MemberRow("jlemaire", "J. Lemaire", "SIG", "contributor", True)]
    assert store.members_list(f24.FakeConn({sql.FN["members_list"]: f24.PgError("42501")}), "c1") is None


def test_save_parametres_dans_l_ordre_du_contrat():
    conn = f24.FakeConn({sql.FN["resource_save"]: [{"saved_id": "r1", "saved_version": 1, "saved_sha256": "b" * 64}]})
    out = store.save_resource(conn, store.SaveRequest(None, "Export B1", "script", b"x", None,
                                                      (("a.svg", b"<svg/>"),), None, "c1"))
    assert out.status == "ok" and out.value == ("r1", 1, "b" * 64)
    query, params = conn.calls[-1]
    assert query == sql.SAVE_QUERY
    assert (params[0], params[1], params[2], params[5], params[7], params[8]) == (None, "Export B1", "script", ["a.svg"], None, "c1")
    raw = lambda b: bytes(getattr(b, "adapted", b))   # psycopg2.Binary ou octets
    assert len(params) == 9 and raw(params[3]) == b"x" and [raw(b) for b in params[6]] == [b"<svg/>"]


def test_creation_de_collection():
    conn = f24.FakeConn({sql.FN["collection_create"]: [{"collection_id": "c9", "collection_version": 1}]})
    out = store.create_collection(conn, "Mes brouillons", "", "p1", True)
    assert out.status == "ok" and out.value == ("c9", 1)
    assert conn.calls[-1][1] == ("Mes brouillons", "", "p1", True)


@pytest.mark.parametrize("code,hint,status", [
    ("42501", "PRES_NOT_CONTRIBUTOR", "not_contributor"), ("42501", "PRES_COLL_NOT_FOUND", "gone"),
    ("42501", "QGISP_NOT_NOMINATIVE", "nominative"), ("23514", "PRES_NOT_ELIGIBLE", "ineligible"),
    ("42501", "INCONNU", "denied"), ("FP409", "", "conflict"), ("54000", "PRES_TOO_LARGE", "too_large"),
    ("22023", "", "invalid"), ("XX000", "", "error")])
def test_classement_des_refus(code, hint, status):
    out = store.classify(f24.PgError(code, hint=hint, message="permission denied for function x"))
    assert out.status == status and out.hint == hint


def test_nom_existant_detail_id_version():
    out = store.classify(f24.PgError("FP409", hint="PRES_NAME_EXISTS", detail="id 06290000-0000-4000-8000-000000000603, version 3"))
    assert out.status == "name_taken" and out.value == ("06290000-0000-4000-8000-000000000603", 3)


def test_non_eligibles_compte():
    out = store.classify(f24.PgError("23514", hint="PRES_NOT_ELIGIBLE",
                                     message="membres de la collection Processing refuses : 2 personne(s) non eligible(s)"))
    assert out.count == 2


def test_ecriture_ne_leve_jamais():
    conn = f24.FakeConn({sql.FN["item_add"]: f24.LostError()})
    assert store.item_add(conn, "c1", "r1").status == "error"


def test_apply_steps_s_arrete_au_premier_refus():
    conn = f24.FakeConn({sql.FN["collection_set_share_project"]: [{"r": True}],
                         sql.FN["members_set"]: f24.PgError("23514", hint="PRES_NOT_ELIGIBLE", message="refus : 2 personne(s)")})
    out = store.apply_steps(conn, [(store.set_share_project, ("c1", True)), (store.members_set, ("c1", ["a"], "reader")),
                                   (store.members_remove, ("c1", ["b"]))])
    assert (out.status, out.value, out.count) == ("ineligible", 1, 2)
    assert not any(sql.FN["members_remove"] in q for q, _ in conn.calls)


def test_apply_steps_tout_reussi():
    conn = f24.FakeConn({})
    out = store.apply_steps(conn, [(store.leave, ("c1",)), (store.item_remove, ("c1", "r1"))])
    assert (out.status, out.value) == ("ok", 2)


def test_revue_uuid_tableau_lu_en_texte_par_psycopg2():
    # psycopg2 n'a pas de conversion pour uuid[] : la valeur arrive en littéral texte.
    assert f24.resource_row(collection_ids="{3f25aa00-0000-4000-8000-000000000001,9a000000-0000-4000-8000-000000000002}").collection_ids == (
        "3f25aa00-0000-4000-8000-000000000001", "9a000000-0000-4000-8000-000000000002")
    assert f24.resource_row(collection_ids="{}").collection_ids == ()
    assert f24.resource_row(collection_ids=["a", "b"]).collection_ids == ("a", "b")


@pytest.mark.parametrize("answer", [f24.PgError("57014", message="statement timeout"),
                                   [{"version": 2, "path": "script.py", "content": b"x = 2"}]])
def test_fetch_en_echec_ne_signifie_pas_ressource_disparue(answer):
    conn = f24.FakeConn({sql.FN["resource_fetch"]: answer})
    with pytest.raises(store.ResourceFetchError):
        store.fetch_resource(conn, "r1")
