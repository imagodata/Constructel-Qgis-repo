"""Real Qt offscreen regressions; QGIS signals are replaced with Qt QObjects."""

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest


def _qt_binding():
    """Binding already loaded in this process (never two Qt in one process),
    else PyQt6 (QGIS 4) when installed, else PyQt5 (QGIS 3)."""
    loaded = [name for name in ("PyQt6", "PyQt5") if name in sys.modules]
    for name in loaded or ("PyQt6", "PyQt5"):
        if importlib.util.find_spec(name) is not None:
            return importlib.import_module(name)
    pytest.skip("neither PyQt6 nor PyQt5 is installed")


@pytest.fixture
def native_qt(monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qt = _qt_binding()
    QtCore, QtGui, QtWidgets, sip = (
        importlib.import_module(f"{qt.__name__}.{name}")
        for name in ("QtCore", "QtGui", "QtWidgets", "sip")
    )
    if not hasattr(QtWidgets, "QAction"):
        # Qt6 moved QAction to QtGui; QGIS 4's qgis.PyQt.QtWidgets re-exports it.
        widgets = ModuleType("qgis.PyQt.QtWidgets")
        widgets.__dict__.update(vars(QtWidgets))
        widgets.QAction = QtGui.QAction
        QtWidgets = widgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    class Layer(QtCore.QObject):
        selectionChanged = QtCore.pyqtSignal()

        def __init__(self, kind=0):
            super().__init__()
            self.kind = kind
            self.selection = []

        def type(self):
            return self.kind

        def dataProvider(self):
            return SimpleNamespace(name=lambda: "postgres")

        def providerType(self):
            return "postgres" if self.kind == 0 else "gdal"

        def id(self):
            return "fixture-layer"

        def name(self):
            return "Fixture source"

        def source(self):
            return "service=fixture schema=wyre table=zone_drop"

        def selectedFeatureIds(self):
            return self.selection

        def selectedFeatureCount(self):
            return len(self.selection)

        def selectByIds(self, ids):
            self.selection = ids
            self.selectionChanged.emit()

        def triggerRepaint(self):
            pass

    class Project(QtCore.QObject):
        layersAdded = QtCore.pyqtSignal(list)
        layersRemoved = QtCore.pyqtSignal(list)
        cleared = QtCore.pyqtSignal()

        def __init__(self):
            super().__init__()
            self.layers = {}

        def mapLayers(self):
            return self.layers

        def mapLayer(self, ident):
            return self.layers.get(ident)

    class Iface(QtCore.QObject):
        currentLayerChanged = QtCore.pyqtSignal(object)

        def __init__(self):
            super().__init__()
            self.layer = None
            self.canvas = Mock()
            self.window = QtWidgets.QMainWindow()
            self.window.setCentralWidget(QtWidgets.QWidget())

        def activeLayer(self):
            return self.layer

        def mapCanvas(self):
            return self.canvas

        def setActiveLayer(self, layer):
            self.layer = layer
            self.currentLayerChanged.emit(layer)

        def mainWindow(self):
            return self.window

        def addToolBar(self, title):
            return self.window.addToolBar(title)

        def addPluginToMenu(self, menu, action):
            pass

        def removePluginMenu(self, menu, action):
            pass

        def addDockWidget(self, area, panel):
            self.window.addDockWidget(area, panel)

        def removeDockWidget(self, panel):
            self.window.removeDockWidget(panel)

    project, iface = Project(), Iface()
    core = ModuleType("qgis.core")
    core.QgsProject = SimpleNamespace(instance=lambda: project)
    core.QgsDataSourceUri = lambda source: SimpleNamespace()
    for name, module in {
        "qgis": ModuleType("qgis"),
        "qgis.PyQt": qt,
        "qgis.PyQt.QtCore": QtCore,
        "qgis.PyQt.QtGui": QtGui,
        "qgis.PyQt.QtWidgets": QtWidgets,
        "qgis.PyQt.sip": sip,
        "qgis.core": core,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    spec = importlib.util.spec_from_file_location(
        "plugins.farois_audit_rollback.gui._native_qt_dock",
        Path(__file__).parents[1] / "gui/dockwidget.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    panel = module.FaroisAuditDock(iface)
    panel._capture_history_source = lambda layer: None

    def inline_page(spec, parameters, finished):
        repository = panel.repository
        if hasattr(repository, "history_page"):
            page = repository.history_page(**parameters)
        else:
            mode = panel._history_mode()
            if mode == "object":
                rows = repository.history(parameters["schema_name"], parameters["table_name"], parameters["record_id"])
            elif mode == "layer":
                rows = repository.layer_history(parameters["schema_name"], parameters["table_name"])
            else:
                rows = repository.visible_history()
            user = parameters["user"].lower()
            rows = [row for row in rows if not user or user in str(row.get("actor", row.get("username", ""))).lower()]
            page = {"items": rows, "next_cursor": None}
        finished(None, page, repository)
        return None

    panel._submit_history_page = inline_page
    iface.window.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, panel)
    yield SimpleNamespace(
        app=app,
        panel=panel,
        project=project,
        iface=iface,
        Layer=Layer,
        sip=sip,
        Qt=QtCore.Qt,
    )
    panel.dispose()
    if not sip.isdeleted(panel):
        sip.delete(panel)
    sip.delete(iface.window)


def test_native_widget_destruction_detaches_project_signals(native_qt):
    q = native_qt
    scope = q.panel._signals
    q.sip.delete(q.panel)
    assert scope.disposed and scope.connections == []
    q.project.layersRemoved.emit(["fixture"])
    q.project.layersAdded.emit([])
    q.project.cleared.emit()
    q.iface.currentLayerChanged.emit(None)
    q.app.processEvents()


def test_native_deleted_combo_ignores_late_callbacks(native_qt):
    q = native_qt
    q.sip.delete(q.panel.layer_combo)
    assert not q.panel.is_usable()
    q.project.layersRemoved.emit([])
    q.iface.currentLayerChanged.emit(None)
    assert q.panel._signals.disposed


def test_native_vector_to_raster_and_deleted_vector(native_qt):
    q = native_qt
    vector = q.Layer()
    q.project.layers[vector.id()] = vector
    q.iface.layer = vector
    q.iface.currentLayerChanged.emit(vector)
    assert q.panel._connected_selection_layer is vector
    q.sip.delete(vector)
    q.project.layers.clear()
    raster = q.Layer(kind=1)
    q.iface.layer = raster
    q.iface.currentLayerChanged.emit(raster)
    q.project.layersRemoved.emit(["fixture-layer"])
    assert q.panel._connected_selection_layer is None


def test_native_dock_can_shrink_below_old_920px_limit(native_qt):
    q = native_qt
    q.iface.window.resize(1000, 700)
    q.iface.window.show()
    q.app.processEvents()
    assert q.panel.minimumWidth() == 320
    assert q.panel.minimumSizeHint().width() <= 380
    q.iface.window.resizeDocks([q.panel], [360], q.Qt.Orientation.Horizontal)
    q.app.processEvents()
    assert q.panel.width() <= 380


def test_native_reopen_recreates_a_dock_with_deleted_children(native_qt):
    q = native_qt
    spec = importlib.util.spec_from_file_location(
        "plugins.farois_audit_rollback._native_qt_plugin",
        Path(__file__).parents[1] / "plugin.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FaroisAuditDock = type(q.panel)
    plugin = module.FaroisAuditRollback(q.iface)
    plugin.initGui()
    plugin.dock = q.panel
    q.sip.delete(q.panel.layer_combo)
    plugin.show_dock()
    assert plugin.dock is not q.panel and plugin.dock.is_usable()
    assert q.panel._signals.disposed
    plugin.unload()
    plugin.sync_actions()  # a late queued notification during unload is harmless
    q.project.layersAdded.emit([])
    q.app.processEvents()


def setup_history_panel(q, rows):
    q.iface.layer = q.Layer()
    q.panel.repository = SimpleNamespace(
        engine_available=False,
        close=Mock(),
        layer_history=Mock(return_value=rows),
        visible_history=Mock(return_value=rows),
    )
    q.panel._ensure_repository = lambda layer: None
    q.panel._history_context = lambda: (q.iface.layer, "wyre", "zone_drop", None)


def test_native_layer_history_populates_without_selection(native_qt):
    q = native_qt
    rows = [
        dict(
            change_id="fixture-change",
            table_name="zone_drop",
            actor="synthetic",
            changed_at="fixture-date",
            changed_columns=["status"],
            operation="UPDATE",
        )
    ]
    setup_history_panel(q, rows)
    q.panel.cancelable.setChecked(
        True
    )  # old filter must not hide all history without undo engine
    q.panel.load_history()
    assert q.panel.table.rowCount() == 1
    assert q.panel.table.item(0, 1).text() == "synthetic"
    assert "1 entrée(s) chargée(s), 1 affichée(s)" in q.panel.connection_label.text()
    assert not q.panel.cancelable.isChecked() and not q.panel.cancelable.isEnabled()


def _update_row():
    return dict(
        change_id="chg-1",
        table_name="zone_drop",
        actor="synthetic",
        changed_at="fixture-date",
        changed_columns=["label"],
        operation="UPDATE",
        label="L1",
        before_values={"label": "a0", "status": "TODO"},
        after_values={"label": "w1", "status": "TODO"},
    )


def test_native_before_after_column_follows_columns_with_tooltip(native_qt):
    q = native_qt
    setup_history_panel(q, [_update_row()])
    q.panel.load_history()
    headers = q.panel.HEADERS
    col = headers.index("Avant → après")
    assert col == headers.index("Colonnes") + 1
    assert q.panel.table.columnCount() == len(headers)
    item = q.panel.table.item(0, col)
    assert "label : a0 → w1" in item.text()
    assert item.toolTip() == "label : a0 → w1"
    assert q.panel.table.item(0, headers.index("Colonnes")).text() == "label"


def test_native_context_details_opens_field_table_dialog(native_qt, monkeypatch):
    from qgis.PyQt.QtCore import QEvent
    from qgis.PyQt.QtWidgets import QDialog, QMenu

    q = native_qt
    setup_history_panel(q, [_update_row()])
    q.panel.load_history()
    seen = {}

    def run_dialog(dialog):
        table = dialog.table
        seen["headers"] = [
            table.horizontalHeaderItem(i).text() for i in range(table.columnCount())
        ]
        seen["default"] = [table.item(r, 0).text() for r in range(table.rowCount())]
        seen["editable"] = bool(table.item(0, 1).flags() & q.Qt.ItemFlag.ItemIsEditable)
        dialog.show_all.setChecked(True)
        seen["all"] = [table.item(r, 0).text() for r in range(table.rowCount())]
        seen["dialog"] = dialog
        return 0

    monkeypatch.setattr(QDialog, "exec", run_dialog)
    monkeypatch.setattr(
        QMenu,
        "exec",
        lambda menu, pos: next(
            a for a in menu.actions() if a.text() == "Voir les valeurs avant/après"
        ),
    )
    position = q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    q.panel._history_context_menu(position)
    assert seen["headers"] == ["Champ", "Avant", "Après"]
    q.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert q.sip.isdeleted(seen["dialog"])
    assert seen["default"] == ["label"]
    assert seen["all"] == ["label", "status"]
    assert seen["editable"] is False


def test_native_filters_explain_empty_table_and_reset(native_qt):
    q = native_qt
    setup_history_panel(q, [dict(change_id="fixture-change", actor="synthetic")])
    q.panel.user.setText("does-not-match-fixture")
    q.panel.load_history()
    assert q.panel.table.rowCount() == 0
    assert "correspond à la recherche" in q.panel.connection_label.text()
    q.panel._reset_filters()
    assert q.panel.table.rowCount() == 1


def test_native_all_visible_mode_calls_scoped_repository(native_qt):
    q = native_qt
    setup_history_panel(q, [dict(change_id="fixture-change")])
    q.panel.history_scope.setCurrentIndex(2)
    q.panel.repository.visible_history.assert_called()
    assert q.panel.table.rowCount() == 1
    assert not q.panel.action_states()[0][0]


def test_native_empty_history_explains_scope(native_qt):
    q = native_qt
    setup_history_panel(q, [])
    q.panel.load_history()
    assert q.panel.table.rowCount() == 0
    assert "Aucun changement visible" in q.panel.connection_label.text()


def setup_navigation_panel(q, monkeypatch):
    row = dict(
        change_id="fixture-change",
        schema_name="wyre",
        table_name="zone_drop",
        record_id="00000000-0000-4000-8000-000000000020",
    )
    setup_history_panel(q, [row])
    q.project.layers[q.iface.layer.id()] = q.iface.layer
    q.panel._populate_layers()
    q.panel.table.selectRow(0)
    finder = Mock(return_value=(q.iface.layer, SimpleNamespace(id=lambda: 42)))
    monkeypatch.setitem(
        q.panel._navigate_history_object.__wrapped__.__globals__,
        "find_history_feature",
        finder,
    )
    return finder


def test_native_navigation_state_follows_selected_history_rows(native_qt, monkeypatch):
    q = native_qt
    setup_navigation_panel(q, monkeypatch)
    assert q.panel._navigation_state()[0]
    q.panel.table.clearSelection()
    q.panel.table.setCurrentCell(-1, -1)
    q.panel._update_actions()
    assert not q.panel._navigation_state()[0]


def test_native_select_object_keeps_row_and_ignores_reentrant_refresh(
    native_qt, monkeypatch
):
    q = native_qt
    finder = setup_navigation_panel(q, monkeypatch)
    q.panel.select_history_object()
    finder.assert_called_once()
    assert q.iface.layer.selectedFeatureIds() == [42]
    assert q.panel.table.currentRow() == 0
    assert "Objet sélectionné" in q.panel.navigation_label.text()
    assert not q.panel._navigation_in_progress


def test_native_identify_is_read_only_and_never_starts_editing(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QDialog

    q = native_qt
    setup_navigation_panel(q, monkeypatch)
    context, dialog = Mock(), QDialog(q.panel)
    dialog.setMode = Mock()
    dialog.exec = Mock()
    dialog.deleteLater = Mock()
    context_class = Mock(return_value=context)
    context_class.Mode.IdentifyMode = "fixture-identify-mode"
    gui = ModuleType("qgis.gui")
    gui.QgsAttributeEditorContext = context_class
    gui.QgsAttributeDialog = Mock(return_value=dialog)
    monkeypatch.setitem(sys.modules, "qgis.gui", gui)
    q.panel.identify_history_object()
    assert q.iface.layer.selectedFeatureIds() == [42]
    context.setAttributeFormMode.assert_called_once_with("fixture-identify-mode")
    context.setAllowCustomUi.assert_called_once_with(False)
    dialog.setMode.assert_called_once_with("fixture-identify-mode")
    dialog.exec.assert_called_once()
    dialog.deleteLater.assert_called_once()
    assert not q.panel._navigation_in_progress


def test_native_missing_object_does_not_change_selection(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMessageBox

    q = native_qt
    finder = setup_navigation_panel(q, monkeypatch)
    finder.side_effect = LookupError("Objet supprimé ou hors périmètre.")
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    q.panel.select_history_object()
    warning.assert_called_once()
    assert q.iface.layer.selectedFeatureIds() == []
    assert "Objet supprimé" in q.panel.navigation_label.text()
    assert q.panel.table.rowCount() == 1


def setup_batch_navigation(q, monkeypatch):
    from qgis.PyQt.QtCore import QItemSelectionModel

    finder = setup_navigation_panel(q, monkeypatch)
    first = dict(q.panel.repository.layer_history.return_value[0])
    second = dict(
        first,
        change_id="fixture-second",
        record_id="00000000-0000-4000-8000-000000000021",
    )
    q.panel.repository.layer_history.return_value = [first, second]
    q.panel.load_history()
    for row in (0, 1):
        q.panel.table.selectionModel().select(
            q.panel.table.model().index(row, 0),
            QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
        )
    features = [
        SimpleNamespace(
            id=lambda ident=ident: ident,
            hasGeometry=lambda: True,
            geometry=lambda: SimpleNamespace(isEmpty=lambda: False),
        )
        for ident in (42, 43)
    ]
    q.iface.layer.isSpatial = lambda: True
    finder.side_effect = [(q.iface.layer, feature) for feature in features]
    return finder


def test_native_context_menu_preserves_multiple_rows_and_dispatches_selection(
    native_qt, monkeypatch
):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    finder = setup_batch_navigation(q, monkeypatch)

    def choose(menu, position):
        assert [a.text() for a in menu.actions()][:3] == [
            "Identifier les objets",
            "Zoomer sur les objets",
            "Sélectionner les objets",
        ]
        assert len(q.panel._selected_history_entries()) == 2
        assert q.panel._context_menu_open
        previous_calls = q.panel.repository.layer_history.call_count
        q.panel._auto_refresh()
        q.panel.load_history()
        assert q.panel.repository.layer_history.call_count == previous_calls
        return menu.actions()[2]

    monkeypatch.setattr(QMenu, "exec", choose)
    position = q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    q.panel._history_context_menu(position)
    assert finder.call_count == 2
    assert q.iface.layer.selectedFeatureIds() == [42, 43]
    assert len(q.panel._selected_history_entries()) == 2
    assert not q.panel._context_menu_open


def test_native_right_click_unselected_row_replaces_context_selection(
    native_qt, monkeypatch
):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    finder = setup_batch_navigation(q, monkeypatch)
    q.panel.table.clearSelection()
    q.panel.table.selectRow(0)
    selected = []

    def cancel(menu, position):
        selected.extend(e.change_id for e in q.panel._selected_history_entries())
        return None

    monkeypatch.setattr(QMenu, "exec", cancel)
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(1, 0)).center()
    )
    assert selected == ["fixture-second"]
    finder.assert_not_called()


def test_native_context_zoom_frames_selected_features(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    setup_batch_navigation(q, monkeypatch)
    monkeypatch.setattr(QMenu, "exec", lambda menu, position: menu.actions()[1])
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    )
    q.iface.canvas.zoomToSelected.assert_called_once_with([q.iface.layer])
    q.iface.canvas.refresh.assert_called_once()
    assert q.iface.layer.selectedFeatureIds() == [42, 43]


def test_native_dock_has_an_accessible_load_more_button(native_qt):
    from qgis.PyQt.QtWidgets import QPushButton

    buttons = native_qt.panel.findChildren(QPushButton)
    assert buttons == [native_qt.panel.api_connect, native_qt.panel.more_history]
    assert not native_qt.panel.more_history.isEnabled()


@pytest.mark.parametrize(
    "choice", ["Actualiser l’historique", "Réinitialiser les filtres"]
)
def test_native_empty_table_context_has_refresh_and_reset(
    native_qt, monkeypatch, choice
):
    from qgis.PyQt.QtCore import QPoint
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    refresh, reset = Mock(), Mock()
    monkeypatch.setattr(q.panel, "load_history", refresh)
    monkeypatch.setattr(q.panel, "_reset_filters", reset)

    def choose(menu, position):
        assert [a.text() for a in menu.actions()] == [
            "Actualiser l’historique",
            "Réinitialiser les filtres",
            "Se connecter à Farois…",
        ]
        return next(a for a in menu.actions() if a.text() == choice)

    monkeypatch.setattr(QMenu, "exec", choose)
    q.panel._history_context_menu(QPoint(5, 5))
    assert refresh.call_count == int(choice == "Actualiser l’historique")
    assert reset.call_count == int(choice == "Réinitialiser les filtres")


def test_native_identify_multiple_objects_shows_read_only_forms_in_sequence(
    native_qt, monkeypatch
):
    from qgis.PyQt.QtWidgets import QDialog

    q = native_qt
    setup_batch_navigation(q, monkeypatch)
    dialogs, contexts = [], []

    def make_dialog(*args):
        dialog = QDialog(q.panel)
        dialog.setMode = Mock()
        dialog.exec = Mock()
        dialog.deleteLater = Mock()
        dialogs.append(dialog)
        return dialog

    def make_context():
        context = Mock()
        contexts.append(context)
        return context

    gui = ModuleType("qgis.gui")
    gui.QgsAttributeEditorContext = Mock(side_effect=make_context)
    gui.QgsAttributeEditorContext.Mode.IdentifyMode = "fixture-identify-mode"
    gui.QgsAttributeDialog = Mock(side_effect=make_dialog)
    monkeypatch.setitem(sys.modules, "qgis.gui", gui)
    q.panel.identify_history_object()
    assert len(dialogs) == 2
    assert q.iface.layer.selectedFeatureIds() == [42, 43]
    for dialog, context in zip(dialogs, contexts):
        context.setAttributeFormMode.assert_called_once_with("fixture-identify-mode")
        dialog.setMode.assert_called_once_with("fixture-identify-mode")
        dialog.exec.assert_called_once()


def test_native_zoom_multiple_layers_passes_only_target_layers(native_qt, monkeypatch):
    q = native_qt
    finder = setup_batch_navigation(q, monkeypatch)
    source = q.iface.layer
    target = q.Layer()
    target.id = lambda: "fixture-target"
    target.isSpatial = lambda: True
    feature = SimpleNamespace(
        id=lambda: 43,
        hasGeometry=lambda: True,
        geometry=lambda: SimpleNamespace(isEmpty=lambda: False),
    )
    finder.side_effect = [(source, feature), (target, feature)]
    q.panel.zoom_history_objects()
    q.iface.canvas.zoomToSelected.assert_called_once_with([source, target])
    assert source.selectedFeatureIds() == [43] and target.selectedFeatureIds() == [43]
    q.iface.canvas.refresh.assert_called_once()


def test_native_zoom_without_geometry_does_not_change_selection(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMessageBox

    q = native_qt
    finder = setup_navigation_panel(q, monkeypatch)
    q.iface.layer.isSpatial = lambda: False
    monkeypatch.setattr(QMessageBox, "warning", Mock())
    q.panel.zoom_history_objects()
    finder.assert_called_once()
    assert q.iface.layer.selectedFeatureIds() == []
    assert "géométrie" in q.panel.navigation_label.text()
    q.iface.canvas.zoomToSelected.assert_not_called()


def test_native_batch_missing_object_leaves_layer_selection_unchanged(
    native_qt, monkeypatch
):
    from qgis.PyQt.QtWidgets import QMessageBox

    q = native_qt
    finder = setup_batch_navigation(q, monkeypatch)
    finder.side_effect = [
        (q.iface.layer, SimpleNamespace(id=lambda: 42)),
        LookupError("Objet supprimé"),
    ]
    monkeypatch.setattr(QMessageBox, "warning", Mock())
    q.panel.select_history_object()
    assert q.iface.layer.selectedFeatureIds() == []
    assert len(q.panel._selected_history_entries()) == 2


def test_native_refresh_preserves_all_selected_history_rows(native_qt, monkeypatch):
    q = native_qt
    setup_batch_navigation(q, monkeypatch)
    q.panel.load_history()
    assert len(q.panel._selected_history_entries()) == 2


def test_native_context_identify_is_dispatched(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    setup_navigation_panel(q, monkeypatch)
    identify = Mock()
    monkeypatch.setattr(q.panel, "identify_history_object", identify)
    monkeypatch.setattr(QMenu, "exec", lambda menu, position: menu.actions()[0])
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    )
    identify.assert_called_once()


def test_native_context_menu_invalid_uuid_actions_disabled(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    setup_history_panel(
        q,
        [dict(change_id="fixture-change", schema_name="wyre", table_name="zone_drop")],
    )
    q.panel.load_history()
    q.panel.table.selectRow(0)

    def cancel(menu, position):
        assert all(
            not a.isEnabled() and "UUID" in a.toolTip() for a in menu.actions()[:3]
        )
        return None

    monkeypatch.setattr(QMenu, "exec", cancel)
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    )


def test_native_context_menu_offers_farois_login(native_qt, monkeypatch):
    q = native_qt
    from qgis.PyQt.QtCore import QPoint
    from qgis.PyQt.QtWidgets import QMenu

    seen = []

    def fake_exec(menu, *args):
        seen.extend(action.text() for action in menu.actions() if action.text())
        return None

    monkeypatch.setattr(QMenu, "exec", fake_exec)
    q.panel._history_context_menu(QPoint(0, 0))
    assert "Se connecter à Farois…" in seen


def test_native_admin_undo_actions_are_enabled_in_layer_scope(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    row = dict(
        change_id="fixture-change",
        transaction_id="00000000-0000-4000-8000-000000000010",
        schema_name="wyre",
        table_name="zone_drop",
        operation="DELETE",
        in_engine=True,
        record_id="00000000-0000-4000-8000-000000000020",
    )
    setup_history_panel(q, [row])
    q.panel.repository.engine_available = True
    q.panel.api = SimpleNamespace(
        connected=True,
        is_admin=True,
        profile=SimpleNamespace(email="admin@constructel.example.be", role="ADMIN"),
    )
    assert q.panel.history_scope.currentData() == "layer"
    assert q.iface.layer.selectedFeatureIds() == []
    q.panel.load_history()
    q.panel.table.selectRow(0)
    seen = {}

    def capture(menu, position):
        seen.update({a.text(): (a.isEnabled(), a.toolTip()) for a in menu.actions()})
        return None

    monkeypatch.setattr(QMenu, "exec", capture)
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    )
    assert seen["Annuler la modification"][0], seen["Annuler la modification"][1]
    assert seen["Annuler la transaction"][0], seen["Annuler la transaction"][1]
    q.panel.api = None  # A loaded admin view cannot silently become a direct SQL view.
    assert not q.panel.action_states()[0][0]
    assert "session Farois a changé" in q.panel.action_states()[0][1]


def drive_login_dialog(monkeypatch, fill):
    """Remplace exec : relève l'état initial du dialogue puis le remplit."""
    from qgis.PyQt.QtWidgets import QCheckBox, QDialog, QLineEdit

    seen = {}

    def fake_exec(dialog):
        edits = dialog.findChildren(QLineEdit)
        password = next(e for e in edits if e.echoMode() == QLineEdit.EchoMode.Password)
        email = next(e for e in edits if e is not password)
        boxes = dialog.findChildren(QCheckBox)
        seen.update(email=email.text(), boxes=[(b.text(), b.isChecked()) for b in boxes],
                    tips=[b.toolTip() for b in boxes], password=password)
        fill(email, password, boxes)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", fake_exec)
    return seen


def test_native_login_dialog_offers_remember_me_checked_by_default(native_qt, monkeypatch):
    from plugins.farois_audit_rollback.gui.login_dialog import ask_credentials

    seen = drive_login_dialog(monkeypatch, lambda email, password, boxes: password.setText("pw"))
    result = ask_credentials(native_qt.panel, "simon@constructel.example.be")
    assert seen["email"] == "simon@constructel.example.be"
    assert seen["boxes"] == [("Se souvenir de moi (30 jours)", True)]
    assert "mot de passe maître" in seen["tips"][0]
    assert result == ("simon@constructel.example.be", "pw", True)
    assert seen["password"].text() == ""  # champ vidé dès la fermeture


def test_native_login_dialog_remember_me_can_be_declined(native_qt, monkeypatch):
    from plugins.farois_audit_rollback.gui.login_dialog import ask_credentials

    def fill(email, password, boxes):
        password.setText("pw")
        boxes[0].setChecked(False)

    seen = drive_login_dialog(monkeypatch, fill)
    assert ask_credentials(native_qt.panel, "a@constructel.example.be") == (
        "a@constructel.example.be", "pw", False)
    seen = drive_login_dialog(monkeypatch, lambda email, password, boxes: password.setText("pw"))
    assert ask_credentials(native_qt.panel, "a@constructel.example.be", remember=False)[2] is False
    assert seen["boxes"] == [("Se souvenir de moi (30 jours)", False)]


def test_native_auto_connect_reports_in_the_banner_without_any_dialog(native_qt, monkeypatch):
    from qgis.PyQt.QtWidgets import QMessageBox
    from plugins.farois_audit_rollback.api.farois_client import FaroisNotAuthenticated
    from plugins.farois_audit_rollback.api.session_store import MemorySessionStore

    for name in ("critical", "warning", "information", "question"):
        monkeypatch.setattr(QMessageBox, name, Mock(side_effect=AssertionError(name)))
    q = native_qt
    store = MemorySessionStore()
    store.save("simon@constructel.example.be", "rt-1")
    q.panel.store = store
    q.panel.api = SimpleNamespace(
        connected=False, profile=None, last_email="",
        resume=Mock(side_effect=FaroisNotAuthenticated("Session expirée", status=401)),
    )
    q.panel.auto_connect_farois()
    assert q.panel.api_label.text() == "Farois : session expirée — reconnectez-vous (clic droit)"
    assert store.load() is None


def test_native_context_menu_shows_the_refusal_reason_in_the_disabled_undo_texts(
    native_qt, monkeypatch
):
    from qgis.PyQt.QtWidgets import QMenu

    q = native_qt
    setup_history_panel(
        q,
        [dict(change_id="fixture-change", schema_name="wyre", table_name="zone_drop")],
    )
    q.panel.load_history()
    q.panel.table.selectRow(0)
    full = q.panel.action_states()[0][1]
    seen = {}

    def capture(menu, position):
        seen["tips"] = menu.toolTipsVisible()
        seen["actions"] = [(a.text(), a.isEnabled(), a.toolTip()) for a in menu.actions()]
        return None

    monkeypatch.setattr(QMenu, "exec", capture)
    q.panel._history_context_menu(
        q.panel.table.visualItemRect(q.panel.table.item(0, 0)).center()
    )
    assert seen["tips"]
    short = full if len(full) <= 70 else full[:69] + "…"
    by_prefix = {a[0].split(" — ")[0]: a for a in seen["actions"]}
    for label in ("Annuler la modification", "Annuler la transaction"):
        text, enabled, tip = by_prefix[label]
        assert not enabled and tip == full
        assert text == f"{label} — {short}"


@pytest.mark.parametrize("invalid_feature", [False, True])
def test_native_empty_provider_selection_clears_history_and_updates_plugin_actions(
    native_qt, monkeypatch, invalid_feature,
):
    q = native_qt
    spec = importlib.util.spec_from_file_location(
        "plugins.farois_audit_rollback._native_qt_empty_selection_plugin",
        Path(__file__).parents[1] / "plugin.py",
    )
    plugin_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin_module)
    plugin = plugin_module.FaroisAuditRollback(q.iface)
    plugin.initGui()
    plugin.dock = q.panel
    q.panel.actionsChanged.connect(plugin.sync_actions)
    layer = q.Layer()
    layer.selection = [7]
    layer.getSelectedFeatures = lambda: iter(
        [SimpleNamespace(isValid=lambda: False)] if invalid_feature else []
    )
    q.panel._resolve_source_layer = lambda: layer
    q.panel.history_scope.blockSignals(True)
    q.panel.history_scope.setCurrentIndex(q.panel.history_scope.findData("object"))
    q.panel.history_scope.blockSignals(False)
    q.panel.repository = SimpleNamespace(engine_available=True, history=Mock())
    q.panel._ensure_repository = Mock()
    q.panel._last_context = (layer.id(), "old-uuid")
    callback_errors = Mock()
    monkeypatch.setattr(sys, "excepthook", callback_errors)

    q.panel.load_history(silent=True)
    q.panel.actionsChanged.emit()
    plugin.sync_actions()
    q.app.processEvents()

    callback_errors.assert_not_called()
    assert "n'est plus disponible" in q.panel.connection_label.text()
    assert q.panel.table.rowCount() == 0 and not q.panel._loading
    assert not plugin.change_action.isEnabled()
    assert not plugin.transaction_action.isEnabled()
    assert "n'est plus disponible" in plugin.change_action.toolTip()
    q.panel._ensure_repository.assert_not_called()
    q.panel.repository.history.assert_not_called()
    plugin.unload()


def paged_native_panel(q):
    """Capture task completion while exercising real Qt widgets and signals."""
    setup_history_panel(q, [])
    q.panel._history_context = lambda: (
        (q.iface.layer, None, None, None)
        if q.panel._history_mode() == "visible"
        else (q.iface.layer, "wyre", "zone_drop", None)
    )
    q.panel.repository.engine_available = True
    requests = []
    auth = [SimpleNamespace(connection_info="service=first", tls={})]
    q.panel._capture_history_source = lambda layer: auth[0]

    def submit(spec, parameters, finished):
        task = SimpleNamespace(cancel=Mock())
        requests.append(SimpleNamespace(spec=spec, parameters=dict(parameters), finished=finished, task=task))
        return task

    q.panel._submit_history_page = submit
    return requests, auth


def page_row(number, actor=None):
    return dict(
        change_id=f"00000000-0000-4000-8000-{number:012d}",
        record_id=f"10000000-0000-4000-8000-{number:012d}",
        transaction_id="20000000-0000-4000-8000-000000000001",
        schema_name="wyre", table_name="zone_drop", record_label=f"Objet {number}",
        actor=actor or f"User {number}", changed_at="2026-12-11 08:00:00",
        changed_columns=["label"], before_data={"label": "before"}, after_data={"label": "after"},
        operation="UPDATE", provenance="MANUAL", origin="DIRECT", can_undo=True, in_engine=True,
    )


def page_repository():
    return SimpleNamespace(
        engine_available=True, close=Mock(), validate_session=Mock(),
        revert_change=Mock(return_value={"reverted": ["label"], "conflicts": []}),
        revert_transaction=Mock(),
    )


def test_native_identical_pending_refresh_keeps_the_same_task(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.panel.load_history(silent=True)
    q.panel.load_history(silent=True)
    q.panel.refresh_context(auto=True)
    assert len(requests) == 1
    requests[0].task.cancel.assert_not_called()


def test_native_same_context_refresh_preserves_rows_selection_and_blocks_undo(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.panel.load_history(silent=True)
    first_repo = page_repository()
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": None}, first_repo)
    q.panel.table.selectRow(0)
    q.panel.refresh_context(auto=True)
    assert len(requests) == 1  # an unchanged source notification does not query again
    q.panel.load_history(silent=True)  # explicit refresh still requests current data
    assert len(requests) == 2 and q.panel._loading
    assert q.panel.table.rowCount() == 1
    assert q.panel._entry_for_current_row().change_id == page_row(1)["change_id"]
    assert not q.panel.action_states()[0][0]
    first_repo.close.assert_not_called()
    requests[1].finished(None, {"items": [page_row(1), page_row(2)], "next_cursor": None}, page_repository())
    assert q.panel._entry_for_current_row().change_id == page_row(1)["change_id"]
    first_repo.close.assert_called_once()


def test_native_filter_or_auth_change_clears_previous_results_immediately(native_qt):
    q = native_qt
    requests, auth = paged_native_panel(q)
    q.panel.load_history(silent=True)
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": None}, page_repository())
    q.panel.user.setText("new user")
    assert q.panel.table.rowCount() == 0 and not q.panel.action_states()[0][0]
    q.panel.search_timer.timeout.emit()
    requests[1].finished(None, {"items": [page_row(2)], "next_cursor": None}, page_repository())
    auth[0] = SimpleNamespace(connection_info="service=another-identity", tls={})
    q.panel.load_history(silent=True)
    assert q.panel.table.rowCount() == 0 and q.panel._loading


@pytest.mark.parametrize("role,granted", [("ADMIN", True), ("MANAGER", True), ("MANAGER", False)])
def test_native_bridge_sync_controls_cross_user_actions_without_second_login(native_qt, monkeypatch, role, granted):
    from plugins.farois_audit_rollback.api import bridge_session as sso
    from plugins.farois_audit_rollback.api.farois_client import FaroisApiClient, FaroisProfile
    from plugins.farois_audit_rollback.api.session_store import MemorySessionStore

    q = native_qt
    requests, auth = paged_native_panel(q)
    uid = "90000000-0000-4000-8000-000000000001"
    token = (1, 2, "nominal", "user_b")
    binding = [(token, "http://db.example:8080")]
    auth[0].bridge_token = token
    q.panel.api = FaroisApiClient("http://db.example:8080")
    q.panel.store = MemorySessionStore()
    q.panel.store.save("former@example.test", "former-refresh-token")
    login_requests, released = [], []

    def submit(description, work, finished):
        task = SimpleNamespace(cancel=Mock())
        login_requests.append(SimpleNamespace(finished=finished, task=task))
        return task

    def release(client):
        released.append(client)
        client.forget()

    monkeypatch.setattr(sso, "bridge_auth_binding", lambda layer: binding[0])
    monkeypatch.setattr(sso, "capture_bridge_auth_context",
                        lambda layer: sso.BridgeAuthContext(binding[0][0], {}, binding[0][1]))
    monkeypatch.setattr(sso, "_submit", submit)
    monkeypatch.setattr(sso, "release_client", release)
    monkeypatch.setitem(q.panel.connect_farois.__func__.__globals__, "ask_credentials",
                        Mock(side_effect=AssertionError("No second login dialog")))
    q.panel._render_api_status()
    q.panel.api_connect.click()
    assert len(login_requests) == 1 and q.panel._bridge_sync.managed
    assert q.panel.api_connect.text() == "Synchroniser avec Bridge"
    assert q.panel.store.load() is None
    q.panel.auto_connect_farois()  # never resumes the former history refresh token
    client = FaroisApiClient("http://db.example:8080", opener=Mock())
    client._token = "synthetic-access-token"
    client.profile = FaroisProfile("current@example.test", role)
    client.user_id = uid
    client.permissions = dict(user_id=uid, role=role, history_access=True, rollback_own=True, rollback_others=granted)
    login_requests[0].finished(None, client)
    row = dict(page_row(1), can_undo=False, refusal_reason="Modification effectuée par un autre utilisateur")
    requests[-1].finished(None, {"items": [row], "next_cursor": None}, page_repository())
    q.panel.table.selectRow(0)
    assert q.panel.action_states()[0][0] is granted
    assert client.connected  # a legitimate human session is kept even without the permission
    if not granted:
        assert "non accordée" in q.panel.api_label.text()
        assert "non accordée" in q.panel.action_states()[0][1]
        from qgis.PyQt.QtWidgets import QMessageBox
        monkeypatch.setattr(QMessageBox, "warning", Mock())
        q.panel.undo_selected()
        client._opener.open.assert_not_called()  # production 667: no cross-user POST for MANAGER
    binding[0] = ((1, 3, "nominal", "user_c"), "http://db.example:8080")
    assert not q.panel.action_states()[0][0]  # refuse before the next watcher tick
    q.panel._bridge_sync.poll()
    assert q.panel.table.rowCount() == 0 and not client.connected


def test_native_default_refresh_keeps_loaded_history_on_repeated_timer_events(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.iface.window.show()
    q.panel.show()
    q.app.processEvents()
    q.panel.load_history(silent=True)
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": None}, page_repository())
    q.panel.table.selectRow(0)
    label = q.panel.connection_label.text()
    # Also ignore a timeout already queued before the option was disabled.
    for _ in range(5):
        q.panel.refresh_timer.timeout.emit()
        q.app.processEvents()
    assert len(requests) == 1
    assert q.panel.table.rowCount() == 1
    assert q.panel._entry_for_current_row().change_id == page_row(1)["change_id"]
    assert q.panel.connection_label.text() == label
    assert not q.panel.auto_refresh.isChecked()
    assert not q.panel.refresh_timer.isActive()
    assert q.panel.auto_refresh.text() == "Actualiser toutes les 5 s"
    assert q.panel.refresh_timer.interval() == 5000


def test_native_periodic_refresh_is_explicit_and_stops_when_unchecked(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.iface.window.show()
    q.panel.show()
    q.app.processEvents()
    q.panel.load_history(silent=True)
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": None}, page_repository())
    q.panel.auto_refresh.setChecked(True)
    assert q.panel.refresh_timer.isActive()
    assert len(requests) == 1  # enabling the timer does not reset results immediately
    q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2 and q.panel._loading
    for _ in range(3):
        q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2  # an in-flight page is never canceled by the timer
    requests[1].finished(None, {"items": [page_row(2)], "next_cursor": None}, page_repository())
    q.panel.auto_refresh.setChecked(False)
    assert not q.panel.refresh_timer.isActive()
    q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2 and q.panel.table.rowCount() == 1
    assert q.panel.model.entries[0].change_id == page_row(2)["change_id"]


def test_native_periodic_refresh_preserves_multiple_pages_and_hidden_or_closed_panel(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.iface.window.show()
    q.panel.show()
    q.app.processEvents()
    q.panel.load_history(silent=True)
    cursor = ("2026-12-11 08:00:00", page_row(1)["change_id"])
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": cursor}, page_repository())
    q.panel.load_more_history()
    requests[1].finished(None, {"items": [page_row(2)], "next_cursor": None}, page_repository())
    q.panel.auto_refresh.setChecked(True)
    for _ in range(3):
        q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2 and q.panel.table.rowCount() == 2
    # Hidden docks also suspend the timer callback when only one page is loaded.
    q.panel._pages_loaded = 1
    q.panel.hide()
    q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2 and q.panel.table.rowCount() == 2
    q.panel.dispose()
    assert not q.panel.refresh_timer.isActive()
    q.panel.refresh_timer.timeout.emit()
    assert len(requests) == 2


def test_native_pages_append_evict_and_ignore_reentrant_scroll(native_qt, monkeypatch):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.panel._cache_rows = 3
    q.panel.load_history(silent=True)
    first_repo = page_repository()
    cursor = ("2026-12-11 08:00:00", page_row(3)["change_id"])
    requests[0].finished(None, {"items": [page_row(n) for n in (1, 2, 3)], "next_cursor": cursor}, first_repo)
    q.panel.table.setCurrentCell(0, 0)
    q.panel.table.selectRow(0)
    assert q.panel.more_history.isEnabled()
    q.panel.more_history.click()
    assert len(requests) == 2 and requests[1].parameters["before"] == cursor
    original_append = q.panel._append_history_rows

    def append_with_scroll(*args):
        assert q.panel._loading
        original_append(*args)
        q.panel._history_scroll_changed(10**6)

    monkeypatch.setattr(q.panel, "_append_history_rows", append_with_scroll)
    monkeypatch.setattr(q.panel, "_render", Mock(side_effect=AssertionError("append must not rebuild all rows")))
    second_repo = page_repository()
    requests[1].finished(None, {"items": [page_row(4), page_row(5)], "next_cursor": cursor}, second_repo)
    assert len(requests) == 2
    assert q.panel.table.rowCount() == 3
    assert [entry.change_id for entry in q.panel.model.entries] == [page_row(n)["change_id"] for n in (3, 4, 5)]
    assert not q.panel._selected_history_entries()
    assert "5 parcourues" in q.panel.connection_label.text()
    assert q.panel.repository is first_repo
    second_repo.close.assert_called_once()
    first_repo.close.assert_not_called()


def test_native_user_search_discards_late_previous_results(native_qt):
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.panel.load_history(silent=True)
    q.panel.user.setText("old.user")
    q.panel._filters_changed()
    q.panel.user.setText("late.user@example.test")
    assert q.panel.search_timer.isActive()
    q.panel._filters_changed()
    assert len(requests) == 3
    assert requests[2].parameters["user"] == "late.user@example.test"
    assert requests[2].parameters["before"] is None
    old_repo = page_repository()
    requests[1].finished(None, {"items": [page_row(1, "old.user")], "next_cursor": None}, old_repo)
    old_repo.close.assert_called_once()
    assert q.panel.table.rowCount() == 0
    current_repo = page_repository()
    requests[2].finished(None, {"items": [page_row(2, "late.user@example.test")], "next_cursor": None}, current_repo)
    assert q.panel.table.rowCount() == 1
    assert q.panel.table.item(0, 1).text() == "late.user@example.test"
    assert not q.panel.more_history.isEnabled()
    assert q.panel.more_history.text() == "Fin des résultats"


@pytest.mark.parametrize("bridge_changed", [False, True])
def test_native_page_rejects_changed_expanded_authentication(native_qt, bridge_changed):
    q = native_qt
    requests, auth = paged_native_panel(q)
    q.panel.load_history(silent=True)
    auth[0] = (
        SimpleNamespace(connection_info="service=first", tls={}, bridge_token=(1, 2, "nominal", "user_b"))
        if bridge_changed else SimpleNamespace(connection_info="service=changed-identity", tls={})
    )
    repository = page_repository()
    requests[0].finished(None, {"items": [page_row(1)], "next_cursor": None}, repository)
    assert q.panel.table.rowCount() == 0
    assert "connexion a changé" in q.panel.connection_label.text()
    assert not q.panel._loading
    repository.close.assert_called_once()


@pytest.mark.parametrize("mode,selection", [("layer", []), ("visible", [999])])
def test_native_list_undo_targets_history_row_not_map_selection(native_qt, monkeypatch, mode, selection):
    from qgis.PyQt.QtWidgets import QMessageBox
    q = native_qt
    requests, _ = paged_native_panel(q)
    q.panel.history_scope.blockSignals(True)
    q.panel.history_scope.setCurrentIndex(q.panel.history_scope.findData(mode))
    q.panel.history_scope.blockSignals(False)
    q.iface.layer.selection = selection
    q.panel.load_history(silent=True)
    repository = page_repository()
    requests[0].finished(None, {"items": [page_row(42)], "next_cursor": None}, repository)
    q.panel.table.setCurrentCell(0, 0)
    q.panel.table.selectRow(0)
    monkeypatch.setattr(q.panel, "_selected_context", Mock(side_effect=AssertionError("no map context for list undo")))
    monkeypatch.setattr(q.panel, "_reload_entry_layers", Mock())
    monkeypatch.setattr(q.panel, "load_history", Mock())
    confirm = Mock(return_value=QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "question", confirm)
    monkeypatch.setattr(QMessageBox, "critical", Mock())
    q.panel.undo_selected()
    repository.revert_change.assert_called_once_with(
        page_row(42)["change_id"], "Annulation depuis QGIS (plugin historique)"
    )
    assert q.iface.layer.selection == selection
    assert "Objet 42" in confirm.call_args.args[2] and "wyre.zone_drop" in confirm.call_args.args[2]
    QMessageBox.critical.assert_not_called()
