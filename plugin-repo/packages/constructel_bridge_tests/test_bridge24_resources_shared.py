"""Bridge 2.4 (collections, PR C, tâche 13) : copie locale vérifiée des
ressources partagées, index hors connexion, confiance par version (spec
Ressources § 8.5, § 8.6 ; contrat 629 : updated_by_user_id / session_user_id)."""
from __future__ import annotations

import pytest

from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24

RID = "06290000-0000-4000-8000-000000000603"
RID2 = "06290000-0000-4000-8000-000000000604"
SCRIPT = b"x = 1\n"
SHA = pub.resource_digest({"script.py": SCRIPT})
MODEL = b"<model/>\n"
MODEL_SHA = pub.resource_digest({"model.model3": MODEL})


def fetched(content=SCRIPT, version=1, name="script.py", extra=()):
    files = ((name, content),) + tuple(extra)
    return store.FetchResult(version, pub.resource_digest(dict(files)), files)


def row(**kw):
    base = dict(id=RID, version=1, sha256=SHA, updated_by_user_id="u-autre", session_user_id="u-moi",
                is_owner=False, owner="jlemaire")
    base.update(kw)
    return f24.resource_row(**base)


def test_racine_et_fichier_principal(tmp_path):
    assert sh.shared_root(str(tmp_path)) == tmp_path / "constructel_bridge" / "resources" / "shared"
    assert (sh.main_name("script"), sh.main_name("model")) == ("script.py", "model.model3")


def test_copie_ecrite_et_verifiee(tmp_path):
    path = sh.write_copy(tmp_path, RID, store.FetchResult(1, SHA, (("script.py", SCRIPT),)))
    assert path == tmp_path / RID / SHA[:16] and (path / "script.py").read_bytes() == SCRIPT
    assert cat.verified_copy(tmp_path, RID, SHA) == path


def test_joints_poses_a_cote_du_script(tmp_path):
    result = fetched(extra=(("styles/a.qml", b"<qgis/>"),))
    path = sh.write_copy(tmp_path, RID, result)
    assert (path / "styles" / "a.qml").read_bytes() == b"<qgis/>"


def test_empreinte_non_conforme_rien_ecrit(tmp_path):
    with pytest.raises(cat.CatalogueError) as err:
        sh.write_copy(tmp_path, RID, store.FetchResult(1, "0" * 64, (("script.py", SCRIPT),)))
    assert err.value.code == "hash_mismatch"
    assert not (tmp_path / RID).exists() and not any((tmp_path / cat.STAGING).iterdir())


@pytest.mark.parametrize("bad", ["../x.svg", "/abs.svg", "a\\b.svg", "c:x.svg", "__pycache__/x.svg"])
def test_chemin_piege_refuse(tmp_path, bad):
    files = (("script.py", SCRIPT), (bad, b""))
    with pytest.raises(cat.CatalogueError) as err:
        sh.write_copy(tmp_path, RID, store.FetchResult(1, pub.resource_digest(dict(files)), files))
    assert err.value.code == "unsafe"
    assert not (tmp_path / RID).exists() and not (tmp_path.parent / "x.svg").exists()


def test_identifiant_piege_refuse(tmp_path):
    with pytest.raises(cat.CatalogueError):
        sh.write_copy(tmp_path, "../evil", fetched())


def test_version_changee_entre_liste_et_fetch(tmp_path):
    listed = row(version=1, sha256="1" * 64)
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[listed]), lambda rid: fetched(version=2),
                            None, "t", "moi")
    entry = result.index.entries[0]
    assert (entry.local_sha, entry.row.version, entry.row.sha256, entry.trusted_self) == (SHA, 2, SHA, False)
    assert sh.trust_state(entry, "1" * 64) == "pending"
    assert result.keep == {RID: SHA}


def test_version_changee_meme_par_moi_reste_a_approuver(tmp_path):
    listed = row(version=1, sha256="1" * 64, updated_by_user_id="u-moi")
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[listed]), lambda rid: fetched(version=2),
                            None, "t", "moi")
    assert result.index.entries[0].trusted_self is False


def test_ressource_disparue_entre_liste_et_fetch(tmp_path):
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row()]), lambda rid: None, None, "t", "moi")
    assert result.index.entries == () and result.keep == {}


def test_empreinte_inchangee_aucun_fetch(tmp_path):
    sh.write_copy(tmp_path, RID, fetched())
    calls = []
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row()]), lambda rid: calls.append(rid), None,
                            "t", "moi")
    assert calls == [] and result.index.entries[0].state == "ok"
    assert result.index.entries[0].local_sha == SHA


def test_copie_alteree_refetchee(tmp_path):
    path = sh.write_copy(tmp_path, RID, fetched())
    (path / "script.py").write_bytes(b"x = 2\n")
    calls = []

    def fetch(rid):
        calls.append(rid)
        return fetched()

    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row()]), fetch, None, "t", "moi")
    assert calls == [RID] and (path / "script.py").read_bytes() == SCRIPT
    assert result.index.entries[0].state == "ok"


def test_ma_version_de_confiance_d_office(tmp_path):
    mine = row(updated_by_user_id="u-moi", session_user_id="u-moi", is_owner=True)
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[mine]), lambda rid: fetched(), None, "t", "moi")
    assert result.index.entries[0].trusted_self is True


def test_auteur_inconnu_jamais_de_confiance_d_office(tmp_path):
    unknown = row(updated_by_user_id=None, session_user_id=None)
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[unknown]), lambda rid: fetched(), None, "t", "moi")
    assert result.index.entries[0].trusted_self is False


def test_echec_d_ecriture_copie_precedente_gardee(tmp_path):
    first = sh.sync_shared(tmp_path, f24.snapshot(resources=[row()]), lambda rid: fetched(), None, "t1", "moi")
    v2 = fetched(content=b"x = 2\n", version=2)
    bad = store.FetchResult(2, v2.sha256, (("script.py", b"x = 3\n"),))   # contenu non conforme
    listed = row(version=2, sha256=v2.sha256)
    second = sh.sync_shared(tmp_path, f24.snapshot(resources=[listed]), lambda rid: bad, first.index, "t2", "moi")
    entry = second.index.entries[0]
    assert (entry.state, entry.reason, entry.local_sha, entry.row.version) == ("ok", "hash", SHA, 1)
    assert second.keep == {RID: SHA}


def test_echec_sans_copie_precedente_indisponible(tmp_path):
    bad = store.FetchResult(1, SHA, (("script.py", b"autre"),))
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row()]), lambda rid: bad, None, "t", "moi")
    entry = result.index.entries[0]
    assert (entry.state, entry.reason, entry.local_sha) == ("unavailable", "hash", "")
    assert result.keep == {}


def test_fetch_en_erreur_n_arrete_pas_les_autres(tmp_path):
    def fetch(rid):
        if rid == RID:
            raise RuntimeError("connexion perdue")
        return fetched(content=b"y = 1\n")

    other = row(id=RID2, sha256=pub.resource_digest({"script.py": b"y = 1\n"}))
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row(), other]), fetch, None, "t", "moi")
    states = {e.row.id: (e.state, e.reason) for e in result.index.entries}
    assert states == {RID: ("unavailable", "offline_missing"), RID2: ("ok", "")}


def test_index_ecrit_relu_et_login(tmp_path):
    coll = f24.collection_row(id="c1", name="Outils GoFiber")
    item = f24.item_row(collection_id="c1", resource_id=RID, widened=True)
    snap = f24.snapshot(collections=[coll], items=[item], resources=[row(collection_ids=["c1"])])
    result = sh.sync_shared(tmp_path, snap, lambda rid: fetched(), None, "2026-12-02T10:00:00+01:00", "jdupont")
    again = sh.read_shared_index(tmp_path)
    assert again == result.index
    assert (again.login, again.read_at) == ("jdupont", "2026-12-02T10:00:00+01:00")
    assert again.collections == (coll,) and again.items == (item,)
    assert again.entries[0].row.collection_ids == ("c1",)


@pytest.mark.parametrize("text", ["{", "[]", '{"format": 99}', '{"format": 1, "entries": "x"}'])
def test_index_illisible_vaut_jamais_lu(tmp_path, text):
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / "index.json").write_text(text, encoding="utf-8")
    assert sh.read_shared_index(tmp_path) is None


def test_index_absent(tmp_path):
    assert sh.read_shared_index(tmp_path / "nulle_part") is None


def test_purge(tmp_path):
    keep_path = sh.write_copy(tmp_path, RID, fetched())
    old = sh.write_copy(tmp_path, RID, fetched(content=b"x = 0\n"))
    gone = sh.write_copy(tmp_path, RID2, fetched())
    sh.write_shared_index(tmp_path, sh.SharedIndex("t", "moi", (), (), ()))
    sh.purge_shared(tmp_path, {RID: SHA})
    assert keep_path.exists() and not old.exists() and not gone.parent.exists()
    assert (tmp_path / "index.json").exists()


@pytest.mark.parametrize("kind,self_,accepted,expected", [
    ("model", False, None, "trusted"), ("script", True, None, "trusted"), ("script", False, SHA, "trusted"),
    ("script", False, "1" * 64, "pending"), ("script", False, None, "pending")])
def test_confiance_par_version(kind, self_, accepted, expected):
    entry = sh.SharedEntry(row(kind=kind), SHA, self_, "ok", "")
    assert sh.trust_state(entry, accepted) == expected


def test_confiance_sans_copie_jamais_acceptee():
    entry = sh.SharedEntry(row(), "", False, "unavailable", "hash")
    assert sh.trust_state(entry, "") == "pending"


def test_identifiant_stable_independant_du_proprietaire():
    assert sh.shared_algorithm_name(RID, "Export B1!") == "r06290000000040008000000000000603_export_b1"
    assert sh.shared_algorithm_name(RID, "!!!") == "r06290000000040008000000000000603_alg"
    assert sh.shared_algorithm_name(RID.upper(), "Été") == "r06290000000040008000000000000603_t"


def test_plan_scripts_approuves_seulement(tmp_path):
    rid3 = "06290000-0000-4000-8000-000000000605"
    rows = [row(id=RID), row(id=RID2, kind="model", sha256=MODEL_SHA),
            row(id=rid3, sha256=pub.resource_digest({"script.py": b"z = 1\n"}), updated_by_user_id="u-moi")]
    contents = {RID: fetched(), RID2: fetched(MODEL, name="model.model3"), rid3: fetched(b"z = 1\n")}
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=rows), contents.get, None, "t", "moi")
    loadable, pending, altered = sh.plan_shared(result.index, tmp_path, lambda rid: None)
    assert sorted(item.entry.row.id for item in loadable) == sorted([RID2, rid3])
    assert pending == frozenset({RID}) and altered == {}
    model = next(item for item in loadable if item.kind == "model")
    assert model.path == tmp_path / RID2 / MODEL_SHA[:16]
    # copie modifiée après la synchronisation : signalée, jamais chargée
    (tmp_path / rid3 / contents[rid3].sha256[:16] / "script.py").write_bytes(b"import os\n")
    loadable, pending, altered = sh.plan_shared(result.index, tmp_path, lambda rid: SHA if rid == RID else None)
    assert sorted(item.entry.row.id for item in loadable) == sorted([RID, RID2])
    assert pending == frozenset() and altered == {rid3: "altered"}


def test_plan_sans_index(tmp_path):
    assert sh.plan_shared(None, tmp_path, lambda rid: None) == ([], frozenset(), {})
