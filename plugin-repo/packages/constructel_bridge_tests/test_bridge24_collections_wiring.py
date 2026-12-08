"""Bridge 2.4 (collections, PR A, tâche 7) : collections câblées dans le
plugin (capacités à la connexion, état restauré à la reconnexion, login
partagé et base 628 sans requête fn_processing_*, installation non bloquante)."""
from __future__ import annotations

import pytest

from constructel_bridge import bridge_collections_sql as sql
from constructel_bridge_tests import fakes24 as f24

REGISTRY_EMPTY = {"pg_class": [], "projet_couches": []}
CAPS_629 = [("s", "signature", True)] + [("f", n, True) for n in sql.FN.values()]
CAPS_628 = [("s", "signature", False), ("f", "fn_processing_resources_visible", True),
            ("f", "fn_processing_resource_save", True), ("f", "fn_processing_resource_fetch", True)]


@pytest.fixture
def plugin(bp18, tmp_path, monkeypatch):
    from qgis.core import QgsApplication

    monkeypatch.setattr(QgsApplication, "qgisSettingsDirPath", staticmethod(lambda: str(tmp_path)), raising=False)
    p = bp18.ConstructelBridgePlugin(object())
    p._connected = True
    p._auth_mode = bp18.AUTH_MODE_NOMINAL
    p._pg_login = "sducournau"
    p.bp = bp18
    return p


def _fn_queries(conn):
    return [q for q, _ in conn.calls if "fn_processing_" in q]


def test_capacites_lues_au_chargement_du_registre(plugin):
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_629, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert plugin._collection_caps.publish and plugin._collection_caps.manage


def test_reinitialisees_a_la_deconnexion_et_restaurees_si_reconnexion_degradee(plugin):
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_629, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert "_collection_caps" in plugin._SESSION_STATE
    saved = {name: getattr(plugin, name, None) for name in plugin._SESSION_STATE}
    plugin._reset_projet_registry()
    assert plugin._collection_caps == sql.NO_COLLECTION_CAPS
    plugin._restore_session_state(saved)
    assert plugin._collection_caps.publish


def test_connexion_perdue_pendant_la_detection_sans_capacite(plugin):
    plugin._conn = f24.FakeConn({"bridge:collections_caps": f24.LostError(), **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert plugin._collection_caps == sql.NO_COLLECTION_CAPS


def test_nominatif_relit_les_collections_a_la_connexion(plugin):
    plugin._install_collections()
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_629, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert sql.COLLECTIONS_QUERY in [q for q, _ in plugin._conn.calls]
    assert plugin._collections.available()


def test_login_partage_aucune_requete_collections(plugin):
    plugin._install_collections()
    plugin._auth_mode = plugin.bp.AUTH_MODE_SHARED
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_629, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert _fn_queries(plugin._conn) == []
    assert plugin._collections.available()                 # l'entrée reste visible et explique
    session = plugin._collections_session()
    assert session.connected and not session.nominative and session.caps.publish


def test_base_628_aucune_requete_collections(plugin):
    plugin._install_collections()
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_628, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert plugin._collection_caps == sql.NO_COLLECTION_CAPS and _fn_queries(plugin._conn) == []
    assert not plugin._collections.available()


def test_session_vue_sans_requete(plugin):
    plugin._install_collections()
    plugin._conn = f24.FakeConn({"bridge:collections_caps": CAPS_629, **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    before = len(plugin._conn.calls)
    session = plugin._collections_session()
    assert session.qgis_projects_editable == () and session.catalogue_names == frozenset()
    assert len(plugin._conn.calls) == before


def test_projets_qgis_modifiables_seulement(plugin, monkeypatch):
    from constructel_bridge.bridge_qgis_projects import QgisProjectRow

    def qgis_row(name, is_owner=False, can_edit=False):
        return QgisProjectRow(name, "x", None, None, None, False, False, None, 1, None, None, is_owner, can_edit, None, None)

    rows = [qgis_row("A", is_owner=True), qgis_row("B", can_edit=True, is_owner=False),
            qgis_row("C", can_edit=False, is_owner=False)]
    monkeypatch.setattr(plugin, "_list_qgis_projects", lambda: rows)
    assert plugin._collections_qgis_projects() == ("A", "B")
    monkeypatch.setattr(plugin, "_list_qgis_projects", lambda: None)
    assert plugin._collections_qgis_projects() == ()


def test_installation_en_echec_journalisee_sans_bloquer(plugin, monkeypatch):
    import constructel_bridge.bridge_collections as bc

    def broken(*args, **kwargs):
        raise RuntimeError("collections en panne")

    monkeypatch.setattr(bc, "CollectionsController", broken)
    plugin._install_collections()
    assert plugin._collections is None
    from qgis.core import QgsMessageLog
    assert any("collections en panne" in m for m, _tag, _lvl in QgsMessageLog._messages)
    plugin._unload_collections()


def test_unload_oublie_le_controleur(plugin):
    plugin._install_collections()
    assert plugin._collections is not None
    plugin._unload_collections()
    assert plugin._collections is None


def test_noms_du_catalogue_charges(bp18, monkeypatch):
    import importlib
    import sys
    import types

    from constructel_bridge_tests.test_bridge23_resources_wiring import RESOURCE_MODULES, _patch_widgets

    _patch_widgets(monkeypatch)
    for name in RESOURCE_MODULES:
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)
    ResourcesController = importlib.import_module("constructel_bridge.bridge_resources").ResourcesController
    from constructel_bridge.bridge_resources_catalog import CollectionLoad

    provider = types.SimpleNamespace(load_report=lambda: {
        "a": CollectionLoad(("constructel:layers_to_atlas", "constructel:geo"), ("L", "G"), ()),
        "b": CollectionLoad((), (), ("erreur",))})
    fake = types.SimpleNamespace(_provider=provider)
    assert ResourcesController.catalogue_algorithm_names(fake) == frozenset({"layers_to_atlas", "geo"})
    assert ResourcesController.catalogue_algorithm_names(types.SimpleNamespace(_provider=None)) == frozenset()
    for name in RESOURCE_MODULES:
        sys.modules.pop(f"constructel_bridge.{name}", None)


class RecordingHooks:
    journal: list = []

    def __init__(self):
        self.handlers = None

    def install(self, handlers, *args):
        self.handlers = handlers
        RecordingHooks.journal.append(("install", type(self).__name__))
        return True

    def uninstall(self):
        RecordingHooks.journal.append(("uninstall", type(self).__name__))


def test_accroches_boite_a_outils_branchees_sur_le_controleur(plugin, monkeypatch):
    import constructel_bridge.bridge_toolbox_hooks as th

    class Toolbox(RecordingHooks):
        pass

    RecordingHooks.journal = []
    monkeypatch.setattr(th, "ToolboxHooks", Toolbox)
    plugin._install_collections()
    handlers = plugin._toolbox_hooks.handlers
    ctl = plugin._collections
    assert handlers.eligible == ctl.eligible and handlers.choice == ctl.choice
    assert handlers.add == ctl.publish and handlers.update == ctl.publish and handlers.new == ctl.new_collection
    assert handlers.manage == ctl.manage                   # PR B : « Gérer les collections Bridge… »
    plugin._install_collections()                          # reconnexion / rechargement : retiré puis reposé
    assert RecordingHooks.journal[:3] == [("install", "Toolbox"), ("uninstall", "Toolbox"), ("install", "Toolbox")]


def test_explorateur_branche_et_unload_retire_accroches_puis_controleur(plugin, monkeypatch, tmp_path):
    import constructel_bridge.bridge_browser_hooks as bh
    import constructel_bridge.bridge_toolbox_hooks as th

    seen = []

    class Toolbox(RecordingHooks):
        def uninstall(self):
            seen.append(("toolbox", plugin._collections is not None))

    class Browser(RecordingHooks):
        def install(self, handlers, profile_dir):
            self.profile_dir = profile_dir
            return super().install(handlers)

        def uninstall(self):
            seen.append(("browser", plugin._collections is not None))

    monkeypatch.setattr(th, "ToolboxHooks", Toolbox)
    monkeypatch.setattr(bh, "BrowserHooks", Browser)
    plugin._install_collections()
    assert plugin._browser_hooks.profile_dir == str(tmp_path)
    assert plugin._browser_hooks.handlers.add == plugin._collections.publish
    plugin._unload_collections()
    assert seen == [("toolbox", True), ("browser", True)]
    assert plugin._collections is None and plugin._toolbox_hooks is None and plugin._browser_hooks is None


def test_unload_commence_par_les_collections(plugin, monkeypatch):
    order = []

    class Stop(Exception):
        pass

    def resources():
        order.append("resources")
        raise Stop

    monkeypatch.setattr(plugin, "_unload_collections", lambda: order.append("collections"))
    monkeypatch.setattr(plugin, "_unload_resources", resources)
    with pytest.raises(Stop):
        plugin.unload()
    assert order == ["collections", "resources"]


def test_entree_gerer_dans_la_boite_a_outils_et_l_explorateur(plugin, monkeypatch):
    """PR B : « Gérer les collections Bridge… » branchée sur le contrôleur dans
    la boîte à outils ET l'Explorateur."""
    import constructel_bridge.bridge_browser_hooks as bh
    import constructel_bridge.bridge_toolbox_hooks as th

    class Toolbox(RecordingHooks):
        pass

    class Browser(RecordingHooks):
        pass

    RecordingHooks.journal = []
    monkeypatch.setattr(th, "ToolboxHooks", Toolbox)
    monkeypatch.setattr(bh, "BrowserHooks", Browser)
    plugin._install_collections()
    ctl = plugin._collections
    assert plugin._toolbox_hooks.handlers.manage == ctl.manage
    assert plugin._browser_hooks.handlers.manage == ctl.manage


# -- PR C (tâche 16) : dock par collection -----------------------------------------------------

class FakeResources:
    def __init__(self):
        self.collections = []
        self.opened = []
        self.syncs = []
        self.sync_answer = True

    def set_collections(self, controller, fetch, login):
        self.collections.append((controller, fetch, login))

    def set_opened_qgis_project(self, name):
        self.opened.append(name)

    def set_identity(self, codes):
        pass

    def request_sync(self, reason):
        self.syncs.append(reason)
        return self.sync_answer

    def catalogue_algorithm_names(self):
        return frozenset()


def test_dock_recoit_le_controleur_et_l_oublie_au_dechargement(plugin):
    plugin._resources = FakeResources()
    plugin._install_collections()
    controller, fetch, login = plugin._resources.collections[-1]
    assert controller is plugin._collections and callable(fetch) and login() == "sducournau"
    plugin._connected = False
    assert login() == ""
    plugin._unload_collections()
    assert plugin._resources.collections[-1] == (None, None, None)


def test_fetch_du_dock_par_db_read(plugin):
    plugin._resources = FakeResources()
    plugin._install_collections()
    _controller, fetch, _login = plugin._resources.collections[-1]
    plugin._conn = f24.FakeConn({sql.FN["resource_fetch"]: [
        {"version": 2, "sha256": "a" * 64, "path": "script.py", "content": b"x = 1\n"}]})
    result = fetch("06290000-0000-4000-8000-000000000601")
    assert result.version == 2 and result.files == (("script.py", b"x = 1\n"),)


def test_connexion_une_seule_lecture_des_collections_par_le_dock(plugin, monkeypatch):
    plugin._resources = FakeResources()
    plugin._install_collections()
    reads = []
    monkeypatch.setattr(plugin._collections, "refresh", lambda: reads.append(1))
    plugin._notify_resources_connected()
    assert plugin._resources.syncs == ["connect"] and reads == []      # le dock relit lui-même
    plugin._resources.sync_answer = False                               # lecture du catalogue déjà en cours
    plugin._notify_resources_connected()
    assert reads == [1]


def test_projet_qgis_ouvert_n_est_plus_transmis_aux_ressources(plugin):
    # 2.4.2 : le dock qui rangeait la collection rattachée en tête est retiré ;
    # le projet ouvert reste mémorisé par le plugin, sans appel aux ressources.
    from constructel_bridge.bridge_qgis_projects import OpenedQgisProject

    plugin._resources = FakeResources()
    plugin._opened_qgis_project = OpenedQgisProject("Tracé Ixelles", 1, None, None, True, True)
    assert plugin._opened_qgis_project.name == "Tracé Ixelles"
    plugin._opened_qgis_project = None
    assert plugin._opened_qgis_project is None and plugin._resources.opened == []


def test_menu_contextuel_recoit_suppression_et_resolution(plugin):
    # 2.4.2 : « Supprimer de Bridge… » (clic droit Processing) remplace le
    # « Supprimer » du dock.
    plugin._install_collections()
    handlers = plugin._collection_handlers()
    ctl = plugin._collections
    assert handlers.delete == ctl.delete_resource and handlers.owned == ctl.owned_resource
    assert handlers.shared == ctl.shared_resource
    assert handlers.add_existing == ctl.add_existing     # revue 2.4.2 : seul appelant depuis le dock retiré
    assert handlers.shared_collection == ctl.shared_collection   # revue 2.4.2 : présélection de « Gérer »


def test_fetch_du_dock_connexion_indisponible_ne_signifie_pas_disparue(plugin, monkeypatch):
    from constructel_bridge import bridge_collections_store as store

    monkeypatch.setattr(plugin, "_db_read", lambda read, default=None: default)
    with pytest.raises(store.ResourceFetchError):
        plugin._fetch_shared_resource("06290000-0000-4000-8000-000000000601")
