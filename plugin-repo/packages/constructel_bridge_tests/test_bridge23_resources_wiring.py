"""Bridge 2.3 (panneau Ressources, lot 2) : contrôleur des ressources (QgsTask
de synchronisation, fournisseur, purge, identité) et câblage dans
bridge_plugin (menu, connexion, unload). 2.4.2 : le dock est retiré, l'état
est lu sur le sous-menu « Ressources Constructel » et au journal."""
from __future__ import annotations

import importlib
import io
import sys
import urllib.error
import zipfile

import pytest

from constructel_bridge import bridge_diagnostic as diag
from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_projets as pj
from constructel_bridge_tests.fakes_widgets import (
    _Button,
    _ButtonBox,
    _CheckBox,
    _Combo,
    _Completer,
    _Dialog,
    _Edit,
    _GroupBox,
    _Item,
    _ItemTree,
    _Label,
    _Layout,
    _ListWidget,
    _Menu,
    _PlainText,
    _StringModel,
    _Timer,
    _ToolButton,
    _W,
)

BASE = cat.CATALOGUE_URL
SCRIPT = '''
from qgis.core import QgsProcessingAlgorithm
class A(QgsProcessingAlgorithm):
    def name(self): return "geocode_asbuilt_depth"
    def displayName(self): return "Géocodeur"
'''
SCRIPT_B = SCRIPT.replace("geocode_asbuilt_depth", "layers_to_atlas")
FILES_A = {"processing/geocode_asbuilt_depth.py": SCRIPT, "README.txt": "a"}
FILES_A2 = {"processing/geocode_asbuilt_depth.py": SCRIPT + "\n# 1.6\n", "README.txt": "a"}
FILES_B = {"processing/layers_to_atlas.py": SCRIPT_B}
RESOURCE_MODULES = ("bridge_resources", "bridge_resources_trust", "bridge_resources_provider",
                    "bridge_people_picker", "bridge_qgis_dialogs")


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def sha(files):
    return cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(make_zip(files))))


SHA_A, SHA_A2, SHA_B = sha(FILES_A), sha(FILES_A2), sha(FILES_B)


def metadata(*sections) -> bytes:
    text = "[general]\ncollections=" + ",".join(s[0] for s in sections) + "\n"
    for entry_id, version, digest, projets in sections:
        text += f"[{entry_id}]\nname={entry_id}\nversion={version}\nsha256={digest}\n"
        if projets:
            text += f"projets={projets}\n"
    return text.encode("utf-8")


class FakeFetch:
    def __init__(self, answers):
        self.answers = answers
        self.urls = []

    def __call__(self, url, timeout, max_bytes):
        self.urls.append(url)
        answer = self.answers.get(url, urllib.error.URLError("absent"))
        if isinstance(answer, BaseException):
            raise answer
        return answer


def boom(*_args, **_kwargs):
    raise AssertionError("aucun accès réseau attendu")


def _patch_widgets(monkeypatch):
    from qgis.PyQt import QtCore, QtWidgets

    for name, fake in (("QPushButton", _Button), ("QComboBox", _Combo), ("QCompleter", _Completer),
                       ("QGroupBox", _GroupBox), ("QRadioButton", _CheckBox), ("QCheckBox", _CheckBox),
                       ("QWidget", _W), ("QLabel", _Label), ("QToolButton", _ToolButton),
                       ("QMenu", _Menu), ("QLineEdit", _Edit), ("QTreeWidget", _ItemTree),
                       ("QTreeWidgetItem", _Item), ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout),
                       ("QFormLayout", _Layout), ("QPlainTextEdit", _PlainText), ("QListWidget", _ListWidget),
                       ("QDialog", _Dialog), ("QDialogButtonBox", _ButtonBox)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in RESOURCE_MODULES:
        # setitem PUIS retrait : un module absent avant le test (importé ici avec les
        # doublures) est retiré à la fin, il ne fuit pas vers les tests suivants
        key = f"constructel_bridge.{name}"
        monkeypatch.setitem(sys.modules, key, sys.modules.get(key))
        sys.modules.pop(key, None)


@pytest.fixture
def res(bp18, monkeypatch):
    _patch_widgets(monkeypatch)
    module = importlib.import_module("constructel_bridge.bridge_resources")
    yield module
    for name in RESOURCE_MODULES:
        sys.modules.pop(f"constructel_bridge.{name}", None)
    for name in list(sys.modules):
        if name.startswith("constructel_bridge_catalogue_"):
            del sys.modules[name]


class MessageBar:
    def __init__(self):
        self.warnings = []
        self.infos = []
        self.successes = []

    def pushWarning(self, title, text):
        self.warnings.append((title, text))

    def pushInfo(self, title, text):
        self.infos.append((title, text))

    def pushSuccess(self, title, text):
        self.successes.append((title, text))


class Iface:
    def __init__(self):
        self.bar = MessageBar()
        self.logs_opened = 0

    def mainWindow(self):
        return None

    def messageBar(self):
        return self.bar

    def openMessageLog(self):
        self.logs_opened += 1


def status_of(controller) -> str:
    """Première ligne (grisée) du sous-menu : état de la lecture."""
    return controller._menu_actions["status"].text


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def sync_run(fn, on_finished):
    on_finished(None, fn(None))
    return None


@pytest.fixture
def ctl(res, tmp_path, monkeypatch):
    monkeypatch.setattr(diag, "fetch_bytes", boom)
    clock = Clock()
    iface = Iface()
    controller = res.ResourcesController(iface, str(tmp_path), None, lambda message: None, clock=clock,
                                         run_task=sync_run)
    controller.clock = clock
    controller.iface = iface
    yield controller
    controller.unload()


def root_of(tmp_path):
    return cat.catalogue_root(str(tmp_path))


def registry():
    from qgis.core import QgsApplication

    return QgsApplication.processingRegistry()


def prepare_copy(tmp_path, files=FILES_A, entry_id="geo", version="1.5.0", projets=()):
    root = root_of(tmp_path)
    data = make_zip(files)
    entry = cat.CatalogueEntry(entry_id, entry_id, version, sha(files), tuple(projets), "")
    cat.extract_verified(data, entry, root)
    index = cat.CatalogueIndex("2026-12-01T14:32:00+01:00", BASE,
                               (cat.IndexEntry(entry, cat.STATE_OK, "", entry.sha256, version),))
    cat.write_index(root, index)
    return root


def test_install_sans_index_ni_reseau_sans_erreur(ctl, res):
    action = ctl.install()
    assert registry().providerById("constructel") is ctl._provider and ctl._provider.algorithms() == []
    assert status_of(ctl) == res.tr("res.status_never")
    assert action is ctl._menu.menuAction() and action.text == res.tr("menu.resources")
    assert [a.text for a in ctl._menu.actions] == [
        res.tr("res.status_never"), res.tr("res.menu_refresh"), res.tr("res.menu_review"), res.tr("menu.coll_new"),
        res.tr("menu.coll_manage"), res.tr("res.add_file"), res.tr("res.menu_log")]
    assert not ctl._menu_actions["status"].isEnabled() and not ctl._menu_actions["review"].isEnabled()
    assert not ctl._menu_actions["manage"].isEnabled()   # sans collections


def test_install_charge_la_copie_locale_hors_connexion(ctl, tmp_path):
    prepare_copy(tmp_path)
    ctl.install()
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    assert [r.name for r in ctl._rows()] == ["geo"]


def test_lecture_puis_rafraichissement_puis_purge(ctl, res, tmp_path, monkeypatch):
    root = prepare_copy(tmp_path)
    ctl.install()
    fetch = FakeFetch({BASE + "metadata.ini": metadata(("geo", "1.6.0", SHA_A2, "")),
                       BASE + "collections/geo.zip": make_zip(FILES_A2)})
    monkeypatch.setattr(diag, "fetch_bytes", fetch)
    order = []
    real_refresh = ctl._provider.refreshAlgorithms
    monkeypatch.setattr(ctl._provider, "refreshAlgorithms", lambda: (order.append("refreshAlgorithms"), real_refresh()))
    real_purge = res.purge
    monkeypatch.setattr(res, "purge", lambda r, keep: (order.append("purge"), real_purge(r, keep)))
    assert ctl.request_sync("refresh") is True
    assert order == ["refreshAlgorithms", "purge"]
    assert not (root / "geo" / SHA_A[:16]).exists() and (root / "geo" / SHA_A2[:16]).exists()
    assert ctl._menu_actions["refresh"].isEnabled()
    assert status_of(ctl).startswith(res.tr("res.status_read", date="")[:5])


def test_lecture_hors_connexion_rendue_sans_boite(ctl, res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    ctl.install()
    monkeypatch.setattr(diag, "fetch_bytes", FakeFetch({}))
    assert ctl.request_sync("refresh") is True
    assert status_of(ctl) == res.tr("res.status_offline", date="01/12 14:32")
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    assert ctl.iface.bar.warnings == []


def test_exception_de_la_tache_rendue_hors_connexion(res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    logs = []
    controller = res.ResourcesController(Iface(), str(tmp_path), None, logs.append, clock=Clock(),
                                         run_task=lambda fn, done: done(RuntimeError("boum"), None))
    controller.install()
    assert controller.request_sync("connect") is True
    assert status_of(controller) == res.tr("res.status_offline", date="01/12 14:32")
    assert any("boum" in line for line in logs)
    controller.unload()


def test_actualiser_les_ressources_lit_le_catalogue(ctl, monkeypatch):
    # 2.4.2 : « Actualiser les ressources » remplace ⟳ et l'ouverture du dock ;
    # ouvrir le sous-menu ne lit rien.
    fetch = FakeFetch({})
    monkeypatch.setattr(diag, "fetch_bytes", fetch)
    ctl.install()
    ctl._menu.aboutToShow.emit()
    assert fetch.urls == []
    ctl._menu_actions["refresh"].triggered.emit(False)
    assert fetch.urls == [BASE + "metadata.ini"]


def test_journal_des_ressources_ouvre_le_journal_de_qgis(ctl):
    ctl.install()
    ctl._menu_actions["log"].triggered.emit(False)
    assert ctl.iface.logs_opened == 1


def test_une_seule_lecture_a_la_fois(res, tmp_path, monkeypatch):
    monkeypatch.setattr(diag, "fetch_bytes", boom)
    pending = []

    class Task:
        def __init__(self):
            self.cancelled = False

        def cancel(self):
            self.cancelled = True

        def isCanceled(self):
            return self.cancelled

    def never(fn, done):
        task = Task()
        pending.append((task, fn, done))
        return task

    controller = res.ResourcesController(Iface(), str(tmp_path), None, lambda m: None, clock=Clock(),
                                         run_task=never)
    controller.install()
    assert controller.request_sync("refresh") is True
    assert not controller._menu_actions["refresh"].isEnabled()
    assert controller.request_sync("refresh") is False and controller.request_sync("connect") is False
    controller.unload()
    assert pending[0][0].cancelled
    pending[0][2](None, None)   # fin tardive après unload : ignorée sans erreur


def test_set_identity_recharge_fournisseur_sans_reseau(ctl, tmp_path):
    prepare_copy(tmp_path, projets=("GOFIBER",))
    ctl.install()
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    ctl.set_identity(frozenset())
    assert ctl._provider.algorithms() == [] and ctl._rows() == []
    ctl.set_identity(frozenset({"GOFIBER"}))
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    ctl.set_identity(None)
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    assert len(ctl._rows()) == 1


def test_doublon_resource_sharing_detecte_dans_le_registre(ctl, tmp_path, monkeypatch):
    from qgis.core import QgsProcessingAlgorithm, QgsProcessingProvider

    class Script(QgsProcessingAlgorithm):
        def name(self):
            return "geocode_asbuilt_depth"

    class Scripts(QgsProcessingProvider):
        def id(self):
            return "script"

        def loadAlgorithms(self):
            self.addAlgorithm(Script())

    registry().addProvider(Scripts())
    prepare_copy(tmp_path)
    logs = []
    ctl._log = logs.append
    ctl.install()
    (row,) = ctl._rows()
    assert row.duplicate_of == ("script:geocode_asbuilt_depth",)
    # 2.4.2 : le doublon va au journal après une lecture, une seule fois
    monkeypatch.setattr(diag, "fetch_bytes", FakeFetch({}))
    ctl.request_sync("refresh")
    ctl.request_sync("refresh")
    hints = [line for line in logs if "script:geocode_asbuilt_depth" in line]
    assert len(hints) == 1 and hints[0].startswith("Ressources : geo : ")


# --- Câblage dans bridge_plugin ----------------------------------------------------------


def _plugin(bp18, monkeypatch, tmp_path):
    from constructel_bridge_tests.test_bridge18_connect import _initgui_ready, _install_psycopg2, _FakeCursor
    from qgis.core import QgsApplication

    _patch_widgets(monkeypatch)
    monkeypatch.setattr(diag, "fetch_bytes", boom)
    monkeypatch.setattr(QgsApplication, "qgisSettingsDirPath", staticmethod(lambda: str(tmp_path)), raising=False)
    iface = _initgui_ready(bp18, monkeypatch)
    menus, icons, removed_icons, removed_menus = [], [], [], []
    iface.addPluginToDatabaseMenu = lambda name, action: menus.append(action)
    iface.removePluginDatabaseMenu = lambda name, action: removed_menus.append(action)
    iface.addToolBarIcon = lambda action: icons.append(action)
    iface.removeToolBarIcon = lambda action: removed_icons.append(action)
    docks = []
    iface.addDockWidget = lambda area, dock: docks.append(dock)
    _install_psycopg2(monkeypatch, [None], _FakeCursor())
    plugin = bp18.ConstructelBridgePlugin(iface)
    plugin.test_log = dict(menus=menus, icons=icons, removed_icons=removed_icons, removed_menus=removed_menus,
                           docks=docks)
    return plugin


def _text(action):
    text = getattr(action, "text", "")
    return text() if callable(text) else text


def test_init_gui_et_unload_cablent_le_sous_menu_et_le_fournisseur(bp18, monkeypatch, tmp_path):
    # 2.4.2 : sous-menu « Ressources Constructel » dans le menu du Bridge, sans
    # dock ni bouton de barre d'outils.
    plugin = _plugin(bp18, monkeypatch, tmp_path)
    plugin.initGui()
    log = plugin.test_log
    assert plugin._resources is not None
    action = plugin._resources_action
    assert action in log["menus"] and _text(action) == bp18.tr("menu.resources")
    assert action is plugin._resources._menu.menuAction()
    assert log["icons"].count(action) == 0 and log["docks"] == []
    assert registry().providerById("constructel") is not None
    menu = plugin._resources._menu
    plugin.unload()
    assert registry().providerById("constructel") is None and menu.deleted
    assert plugin._resources is None and plugin._resources_action is None
    assert log["removed_menus"].count(action) == 1


def test_echec_du_lot_ne_bloque_pas_le_demarrage(bp18, monkeypatch, tmp_path):
    plugin = _plugin(bp18, monkeypatch, tmp_path)
    import constructel_bridge.bridge_resources as br

    def broken(self):
        raise RuntimeError("lot 2 en panne")

    monkeypatch.setattr(br.ResourcesController, "install", broken)
    plugin.initGui()
    assert plugin._resources is None
    from qgis.core import QgsMessageLog
    assert any("lot 2 en panne" in m for m, _tag, _lvl in QgsMessageLog._messages)
    assert registry().providerById("constructel") is None
    plugin.unload()


def test_identite_none_en_login_partage_ou_registre_illisible(bp18):
    plugin = bp18.ConstructelBridgePlugin(object())
    plugin._connected = True
    plugin._pg_login = "jdoe"
    plugin._projets = (pj.ProjetInfo("u", "GOFIBER", "GoFiber", None, ()),)
    plugin._auth_mode = "shared"
    plugin._projet_caps = pj.ProjetCapabilities(registry=True)
    assert plugin._resources_identity() is None
    plugin._auth_mode = "nominal"
    plugin._projet_caps = pj.ProjetCapabilities(registry=False)
    assert plugin._resources_identity() is None
    plugin._projet_caps = pj.ProjetCapabilities(registry=True)
    assert plugin._resources_identity() == frozenset({"GOFIBER"})


def test_connexion_pose_l_identite_puis_lit_le_catalogue(bp18, monkeypatch):
    plugin = bp18.ConstructelBridgePlugin(object())
    calls = []

    class Fake:
        def set_identity(self, codes):
            calls.append(("identity", codes))

        def request_sync(self, reason):
            calls.append(("sync", reason))
            return True

    plugin._resources = Fake()
    plugin._conn = None
    plugin._load_projet_registry()
    assert calls == [("identity", None), ("sync", "connect")]
    calls.clear()
    plugin._reset_projet_registry()
    assert calls == [("identity", None)]


def test_registre_des_projets_illisible_identite_none(bp18, monkeypatch):
    # Revue finale I1 : lecture des projets métier en échec -> sans identité
    # (tout est proposé), jamais frozenset() qui masquerait les collections projets=.
    plugin = bp18.ConstructelBridgePlugin(object())
    calls = []

    class Fake:
        def set_identity(self, codes):
            calls.append(codes)

        def request_sync(self, reason):
            return True

    class Conn:
        closed = False

    def failing_query(conn, query, *args):
        raise RuntimeError("registre des projets metier en panne")

    monkeypatch.setattr(bp18.qgis_store, "read_capabilities", lambda conn, log=None: pj.ProjetCapabilities(registry=True))
    monkeypatch.setattr(bp18.qgis_store, "_run", failing_query)
    monkeypatch.setattr(plugin, "_load_catalog_sources", lambda: None)
    plugin._resources = Fake()
    plugin._conn = Conn()
    plugin._connected = True
    plugin._auth_mode = "nominal"
    plugin._pg_login = "jdoe"
    plugin._load_projet_registry()
    assert plugin._projets == () and calls == [None]


def test_lecture_sans_changement_ne_recharge_pas_le_fournisseur(ctl, tmp_path, monkeypatch):
    # Revue finale I2 : recharger réexécute tous les scripts et repeuple la boîte à outils.
    prepare_copy(tmp_path)
    ctl.install()
    refreshes = []
    real_refresh = ctl._provider.refreshAlgorithms
    monkeypatch.setattr(ctl._provider, "refreshAlgorithms", lambda: (refreshes.append(1), real_refresh()))
    same = FakeFetch({BASE + "metadata.ini": metadata(("geo", "1.5.0", SHA_A, ""))})
    monkeypatch.setattr(diag, "fetch_bytes", same)
    assert ctl.request_sync("refresh") is True and ctl.request_sync("refresh") is True
    ctl.set_identity(frozenset({"ORFEO"}))     # collection sans projets= : plan inchangé
    assert refreshes == []
    changed = FakeFetch({BASE + "metadata.ini": metadata(("geo", "1.6.0", SHA_A2, "")),
                         BASE + "collections/geo.zip": make_zip(FILES_A2)})
    monkeypatch.setattr(diag, "fetch_bytes", changed)
    assert ctl.request_sync("refresh") is True
    assert refreshes == [1] and [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]


def test_collection_hors_plage_qgis_non_chargee(ctl, tmp_path, monkeypatch):
    from qgis.core import Qgis

    monkeypatch.setattr(Qgis, "QGIS_VERSION_INT", 32800)
    root = root_of(tmp_path)
    entry = cat.CatalogueEntry("geo", "geo", "1.5.0", SHA_A, (), "", "3.44", "4.99")
    cat.extract_verified(make_zip(FILES_A), entry, root)
    cat.write_index(root, cat.CatalogueIndex("2026-12-01T14:32:00+01:00", BASE,
                                             (cat.IndexEntry(entry, cat.STATE_OK, "", SHA_A, "1.5.0"),)))
    logs = []
    ctl._log = logs.append
    ctl.install()
    assert ctl._provider.algorithms() == []
    (row,) = ctl._rows()
    assert (row.state, row.reason) == ("unavailable", "qgis_version") and "3.44" in row.required_qgis
    monkeypatch.setattr(diag, "fetch_bytes", FakeFetch({}))
    ctl.request_sync("refresh")
    assert any("3.44" in line and line.startswith("Ressources : geo : ") for line in logs)
