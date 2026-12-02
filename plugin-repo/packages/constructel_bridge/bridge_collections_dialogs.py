"""Dialogues des collections (Bridge 2.4, spec Collections § 6.4) : « Ajouter
à une collection » / « Mettre à jour », « Nouvelle collection » et conflit de
publication.

Feuille de style de l'accueil (``style_dialog``), aucune couleur codée en dur,
taille bornée à l'écran (1366×768 compris). La logique (collections
proposées, visibilité, validation) vient des modules sans Qt ; le contrôleur
``bridge_collections`` enchaîne dialogues et écritures.
"""
from __future__ import annotations

import os
import types
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from .bridge_collections_model import visibility_parts
from .bridge_home_style import set_role
from .bridge_people_picker import PeoplePicker
from .bridge_qgis_dialogs import (  # noqa: F401 - CHOICE_* réexportés
    CHOICE_CANCEL,
    CHOICE_OVERWRITE,
    CHOICE_RENAME,
    ConflictDialog,
    fitted_size,
    style_dialog,
)
from .bridge_resources_publish import MAX_NAME_CHARS
from .i18n import tr

ADD_DIALOG_SIZE = (620, 460)
NEW_DIALOG_SIZE = (620, 560)
MAX_DESCRIPTION_CHARS = 2000
MODE_ADD = "add"
MODE_UPDATE = "update"


def vis_text(key: str, params: dict) -> str:
    """Partie de visibilité traduite (K11 : un appel tr littéral par clé)."""
    if key == "coll.vis_projet_all":
        return tr("coll.vis_projet_all", **params)
    if key == "coll.vis_projet_restricted":
        return tr("coll.vis_projet_restricted", **params)
    if key == "coll.vis_qgis":
        return tr("coll.vis_qgis", **params)
    if key == "coll.vis_readers":
        return tr("coll.vis_readers", **params)
    if key == "coll.vis_contributors":
        return tr("coll.vis_contributors", **params)
    if key == "coll.vis_members_unknown":
        return tr("coll.vis_members_unknown")
    return tr("coll.vis_private")


def visibility_text(collection) -> str:
    """« ayants droit GOFIBER · 2 contributeur(s) »."""
    return " · ".join(vis_text(key, params) for key, params in visibility_parts(collection))


def collection_caption(collection) -> str:
    """Libellé d'une collection dans une liste : « Nom (visibilité) »."""
    return f"{collection.name} ({visibility_text(collection)})"


def name_valid(text: str) -> bool:
    """1 à 100 caractères, sans caractère de contrôle, sans blanc en tête ni en queue (après strip)."""
    name = (text or "").strip()
    return 0 < len(name) <= MAX_NAME_CHARS and not any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in name)


@dataclass(frozen=True)
class PublishForm:
    collection_id: Optional[str]
    name: str
    description: str
    attachments: tuple   # chemins absolus


@dataclass(frozen=True)
class NewCollectionRequest:
    name: str
    description: str
    projet_id: Optional[str]
    share_project: bool
    qgis_project: Optional[str]
    readers: tuple
    contributors: tuple


def _buttons_row(dialog, ok_text: str):
    row = QHBoxLayout()
    row.addStretch()
    cancel = QPushButton(tr("coll.cancel"))
    cancel.setAutoDefault(False)
    cancel.clicked.connect(lambda _checked=False: dialog.reject())
    row.addWidget(cancel)
    ok = QPushButton(ok_text)
    set_role(ok, "primary")
    ok.setAutoDefault(False)   # Entrée dans un champ ne valide jamais
    row.addWidget(ok)
    return row, cancel, ok


# =====================================================================
# Ajouter à une collection / Mettre à jour
# =====================================================================

class AddToCollectionDialog(QDialog):
    """Mode ``add`` : collection obligatoire ; mode ``update`` : « Présente
    dans : … » et « Ajouter aussi à » facultatif."""

    def __init__(self, title_name: str, mode: str, collections: Sequence, present_in: Sequence[str],
                 initial: PublishForm, pick_files: Callable[[], list],
                 new_collection: Callable[[], Optional[object]], parent=None):
        super().__init__(parent)
        self._mode = MODE_UPDATE if mode == MODE_UPDATE else MODE_ADD
        self._collections = list(collections)
        self._pick_files = pick_files
        self._new_collection = new_collection
        self._attachments = list(initial.attachments)
        updating = self._mode == MODE_UPDATE
        style_dialog(self, tr("coll.update_title", name=title_name) if updating
                     else tr("coll.add_title", name=title_name))
        self.resize(*fitted_size(self, ADD_DIALOG_SIZE))

        layout = QVBoxLayout(self)
        self.present_label = None
        if updating:
            names = ", ".join(present_in) if present_in else tr("coll.present_none")
            self.present_label = QLabel(tr("coll.present_in", names=names))
            self.present_label.setWordWrap(True)
            layout.addWidget(self.present_label)
        layout.addWidget(QLabel(tr("coll.also_add_to") if updating else tr("coll.collection")))
        self.collection_combo = QComboBox()
        layout.addWidget(self.collection_combo)
        self.new_button = QPushButton(tr("coll.new_inline"))
        set_role(self.new_button, "link")
        self.new_button.setAutoDefault(False)
        layout.addWidget(self.new_button)

        layout.addWidget(QLabel(tr("coll.resource_name")))
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(MAX_NAME_CHARS + 50)
        layout.addWidget(self.name_edit)
        layout.addWidget(QLabel(tr("coll.description")))
        self.description_edit = QLineEdit()
        self.description_edit.setMaxLength(MAX_DESCRIPTION_CHARS)
        layout.addWidget(self.description_edit)

        layout.addWidget(QLabel(tr("coll.attachments")))
        self.attachments_list = QListWidget()
        layout.addWidget(self.attachments_list)
        attach_row = QHBoxLayout()
        self.attach_button = QPushButton(tr("coll.attach"))
        self.attach_button.setAutoDefault(False)
        self.remove_button = QPushButton(tr("coll.attach_remove"))
        self.remove_button.setAutoDefault(False)
        attach_row.addWidget(self.attach_button)
        attach_row.addWidget(self.remove_button)
        attach_row.addStretch()
        layout.addLayout(attach_row)

        self.visible_label = QLabel("")
        self.visible_label.setWordWrap(True)
        layout.addWidget(self.visible_label)
        self.problem_label = QLabel("")
        self.problem_label.setWordWrap(True)
        set_role(self.problem_label, "muted")
        layout.addWidget(self.problem_label)
        layout.addStretch()

        buttons, self.cancel_button, self.ok_button = _buttons_row(
            self, tr("coll.update_button") if updating else tr("coll.add_button"))
        layout.addLayout(buttons)

        self._fill_collections(initial.collection_id)
        self.name_edit.setText(initial.name)
        self.description_edit.setText(initial.description)
        self._refresh_attachments()

        self.collection_combo.currentIndexChanged.connect(lambda _index=0: self._refresh())
        self.name_edit.textChanged.connect(lambda _text="": self._refresh())
        self.new_button.clicked.connect(lambda _checked=False: self._on_new())
        self.attach_button.clicked.connect(lambda _checked=False: self._on_attach())
        self.remove_button.clicked.connect(lambda _checked=False: self._on_remove())
        self.ok_button.clicked.connect(lambda _checked=False: self._on_ok())
        self._refresh()

    # -- collections ------------------------------------------------------------------------

    def _fill_collections(self, selected: Optional[str]) -> None:
        blocked = self.collection_combo.blockSignals(True)
        try:
            self.collection_combo.clear()
            if self._mode == MODE_UPDATE:
                self.collection_combo.addItem(tr("coll.none"), None)
            for collection in self._collections:
                self.collection_combo.addItem(collection_caption(collection), collection.id)
            index = 0
            for i in range(self.collection_combo.count()):
                if selected is not None and self.collection_combo.itemData(i) == selected:
                    index = i
            if self.collection_combo.count():
                self.collection_combo.setCurrentIndex(index)
        finally:
            self.collection_combo.blockSignals(blocked)

    def _selected(self):
        if self.collection_combo.count() == 0 or self.collection_combo.currentIndex() < 0:
            return None
        collection_id = self.collection_combo.currentData()
        for collection in self._collections:
            if collection.id == collection_id:
                return collection
        return None

    def preselect(self, collection_id: Optional[str]) -> None:
        self._fill_collections(collection_id)
        self._refresh()

    def _on_new(self) -> None:
        created = self._new_collection()
        if created is None:
            return
        self._collections = [c for c in self._collections if c.id != created.id] + [created]
        self.preselect(created.id)

    # -- joints -----------------------------------------------------------------------------

    def _refresh_attachments(self) -> None:
        self.attachments_list.clear()
        for path in self._attachments:
            self.attachments_list.addItem(os.path.basename(path) or path)
        self.remove_button.setEnabled(bool(self._attachments))

    def _on_attach(self) -> None:
        for path in self._pick_files() or ():
            if path and path not in self._attachments:
                self._attachments.append(path)
        self._refresh_attachments()

    def _on_remove(self) -> None:
        row = self.attachments_list.currentRow()
        if 0 <= row < len(self._attachments):
            del self._attachments[row]
            self._refresh_attachments()

    # -- état -------------------------------------------------------------------------------

    def _refresh(self) -> None:
        collection = self._selected()
        if collection is not None:
            self.visible_label.setText(tr("coll.visible_from", parts=visibility_text(collection)))
        elif self._mode == MODE_UPDATE:
            self.visible_label.setText(tr("coll.visible_unchanged"))
        else:
            self.visible_label.setText(tr("coll.no_collection") if not self._collections else "")
        needs_collection = self._mode == MODE_ADD
        self.ok_button.setEnabled(name_valid(self.name_edit.text())
                                  and (collection is not None or not needs_collection))

    def show_problem(self, text: str) -> None:
        self.problem_label.setText(text)

    def _on_ok(self) -> None:
        if self.ok_button.isEnabled():
            self.accept()

    def form(self) -> PublishForm:
        collection = self._selected()
        return PublishForm(collection.id if collection is not None else None, self.name_edit.text().strip(),
                           self.description_edit.text().strip(), tuple(self._attachments))


# =====================================================================
# Nouvelle collection
# =====================================================================

class NewCollectionDialog(QDialog):
    """Nom, description, projet métier (fixé à la création), partage avec
    tous les ayants droit, projet QGIS, lecteurs et contributeurs."""

    def __init__(self, projets: Sequence, qgis_projects: Sequence[str], search: Callable, parent=None):
        super().__init__(parent)
        self._projets = tuple(projets)
        self._search = search
        style_dialog(self, tr("coll.new_title"))
        self.resize(*fitted_size(self, NEW_DIALOG_SIZE))

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("coll.collection_name")))
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_edit)
        layout.addWidget(QLabel(tr("coll.description")))
        self.description_edit = QLineEdit()
        self.description_edit.setMaxLength(MAX_DESCRIPTION_CHARS)
        layout.addWidget(self.description_edit)

        layout.addWidget(QLabel(tr("coll.projet")))
        self.projet_combo = QComboBox()
        self.projet_combo.addItem(tr("coll.projet_none"), None)
        for projet in self._projets:
            self.projet_combo.addItem(projet.label, projet)
        layout.addWidget(self.projet_combo)
        self.projet_help = QLabel(tr("coll.projet_fixed"))
        self.projet_help.setWordWrap(True)
        set_role(self.projet_help, "muted")
        layout.addWidget(self.projet_help)
        self.share_check = QCheckBox(tr("coll.share_project"))
        layout.addWidget(self.share_check)

        layout.addWidget(QLabel(tr("coll.qgis_project")))
        self.qgis_combo = QComboBox()
        self.qgis_combo.addItem(tr("coll.qgis_none"), None)
        for name in qgis_projects:
            self.qgis_combo.addItem(name, name)
        layout.addWidget(self.qgis_combo)

        layout.addWidget(QLabel(tr("coll.people")))
        self.picker = PeoplePicker(self._search_people, self,
                                   right_labels=(tr("coll.role_reader"), tr("coll.role_contributor")))
        layout.addWidget(self.picker)

        self.visible_label = QLabel("")
        self.visible_label.setWordWrap(True)
        layout.addWidget(self.visible_label)
        layout.addStretch()
        buttons, self.cancel_button, self.ok_button = _buttons_row(self, tr("coll.create_button"))
        layout.addLayout(buttons)

        self.projet_combo.currentIndexChanged.connect(lambda _index=0: self._on_projet_changed())
        self.qgis_combo.currentIndexChanged.connect(lambda _index=0: self._refresh())
        self.share_check.toggled.connect(lambda _on=False: self._refresh())
        self.name_edit.textChanged.connect(lambda _text="": self._refresh())
        self.picker.on_change = self._refresh
        self.ok_button.clicked.connect(lambda _checked=False: self._on_ok())
        self._on_projet_changed()

    def selected_projet(self):
        return self.projet_combo.currentData()

    def _on_projet_changed(self) -> None:
        projet = self.selected_projet()
        self.picker.clear()   # les ayants droit changent avec le projet métier
        if projet is None:
            blocked = self.share_check.blockSignals(True)
            try:
                self.share_check.setChecked(False)
            finally:
                self.share_check.blockSignals(blocked)
        self.share_check.setEnabled(projet is not None)
        self._refresh()

    def _search_people(self, prefix: str, exclude: Sequence[str]):
        projet = self.selected_projet()
        return self._search(projet.code if projet is not None else None, prefix, exclude)

    def _people(self):
        chosen = self.picker.chosen()
        readers = tuple(login for login, contributor in chosen if not contributor)
        contributors = tuple(login for login, contributor in chosen if contributor)
        return readers, contributors

    def _refresh(self) -> None:
        projet = self.selected_projet()
        readers, contributors = self._people()
        preview = types.SimpleNamespace(
            projet_id=projet.id if projet is not None else None,
            projet_code=projet.code if projet is not None else None, projet_label=None,
            share_project=bool(projet is not None and self.share_check.isChecked()),
            attached_qgis_project=self.qgis_combo.currentData(),
            reader_count=len(readers), contributor_count=len(contributors))
        self.visible_label.setText(tr("coll.visible_from", parts=visibility_text(preview)))
        self.ok_button.setEnabled(name_valid(self.name_edit.text()))

    def _on_ok(self) -> None:
        if self.ok_button.isEnabled():
            self.accept()

    def request(self) -> NewCollectionRequest:
        projet = self.selected_projet()
        readers, contributors = self._people()
        return NewCollectionRequest(
            name=self.name_edit.text().strip(),
            description=self.description_edit.text().strip(),
            projet_id=projet.id if projet is not None else None,
            share_project=bool(projet is not None and self.share_check.isChecked()),
            qgis_project=self.qgis_combo.currentData(),
            readers=readers,
            contributors=contributors,
        )


# =====================================================================
# Conflit de publication
# =====================================================================

class PublishConflictDialog(ConflictDialog):
    """Création (nom déjà pris chez moi) : « Mettre à jour la ressource
    existante » / « Choisir un autre nom » / « Annuler » ; mise à jour
    (version changée) : « Écraser » / « Enregistrer sous un autre nom » /
    « Annuler »."""

    def __init__(self, name: str, creating: bool, detail: str = "", parent=None):
        super().__init__(name, creating, detail, parent)
        self.setWindowTitle(tr("coll.conflict_title"))
        text = tr("coll.conflict_exists", name=name) if creating else tr("coll.conflict_changed", name=name)
        self.message_label.setText(text + (f"\n{detail}" if detail else ""))
        if creating:
            self.overwrite_button.setText(tr("coll.conflict_update_existing"))
            self.rename_button.setText(tr("coll.conflict_other_name"))
        else:
            self.overwrite_button.setText(tr("coll.conflict_overwrite"))
            self.rename_button.setText(tr("coll.conflict_save_as"))
        self.cancel_button.setText(tr("coll.cancel"))


def pick_attachment_files(parent, start_dir: str = "") -> list:
    """Sélecteur de fichiers joints (SVG, QML, PNG, TXT, MD, JSON, CSV)."""
    from qgis.PyQt.QtWidgets import QFileDialog

    files, _filter = QFileDialog.getOpenFileNames(parent, tr("coll.attach_title"), start_dir or "",
                                                  tr("coll.attach_filter"))
    return [str(f) for f in files or ()]
