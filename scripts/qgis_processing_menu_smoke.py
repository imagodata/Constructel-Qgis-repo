#!/usr/bin/env python3
"""Smoke Bridge's Scripts menu against real QGIS/Processing, without a database.

Run with a disposable QGIS profile (the script creates one), e.g.:
  QT_QPA_PLATFORM=offscreen python3 scripts/qgis_processing_menu_smoke.py

The provider, script loader, source resolver and Qt actions are real.
QGIS 3 opens its actual Processing popup; QGIS 4 uses a Qt menu assembled from
the native action registry and a native QgsProcessingActionContext.
Only the publication callback is a recorder: no SQL or publication is performed.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

SCRIPT_NAME = "bridge_processing_menu_smoke"
SCRIPT = '''from qgis.core import QgsProcessingAlgorithm

class BridgeMenuSmoke(QgsProcessingAlgorithm):
    def name(self): return "bridge_processing_menu_smoke"
    def displayName(self): return "Bridge processing menu smoke"
    def group(self): return "Bridge smoke"
    def groupId(self): return "bridge_smoke"
    def createInstance(self): return BridgeMenuSmoke()
    def initAlgorithm(self, config=None): pass
    def processAlgorithm(self, parameters, context, feedback):
        raise RuntimeError("The smoke must publish a source, never run it")
'''


def find_index(tree, algorithm_id):
    from qgis.PyQt.QtCore import QModelIndex

    def walk(parent):
        for row in range(tree.model().rowCount(parent)):
            index = tree.model().index(row, 0, parent)
            algorithm = tree.algorithmForIndex(index)
            if algorithm is not None and algorithm.id() == algorithm_id:
                return index
            child = walk(index)
            if child.isValid():
                return child
        return QModelIndex()

    return walk(QModelIndex())


def exercise_menu(app, hooks, algorithm, provider):
    from qgis.PyQt.QtCore import QObject, QSize, QTimer, pyqtSignal
    from qgis.PyQt.QtWidgets import QApplication, QMenu
    from qgis.PyQt import sip
    from constructel_bridge import bridge_toolbox_hooks as th

    label = th.spec_label(th.SPEC_ADD)
    if hooks._mechanism == "python":
        # Standalone QGIS has no Desktop iface. Supply only the toolbar size
        # and layer signal its real Processing toolbox constructor consumes.
        import qgis.utils

        class InterfaceShell(QObject):
            currentLayerChanged = pyqtSignal(object)

            def iconSize(self, _toolbar=False):
                return QSize(24, 24)

        interface = InterfaceShell()
        qgis.utils.iface = interface
        from processing.gui.ProcessingToolbox import ProcessingToolbox

        widget = ProcessingToolbox()
        tree = widget.algorithmTree
        native_labels = [action.name for action in provider.contextMenuActions]
        popup = widget.showPopupMenu
    else:
        # The standalone native tree does not build Desktop's popup. Exercise
        # the registered C++ actions with a real Qt menu and native context;
        # the QGIS 3 branch above additionally opens the actual Desktop popup.
        from qgis.gui import QgsGui, QgsProcessingActionContext

        registry = QgsGui.processingGuiRegistry()
        registered = list(registry.toolboxContextActions())
        assert all(action in registered for action in hooks.actions)
        menu = QMenu()
        context = QgsProcessingActionContext()
        context.setProviderId("script")
        context.setAlgorithmName(algorithm.name())
        context.setParentWidget(menu)
        try:
            foreign_labels = []
            for action in registered:
                if action.isCompatibleWithAlgorithm("script", algorithm.name()):
                    if action not in hooks.actions:
                        foreign_labels.append(action.actionName())
                    qt_action = menu.addAction(action.actionName())
                    qt_action.triggered.connect(
                        lambda _checked=False, action=action: action.trigger(context))
            labels = [action.text() for action in menu.actions()]
            matching = [action for action in menu.actions() if action.text() == label]
            assert len(matching) == 1, (label, labels)
            assert foreign_labels, "Native script actions missing from registry"
            matching[0].trigger()
            return labels
        finally:
            sip.delete(menu)

    try:
        widget.resize(900, 700)
        widget.show()
        tree.setFilterString(SCRIPT_NAME)
        tree.expandAll()
        app.processEvents()
        index = find_index(tree, algorithm.id())
        assert index.isValid(), "Script absent from the real Processing tree"
        tree.scrollTo(index)
        tree.setCurrentIndex(index)
        app.processEvents()
        point = tree.visualRect(index).center()
        assert tree.algorithmForIndex(tree.indexAt(point)).id() == algorithm.id()
        result = {}

        def capture():
            menu = QApplication.activePopupWidget()
            if not isinstance(menu, QMenu):
                result["error"] = "No real Processing popup became active"
                return
            try:
                result["labels"] = [action.text() for action in menu.actions()]
                matching = [action for action in menu.actions() if action.text() == label]
                assert len(matching) == 1, (label, result["labels"])
                assert native_labels and any(name in result["labels"] for name in native_labels), \
                    "QGIS native script action missing from popup"
                matching[0].trigger()
            except Exception as exc:
                result["error"] = repr(exc)
            finally:
                menu.close()

        QTimer.singleShot(50, capture)
        popup(point)
        assert "error" not in result, result
        assert result.get("labels"), "No Processing popup captured"
        return result["labels"]
    finally:
        widget.close()
        sip.delete(widget)


def main():
    from qgis.core import Qgis, QgsApplication

    with tempfile.TemporaryDirectory(prefix="bridge-processing-menu-") as temporary:
        root = Path(temporary)
        os.environ["QGIS_AUTH_DB_DIR_PATH"] = str(root / "auth")
        app = QgsApplication([], True, str(root / "profile"))
        app.initQgis()
        try:
            plugins = str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins")
            sys.path[:0] = [plugins, str(Path(__file__).resolve().parents[1] / "plugin-repo" / "packages")]
            from processing.core.Processing import Processing
            from processing.core.ProcessingConfig import ProcessingConfig
            from processing.script import ScriptUtils
            from processing.script.ScriptAlgorithmProvider import ScriptAlgorithmProvider
            from constructel_bridge import bridge_toolbox_hooks as th

            folder = root / "scripts"
            folder.mkdir()
            source = folder / (SCRIPT_NAME + ".py")
            source.write_text(SCRIPT, encoding="utf-8")
            Processing.initialize()
            ProcessingConfig.setSettingValue(ScriptUtils.SCRIPTS_FOLDERS, str(folder))
            registry = QgsApplication.processingRegistry()
            provider = registry.providerById("script")
            assert isinstance(provider, ScriptAlgorithmProvider), type(provider)
            provider.refreshAlgorithms()
            algorithm = registry.algorithmById("script:" + SCRIPT_NAME)
            assert algorithm is not None, "Real Scripts provider did not load the temporary file"
            assert Path(ScriptUtils.findAlgorithmSource(algorithm.name())).resolve() == source.resolve()
            assert th.light_source("script", algorithm.name(), algorithm) is not None, \
                "Bridge failed to resolve a script genuinely registered by QGIS"
            calls, errors = [], []
            handlers = th.ToolboxHandlers(
                eligible=lambda provider_id, _name, path: provider_id == "script" and path == str(source),
                choice=lambda _source: th.SPEC_ADD,
                add=calls.append,
                update=lambda _source: errors.append("Unexpected update"),
                new=lambda _source: errors.append("Unexpected new collection"),
                error=errors.append,
                log=errors.append,
            )
            hooks = th.ToolboxHooks()
            assert hooks.install(handlers), errors
            try:
                mechanism = hooks._mechanism
                if mechanism == "python":
                    from processing.gui.ProviderActions import ProviderContextMenuActions
                    foreign = [action for action in ProviderContextMenuActions.actions if action not in hooks.actions]
                else:
                    from qgis.gui import QgsGui
                    foreign = [action for action in QgsGui.processingGuiRegistry().toolboxContextActions()
                               if action not in hooks.actions]
                labels = exercise_menu(app, hooks, algorithm, provider)
                assert not errors, errors
                assert len(calls) == 1, calls
                assert calls[0].path == str(source) and calls[0].algorithm_name == SCRIPT_NAME, calls
                assert calls[0].kind == "script" and source.read_text(encoding="utf-8") == SCRIPT
            finally:
                hooks.uninstall()
            if mechanism == "python":
                assert list(ProviderContextMenuActions.actions) == foreign
            else:
                assert list(QgsGui.processingGuiRegistry().toolboxContextActions()) == foreign
            menu_proof = ("real Desktop Processing popup" if mechanism == "python" else
                          "native C++ registry/context in assembled Qt menu; Desktop popup not exercised")
            print(f"PASS QGIS {Qgis.QGIS_VERSION} mechanism={mechanism} real script provider/source/Add trigger/uninstall")
            print("MENU PROOF", menu_proof)
            print("MENU", labels)
        finally:
            # Widgets reference providers; release them before QGIS teardown.
            app.processEvents()
            app.exitQgis()


if __name__ == "__main__":
    main()
