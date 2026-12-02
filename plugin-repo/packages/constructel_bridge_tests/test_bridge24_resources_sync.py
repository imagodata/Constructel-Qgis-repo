"""Bridge 2.4 (collections, PR C, tâche 16) : contrôleur du dock — lecture des
collections et des ressources partagées avant le catalogue, copie locale
(seules les versions changées sont récupérées), hors connexion, projet QGIS
ouvert, actions du dock routées vers le contrôleur des collections."""
from __future__ import annotations

import pytest

from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_diagnostic as diag
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.test_bridge23_resources_wiring import Clock, Iface, boom, res, sync_run  # noqa: F401

R1 = "06290000-0000-4000-8000-000000000601"
R2 = "06290000-0000-4000-8000-000000000602"


def script(name: str, version: int) -> bytes:
    return (f"from qgis.core import QgsProcessingAlgorithm\n"
            f"class A(QgsProcessingAlgorithm):\n"
            f"    def name(self): return {name!r}\n"
            f"    def displayName(self): return {name!r}\n"
            f"# v{version}\n").encode()


def content(rid: str, version: int) -> bytes:
    return script("export_b1" if rid == R1 else "controle", version)


def rrow(rid, version=1, mine=True, collection_ids=("c1",), kind="script"):
    data = content(rid, version)
    return f24.resource_row(id=rid, name="Export B1" if rid == R1 else "Contrôle", kind=kind, version=version,
                            sha256=pub.resource_digest({"script.py": data}), is_owner=mine,
                            updated_by_user_id="u-moi" if mine else "u-autre", session_user_id="u-moi",
                            collection_ids=list(collection_ids))


R1_V1, R2_V1, R2_V2 = rrow(R1), rrow(R2), rrow(R2, 2)
C1 = f24.collection_row(id="c1", name="Outils GoFiber", my_role="owner", attached_qgis_project="Tracé Ixelles")


def snap(*resources, collections=(C1,)):
    items = [f24.item_row(collection_id=c, resource_id=r.id, is_mine=r.is_owner)
             for r in resources for c in r.collection_ids]
    return f24.snapshot(collections=collections, items=items, resources=resources)


class FakeCollections:
    """CollectionsController factice : refresh() rend le prochain instantané
    et notifie ses auditeurs, comme le vrai."""

    def __init__(self, order):
        self.snapshots = []
        self.snapshot = None
        self.listeners = []
        self.order = order
        self.available_flag = True
        self.calls = []

    def add_listener(self, callback):
        self.listeners.append(callback)

    def refresh(self):
        self.order.append("collections")
        result = self.snapshots.pop(0) if self.snapshots else None
        if result is not None:
            self.snapshot = result
            for callback in list(self.listeners):
                callback()
        return result

    def available(self):
        return self.available_flag

    def __getattr__(self, name):
        if name in ("manage", "new_collection", "update_resource", "add_existing", "remove_item", "acknowledge",
                    "delete_resource", "publish_file"):
            return lambda *args: self.calls.append((name,) + args)
        raise AttributeError(name)


def make_ctl(res, tmp_path, monkeypatch, login="moi"):  # noqa: F811
    monkeypatch.setattr(diag, "fetch_bytes", boom)
    order = []
    clock = Clock()

    def run_task(fn, on_finished):
        order.append("catalogue")
        return sync_run(fn, on_finished)

    controller = res.ResourcesController(Iface(), str(tmp_path), None, lambda message: None, clock=clock,
                                         run_task=run_task)
    controller.clock = clock
    controller.order = order
    controller.fetched = []
    controller.collections = FakeCollections(order)

    def fetch(rid):
        controller.fetched.append(rid)
        row = next(r for s in [controller.collections.snapshot] if s for r in s.resources if r.id == rid)
        data = content(rid, row.version)
        return store.FetchResult(row.version, pub.resource_digest({"script.py": data}), (("script.py", data),))

    controller.login_value = login
    controller.install()
    controller.set_collections(controller.collections, fetch, lambda: controller.login_value)
    return controller


@pytest.fixture
def ctl(res, tmp_path, monkeypatch):  # noqa: F811
    controller = make_ctl(res, tmp_path, monkeypatch)
    yield controller
    controller.unload()


def shared_root(tmp_path):
    return sh.shared_root(str(tmp_path))


def group_titles(ctl):
    tree = ctl._dock._tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def provider_names(ctl):
    return sorted(a.name() for a in ctl._provider.algorithms())


def test_connexion_lit_les_collections_avant_le_catalogue_et_fetch_les_seuls_changements(ctl, tmp_path):
    ctl.collections.snapshots = [snap(R1_V1, R2_V1)]
    ctl.request_sync("connect")
    assert ctl.order[:2] == ["collections", "catalogue"]
    assert ctl.fetched == [R1_V1.id, R2_V1.id]
    ctl.collections.snapshots = [snap(R1_V1, R2_V2)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert ctl.fetched[2:] == [R2_V2.id]
    assert provider_names(ctl) == sorted([sh.shared_algorithm_name(R1, "export_b1"),
                                          sh.shared_algorithm_name(R2, "controle")])
    assert any(t.startswith("Outils GoFiber") for t in group_titles(ctl))
    assert sh.read_shared_index(shared_root(tmp_path)).login == "moi"


def test_login_partage_ou_base_628_catalogue_seul_sans_erreur(ctl, res):
    ctl.collections.available_flag = False
    ctl.request_sync("connect")
    assert ctl.fetched == [] and group_titles(ctl) == []
    assert ctl._iface.bar.warnings == []
    assert not ctl._dock._new_collection.isVisible()


def test_sans_controleur_de_collections_comme_en_2_3(res, tmp_path, monkeypatch):  # noqa: F811
    controller = make_ctl(res, tmp_path, monkeypatch)
    try:
        controller.set_collections(None, None, None)
        assert controller.request_sync("connect") is True
        assert controller.order == ["catalogue"] and group_titles(controller) == []
    finally:
        controller.unload()


def test_hors_connexion_index_precedent(res, tmp_path, monkeypatch):  # noqa: F811
    first = make_ctl(res, tmp_path, monkeypatch)
    first.collections.snapshots = [snap(R1_V1)]
    first.request_sync("connect")
    first.unload()
    again = make_ctl(res, tmp_path, monkeypatch, login="")
    try:
        assert provider_names(again) == [sh.shared_algorithm_name(R1, "export_b1")]   # au démarrage, sans réseau
        assert any(t.startswith("Outils GoFiber") for t in group_titles(again))
        again.login_value = "moi"
        again.request_sync("refresh")          # refresh() -> None alors que la base 629 est là
        assert again.fetched == [] and any(t.startswith("Outils GoFiber") for t in group_titles(again))
        assert again._dock._status.text().startswith(res.tr("res.status_offline", date="")[:8])
    finally:
        again.unload()


def test_index_d_un_autre_login_jamais_montre(res, tmp_path, monkeypatch):  # noqa: F811
    first = make_ctl(res, tmp_path, monkeypatch)
    first.collections.snapshots = [snap(R1_V1)]
    first.request_sync("connect")
    first.unload()
    other = make_ctl(res, tmp_path, monkeypatch, login="jlemaire")
    try:
        other.collections.available_flag = False
        other.request_sync("connect")
        assert group_titles(other) == [] and provider_names(other) == []
    finally:
        other.unload()


def test_ressource_retiree_disparait_du_fournisseur_et_de_la_copie(ctl, tmp_path):
    ctl.collections.snapshots = [snap(R1_V1, R2_V1)]
    ctl.request_sync("connect")
    assert (shared_root(tmp_path) / R2).exists()
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert provider_names(ctl) == [sh.shared_algorithm_name(R1, "export_b1")]
    assert not (shared_root(tmp_path) / R2).exists() and (shared_root(tmp_path) / R1).exists()


def test_script_d_autrui_a_approuver_jamais_charge(ctl):
    foreign = rrow(R2, mine=False)
    ctl.collections.snapshots = [snap(foreign)]
    ctl.request_sync("connect")
    assert provider_names(ctl) == []
    top = ctl._dock._tree.topLevelItem(0)
    assert top.child(0).text(2) == ctl_tr("res.state_pending")


def ctl_tr(key, **kw):
    from constructel_bridge.i18n import tr

    return tr(key, **kw)


def test_projet_qgis_ouvert_rend_sans_requete(ctl):
    other = f24.collection_row(id="c0", name="Aaa", my_role="owner")
    ctl.collections.snapshots = [snap(R1_V1, collections=(C1, other))]
    ctl.request_sync("connect")
    assert group_titles(ctl)[0].startswith("Aaa")
    calls = list(ctl.order)
    ctl.set_opened_qgis_project("Tracé Ixelles")
    assert ctl.order == calls and group_titles(ctl)[0].startswith("Outils GoFiber")
    ctl.set_opened_qgis_project(None)
    assert group_titles(ctl)[0].startswith("Aaa")


def test_actions_du_dock_routees_vers_le_controleur(ctl):
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    top = ctl._dock._tree.topLevelItem(0)
    row, group = ctl._dock._payloads[top.child(0).data(0, 0)]
    for key in ("update", "add_to_collection", "remove_from_collection", "acknowledge", "delete_resource"):
        ctl.on_action(key, row, group)
    ctl.on_action("manage", None, group)
    ctl.on_action("new_collection", None, None)
    ctl.on_action("add_file", None, None)
    assert ctl.collections.calls == [
        ("update_resource", R1), ("add_existing", R1), ("remove_item", "c1", R1), ("acknowledge", "c1", R1),
        ("delete_resource", R1), ("manage", "c1"), ("new_collection", None), ("publish_file",)]


def test_ecriture_relance_la_lecture(ctl):
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    assert provider_names(ctl) == [sh.shared_algorithm_name(R1, "export_b1")]
    # une écriture du contrôleur des collections relit : le dock suit sans relire lui-même
    ctl.collections.snapshots = [snap(R1_V1, R2_V1)]
    before = list(ctl.order)
    ctl.collections.refresh()
    assert ctl.order == before + ["collections"]
    assert provider_names(ctl) == sorted([sh.shared_algorithm_name(R1, "export_b1"),
                                          sh.shared_algorithm_name(R2, "controle")])


def test_bouton_nouvelle_collection_selon_disponibilite(ctl):
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    assert ctl._dock._new_collection.isVisible()


def test_echec_sql_du_fetch_garde_la_copie_verifiee_et_le_fournisseur(ctl, tmp_path):
    from constructel_bridge import bridge_collections_sql as sql

    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    path = shared_root(tmp_path) / R1 / R1_V1.sha256[:16]
    newer = rrow(R1, 2)
    broken = f24.FakeConn({sql.FN["resource_fetch"]: f24.PgError("57014", message="statement timeout")})
    ctl._fetch = lambda rid: store.fetch_resource(broken, rid)
    ctl.collections.snapshots = [snap(newer)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert path.exists() and (path / "script.py").read_bytes() == content(R1, 1)
    assert provider_names(ctl) == [sh.shared_algorithm_name(R1, "export_b1")]
    assert ctl._shared_index.entries[0].row.version == 1
    assert ctl._shared_index.entries[0].reason == "offline_missing"
