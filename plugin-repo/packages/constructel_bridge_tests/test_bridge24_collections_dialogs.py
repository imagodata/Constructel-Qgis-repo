"""Bridge 2.4 (collections, PR A, tâche 5) : dialogues « Ajouter à la
collection », « Nouvelle collection » et conflit de publication, sur les
doublures fakes_widgets. Le rendu Qt réel est couvert par smoke_real_qt.py
(smoke_collections_dialogs)."""
from __future__ import annotations

import importlib
import sys

import pytest

from constructel_bridge.bridge_qgis_projects import EligibleUser
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.fakes_widgets import (
    _Button,
    _CheckBox,
    _Combo,
    _Completer,
    _Dialog,
    _Edit,
    _GroupBox,
    _ItemTree,
    _Item,
    _Label,
    _Layout,
    _ListWidget,
    _StringModel,
    _Timer,
    _W,
)

MODULE = "constructel_bridge.bridge_collections_dialogs"
_RELOADED = ("bridge_people_picker", "bridge_qgis_dialogs", "bridge_collections_dialogs")


@pytest.fixture
def dlg(bp18, monkeypatch):
    from qgis.PyQt import QtCore, QtWidgets

    for name, fake in (("QPushButton", _Button), ("QComboBox", _Combo), ("QCompleter", _Completer),
                       ("QGroupBox", _GroupBox), ("QRadioButton", _CheckBox), ("QCheckBox", _CheckBox),
                       ("QWidget", _W), ("QLabel", _Label), ("QLineEdit", _Edit), ("QTreeWidget", _ItemTree),
                       ("QTreeWidgetItem", _Item), ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout),
                       ("QFormLayout", _Layout), ("QListWidget", _ListWidget), ("QDialog", _Dialog)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in _RELOADED:
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)
    module = importlib.import_module(MODULE)
    yield module
    for name in _RELOADED:
        sys.modules.pop(f"constructel_bridge.{name}", None)


def add_dialog(dlg, collections=(), mode="add", present=(), initial=None, pick=lambda: [], new=lambda: None):
    initial = initial or dlg.PublishForm(None, "Export B1", "", ())
    return dlg.AddToCollectionDialog("Export B1", mode, list(collections), tuple(present), initial, pick, new)


def test_ajout_exige_une_collection(dlg):
    d = add_dialog(dlg)
    assert not d.ok_button.isEnabled()
    assert d.ok_button.text() == dlg.tr("coll.add_button")
    assert d.title == dlg.tr("coll.add_title", name="Export B1")


def test_ajout_formulaire_et_visible_de(dlg):
    cols = [f24.collection_row(id="c1", name="Outils GoFiber", projet_id="p", projet_code="GOFIBER", share_project=True,
                               reader_count=0, contributor_count=2)]
    d = add_dialog(dlg, cols, pick=lambda: ["/w/b1.qml"])
    d.attach_button.click()
    d.attach_button.click()            # même fichier : pas de doublon
    assert d.visible_label.text() == dlg.tr("coll.visible_from", parts=" · ".join([
        dlg.tr("coll.vis_projet_all", code="GOFIBER"), dlg.tr("coll.vis_contributors", count=2)]))
    assert d.form() == dlg.PublishForm("c1", "Export B1", "", ("/w/b1.qml",))
    assert d.ok_button.isEnabled()


def test_visible_de_recalcule_au_changement_de_collection(dlg):
    cols = [f24.collection_row(id="c1", name="A"), f24.collection_row(id="c2", name="B", attached_qgis_project="Tracé")]
    d = add_dialog(dlg, cols)
    d.collection_combo.setCurrentIndex(1)
    assert d.visible_label.text() == dlg.tr("coll.visible_from", parts=dlg.tr("coll.vis_qgis", name="Tracé"))
    assert d.form().collection_id == "c2"


def test_retirer_un_joint(dlg):
    d = add_dialog(dlg, [f24.collection_row()], pick=lambda: ["/w/a.svg", "/w/b.svg"])
    d.attach_button.click()
    d.attachments_list.setCurrentRow(0)
    d.remove_button.click()
    assert d.form().attachments == ("/w/b.svg",)


def test_nom_invalide_bloque(dlg):
    d = add_dialog(dlg, [f24.collection_row()])
    d.name_edit.setText("   ")
    assert not d.ok_button.isEnabled()
    d.name_edit.setText("x" * 101)
    assert not d.ok_button.isEnabled()
    d.name_edit.setText("Export")
    assert d.ok_button.isEnabled()


def test_nouvelle_collection_depuis_le_dialogue_selectionnee(dlg):
    created = f24.collection_row(id="c9", name="Mes brouillons", can_add=True)
    d = add_dialog(dlg, new=lambda: created)
    d.new_button.click()
    assert d.form().collection_id == "c9" and d.ok_button.isEnabled()


def test_preselection(dlg):
    d = add_dialog(dlg, [f24.collection_row(id="c1", name="A"), f24.collection_row(id="c2", name="B")])
    d.preselect("c2")
    assert d.form().collection_id == "c2"


def test_mise_a_jour_collection_facultative(dlg):
    d = add_dialog(dlg, [f24.collection_row(id="c1", can_add=True)], mode="update", present=("Outils GoFiber",),
                   initial=dlg.PublishForm(None, "Export B1", "d", ()))
    assert d.form().collection_id is None and d.ok_button.isEnabled() and "Outils GoFiber" in d.present_label.text()
    assert d.ok_button.text() == dlg.tr("coll.update_button") and d.title == dlg.tr("coll.update_title", name="Export B1")
    assert d.visible_label.text() == dlg.tr("coll.visible_unchanged")
    d.collection_combo.setCurrentIndex(1)
    assert d.form().collection_id == "c1"


def test_probleme_affiche_dialogue_ouvert(dlg):
    d = add_dialog(dlg, [f24.collection_row()])
    d.show_problem("Refus")
    assert d.problem_label.text() == "Refus" and not d.closed


def test_partager_ayants_droit_seulement_avec_projet_metier(dlg):
    d = dlg.NewCollectionDialog((f24.projet("GOFIBER"),), ("Tracé Ixelles",), lambda *a: [])
    assert not d.share_check.isEnabled() and not d.ok_button.isEnabled()
    d.projet_combo.setCurrentIndex(1)
    assert d.share_check.isEnabled()
    d.name_edit.setText("Outils GoFiber")
    d.share_check.setChecked(True)
    assert d.request().projet_id == "p-GOFIBER" and d.request().share_project is True
    assert d.visible_label.text() == dlg.tr("coll.visible_from", parts=dlg.tr("coll.vis_projet_all", code="GOFIBER"))
    d.projet_combo.setCurrentIndex(0)
    assert not d.share_check.isEnabled() and d.request().share_project is False


def test_projet_qgis_et_recherche_par_projet_metier(dlg):
    searches = []
    d = dlg.NewCollectionDialog((f24.projet("GOFIBER"),), ("Tracé Ixelles",),
                                lambda *a: searches.append(a) or [])
    d.projet_combo.setCurrentIndex(1)
    d.qgis_combo.setCurrentIndex(1)
    d.picker.input.type("jle")
    d.picker.timer.timeout.emit()
    assert searches == [("GOFIBER", "jle", [])]
    d.name_edit.setText("C")
    assert d.request().qgis_project == "Tracé Ixelles"


def test_roles_lecteur_contributeur(dlg):
    d = dlg.NewCollectionDialog((), (), lambda *a: [])
    d.picker.choose(EligibleUser("jlemaire", "J. Lemaire", "SIG"))
    d.picker.choose(EligibleUser("amartin", "A. Martin", "BE"))
    d.picker.set_right("jlemaire", True)
    d.name_edit.setText("Mes brouillons")
    assert d.request().contributors == ("jlemaire",) and d.request().readers == ("amartin",)
    combo = d.picker.list.itemWidget(d.picker.list.topLevelItem(0), 1)
    assert [text for text, _ in combo.entries] == [dlg.tr("coll.role_reader"), dlg.tr("coll.role_contributor")]
    assert d.visible_label.text() == dlg.tr("coll.visible_from", parts=" · ".join([
        dlg.tr("coll.vis_readers", count=1), dlg.tr("coll.vis_contributors", count=1)]))


def test_conflit_creation_et_mise_a_jour(dlg):
    c = dlg.PublishConflictDialog("Export B1", True, "")
    assert c.overwrite_button.text() == dlg.tr("coll.conflict_update_existing")
    assert c.rename_button.text() == dlg.tr("coll.conflict_other_name")
    c.overwrite_button.clicked.emit(False)
    assert c.choice() == dlg.CHOICE_OVERWRITE
    u = dlg.PublishConflictDialog("Export B1", False, "")
    assert u.overwrite_button.text() == dlg.tr("coll.conflict_overwrite")
    assert u.message_label.text() == dlg.tr("coll.conflict_changed", name="Export B1")
