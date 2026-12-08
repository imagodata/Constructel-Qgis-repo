"""Fumee Qt reel (2.0.1, versions 2.0.2) : la fenetre d'accueil construite avec de VRAIS
widgets PyQt5 (rendu hors ecran), sur les stubs qgis.core habituels.

Les tests pytest tournent sur des doublures de widgets ; elles ne voient pas
les differences de types de Qt reel (ex. QTreeWidgetItem non hachable, cause
du plantage de la 2.0.0). Ce script parcourt les quatre pages et les gestes
principaux. Lancement manuel (non collecte par pytest) :

    QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py

Sortie : « SMOKE OK » ou la trace de l'erreur.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "stubs"))
sys.path.insert(0, str(HERE.parent))

import qgis  # noqa: E402  (stub)
import qgis.PyQt  # noqa: E402,F401
from PyQt5 import QtCore, QtGui, QtNetwork, QtWidgets, QtXml  # noqa: E402

# Les modules du plugin importent qgis.PyQt.* : on les branche sur PyQt5.
for name, module in (("QtCore", QtCore), ("QtGui", QtGui), ("QtWidgets", QtWidgets),
                     ("QtNetwork", QtNetwork), ("QtXml", QtXml)):
    sys.modules[f"qgis.PyQt.{name}"] = module
    setattr(qgis.PyQt, name, module)

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

# Imports qgis.* non couverts par les stubs : classes nommees vides (meme
# recette que la fixture pi), sauf QgsTask, rendu inerte pour le Diagnostic.
import ast  # noqa: E402
import importlib  # noqa: E402
from types import ModuleType  # noqa: E402

import qgis.core as _core  # noqa: E402


class _InertTask:
    @staticmethod
    def fromFunction(*_args, **_kwargs):
        return _InertTask()


if not hasattr(_core, "QgsTask"):
    _core.QgsTask = _InertTask
_manager = type("_TaskManager", (), {"addTask": lambda self, task: None})()
if not hasattr(_core.QgsApplication, "taskManager"):
    _core.QgsApplication.taskManager = staticmethod(lambda: _manager)
for _path in (HERE.parent / "constructel_bridge").glob("*.py"):
    for _node in ast.walk(ast.parse(_path.read_text(encoding="utf-8"))):
        if not (isinstance(_node, ast.ImportFrom) and (_node.module or "").startswith("qgis")):
            continue
        if _node.module.startswith("qgis.PyQt"):
            continue
        try:
            _module = importlib.import_module(_node.module)
        except ImportError:
            _module = ModuleType(_node.module)
            sys.modules[_node.module] = _module
        for _alias in _node.names:
            if not hasattr(_module, _alias.name):
                setattr(_module, _alias.name, type(_alias.name, (), {}))

_utils = sys.modules["qgis.utils"]
for _name in ("available_plugins", "active_plugins"):
    if not isinstance(getattr(_utils, _name, None), list):  # 2.3 : importee par nom (bridge_resources)
        setattr(_utils, _name, [])

from constructel_bridge import bridge_home_model as hm  # noqa: E402
from constructel_bridge import bridge_presets as bp  # noqa: E402
from constructel_bridge.bridge_diagnostic import PluginSummary  # noqa: E402
from constructel_bridge.bridge_operators import OperatorInfo  # noqa: E402
from constructel_bridge.bridge_project_init import LoadedCounts  # noqa: E402
from constructel_bridge import bridge_projets as pj  # noqa: E402
from constructel_bridge.bridge_qgis_projects import EligibleUser  # noqa: E402

WYRE = OperatorInfo("WYRE", "Wyre", "wyre")
ORANGE = OperatorInfo("ORANGE", "Orange", "orange")
LOG: list = []


def snapshot(connected=True, operators=(WYRE, ORANGE)):
    return hm.HomeSnapshot(
        connected=connected, header="a.leroy · 10 MRO" if connected else "", operators=operators,
        counts=LoadedCounts({}, 0, 0), labels={"wyre": "Wyre", "orange": "Orange"},
        project_suffix=None, last_suffix=False, plugin_summary=PluginSummary(5, 6, 1),
        plugin_version="2.0.2", project_operators=(), last_selection=None, user_presets=(),
        checkin=hm.CheckinState(PluginSummary(5, 6, 1), True, False),
        login="a.leroy" if connected else "", email="a.leroy@example.invalid" if connected else "",
    )


STATE = {"snap": snapshot()}

# --- Bridge 2.1 -------------------------------------------------------------------------------
FULL_CAPS = pj.ProjetCapabilities(True, True, True, True, True, True, True)
GOFIBER = pj.ProjetInfo("b3f1", "GOFIBER", "GoFiber", "WYRE", (
    pj.ProjetLayer("geofiber_asbuilt_depth_connectors", "Connecteurs", "Profondeur As-Built", "default", "geom", 10),
    pj.ProjetLayer("geofiber_asbuilt_depth_points", "Points", "Profondeur As-Built", "default", "geom", 20),
    pj.ProjetLayer("geofiber_meta", "Métadonnées", None, "default", None, 30),
))
MINE = None  # pose plus bas (QgisProjectRow)
LIBRE = pj.ProjetInfo("c4", "LIBRE", "Libre", None, (pj.ProjetLayer("t", "T", None, "default", None, 0),))
PEOPLE = [EligibleUser("a.leroy", "Alice Leroy", "BE"), EligibleUser("a.lemaire", None, "ADMIN"),
          EligibleUser("b.alex", "Bernard Alex", None)]


def snapshot21(nominative=True, capabilities=FULL_CAPS):
    import dataclasses

    return dataclasses.replace(snapshot(), projets=(GOFIBER, LIBRE), capabilities=capabilities,
                               nominative=nominative, operator_code_labels=(("WYRE", "Wyre"), ("ORANGE", "Orange")),
                               counts=LoadedCounts({}, 0, 0, 2))


def _mine_row():
    from constructel_bridge.bridge_qgis_projects import QgisProjectRow

    return QgisProjectRow("Vue Ixelles", "a.leroy", "b3f1", "GOFIBER", "GoFiber", False, False, "BE", 3,
                          "2026-11-19T10:00:00", "a.leroy", True, True, 2, "ma vue")


def qgis_actions(rows=None):
    from constructel_bridge.bridge_qgis_projects import QgisProjectRow, ShareRow
    from constructel_bridge import bridge_qgis_store as qs

    shared = QgisProjectRow("Vue de Bob", "b.martin", None, None, None, False, False, "ADMIN", 1,
                            None, "b.martin", False, True, None, "")
    published = QgisProjectRow("Référence GoFiber", "admin", "b3f1", "GOFIBER", "GoFiber", True, True, "ADMIN", 9,
                               None, "admin", False, False, None, "publiée")
    rows = [MINE, shared, published] if rows is None else rows
    ok = qs.StoreOutcome(qs.STATUS_OK, value=1)
    return hm.QgisProjectActions(
        list_visible=lambda: LOG.append("list_visible") or list(rows),
        open=lambda row: LOG.append(("open_qgis", row.name)) or True,
        save=lambda request: ok,
        overwrite=lambda request: ok,
        delete=lambda name: LOG.append(("delete", name)) or ok,
        shares_list=lambda name: [ShareRow("b.martin", "Bob Martin", "ADMIN", True, True),
                                  ShareRow("c.vieux", None, None, False, False)],
        apply_shares=lambda name, plan: LOG.append(("apply_shares", name)) or ok,
        eligible_users=lambda code, prefix, exclude: search_people(prefix, exclude),
        current_state=lambda: hm.CurrentProjectState("Ixelles", 4, "a.leroy"),
    )


def search_people(prefix, exclude):
    LOG.append(("search", prefix, tuple(exclude)))
    return [p for p in PEOPLE if p.username not in exclude]


def smoke_21(dialog) -> None:
    """Scenario de la Task 21 du plan 2.1 : chaque nouvel ecran construit,
    affiche hors ecran, pilote puis ferme, sans exec() ; les boites
    QMessageBox repondent tout de suite (Yes / Ok)."""
    global MINE
    MINE = _mine_row()
    box = QtWidgets.QMessageBox
    for name in ("question", "information", "warning", "critical"):
        answer = box.StandardButton.Yes if name == "question" else box.StandardButton.Ok
        setattr(box, name, staticmethod(lambda *a, _answer=answer, **k: _answer))
    """Ecrans 2.1 (Task 21) : rangee Projets metier, selecteur de personnes."""
    from constructel_bridge.bridge_people_picker import PeoplePicker

    # 1. Page Charger : GoFiber avec « Aucun », puis avec Wyre et Orange.
    STATE["snap"] = snapshot21()
    dialog.render()
    dialog.show_page("load")
    app.processEvents()
    load = dialog._pages["load"]
    load._none_button.click()
    load._projet_buttons["GOFIBER"].click()
    app.processEvents()
    tree = load._selection._tree
    captions = [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]
    assert any(c.startswith("GoFiber") for c in captions), captions
    load._operator_buttons["wyre"].click()
    load._operator_buttons["orange"].click()
    load._projet_buttons["LIBRE"].click()
    app.processEvents()
    assert set(load._selection.selection().projet) == {"GOFIBER", "LIBRE"}
    load._load_button.click()            # load factice rend 0
    app.processEvents()

    # Selecteur de personnes (enregistrer / partager).
    picker = PeoplePicker(search_people, None, excluded=("x.deja",))
    picker.show()
    picker.input.setText("ale")
    picker.timer.timeout.emit()
    app.processEvents()
    assert picker._model.stringList(), "modele du completer vide"
    picker.choose(PEOPLE[0])
    picker.choose(PEOPLE[1])
    app.processEvents()
    combo = picker.list.itemWidget(picker.list.topLevelItem(0), 1)
    combo.setCurrentIndex(1)
    assert picker.chosen() == (("a.leroy", True), ("a.lemaire", False)), picker.chosen()
    picker.list.itemWidget(picker.list.topLevelItem(1), 2).click()
    app.processEvents()
    assert picker.chosen() == (("a.leroy", True),)
    picker.close()

    # 3. Dialogue « Enregistrer le projet courant… ».
    from constructel_bridge import bridge_qgis_dialogs as qd
    from constructel_bridge import bridge_qgis_store as qs
    from constructel_bridge.bridge_project_safety import Finding

    state = hm.CurrentProjectState("Ixelles", 4, "a.leroy")
    save = qd.SaveDialog((GOFIBER, LIBRE), None, state, FULL_CAPS,
                         lambda code, prefix, exclude: search_people(prefix, exclude), None)
    save.show()
    app.processEvents()
    assert save.objectName() == "bridgeHome"
    width, height = save.width(), save.height()
    assert width <= 640 and height <= 560, (width, height)
    save.name_edit.setText("Vue Ixelles / GoFiber")
    save.projet_combo.setCurrentIndex(1)
    save.people_radio.setChecked(True)
    app.processEvents()
    save.picker.input.setText("ale")
    save.picker.timer.timeout.emit()
    save.picker.choose(PEOPLE[0])
    save.picker.choose(PEOPLE[2])
    save.picker.list.itemWidget(save.picker.list.topLevelItem(1), 1).setCurrentIndex(1)
    request = save.request()
    assert request.visibility == hm.VISIBILITY_PEOPLE and request.projet_code == "GOFIBER", request
    assert request.people == (("a.leroy", False), ("b.alex", True)), request.people
    save.show_outcome(qs.StoreOutcome(qs.STATUS_NAME_TAKEN), "a.leroy")
    save.show_outcome(qs.StoreOutcome("unsafe", value=(Finding("macros"), Finding("action", "Points", "Py (type=1)"))),
                      "a.leroy")
    app.processEvents()
    save.reject()

    # 4. Dialogue de conflit (creation puis mise a jour) : chacun des trois boutons.
    for creating in (True, False):
        for button in ("rename_button", "overwrite_button", "cancel_button"):
            conflict = qd.ConflictDialog("Vue", creating, "version courante 5, modifiee le 2026-11-19 par bob")
            conflict.show()
            app.processEvents()
            assert conflict.cancel_button.isDefault()
            getattr(conflict, button).click()
            app.processEvents()
            LOG.append(("conflict", creating, conflict.choice()))

    # 5. Dialogue « Partager… » sur un de mes projets, avec une ligne inoperante.
    from constructel_bridge.bridge_qgis_projects import ShareRow

    share_actions = qgis_actions()
    share = qd.ShareDialog(MINE, share_actions, FULL_CAPS, None)
    share.show()
    app.processEvents()
    assert share.objectName() == "bridgeHome" and share.who.topLevelItemCount() == 2
    assert share.width() <= 640 and share.height() <= 560, (share.width(), share.height())
    assert share.who.topLevelItem(1).font(0).italic()          # ligne inoperante
    share.who.itemWidget(share.who.topLevelItem(0), 1).setCurrentIndex(0)
    share.who.itemWidget(share.who.topLevelItem(1), 2).click()
    share.projet_box.setChecked(True)
    share.picker.choose(PEOPLE[0])
    plan = share.plan()
    assert plan.share_project is True and plan.unshare == ("c.vieux",), plan
    share.apply()
    app.processEvents()

    # 6. Confirmation de suppression (reponse factice, puis QMessageBox.question remplacee).
    assert qd.confirm_delete(None, "Vue", ask=lambda title, text: LOG.append(("ask", title)) or True)
    assert qd.confirm_delete(None, "Vue")

    # 2. Page Projets QGIS 2.1 : trois sections, selection de « mien », recherche.
    from constructel_bridge.bridge_home import HomeDialog
    import dataclasses

    STATE["snap"] = snapshot21()
    home = HomeDialog(dataclasses.replace(actions(), qgis=qgis_actions()), None)
    home.resize(1100, 700)
    home.show()
    home.show_page("projects")
    app.processEvents()
    page = home._pages["projects"]
    assert page._mode == "qgis", page._mode
    assert page._tree.topLevelItemCount() == 3
    assert_names_fit(page._tree, 3)
    mine_section = page._tree.topLevelItem(0)
    page._tree.setCurrentItem(mine_section.child(0))
    app.processEvents()
    assert page._share_button.isEnabled() and page._delete_button.isEnabled()
    page._search.setText("gofib")
    app.processEvents()
    assert_names_fit(page._tree, 3)
    page._search.setText("")
    app.processEvents()
    assert_names_fit(page._tree, 3)
    page._delete_selected(ask=lambda title, text: True) if page._selected_own_row() else None
    app.processEvents()

    # 7. Login partage puis base sans capacites : rendu et page Projets.
    for snap21 in (snapshot21(nominative=False), snapshot21(capabilities=pj.NO_CAPABILITIES)):
        STATE["snap"] = snap21
        home.render()
        home.show_page("projects")
        app.processEvents()
        LOG.append(("mode", home._pages["projects"]._mode))
        tree = home._pages["projects"]._tree
        assert_names_fit(tree, 3 if home._pages["projects"]._mode == "nominative" else 2)

    # 8. Changement de langue EN puis PT, page Projets affichee.
    STATE["snap"] = snapshot21()
    home.render()
    home.show_page("projects")
    for code in ("en", "pt"):
        home._lang_buttons[code].click()
        app.processEvents()
    home.reject()
    app.processEvents()


def assert_names_fit(tree, columns: int) -> None:
    """En-tetes visibles et colonne 0 assez large pour chaque nom affiche
    (sections, groupes, projets) : aucun nom tronque."""
    assert not tree.isHeaderHidden() and tree.columnCount() == columns, (tree.isHeaderHidden(), tree.columnCount())
    labels = [tree.headerItem().text(c) for c in range(columns)]
    assert all(labels), labels
    metrics = tree.fontMetrics()
    iterator = QtWidgets.QTreeWidgetItemIterator(tree)
    while iterator.value() is not None:
        item = iterator.value()
        depth, parent = 1, item.parent()
        while parent is not None:
            depth, parent = depth + 1, parent.parent()
        visible = all(p.isExpanded() for p in _ancestors(item))
        need = metrics.horizontalAdvance(item.text(0)) + depth * tree.indentation()
        if visible:
            assert tree.columnWidth(0) >= need, (item.text(0), tree.columnWidth(0), need)
        iterator += 1
    LOG.append(("columns", labels, tree.columnWidth(0)))


def _ancestors(item):
    parent = item.parent()
    while parent is not None:
        yield parent
        parent = parent.parent()


def actions():
    return hm.HomeActions(
        snapshot=lambda: STATE["snap"],
        connect=lambda: LOG.append("connect"),
        load=lambda *a: LOG.append(("load", len(a))) or 0,
        list_projects=lambda: [{"name": "Ixelles", "schema": "wyre", "description": "essai", "updated": ""},
                               {"name": "Gofiber", "schema": "projet", "description": "", "updated": ""}],
        open_project=lambda schema, name: LOG.append(("open", schema, name)) or True,
        diagnostic_inputs=lambda: ("connecte (essai)", [], {"host": "127.0.0.1", "port": 9, "cafile": "",
                                                           "installed_version": "2.0.2"}),
        diagnostic_action=lambda check: [],
        configure_sharing=lambda kind: LOG.append(("configure", kind)) or "ok",
        make_wizard=lambda parent: QtWidgets.QWizard(parent),
        set_language=lambda code: LOG.append(("lang", code)),
        save_presets=lambda presets: LOG.append(("presets", len(presets))),
    )


def smoke_211_projet_only() -> None:
    """2.1.1 : login « projet seul » (aucun operateur, scope PROJET, groupe
    ftth_reader_communs) : GoFiber coche avec la tuile OSIRIS ; la couche des
    zones gelees est servie par la vue osiris.v_frozen_zones_communs, puis
    reconnue « deja chargee » (grisee) par le vrai arbre Qt. 2.5.0 : idem pour
    les hypercoordinations, deviations et evenements (vues *_communs), que
    le filtre d'emprise OSIRIS ne touche jamais."""
    import dataclasses

    from _pytest.monkeypatch import MonkeyPatch

    from constructel_bridge import bridge_osiris_filter as of
    from constructel_bridge import bridge_project_init as bpi
    from constructel_bridge.bridge_home import HomeDialog
    from constructel_bridge.bridge_operators import CATALOG_FALLBACKS
    from constructel_bridge_tests.fakes19 import install_fake_project

    patch = MonkeyPatch()
    try:
        project = install_fake_project(bpi, patch)
        fallback = frozenset(CATALOG_FALLBACKS)       # decision de connexion : tables illisibles, vues lisibles
        loads = []

        def load(operators, selection, basemaps, styles, suffix):
            count = 0
            for schema, keys in selection.load_plan() or [(None, frozenset(bp.ALWAYS_KEYS))]:
                count += bpi.init_project({}, "", set(keys), add_basemap=False, apply_styles=False,
                                          operator=None, fallback_keys=fallback)
            for code, tables in selection.projet.items():
                count += bpi.load_projet_layers({}, "", GOFIBER, tables, False)
            loads.append((tuple(operators), count))
            return count

        STATE["snap"] = dataclasses.replace(snapshot21(), operators=(), header="ext.user · projet GOFIBER",
                                            counts=LoadedCounts({}, 0, 0))
        home = HomeDialog(dataclasses.replace(actions(), load=load, qgis=qgis_actions()), None)
        home.show()
        home.show_page("load")
        app.processEvents()
        page = home._pages["load"]
        assert page._operator_buttons == {} and page._none_button.isChecked()
        page._projet_buttons["GOFIBER"].click()
        page._selection.toggle_tile("osiris")
        app.processEvents()
        assert set(CATALOG_FALLBACKS) <= set(page._selection.selection().common), page._selection.selection()
        page._load_button.click()
        app.processEvents()
        assert loads and loads[0][0] == () and loads[0][1] >= 1, loads
        for key, (table, view) in CATALOG_FALLBACKS.items():
            assert project.count_pg(*view) == 1, f"{key} non servie par la vue {view}"
            assert project.count_pg(*table) == 0, key
            (layer,) = project.pg_layers(*view)
            assert layer.name() == table[1] and of.osiris_table_of(layer) is None, key
        # Fenetre rouverte : la couche chargee depuis la vue est grisee (T9-c2b).
        home = HomeDialog(dataclasses.replace(actions(), load=load, qgis=qgis_actions()), None)
        home.show()
        home.show_page("load")
        app.processEvents()
        for key in CATALOG_FALLBACKS:
            item = home._pages["load"]._selection._items[(None, key)]
            assert item.isDisabled() and item.checkState(0) == QtCore.Qt.CheckState.Unchecked, key
            assert key not in home._pages["load"]._selection.selection().common
        home.reject()
        app.processEvents()
        LOG.append(("projet_only", loads[0][1]))
    finally:
        patch.undo()


def smoke_disquette() -> None:
    """Disquette d'un projet en base : writeProject du stockage avec un VRAI
    QIODevice (QBuffer) et un vrai QByteArray (conversion en octets) ; la base
    QgsProjectStorage reste une doublure (pas de QGIS ici)."""
    import io
    import zipfile

    from constructel_bridge import bridge_db_save as dbs

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Vue.qgs", "<qgis/>")
    archive = buf.getvalue()
    device = QtCore.QBuffer()
    device.setData(QtCore.QByteArray(archive))
    assert device.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)
    received = []

    class _Context:
        def __init__(self):
            self.messages = []

        def pushMessage(self, message, level=None):  # noqa: N802
            self.messages.append(message)

    storage = dbs.storage_class()(lambda uri, data: received.append((uri, data)) or (True, ""))
    uri = dbs.bridge_uri("Vue Ixelles / lot 2")
    assert storage.writeProject(uri, device, _Context()) is True
    assert received == [(uri, archive)] and isinstance(received[0][1], bytes)
    refused = dbs.storage_class()(lambda uri, data: (False, "conflit"))
    device.seek(0)
    context = _Context()
    assert refused.writeProject(uri, device, context) is False and context.messages == ["conflit"]
    LOG.append(("disquette", len(archive)))


def _resource_row(source_id, name, state="ok", reason="", algorithm_ids=(), algorithm_names=(),
                  duplicate_of=(), path="", kept=""):
    from constructel_bridge import bridge_resources_model as rm

    return rm.ResourceRow(key=f"catalogue:{source_id}", kind="script", name=name, detail="1.2.0", state=state,
                          reason=reason, kept_version=kept, duplicate_of=tuple(duplicate_of),
                          algorithm_ids=tuple(algorithm_ids), algorithm_names=tuple(algorithm_names),
                          description="Atlas PDF", source_id=source_id, sha256="a" * 64, path=path)


def smoke_resources() -> None:
    """Dock « Ressources Constructel » et dialogue Détails avec de VRAIS
    widgets : rendu d'un groupe catalogue (une ligne a 1 algorithme, une a 2,
    une indisponible, une en doublon), recherche, menu ⋯, Détails sur une
    copie ecrite dans un dossier temporaire, puis lecture en cours et
    catalogue jamais lu."""
    import tempfile

    from constructel_bridge import bridge_resources_dock as rd
    from constructel_bridge import bridge_resources_model as rm

    runs, details = [], []
    dock = rd.ResourcesDock(None, lambda: LOG.append("res_refresh"),
                            lambda row, alg: runs.append(alg),
                            lambda key, row, group: details.append(row.source_id if row is not None else key))
    one = _resource_row("layers_to_atlas", "Layers to Atlas — Atlas PDF",
                        algorithm_ids=("constructel:layers_to_atlas",), algorithm_names=("Layers to Atlas",))
    two = _resource_row("merge", "Fusion GPKG par JMS", algorithm_ids=("constructel:a", "constructel:b"),
                        algorithm_names=("A", "B"))
    broken = _resource_row("geo", "Géocodeur As-Built", "unavailable", "altered")
    dup = _resource_row("dup", "Doublon", "kept_previous", "hash", algorithm_ids=("constructel:dup",),
                        algorithm_names=("Doublon",), duplicate_of=("script:dup",), kept="1.4.0")
    group = rm.DockGroup("catalogue", "", (one, two, broken, dup))
    dock.render(rd.DockView((group,), "res.status_offline", {"date": "01/12 14:32"}, False, True))
    dock.show()
    app.processEvents()
    top = dock._tree.topLevelItem(0)
    assert dock._tree.topLevelItemCount() == 1 and top.childCount() == 4 and top.isExpanded()
    assert dock.objectName() == rd.DOCK_OBJECT_NAME and dock.widget().objectName() == "bridgeResources"
    assert "background: #" not in dock.widget().styleSheet()
    cell = dock._tree.itemWidget(top.child(0), 3)
    run, more = cell.findChildren(QtWidgets.QToolButton)
    run.click()
    assert runs == ["constructel:layers_to_atlas"], runs
    assert more.menu() is not None and more.menu().actions()
    more.menu().actions()[1].trigger()
    assert details == ["layers_to_atlas"], details
    run_two = dock._tree.itemWidget(top.child(1), 3).findChildren(QtWidgets.QToolButton)[0]
    assert len(run_two.menu().actions()) == 2
    assert not dock._tree.itemWidget(top.child(2), 3).findChildren(QtWidgets.QToolButton)[0].isEnabled()
    dock._search.setText("fusion")
    app.processEvents()
    assert dock._tree.topLevelItem(0).childCount() == 1
    dock._search.setText("zzz")
    app.processEvents()
    assert dock._tree.topLevelItemCount() == 0 and not dock._empty.isHidden()
    dock._search.setText("")
    app.processEvents()
    assert dock._tree.topLevelItem(0).childCount() == 4

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "processing").mkdir()
        (root / "processing" / "layers_to_atlas.py").write_text("class A:\n    pass\n", encoding="utf-8")
        (root / "svg").mkdir()
        (root / "svg" / "constructel.svg").write_text("<svg/>", encoding="utf-8")
        (root / "README.txt").write_text("lisez-moi", encoding="utf-8")
        dialog = rd.ResourceDetailsDialog(None, _resource_row(
            "layers_to_atlas", "Layers to Atlas", algorithm_ids=("constructel:layers_to_atlas",), path=tmp))
        dialog.show()
        app.processEvents()
        assert dialog.objectName() == "bridgeHome" and dialog._code.isReadOnly()
        assert "class A" in dialog._code.toPlainText()
        assert dialog.width() <= 1366 and dialog.height() <= 768
        dialog._files.setCurrentRow(0)
        app.processEvents()
        assert dialog._code.toPlainText() == "lisez-moi"
        dialog.reject()
        app.processEvents()

    dock.render(rd.DockView((group,), "res.status_syncing", {}, True, True))
    app.processEvents()
    assert not dock._refresh.isEnabled()
    dock.render(rd.DockView((), "res.status_never", {}, False, False))
    app.processEvents()
    assert dock._tree.topLevelItemCount() == 0 and dock._refresh.isEnabled()
    dock.close()
    dock.deleteLater()
    app.processEvents()
    LOG.append(("resources", 4, len(runs) + len(details)))
    smoke_resources_collections()
    smoke_resources_controller()


def smoke_resources_collections() -> None:
    """2.4 : dock groupé par collection avec de VRAIS widgets — catalogue,
    collection avec ⚙ (une ligne à approuver, une à visibilité élargie),
    collection vide au propriétaire, « Mes ressources hors collection »,
    « + Nouvelle collection » ; menus contextuels d'une ligne et d'un en-tête
    construits puis fermés sans être exécutés ; largeur 1366×768."""
    from constructel_bridge import bridge_resources_dock as rd
    from constructel_bridge import bridge_resources_model as rm

    actions, runs = [], []
    dock = rd.ResourcesDock(None, lambda: None, lambda row, alg: runs.append(alg),
                            lambda key, row, group: actions.append(key))
    catalogue = rm.DockGroup("catalogue", "", (_resource_row("atlas", "Atlas", algorithm_ids=("constructel:atlas",)),))

    def shared(rid, name, **kw):
        base = dict(key=f"shared:{rid}", kind="script", name=name, detail="v2 · J. Lemaire", state="ok", reason="",
                    kept_version="", duplicate_of=(), algorithm_ids=(), algorithm_names=(), description="",
                    source_id=rid, sha256="b" * 64, path="", origin="shared", resource_id=rid, collection_id="c1",
                    owner_display="J. Lemaire", trust="trusted")
        base.update(kw)
        return rm.ResourceRow(**base)

    pending = shared("r1", "Export B1", state="pending", trust="pending")
    widened = shared("r2", "Contrôle profondeurs", is_mine=True, widened=True,
                     algorithm_ids=("constructel:r2_x",), algorithm_names=("Contrôle",))
    gofiber = rm.DockGroup("collection", "Outils GoFiber", (pending, widened), collection_id="c1",
                           parts=(("coll.vis_projet_all", {"code": "GOFIBER"}), ("coll.vis_readers", {"count": 2})),
                           role="owner")
    empty = rm.DockGroup("collection", "Mes brouillons", (), collection_id="c2", parts=(("coll.vis_private", {}),),
                         role="owner")
    mine = rm.DockGroup("mine", "", (shared("r3", "Brouillon", is_mine=True, collection_id=""),))
    dock.render(rd.DockView((catalogue, gofiber, empty, mine), "res.status_read", {"date": "02/12 10:00"}, False,
                            False, True))
    dock.resize(380, 700)
    dock.show()
    app.processEvents()
    assert dock._tree.topLevelItemCount() == 4 and not dock._new_collection.isHidden()
    head = dock._tree.topLevelItem(1)
    gear = dock._tree.itemWidget(head, 3)
    assert isinstance(gear, QtWidgets.QToolButton) and head.text(0).startswith("Outils GoFiber · ")
    gear.click()
    assert actions == ["manage"], actions
    assert dock._tree.itemWidget(dock._tree.topLevelItem(2), 3) is not None   # collection vide gardée
    run_pending = dock._tree.itemWidget(head.child(0), 3).findChildren(QtWidgets.QToolButton)[0]
    assert run_pending.isEnabled()
    run_pending.click()
    assert runs == [None], runs
    assert rd.tr("res.badge_widened") in head.child(1).text(2)
    for item in (head.child(1), head, dock._tree.topLevelItem(3)):
        menu = dock.context_menu_for(item)
        assert menu is not None and menu.actions()
        menu.close()
        menu.deleteLater()
    assert dock.context_menu_for(dock._tree.topLevelItem(0)) is None
    dock._new_collection.click()
    assert actions[-1] == "new_collection"
    dock._search.setText("export")
    app.processEvents()
    assert dock._tree.topLevelItemCount() == 1
    assert dock.width() <= 1366 and dock.height() <= 768
    dock.close()
    dock.deleteLater()
    app.processEvents()
    LOG.append(("resources_collections", 4, len(actions)))
    smoke_trust()


def smoke_trust() -> None:
    """2.4 : dialogue de confiance avec de VRAIS widgets — avertissement,
    code en lecture seule depuis une copie temporaire, « Annuler » par défaut,
    « Faire confiance » accepte ; borné à 1366×768."""
    import tempfile

    from constructel_bridge import bridge_resources_dock as rd
    from constructel_bridge import bridge_resources_model as rm

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "script.py").write_text("import os\nprint('jamais importé ici')\n", encoding="utf-8")
        (root / "styles").mkdir()
        (root / "styles" / "a.qml").write_text("<qgis/>", encoding="utf-8")
        row = rm.ResourceRow(key="shared:r1", kind="script", name="Export B1", detail="v2 · J. Lemaire",
                             state="pending", reason="", kept_version="", duplicate_of=(), algorithm_ids=(),
                             algorithm_names=(), description="", source_id="r1", sha256="b" * 64, path=tmp,
                             origin="shared", resource_id="r1", owner_display="J. Lemaire", trust="pending")
        results = []
        for accept in (False, True):
            dialog = rd.TrustDialog(None, row, "J. Lemaire", "01/12/2026 14:32", ["Outils GoFiber"])
            dialog.show()
            app.processEvents()
            assert dialog._code.isReadOnly() and "jamais importé" in dialog._code.toPlainText()
            assert dialog._files.count() == 2 and dialog._cancel_button.isDefault()
            assert dialog._warning.text() == rd.tr("res.trust_warning", author="J. Lemaire")
            assert dialog.width() <= 1366 and dialog.height() <= 768
            (dialog._trust_button if accept else dialog._cancel_button).click()
            app.processEvents()
            results.append(dialog.result())
            dialog.deleteLater()
        assert results == [0, 1], results
    app.processEvents()
    LOG.append(("trust", 2))


def smoke_resources_controller() -> None:
    """Contrôleur réel sur une vraie QMainWindow : install (aucun réseau),
    dock affiché, lecture ⟳ hors connexion (fetch qui lève), unload."""
    import tempfile

    from constructel_bridge import bridge_diagnostic
    from constructel_bridge import bridge_resources as br

    window = QtWidgets.QMainWindow()
    window.setCentralWidget(QtWidgets.QWidget())
    messages = []

    class _Bar:
        def pushWarning(self, title, text):  # noqa: N802
            messages.append(text)

    class _Iface:
        def mainWindow(self):  # noqa: N802
            return window

        def addDockWidget(self, area, dock):  # noqa: N802
            window.addDockWidget(area, dock)

        def removeDockWidget(self, dock):  # noqa: N802
            window.removeDockWidget(dock)

        def messageBar(self):  # noqa: N802
            return _Bar()

    fetched = []

    def offline(url, timeout, max_bytes):
        fetched.append(url)
        raise OSError("hors réseau")

    real_fetch = bridge_diagnostic.fetch_bytes
    bridge_diagnostic.fetch_bytes = offline
    try:
        with tempfile.TemporaryDirectory() as profile:
            controller = br.ResourcesController(_Iface(), profile, None, lambda message: None,
                                                run_task=lambda fn, done: done(None, fn(None)))
            action = controller.install()
            assert fetched == [] and action.text() == br.tr("menu.resources")
            window.show()
            controller._dock.show()
            app.processEvents()
            assert fetched, "l'ouverture du dock lit le catalogue"
            assert controller._dock._status.text() == br.tr("res.status_never")
            controller._dock._refresh.click()
            app.processEvents()
            controller.unload()
            app.processEvents()
    finally:
        bridge_diagnostic.fetch_bytes = real_fetch
    window.close()
    window.deleteLater()
    app.processEvents()
    LOG.append(("resources_controller", len(fetched), len(messages)))


def smoke_connection_lost() -> None:
    """2.3 : connexion perdue et non rouverte -> la page Projets affiche le
    message traduit (jamais une liste vide silencieuse)."""
    import dataclasses

    from constructel_bridge.bridge_home import HomeDialog

    from constructel_bridge.i18n import tr

    message = tr("conn.lost_failed", error="timeout expired")
    STATE["snap"] = dataclasses.replace(snapshot(), connection_error=message)
    lost = actions()
    lost = dataclasses.replace(lost, list_projects=lambda: None)
    dialog = HomeDialog(lost, None, page="projects")
    dialog.show()
    app.processEvents()
    projects = dialog._pages["projects"]
    assert projects._message.text() == message, projects._message.text()
    assert projects._message.isVisible()
    dialog.reject()
    app.processEvents()
    LOG.append(("connection_lost", 1))


def _collection_row(**kw):
    from constructel_bridge import bridge_collections_store as cs

    base = dict(id="c1", name="Outils GoFiber", description="", owner="sducournau", owner_display="Simon",
                projet_id=None, projet_code=None, projet_label=None, share_project=False,
                attached_qgis_project=None, version=1, my_role="owner", can_add=True, reader_count=0,
                contributor_count=0, item_count=0, updated_at="2026-12-01T10:00:00")
    base.update(kw)
    return cs.CollectionRow(**base)


def smoke_collections_dialogs() -> None:
    """Dialogues des collections (2.4) avec de VRAIS widgets : Ajouter (mode
    ajout puis mise à jour), Nouvelle collection avec projet métier coché et
    une personne contributrice, conflit de publication (création, mise à
    jour). Tailles bornées à 1366×768."""
    from constructel_bridge import bridge_collections_dialogs as cd

    gofiber = _collection_row(id="c1", projet_id="p1", projet_code="GOFIBER", share_project=True,
                              contributor_count=2)
    created = _collection_row(id="c9", name="Mes brouillons")
    add = cd.AddToCollectionDialog("Export B1", "add", [gofiber], (), cd.PublishForm(None, "Export B1", "", ()),
                                   lambda: ["/tmp/style/b1.qml"], lambda: created)
    add.show()
    app.processEvents()
    assert add.ok_button.isEnabled() and add.objectName() == "bridgeHome"
    assert "GOFIBER" in add.visible_label.text()
    add.attach_button.click()
    add.new_button.click()
    app.processEvents()
    assert add.form().collection_id == "c9" and add.form().attachments == ("/tmp/style/b1.qml",)
    assert add.width() <= 1366 and add.height() <= 768
    add.attachments_list.setCurrentRow(0)
    add.remove_button.click()
    assert add.form().attachments == ()
    add.reject()
    update = cd.AddToCollectionDialog("Export B1", "update", [gofiber], ("Mes brouillons",),
                                      cd.PublishForm(None, "Export B1", "desc", ()), lambda: [], lambda: None)
    update.show()
    app.processEvents()
    assert update.form().collection_id is None and update.ok_button.isEnabled()
    update.collection_combo.setCurrentIndex(1)
    assert update.form().collection_id == "c1"
    update.reject()

    new = cd.NewCollectionDialog((pj.ProjetInfo("p1", "GOFIBER", "GoFiber", None, ()),), ("Tracé Ixelles",),
                                 lambda code, prefix, exclude: [EligibleUser("jlemaire", "J. Lemaire", "SIG")])
    new.show()
    app.processEvents()
    assert not new.share_check.isEnabled()
    new.projet_combo.setCurrentIndex(1)
    new.share_check.setChecked(True)
    new.qgis_combo.setCurrentIndex(1)
    new.name_edit.setText("Outils GoFiber")
    new.picker.choose(EligibleUser("jlemaire", "J. Lemaire", "SIG"))
    new.picker.set_right("jlemaire", True)
    app.processEvents()
    request = new.request()
    assert request.share_project and request.contributors == ("jlemaire",) and request.qgis_project == "Tracé Ixelles"
    assert new.width() <= 1366 and new.height() <= 768
    new.reject()

    for creating in (True, False):
        conflict = cd.PublishConflictDialog("Export B1", creating, "")
        conflict.show()
        app.processEvents()
        conflict.reject()
    app.processEvents()
    LOG.append(("collections_dialogs", 4))


def smoke_window_reconnect() -> None:
    """2.3.1 : fenetre ouverte, connexion perdue puis retablie. Activation de
    la fenetre apres une pause -> verification (echec : message en direct sur
    Projets et sur la rangee Projets metier de Charger) ; dialogue enfant
    ouvert -> redessin reporte ; « Actualiser » apres le retour du reseau ->
    reconnexion, redessin differe, listes relues."""
    import dataclasses

    from constructel_bridge.bridge_home import HomeDialog
    from constructel_bridge.i18n import tr

    message = tr("conn.lost_failed", error="timeout expired")
    link = {"alive": True, "error": "", "dialog": None, "checks": 0}
    STATE["snap"] = dataclasses.replace(snapshot21(), connection_error="")

    def check_session():
        link["checks"] += 1
        if not link["alive"]:
            link["error"] = message
            return False
        if link["error"]:                       # reconnexion reussie : redessin differe (plugin)
            link["error"] = ""
            link["dialog"].schedule_redraw()
        return True

    def list_projects():
        if not link["alive"]:
            return None
        return [{"name": "Ixelles", "schema": "wyre", "description": "essai", "updated": ""}]

    def list_visible():
        return list([MINE]) if link["alive"] else None

    base = actions()
    live = dataclasses.replace(base, list_projects=list_projects, check_session=check_session,
                               connection_error=lambda: link["error"],
                               qgis=dataclasses.replace(qgis_actions(), list_visible=list_visible))
    dialog = HomeDialog(live, None, page="projects")
    link["dialog"] = dialog
    dialog.show()
    app.processEvents()
    projects = dialog._pages["projects"]
    assert projects._refresh_button.isVisible() and projects._tree.topLevelItemCount() > 0

    # Pause : la connexion meurt ; la fenetre redevient active apres 61 s.
    link["alive"] = False
    dialog._checked_at -= 61
    QtWidgets.QApplication.sendEvent(dialog, QtCore.QEvent(QtCore.QEvent.Type.WindowActivate))
    app.processEvents()
    assert link["checks"] == 1, link
    projects = dialog._pages["projects"]
    assert projects._message.text() == message, projects._message.text()
    assert projects._message.isVisible() and not projects._tree.isVisible()
    dialog._sidebar.setCurrentRow(0)            # page Charger : rangee Projets metier
    app.processEvents()
    load = dialog._pages["load"]
    assert load._projets_error is not None and load._projets_error.text() == message

    # Dialogue enfant ouvert : un redessin demande attend sa fermeture.
    child = QtWidgets.QDialog(dialog)
    child.setModal(True)
    child.show()
    app.processEvents()
    dialog.schedule_redraw()
    app.processEvents()
    assert dialog._pages["load"] is load, "redessin pendant un dialogue enfant"
    child.reject()
    app.processEvents()
    QtWidgets.QApplication.sendEvent(dialog, QtCore.QEvent(QtCore.QEvent.Type.WindowActivate))
    app.processEvents()
    assert dialog._pages["load"] is not load

    # Reseau revenu : « Actualiser » sur Projets -> reconnexion, listes relues.
    link["alive"] = True
    dialog._sidebar.setCurrentRow(1)
    app.processEvents()
    projects = dialog._pages["projects"]
    projects._refresh_button.click()
    app.processEvents()
    projects = dialog._pages["projects"]
    assert not projects._message.isVisible(), projects._message.text()
    # Recherche gardee d'un redessin a l'autre ; session saine apres une
    # pause : verifiee, page jamais detruite.
    projects._search.setText("Ixe")
    dialog._checked_at -= 61
    checks = link["checks"]
    QtWidgets.QApplication.sendEvent(dialog, QtCore.QEvent(QtCore.QEvent.Type.WindowActivate))
    app.processEvents()
    assert link["checks"] == checks + 1 and dialog._pages["projects"] is projects
    assert projects._search.text() == "Ixe"
    # Curseur d'attente (action de page en cours) : redessin reporte.
    QtWidgets.QApplication.setOverrideCursor(QtGui.QCursor(QtCore.Qt.CursorShape.WaitCursor))
    dialog.schedule_redraw()
    app.processEvents()
    assert dialog._pages["projects"] is projects, "redessin pendant une action de page"
    QtWidgets.QApplication.restoreOverrideCursor()
    QtWidgets.QApplication.sendEvent(dialog, QtCore.QEvent(QtCore.QEvent.Type.WindowActivate))
    app.processEvents()
    projects = dialog._pages["projects"]
    assert projects._search.text() == "Ixe", projects._search.text()
    projects._search.setText("")
    assert projects._tree.topLevelItemCount() > 0
    assert any(entry[0] == "qgis" and entry[1].name == MINE.name for entry in projects._entries)
    assert dialog._pages.get("load") is None or dialog._pages["load"]._projets_error is None
    dialog.reject()
    app.processEvents()

    # Cas de production : fenetre en exec() (elle est alors le modal actif).
    modal = HomeDialog(live, None, page="projects")
    link["dialog"] = modal
    seen = {}

    def inside_exec():
        page = modal._pages["projects"]
        seen["modal_is_self"] = QtWidgets.QApplication.activeModalWidget() is modal
        modal.schedule_redraw()
        app.processEvents()
        seen["redrawn"] = modal._pages["projects"] is not page
        modal.accept()

    QtCore.QTimer.singleShot(0, inside_exec)
    modal.exec()
    assert seen == {"modal_is_self": True, "redrawn": True}, seen
    modal.deleteLater()
    app.processEvents()
    LOG.append(("window_reconnect", link["checks"]))


def smoke_collection_manage() -> None:
    """Dialogue « Gérer les collections » (2.4, PR B) avec de VRAIS widgets :
    propriétaire (réglages éditables, membres, retrait de toute ressource),
    contributeur (ses ressources, dont une à visibilité élargie, quitter) et
    lecteur (voir, quitter). Tailles bornées à 1366×768."""
    from constructel_bridge import bridge_collections_manage as cm
    from constructel_bridge import bridge_collections_store as cs

    def item(rid, mine, widened=None, owner="jlemaire"):
        return cs.ItemRow("c1", rid, owner, "J. Lemaire", "2026-12-01T10:00:00", True, mine, widened)

    def resource(rid, name):
        return cs.SharedResourceRow(rid, name, "script", "", "jlemaire", "J. Lemaire", 3, "0123456789abcdef" * 4,
                                    "2026-12-01T14:32:00", "J. Lemaire", False, 0, 10, "u2", "u1", ("c1",))

    calls = []
    callbacks = cm.ManageCallbacks(
        save=lambda cid, form: calls.append(("save", form)), delete=lambda cid: calls.append(("delete",)),
        leave=lambda cid: calls.append(("leave",)), remove_item=lambda cid, rid: calls.append(("remove", rid)),
        acknowledge=lambda cid, rid: calls.append(("ack", rid)), update_resource=lambda rid: calls.append(("upd", rid)),
        members=lambda cid: [cs.MemberRow("jlemaire", "J. Lemaire", "SIG", "contributor", True),
                             cs.MemberRow("abel", None, None, "reader", False)],
        search=lambda code, prefix, exclude: [EligibleUser("zoe", "Zoé", "SIG")])
    resources = (resource("r1", "Export_B1"), resource("r2", "Styles B1"))
    for role, items in (("owner", (item("r1", False), item("r2", False))),
                        ("contributor", (item("r1", True, True), item("r2", False))),
                        ("reader", (item("r1", False),))):
        snap = cs.CollectionsSnapshot(
            (_collection_row(id="c1", my_role=role, projet_id="p1", projet_code="GOFIBER", share_project=False,
                             attached_qgis_project="Tracé Uccle", reader_count=1, contributor_count=1),
             _collection_row(id="c2", name="Mes brouillons")), items, resources)
        d = cm.CollectionManageDialog(snap, "c1", (pj.ProjetInfo("p1", "GOFIBER", "GoFiber", None, ()),),
                                      ("Tracé Ixelles",), callbacks)
        d.show()
        app.processEvents()
        assert d.objectName() == "bridgeHome" and d.width() <= 1366 and d.height() <= 768
        assert not d.projet_combo.isEnabled()
        owner = role == "owner"
        assert d.save_button.isVisible() is owner and d.delete_button.isVisible() is owner
        assert d.leave_button.isVisible() is (not owner) and d.members_box.isVisible() is owner
        assert d.name_edit.isEnabled() is owner
        if owner:
            assert d.member_logins() == ["abel", "jlemaire"] and d.row_buttons("r1") == [cm.tr("coll.res_remove")]
            # revue I3 : colonnes à la taille du contenu (texte jamais élidé)
            metrics = d.resources_tree.fontMetrics()
            row0 = d.resources_tree.topLevelItem(0)
            for column in range(3):
                assert d.resources_tree.columnWidth(column) >= metrics.horizontalAdvance(row0.text(column)), column
            caption = d.members_tree.topLevelItem(0).text(0)
            assert d.members_tree.columnWidth(0) >= d.members_tree.fontMetrics().horizontalAdvance(caption)
            # revue I2 : une action sur une ressource garde la saisie
            d.name_edit.setText("Nom en cours")
            d.reload(snap, "c1", keep_edits=True)
            assert d.name_edit.text() == "Nom en cours"
            d.name_edit.setText("Outils GoFiber")
            d.picker.choose(EligibleUser("zoe", "Zoé", "SIG"))
            d.set_member_role("abel", "contributor")
            d.share_check.setChecked(True)
            d.qgis_combo.setCurrentIndex(1)
            d.save_button.click()
            form = calls[-1][1]
            assert form.share_project and form.qgis_project == "Tracé Ixelles"
            assert form.members == (("abel", "contributor"), ("jlemaire", "contributor"), ("zoe", "reader"))
            d.collection_combo.setCurrentIndex(0)       # « Mes brouillons » (c2) avant « Outils GoFiber »
            app.processEvents()
            assert d.selected_id() == "c2" and not d.share_check.isVisible()
        elif role == "contributor":
            assert d.row_buttons("r1") == [cm.tr("coll.res_update"), cm.tr("coll.res_remove"), cm.tr("coll.res_ack")]
            assert d.row_buttons("r2") == []
            for button in d.row_button_widgets("r1"):
                button.click()
            assert calls[-3:] == [("upd", "r1"), ("remove", "r1"), ("ack", "r1")]
        else:
            d.leave_button.click()
            assert calls[-1] == ("leave",)
        d.reload(cs.CollectionsSnapshot((), (), ()), None)
        app.processEvents()
        assert not d.empty_label.isHidden() and d.selected_id() is None
        d.reject()
    app.processEvents()
    LOG.append(("collection_manage", 3))


def smoke_osiris_filter() -> None:
    """2.5 : bascule « Filtrer OSIRIS sur l'emprise du projet » avec une VRAIE
    QAction dans un vrai QMenu de QToolButton : masquee sans la vue, clic
    (trigger) qui pose puis retire le filtre, couche en edition ajustee a la
    fin de l'edition (vrai signal pyqtSignal), bascule grisee sans emprise,
    puis geste de reparation : projet filtre rouvert sur une base sans la
    colonne -> filtre retire d'office, un message, bascule masquee ensuite."""
    from constructel_bridge import bridge_osiris_filter as of
    from constructel_bridge.bridge_osiris_filter_controller import OsirisFilterController, install_toggle_action
    from constructel_bridge.i18n import tr

    class _Fields:
        def indexOf(self, name):  # noqa: N802
            return 2 if name == of.OPERATOR_CODES_COLUMN else -1

    class _Layer(QtCore.QObject):
        editingStopped = QtCore.pyqtSignal()

        def __init__(self, table, editing=False):
            super().__init__()
            self._table, self._subset, self._props, self.editing = table, "", {}, editing

        def id(self):
            return self._table

        def providerType(self):  # noqa: N802
            return "postgres"

        def source(self):
            return f"dbname='farois_ftth' key='ogc_fid' table=\"osiris\".\"{self._table}\" (geom)"

        def name(self):
            return self._table

        def isValid(self):  # noqa: N802
            return True

        def fields(self):
            return _Fields()

        def isEditable(self):  # noqa: N802
            return self.editing

        def subsetString(self):  # noqa: N802
            return self._subset

        def setSubsetString(self, subset):  # noqa: N802
            if self.editing:
                return False
            self._subset = subset
            return True

        def customProperty(self, key, default=None):  # noqa: N802
            return self._props.get(key, default)

        def setCustomProperty(self, key, value):  # noqa: N802
            self._props[key] = value

        def removeCustomProperty(self, key):  # noqa: N802
            self._props.pop(key, None)

    class _Project:
        def __init__(self, layers):
            self.entries = {("bridge", "operator"): "wyre,orange",
                            ("bridge", "operator_labels"): '{"orange": "Orange", "wyre": "Wyre"}'}
            self.layers = layers

        def readEntry(self, scope, key, default=""):  # noqa: N802
            return (self.entries[(scope, key)], True) if (scope, key) in self.entries else (default, False)

        def writeEntry(self, scope, key, value):  # noqa: N802
            self.entries[(scope, key)] = str(value)
            return True

        def mapLayers(self):  # noqa: N802
            return {layer.name(): layer for layer in self.layers}

    worksites, events = _Layer("worksites"), _Layer("events", editing=True)
    project = _Project([worksites, events])
    state = {"base": None}
    messages = []
    window = QtWidgets.QMainWindow()
    button = QtWidgets.QToolButton(window)
    menu = QtWidgets.QMenu(window)
    button.setMenu(menu)
    controller = OsirisFilterController(lambda: project, lambda: state["base"],
                                        lambda level, text: messages.append((level, text)), lambda _text: None)
    action = install_toggle_action(controller, menu, window, QtGui.QIcon())
    assert action in menu.actions() and action.isCheckable()
    assert not action.isVisible() and not menu.toolTipsVisible()     # base sans la vue
    columns = frozenset(of.OSIRIS_FILTER_TABLES)
    state["base"] = of.BaseInfo({"wyre": of.FootprintStatus("WYRE", "wyre", True, 200.0, "2026-12-07"),
                                 "orange": of.FootprintStatus("ORANGE", "orange", False)}, columns)
    controller.sync()
    assert action.isVisible() and action.isEnabled() and not action.isChecked() and menu.toolTipsVisible()
    action.trigger()                                                # vrai clic Qt : triggered(bool)
    app.processEvents()
    wanted = '"operator_codes" && ARRAY[\'WYRE\']::text[]'
    assert action.isChecked() and worksites.subsetString() == wanted
    assert events.subsetString() == "" and messages[-1][0] == "warning"
    assert tr("osiris_filter.without_footprint", operators="Orange") in messages[-1][1]
    events.editing = False
    events.editingStopped.emit()                                    # fin d'edition : filtre ajuste
    app.processEvents()
    assert events.subsetString() == wanted
    action.trigger()
    app.processEvents()
    assert not action.isChecked() and worksites.subsetString() == "" and events.subsetString() == ""
    state["base"] = of.BaseInfo({"wyre": of.FootprintStatus("WYRE", "wyre", False)}, columns)
    controller.sync()
    assert action.isVisible() and not action.isEnabled()
    assert action.text() == tr("osiris_filter.action_no_footprint", operators="Wyre, Orange")
    menu.popup(QtCore.QPoint(0, 0))
    app.processEvents()
    menu.hide()

    # Reparation : projet enregistre filtre, rouvert sur une base sans la colonne ni la vue.
    worksites.setCustomProperty(of.LAYER_MARK_PROPERTY, wanted)
    worksites.setSubsetString(wanted)
    state["base"] = None                                            # avant la connexion : rien
    controller.sync()
    assert worksites.subsetString() == wanted and action.isVisible() and action.isChecked() and action.isEnabled()
    count = len(messages)
    state["base"] = of.BaseInfo(None, frozenset())                  # connexion : catalogue sans colonne
    controller.sync()
    assert worksites.subsetString() == "" and not action.isVisible()
    assert messages[count:] == [("warning", tr("osiris_filter.repaired", names="worksites"))]
    controller.unload()

    # Lecture de projet : layersAdded couche par couche, un seul avertissement
    # (vrai QTimer.singleShot(0) : rien avant le retour a la boucle Qt).
    added = [_Layer("frozen_zones"), _Layer("deviations")]
    for layer in added:
        layer.setCustomProperty(of.LAYER_MARK_PROPERTY, wanted)
        layer.setSubsetString(wanted)
    grouped = []
    reading = _Project([])
    reader = OsirisFilterController(lambda: reading, lambda: of.BaseInfo(None, frozenset()),
                                    lambda level, text: grouped.append((level, text)), lambda _text: None,
                                    defer=lambda fn: QtCore.QTimer.singleShot(0, fn))
    for layer in added:
        reading.layers.append(layer)
        reader.on_layers_added([layer])
    assert grouped == [] and all(layer.subsetString() == "" for layer in added)
    app.processEvents()
    assert grouped == [("warning", tr("osiris_filter.repaired", names="frozen_zones, deviations"))]
    reader.unload()
    window.deleteLater()
    app.processEvents()
    LOG.append(("osiris_filter", len(messages)))


def main() -> int:
    from constructel_bridge.bridge_home import HomeDialog

    dialog = HomeDialog(actions(), None)
    dialog.show()
    app.processEvents()

    load = dialog._pages["load"]
    # Perimetre : Orange en plus, puis « Aucun », puis Wyre a nouveau.
    load._operator_buttons["orange"].click()
    load._none_button.click()
    load._operator_buttons["wyre"].click()
    selection = load._selection
    for tile in bp.OPERATOR_TILES + bp.COMMON_TILES:
        selection.toggle_tile(tile)
    selection.set_show_expert(True)
    selection.set_row("common", False)
    for item in list(selection._items.values())[:3]:
        item.setCheckState(0, QtCore.Qt.CheckState.Checked)
    assert isinstance(selection.selection(), bp.LayerSelection)
    load._load_button.click()            # load rend 0 : la fenetre se redessine
    app.processEvents()

    for page in ("projects", "checkin", "diagnostic", "load"):
        dialog.show_page(page)
        app.processEvents()

    projects = dialog._pages["projects"]
    projects._search.setText("ixe")
    app.processEvents()

    dialog._lang_buttons["en"].click()   # changement de langue : redessin complet
    app.processEvents()

    smoke_21(dialog)
    smoke_211_projet_only()
    smoke_disquette()
    smoke_resources()
    smoke_connection_lost()
    smoke_collections_dialogs()
    smoke_window_reconnect()
    smoke_collection_manage()
    smoke_osiris_filter()

    STATE["snap"] = snapshot(connected=False, operators=())
    dialog.render()
    app.processEvents()

    dialog.reject()
    app.processEvents()
    print("SMOKE OK", [entry for entry in LOG if isinstance(entry, tuple)][:6],
          [entry for entry in LOG if isinstance(entry, tuple) and entry[0] in ("mode", "projet_only", "disquette", "resources", "resources_collections", "trust", "resources_controller", "connection_lost", "collections_dialogs", "window_reconnect", "collection_manage", "osiris_filter")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
