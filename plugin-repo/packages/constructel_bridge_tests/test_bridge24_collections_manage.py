"""Bridge 2.4 (collections, PR B, tâche 11) : dialogue « Gérer les
collections » sur les doublures fakes_widgets — propriétaire, contributeur,
lecteur ; réglages, lecteurs et contributeurs, ressources. Le rendu Qt réel est
couvert par smoke_real_qt.py (smoke_collection_manage)."""
from __future__ import annotations

import importlib
import sys
import types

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
    _Item,
    _ItemTree,
    _Label,
    _Layout,
    _ListWidget,
    _StringModel,
    _Timer,
    _W,
)

MODULE = "constructel_bridge.bridge_collections_manage"
_RELOADED = ("bridge_people_picker", "bridge_qgis_dialogs", "bridge_collections_dialogs", "bridge_collections_manage")


@pytest.fixture
def manage(bp18, monkeypatch):
    from qgis.PyQt import QtCore, QtWidgets

    for name, fake in (("QPushButton", _Button), ("QComboBox", _Combo), ("QCompleter", _Completer),
                       ("QGroupBox", _GroupBox), ("QCheckBox", _CheckBox), ("QRadioButton", _CheckBox), ("QWidget", _W), ("QLabel", _Label),
                       ("QLineEdit", _Edit), ("QTreeWidget", _ItemTree), ("QTreeWidgetItem", _Item),
                       ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout), ("QFormLayout", _Layout),
                       ("QListWidget", _ListWidget), ("QDialog", _Dialog), ("QScrollArea", _W)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in _RELOADED:
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)
    module = importlib.import_module(MODULE)
    calls = []

    def callbacks(members=lambda cid: [f24.member("jlemaire", "contributor"),
                                       f24.member("abel", "reader", display_name="A. Bel", operant=False)]):
        return module.ManageCallbacks(
            save=lambda cid, form: calls.append(("save", cid, form)),
            delete=lambda cid: calls.append(("delete", cid)),
            leave=lambda cid: calls.append(("leave", cid)),
            remove_item=lambda cid, rid: calls.append(("remove_item", cid, rid)),
            acknowledge=lambda cid, rid: calls.append(("acknowledge", cid, rid)),
            update_resource=lambda rid: calls.append(("update_resource", rid)),
            members=lambda cid: (calls.append(("members", cid)), members(cid))[1],
            search=lambda code, prefix, exclude: [EligibleUser("zoe", "Zoé", "SIG")])

    def open_(my_role="owner", projet_code=None, items=(), resources=None, collections=None, selected="c1",
              members=None, qgis_projects=("Tracé Ixelles",), **kw):
        projet_id = f"p-{projet_code}" if projet_code else None
        cols = collections or [f24.collection_row(id="c1", name="Outils GoFiber", my_role=my_role,
                                                  projet_id=projet_id, projet_code=projet_code, **kw)]
        if resources is None:
            resources = [f24.resource_row(id=i.resource_id, name=f"Res {i.resource_id}") for i in items]
        snap = f24.snapshot(collections=cols, items=items, resources=resources)
        projets = [f24.projet(projet_code)] if projet_code else []
        cb = callbacks(members) if members is not None else callbacks()
        return module.CollectionManageDialog(snap, selected, projets, qgis_projects, cb)

    return types.SimpleNamespace(module=module, open=open_, calls=calls, tr=module.tr, callbacks=callbacks)


def test_proprietaire_tout_editable_projet_metier_grise(manage):
    d = manage.open(my_role="owner", projet_code="GOFIBER")
    assert not d.projet_combo.isEnabled() and d.projet_combo.currentText() == "Gofiber"
    assert d.share_check.isEnabled() and d.share_check.isVisible() and d.save_button.isVisible()
    assert d.delete_button.isVisible() and not d.leave_button.isVisible()
    assert d.name_edit.isEnabled() and d.qgis_combo.isEnabled() and d.members_box.isVisible()
    assert d.title == manage.tr("coll.manage_title")


def test_sans_projet_metier_case_absente(manage):
    d = manage.open(my_role="owner")
    assert not d.share_check.isVisible() and d.projet_combo.currentText() == manage.tr("coll.projet_none")


def test_contributeur_lecture_seule_peut_quitter(manage):
    d = manage.open(my_role="contributor", reader_count=None, contributor_count=None)
    assert not d.name_edit.isEnabled() and not d.description_edit.isEnabled() and not d.qgis_combo.isEnabled()
    assert not d.share_check.isEnabled() and not d.members_box.isVisible() and d.leave_button.isVisible()
    assert not d.save_button.isVisible() and not d.delete_button.isVisible()
    assert ("members", "c1") not in manage.calls       # seul le propriétaire voit la liste des membres


def test_lecteur_voit_seulement(manage):
    d = manage.open(my_role="reader", items=[f24.item_row(resource_id="r1", is_mine=False)])
    assert not d.name_edit.isEnabled() and not d.members_box.isVisible()
    assert d.leave_button.isVisible() and not d.save_button.isVisible() and d.row_buttons("r1") == []


def test_ayant_droit_sans_role_ne_peut_pas_quitter(manage):
    d = manage.open(my_role=None)
    assert not d.leave_button.isVisible() and not d.save_button.isVisible()


def test_ressources_boutons_selon_l_auteur(manage):
    tr = manage.tr
    d = manage.open(my_role="contributor", items=[f24.item_row(resource_id="r1", is_mine=True, widened=True),
                                                  f24.item_row(resource_id="r2", is_mine=False)])
    assert d.row_buttons("r1") == [tr("coll.res_update"), tr("coll.res_remove"), tr("coll.res_ack")]
    assert d.row_buttons("r2") == []
    assert tr("coll.res_widened") in d.row_texts("r1")
    owner = manage.open(my_role="owner", items=[f24.item_row(resource_id="r2", is_mine=False)])
    assert owner.row_buttons("r2") == [tr("coll.res_remove")]


def test_ressource_version_courante_affichee(manage):
    d = manage.open(items=[f24.item_row(resource_id="r1", resource_owner_display="J. Lemaire")],
                    resources=[f24.resource_row(id="r1", name="Export_B1", version=3, sha256="0123456789abcdef" * 4,
                                                updated_at="2026-12-01T14:32:00")])
    texts = d.row_texts("r1")
    assert "Export_B1" in texts and "J. Lemaire" in texts
    assert manage.tr("coll.res_version", version=3, date="01/12/2026 14:32", sha="0123456789ab") in texts


def test_boutons_des_ressources_appellent_les_rappels(manage):
    d = manage.open(my_role="contributor", items=[f24.item_row(resource_id="r1", is_mine=True, widened=True)])
    for button in d.row_button_widgets("r1"):
        button.click()
    assert [c for c in manage.calls if c[0] != "members"] == [
        ("update_resource", "r1"), ("remove_item", "c1", "r1"), ("acknowledge", "c1", "r1")]


def test_membres_listes_role_modifiable_et_retrait(manage):
    d = manage.open(my_role="owner", projet_code="GOFIBER")
    assert d.member_logins() == ["abel", "jlemaire"]
    assert manage.tr("coll.member_inoperant") in d.member_texts("abel")[0]
    assert manage.tr("coll.member_inoperant") not in d.member_texts("jlemaire")[0]
    d.set_member_role("abel", "contributor")
    d.remove_member("jlemaire")
    assert d.form().members == (("abel", "contributor"),)


def test_membres_illisibles_message_sans_plantage(manage):
    d = manage.open(my_role="owner", members=lambda cid: None)
    assert d.members_error.isVisible() and d.members_error.text() == manage.tr("coll.members_error")
    assert not d.picker.isEnabled() and d.form().members is None


def test_ajout_de_personnes_par_le_selecteur(manage):
    d = manage.open(my_role="owner")
    d.picker.choose(EligibleUser("zoe", "Zoé", "SIG"))
    d.picker.set_right("zoe", True)
    assert d.form().members == (("abel", "reader"), ("jlemaire", "contributor"), ("zoe", "contributor"))


def test_formulaire(manage):
    d = manage.open(my_role="owner", projet_code="GOFIBER", qgis_projects=("Tracé Ixelles",),
                    attached_qgis_project="Tracé Uccle", description="avant")
    assert [d.qgis_combo.itemData(i) for i in range(d.qgis_combo.count())] == [None, "Tracé Ixelles", "Tracé Uccle"]
    assert d.qgis_combo.currentData() == "Tracé Uccle"     # valeur courante ajoutée si absente
    d.name_edit.setText(" Outils GoFiber 2 ")
    d.description_edit.setText("après")
    d.share_check.setChecked(True)
    d.qgis_combo.setCurrentIndex(1)
    form = d.form()
    assert (form.name, form.description, form.share_project, form.qgis_project) == (
        "Outils GoFiber 2", "après", True, "Tracé Ixelles")
    d.save_button.click()
    assert manage.calls[-1] == ("save", "c1", form)


def test_enregistrer_inactif_si_nom_invalide(manage):
    d = manage.open(my_role="owner")
    d.name_edit.setText("   ")
    assert not d.save_button.isEnabled()


def test_supprimer_et_quitter_appellent_les_rappels(manage):
    d = manage.open(my_role="owner")
    d.delete_button.click()
    c = manage.open(my_role="contributor")
    c.leave_button.click()
    assert [x for x in manage.calls if x[0] in ("delete", "leave")] == [("delete", "c1"), ("leave", "c1")]


def test_changer_de_collection_recharge(manage):
    cols = [f24.collection_row(id="c1", name="Alpha", my_role="owner"),
            f24.collection_row(id="c2", name="Bravo", my_role="reader", owner="jlemaire", owner_display="J. Lemaire")]
    d = manage.open(collections=cols, selected="c2")
    assert d.selected_id() == "c2" and not d.name_edit.isEnabled() and d.name_edit.text() == "Bravo"
    d.collection_combo.setCurrentIndex(0)
    assert d.selected_id() == "c1" and d.name_edit.isEnabled() and d.name_edit.text() == "Alpha"
    assert ("members", "c1") in manage.calls


def test_recharger_apres_ecriture(manage):
    d = manage.open(my_role="owner", items=[f24.item_row(resource_id="r1")])
    snap = f24.snapshot(collections=[f24.collection_row(id="c1", name="Renommée", my_role="owner")])
    d.reload(snap, "c1")
    assert d.name_edit.text() == "Renommée" and d.row_buttons("r1") is None
    d.reload(f24.snapshot(), None)
    assert d.empty_label.isVisible() and not d.save_button.isVisible() and d.selected_id() is None


def test_probleme_affiche(manage):
    d = manage.open()
    d.show_problem("refus")
    assert d.problem_label.text() == "refus"



# -- revue finale PR B ------------------------------------------------------------------

def test_revue_recharger_en_gardant_la_saisie(manage):
    """I2 : après une action sur une ressource, la saisie non enregistrée reste."""
    d = manage.open(my_role="owner", items=[f24.item_row(resource_id="r1"), f24.item_row(resource_id="r2")])
    d.name_edit.setText("Nom en cours")
    d.set_member_role("abel", "contributor")
    d.picker.choose(EligibleUser("zoe", "Zoé", "SIG"))
    calls_before = len(manage.calls)
    snap = f24.snapshot(collections=[f24.collection_row(id="c1", name="Outils GoFiber", my_role="owner")],
                        items=[f24.item_row(resource_id="r2")], resources=[f24.resource_row(id="r2", name="R2")])
    d.reload(snap, "c1", keep_edits=True)
    assert d.name_edit.text() == "Nom en cours" and d.row_buttons("r1") is None and d.row_buttons("r2") is not None
    assert d.form().members == (("abel", "contributor"), ("jlemaire", "contributor"), ("zoe", "reader"))
    assert len(manage.calls) == calls_before                # membres non relus


def test_revue_garder_la_saisie_mais_collection_disparue_recharge(manage):
    d = manage.open(my_role="owner")
    d.name_edit.setText("Nom en cours")
    d.reload(f24.snapshot(collections=[f24.collection_row(id="c2", name="Autre", my_role="owner")]), "c1",
             keep_edits=True)
    assert d.selected_id() == "c2" and d.name_edit.text() == "Autre"


def test_revue_colonnes_a_la_taille_du_contenu_et_infobulles(manage):
    """I3 : colonnes lisibles (taille du contenu), texte complet en infobulle."""
    from qgis.PyQt.QtWidgets import QHeaderView

    d = manage.open(my_role="owner", items=[f24.item_row(resource_id="r1")])
    fit = QHeaderView.ResizeMode.ResizeToContents
    assert all(d.resources_tree.header().modes.get(c) == fit for c in range(4))
    assert d.members_tree.header().modes.get(0) == fit and d.members_tree.header().modes.get(1) == fit
    item = d.members_tree.topLevelItem(0)
    assert item.toolTip(0) == item.text(0)
    res = d.resources_tree.topLevelItem(0)
    assert res.toolTip(0) == res.text(0) and res.toolTip(2) == res.text(2)


def test_254_publication_suspendue_plus_de_bouton_mettre_a_jour(manage, monkeypatch):
    """2.5.4 : « Mettre à jour » publie une nouvelle version : masqué ;
    « Retirer » et « J'ai vu » restent."""
    from constructel_bridge import bridge_publication

    monkeypatch.setattr(bridge_publication, "PUBLICATION_SUSPENDUE", True)
    tr = manage.tr
    d = manage.open(my_role="contributor", items=[f24.item_row(resource_id="r1", is_mine=True, widened=True)])
    assert d.row_buttons("r1") == [tr("coll.res_remove"), tr("coll.res_ack")]
