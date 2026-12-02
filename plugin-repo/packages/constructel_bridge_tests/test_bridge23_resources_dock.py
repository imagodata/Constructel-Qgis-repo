"""Bridge 2.3 (panneau Ressources, lot 2) : dock « Ressources Constructel » et
dialogue Détails sur les doublures fakes_widgets. Le rendu Qt réel est couvert
par smoke_real_qt.py (smoke_resources)."""
from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import pytest

from constructel_bridge import bridge_resources_model as rm
from constructel_bridge_tests.fakes_widgets import (
    _Button,
    _CheckBox,
    _Combo,
    _Completer,
    _GroupBox,
    _StringModel,
    _Timer,
    _ButtonBox,
    _Dialog,
    _Dock,
    _Edit,
    _Item,
    _ItemTree,
    _Label,
    _Layout,
    _ListWidget,
    _Menu,
    _PlainText,
    _ToolButton,
    _W,
)

MODULE = "constructel_bridge.bridge_resources_dock"
PLUGIN_DIR = Path(__file__).resolve().parents[1] / "constructel_bridge"


@pytest.fixture
def dock(bp18, monkeypatch):
    from qgis.PyQt import QtCore, QtWidgets

    # bridge_qgis_dialogs (fitted_size, style_dialog) s'importe sur les mêmes doublures
    for name, fake in (("QPushButton", _Button), ("QComboBox", _Combo), ("QCompleter", _Completer),
                       ("QGroupBox", _GroupBox), ("QRadioButton", _CheckBox), ("QCheckBox", _CheckBox)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in ("bridge_people_picker", "bridge_qgis_dialogs"):
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)
    for name, fake in (("QWidget", _W), ("QDockWidget", _Dock), ("QLabel", _Label), ("QToolButton", _ToolButton),
                       ("QMenu", _Menu), ("QLineEdit", _Edit), ("QTreeWidget", _ItemTree),
                       ("QTreeWidgetItem", _Item), ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout),
                       ("QFormLayout", _Layout), ("QPlainTextEdit", _PlainText), ("QListWidget", _ListWidget),
                       ("QDialog", _Dialog), ("QDialogButtonBox", _ButtonBox)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.delitem(sys.modules, MODULE, raising=False)
    module = importlib.import_module(MODULE)
    yield module
    for name in (MODULE, "constructel_bridge.bridge_people_picker", "constructel_bridge.bridge_qgis_dialogs"):
        sys.modules.pop(name, None)


def row(source_id="layers_to_atlas", name="Layers to Atlas", state="ok", reason="", kept="",
        algorithm_ids=("constructel:layers_to_atlas",), algorithm_names=("Layers to Atlas",),
        duplicate_of=(), path="", detail="1.2.0", kind="script"):
    return rm.ResourceRow(key=f"catalogue:{source_id}", kind=kind, name=name, detail=detail, state=state,
                          reason=reason, kept_version=kept, duplicate_of=tuple(duplicate_of),
                          algorithm_ids=tuple(algorithm_ids), algorithm_names=tuple(algorithm_names),
                          description="", source_id=source_id, sha256="a" * 64, path=path)


def group(*rows):
    return rm.DockGroup("catalogue", "", tuple(rows))


def view(dock, groups=(), status=("res.status_read", {"date": "01/12 14:32"}), syncing=False, rs=True):
    return dock.DockView(groups=tuple(groups), status_key=status[0], status_params=status[1],
                         syncing=syncing, rs_available=rs)


def make(dock):
    calls = []
    d = dock.ResourcesDock(None, lambda: calls.append("refresh"),
                           lambda r, alg: calls.append(("run", r.source_id, alg)),
                           lambda key, r, g: calls.append((key, r.source_id)))
    return d, calls


def cell(d, item, column=3):
    return d._tree.itemWidget(item, column)


def buttons(d, item):
    return [w for w in cell(d, item).layout.items if isinstance(w, _ToolButton)]


def test_dock_nomme_et_style(dock):
    d, _ = make(dock)
    assert d.objectName() == "ConstructelBridgeResourcesDock" and d.widget().objectName() == "bridgeResources"
    assert d.title == dock.tr("res.dock_title")
    assert d.widget().styleSheet() and "background: #" not in d.widget().styleSheet()
    assert d._tree.objectName() == "bridgeResourcesTree"
    assert d._search.placeholder == dock.tr("res.search")
    assert d._refresh.toolTip() == dock.tr("res.refresh")


def test_rendu_groupe_catalogue_et_ligne_d_etat(dock):
    d, _ = make(dock)
    d.render(view(dock, [group(row(), row("b", "Géocodeur", "kept_previous", "hash", "1.4.0"))],
                  ("res.status_offline", {"date": "01/12 14:32"})))
    top = d._tree.topLevelItem(0)
    assert top.text(0) == dock.tr("res.group_catalogue") and top.childCount() == 2 and top.isExpanded()
    assert top.child(0).text(0) == "Layers to Atlas" and top.child(0).text(1) == "1.2.0"
    assert top.child(0).text(2) == dock.tr("res.state_ok")
    assert top.child(1).text(2) == dock.tr("res.state_kept_hash", version="1.4.0")
    assert d._status.text() == dock.tr("res.status_offline", date="01/12 14:32")
    assert not d._empty.isVisible()


def test_refresh_desactive_pendant_la_lecture_et_rappel(dock):
    d, calls = make(dock)
    d.render(view(dock, syncing=True, status=("res.status_syncing", {})))
    assert not d._refresh.isEnabled() and d._status.text() == dock.tr("res.status_syncing")
    d.render(view(dock, syncing=False))
    assert d._refresh.isEnabled()
    d._refresh.clicked.emit()
    assert calls == ["refresh"]


def test_executer_un_ou_plusieurs_algorithmes(dock):
    d, calls = make(dock)
    two = row("m", "Fusion", algorithm_ids=("constructel:a", "constructel:b"), algorithm_names=("A", "B"))
    none = row("c", "Cassé", "unavailable", "load_error", algorithm_ids=(), algorithm_names=())
    d.render(view(dock, [group(row(), two, none)]))
    top = d._tree.topLevelItem(0)
    run, more = buttons(d, top.child(0))
    assert run.toolTip() == dock.tr("res.run") and more.toolTip() == dock.tr("res.more")
    run.clicked.emit()
    assert calls == [("run", "layers_to_atlas", "constructel:layers_to_atlas")]
    run2, _ = buttons(d, top.child(1))
    assert [a.text for a in run2.menu.actions] == ["A", "B"]
    run2.menu.actions[1].triggered.emit(False)
    assert calls[-1] == ("run", "m", "constructel:b")
    run3, _ = buttons(d, top.child(2))
    assert not run3.isEnabled()


def test_menu_plus_voir_le_code_et_details(dock):
    d, calls = make(dock)
    d.render(view(dock, [group(row())]))
    _, more = buttons(d, d._tree.topLevelItem(0).child(0))
    assert [a.text for a in more.menu.actions] == [dock.tr("res.view_code"), dock.tr("res.details")]
    more.menu.actions[0].triggered.emit(False)
    more.menu.actions[1].triggered.emit(False)
    assert calls == [("view_code", "layers_to_atlas"), ("details", "layers_to_atlas")]


def test_recherche_filtre_et_message_vide(dock):
    d, _ = make(dock)
    d.render(view(dock, [group(row(), row("b", "Géocodeur"))]))
    d._search.setText("géo")
    assert d._tree.topLevelItemCount() == 1 and d._tree.topLevelItem(0).childCount() == 1
    d._search.setText("zzz")
    assert d._tree.topLevelItemCount() == 0 and d._empty.isVisible()
    assert d._empty.text() == dock.tr("res.empty_search")
    d._search.setText("")
    assert d._tree.topLevelItem(0).childCount() == 2 and not d._empty.isVisible()


def test_catalogue_vide_sans_recherche_pas_de_message_recherche(dock):
    d, _ = make(dock)
    d.render(view(dock, [], ("res.status_never", {})))
    assert d._tree.topLevelItemCount() == 0 and not d._empty.isVisible()
    assert d._status.text() == dock.tr("res.status_never")


def test_doublon_infobulle_selon_resource_sharing(dock):
    dup = row(duplicate_of=("script:layers_to_atlas",))
    hint_rs = dock.duplicate_hint(dup, True)
    assert "script:layers_to_atlas" in hint_rs and "constructel:layers_to_atlas" in hint_rs
    assert hint_rs != dock.duplicate_hint(dup, False)
    assert "constructel:layers_to_atlas" in dock.duplicate_hint(dup, False)
    d, _ = make(dock)
    d.render(view(dock, [group(dup)], rs=False))
    item = d._tree.topLevelItem(0).child(0)
    assert item.toolTip(0) == dock.duplicate_hint(dup, False)


@pytest.mark.parametrize("state, reason, key", [
    ("ok", "", "res.state_ok"),
    ("kept_previous", "download", "res.state_kept_download"),
    ("unavailable", "hash", "res.state_unavailable_hash"),
    ("unavailable", "altered", "res.state_unavailable_altered"),
    ("unavailable", "load_error", "res.state_load_error"),
    ("unavailable", "download", "res.state_unavailable_download"),
    ("unavailable", "unsafe", "res.state_unavailable_download"),
    ("unavailable", "too_large", "res.state_unavailable_download"),
])
def test_libelles_d_etat(dock, state, reason, key):
    assert dock.state_label(row(state=state, reason=reason, kept="1.0")) == dock.tr(key, version="1.0")


def test_titre_de_groupe_inconnu_rend_le_parametre(dock):
    assert dock.group_title(rm.DockGroup("projet", "GOFIBER", ())) == "GOFIBER"


def write_copy(tmp_path):
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_text("class A:\n    pass\n", encoding="utf-8")
    (tmp_path / "README.txt").write_text("lisez-moi", encoding="utf-8")
    (tmp_path / "svg").mkdir()
    (tmp_path / "svg/logo.png").write_bytes(b"\x89PNG\0\0")
    return row(path=str(tmp_path))


def test_details_lecture_seule_et_borne_1366x768(dock, tmp_path):
    dialog = dock.ResourceDetailsDialog(None, write_copy(tmp_path))
    assert dialog._code.isReadOnly() and "class A" in dialog._code.toPlainText()
    assert dialog.objectName() == "bridgeHome" and dialog.size[0] <= 1366 and dialog.size[1] <= 768
    assert dialog.title == dock.tr("res.details_title", name="Layers to Atlas")
    assert dialog._files.rows == ["README.txt", "processing/a.py", "svg/logo.png"]
    assert dialog._files.currentRow() == 1


def test_details_change_de_fichier_et_binaire(dock, tmp_path):
    dialog = dock.ResourceDetailsDialog(None, write_copy(tmp_path))
    dialog._files.setCurrentRow(0)
    assert dialog._code.toPlainText() == "lisez-moi"
    dialog._files.setCurrentRow(2)
    assert dialog._code.toPlainText() == dock.tr("res.details_binary")


def test_details_sans_copie_locale(dock):
    dialog = dock.ResourceDetailsDialog(None, row(path=""))
    assert dialog._files.rows == [] and dialog._code.toPlainText() == ""


def test_details_fichier_tronque_a_2_mio(dock, tmp_path, monkeypatch):
    monkeypatch.setattr(dock, "MAX_SHOWN_BYTES", 10)
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_text("x" * 50, encoding="utf-8")
    dialog = dock.ResourceDetailsDialog(None, row(path=str(tmp_path)))
    assert dialog._code.toPlainText().startswith("x" * 10) and "x" * 11 not in dialog._code.toPlainText()


def test_libelles_d_etat_litteraux():
    tree = ast.parse((PLUGIN_DIR / "bridge_resources_dock.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr":
            assert node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str), \
                ast.dump(node)


def test_libelle_hors_plage_qgis(dock):
    import dataclasses

    r = dataclasses.replace(row(state="unavailable", reason="qgis_version"), required_qgis="3.44 – 4.99")
    assert dock.state_label(r) == dock.tr("res.state_qgis_version", version="3.44 – 4.99")
