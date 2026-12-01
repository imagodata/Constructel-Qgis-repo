"""Bridge 2.3 (panneau Ressources, lot 2) : contrôleur du dock (QgsTask de
synchronisation, fournisseur, purge, identité) et câblage dans bridge_plugin
(menu, barre d'outils, connexion, unload)."""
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
    _Dock,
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
RESOURCE_MODULES = ("bridge_resources", "bridge_resources_dock", "bridge_resources_provider",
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
                       ("QWidget", _W), ("QDockWidget", _Dock), ("QLabel", _Label), ("QToolButton", _ToolButton),
                       ("QMenu", _Menu), ("QLineEdit", _Edit), ("QTreeWidget", _ItemTree),
                       ("QTreeWidgetItem", _Item), ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout),
                       ("QFormLayout", _Layout), ("QPlainTextEdit", _PlainText), ("QListWidget", _ListWidget),
                       ("QDialog", _Dialog), ("QDialogButtonBox", _ButtonBox)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in RESOURCE_MODULES:
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)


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

    def pushWarning(self, title, text):
        self.warnings.append((title, text))


class Iface:
    def __init__(self):
        self.docks = []
        self.removed_docks = []
        self.bar = MessageBar()

    def mainWindow(self):
        return None

    def addDockWidget(self, area, dock):
        self.docks.append((area, dock))

    def removeDockWidget(self, dock):
        self.removed_docks.append(dock)

    def messageBar(self):
        return self.bar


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
    assert ctl._dock._status.text() == res.tr("res.status_never")
    assert action is ctl._dock.toggleViewAction() and action.text == res.tr("menu.resources")
    assert ctl.iface.docks and ctl.iface.docks[0][1] is ctl._dock


def test_install_charge_la_copie_locale_hors_connexion(ctl, tmp_path):
    prepare_copy(tmp_path)
    ctl.install()
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    rows = ctl._dock._tree.topLevelItem(0)
    assert rows.childCount() == 1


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
    assert ctl._dock._refresh.isEnabled() and ctl._dock._status.text().startswith(res.tr("res.status_read", date="")[:5])


def test_lecture_hors_connexion_rendue_sans_boite(ctl, res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    ctl.install()
    monkeypatch.setattr(diag, "fetch_bytes", FakeFetch({}))
    assert ctl.request_sync("refresh") is True
    assert ctl._dock._status.text() == res.tr("res.status_offline", date="01/12 14:32")
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    assert ctl.iface.bar.warnings == []


def test_exception_de_la_tache_rendue_hors_connexion(res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    logs = []
    controller = res.ResourcesController(Iface(), str(tmp_path), None, logs.append, clock=Clock(),
                                         run_task=lambda fn, done: done(RuntimeError("boum"), None))
    controller.install()
    assert controller.request_sync("connect") is True
    assert controller._dock._status.text() == res.tr("res.status_offline", date="01/12 14:32")
    assert any("boum" in line for line in logs)
    controller.unload()


def test_anti_rebond_a_l_ouverture_du_dock(ctl, monkeypatch):
    monkeypatch.setattr(diag, "fetch_bytes", FakeFetch({}))
    ctl.install()
    assert ctl.request_sync("shown") is True
    ctl.clock.t += 30
    assert ctl.request_sync("shown") is False
    assert ctl.request_sync("refresh") is True
    ctl.clock.t += 61
    assert ctl.request_sync("shown") is True


def test_ouverture_du_dock_declenche_une_lecture(ctl, monkeypatch):
    fetch = FakeFetch({})
    monkeypatch.setattr(diag, "fetch_bytes", fetch)
    ctl.install()
    ctl._dock.visibilityChanged.emit(False)
    assert fetch.urls == []
    ctl._dock.visibilityChanged.emit(True)
    assert fetch.urls == [BASE + "metadata.ini"]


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
    assert not controller._dock._refresh.isEnabled()
    assert controller.request_sync("refresh") is False and controller.request_sync("connect") is False
    controller.unload()
    assert pending[0][0].cancelled
    pending[0][2](None, None)   # fin tardive après unload : ignorée sans erreur


def test_set_identity_recharge_fournisseur_sans_reseau(ctl, tmp_path):
    prepare_copy(tmp_path, projets=("GOFIBER",))
    ctl.install()
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    ctl.set_identity(frozenset())
    assert ctl._provider.algorithms() == [] and ctl._dock._tree.topLevelItemCount() == 0
    ctl.set_identity(frozenset({"GOFIBER"}))
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    ctl.set_identity(None)
    assert [a.name() for a in ctl._provider.algorithms()] == ["geocode_asbuilt_depth"]
    assert ctl._dock._tree.topLevelItem(0).childCount() == 1


def _model_row(res, alg_id):
    from constructel_bridge import bridge_resources_model as rm

    return rm.ResourceRow(key="catalogue:m", kind="model", name="M", detail="1", state="ok", reason="",
                          kept_version="", duplicate_of=(), algorithm_ids=(alg_id,), algorithm_names=("M",),
                          description="", source_id="m", sha256="a" * 64, path="")


def test_modele_avec_algorithme_absent_message_clair(ctl, res, tmp_path, monkeypatch):
    model = '{"name": "controle", "children": ["constructel:absent", "native:buffer"]}'
    prepare_copy(tmp_path, files={"models/m.model3": model}, entry_id="m")
    ctl.install()
    executed = []
    fake_processing = type(sys)("processing")
    fake_processing.execAlgorithmDialog = lambda alg_id, *a: executed.append(alg_id)
    monkeypatch.setitem(sys.modules, "processing", fake_processing)
    ctl.run(_model_row(res, "constructel:controle"), "constructel:controle")
    assert executed == []
    (title, text), = ctl.iface.bar.warnings
    assert "constructel:absent" in text and "native:buffer" in text


def test_executer_appelle_le_dialogue_processing(ctl, res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    ctl.install()
    executed = []
    fake_processing = type(sys)("processing")
    fake_processing.execAlgorithmDialog = lambda alg_id, *a: executed.append(alg_id)
    monkeypatch.setitem(sys.modules, "processing", fake_processing)
    ctl.run(_model_row(res, "constructel:geocode_asbuilt_depth"), "constructel:geocode_asbuilt_depth")
    assert executed == ["constructel:geocode_asbuilt_depth"] and ctl.iface.bar.warnings == []


def test_processing_absent_message_clair(ctl, res, tmp_path, monkeypatch):
    prepare_copy(tmp_path)
    ctl.install()
    monkeypatch.setitem(sys.modules, "processing", None)   # import processing -> ImportError
    ctl.run(_model_row(res, "constructel:geocode_asbuilt_depth"), "constructel:geocode_asbuilt_depth")
    assert ctl.iface.bar.warnings[0][1] == res.tr("res.processing_unavailable")


def test_details_ouvre_le_dialogue(ctl, res, monkeypatch):
    ctl.install()
    opened = []

    class Dialog:
        def __init__(self, parent, row):
            opened.append(row.source_id)

        def exec(self):
            return 0

    monkeypatch.setattr(res, "ResourceDetailsDialog", Dialog)
    ctl.details(_model_row(res, "constructel:x"))
    assert opened == ["m"]


def test_doublon_resource_sharing_detecte_dans_le_registre(ctl, tmp_path):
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
    ctl.install()
    item = ctl._dock._tree.topLevelItem(0).child(0)
    assert "script:geocode_asbuilt_depth" in item.toolTip(0)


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
    docks, removed_docks = [], []
    iface.addDockWidget = lambda area, dock: docks.append(dock)
    iface.removeDockWidget = lambda dock: removed_docks.append(dock)
    _install_psycopg2(monkeypatch, [None], _FakeCursor())
    plugin = bp18.ConstructelBridgePlugin(iface)
    plugin.test_log = dict(menus=menus, icons=icons, removed_icons=removed_icons, removed_menus=removed_menus,
                           docks=docks, removed_docks=removed_docks)
    return plugin


def _text(action):
    text = getattr(action, "text", "")
    return text() if callable(text) else text


def test_init_gui_et_unload_cablent_le_dock_et_le_fournisseur(bp18, monkeypatch, tmp_path):
    plugin = _plugin(bp18, monkeypatch, tmp_path)
    plugin.initGui()
    log = plugin.test_log
    assert plugin._resources is not None
    assert bp18.tr("menu.resources") in [_text(a) for a in log["menus"]]
    assert log["icons"] == [plugin._resources_action]
    assert registry().providerById("constructel") is not None
    dock = plugin._resources._dock
    plugin.unload()
    assert registry().providerById("constructel") is None and log["removed_docks"] == [dock]
    assert plugin._resources is None and log["removed_icons"].count(plugin._resources_action) == 1 or \
        plugin._resources_action is None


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
    ctl.install()
    assert ctl._provider.algorithms() == []
    item = ctl._dock._tree.topLevelItem(0).child(0)
    assert "3.44" in item.text(2)


def test_dock_cache_meme_si_qgis_l_affiche_en_l_ajoutant(res, tmp_path, monkeypatch):
    # Revue finale I4 : QgisApp::addDockWidget appelle show() ; le dock reste caché à l'installation.
    monkeypatch.setattr(diag, "fetch_bytes", boom)

    class ShowingIface(Iface):
        def addDockWidget(self, area, dock):
            super().addDockWidget(area, dock)
            dock.show()

    controller = res.ResourcesController(ShowingIface(), str(tmp_path), None, lambda m: None, clock=Clock(),
                                         run_task=sync_run)
    controller.install()
    assert controller._dock.hidden is True
    controller.unload()
