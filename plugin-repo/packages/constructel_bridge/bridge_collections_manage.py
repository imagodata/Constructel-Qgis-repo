"""Dialogue « Gérer les collections » (Bridge 2.4, spec Collections § 6.5,
décisions 15, 18 et 19).

- Propriétaire : nom, description, case « Partager avec tous les ayants
  droit » (projet métier grisé, fixé à la création), projet QGIS, lecteurs et
  contributeurs, retirer toute ressource, supprimer la collection.
- Contributeur : voit les réglages, met à jour et retire SES ressources, quitte.
- Lecteur : voit, quitte. Seul le propriétaire voit la liste des membres.
- Version courante seule (la base ne garde pas d'historique).

Aucune écriture ici : les gestes passent par ``ManageCallbacks`` (contrôleur
``bridge_collections``), qui rappelle ``reload`` après chaque écriture. Feuille
de style de l'accueil, aucune couleur codée en dur, taille bornée à l'écran.
"""
from __future__ import annotations

from typing import Optional, Sequence

from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import bridge_publication
from .bridge_collections_dialogs import MAX_DESCRIPTION_CHARS, name_valid, visibility_text
from .bridge_collections_model import (  # noqa: F401 - ManageCallbacks réexporté
    ACTION_ACK,
    ACTION_REMOVE,
    ACTION_UPDATE,
    ManageCallbacks,
    SettingsForm,
    manage_rows,
    manageable,
    permissions,
)
from .bridge_collections_sql import ROLE_CONTRIBUTOR, ROLE_READER
from .bridge_home_style import set_role
from .bridge_people_picker import PeoplePicker
from .bridge_qgis_dialogs import fitted_size, style_dialog
from .bridge_resources_publish import MAX_NAME_CHARS
from .i18n import tr

MANAGE_DIALOG_SIZE = (900, 640)


def _action_label(action: str) -> str:
    if action == ACTION_UPDATE:
        return tr("coll.res_update")
    if action == ACTION_ACK:
        return tr("coll.res_ack")
    return tr("coll.res_remove")


def _person_caption(member) -> str:
    name = member.display_name or member.username
    text = f"{name} ({member.username})" if member.display_name else name
    if member.unit:
        text = f"{text} — {member.unit}"
    if not member.operant:
        text = f"{text} · {tr('coll.member_inoperant')}"
    return text


class CollectionManageDialog(QDialog):
    """Voir le module."""

    def __init__(self, snapshot, selected_id: Optional[str], projets: Sequence, qgis_projects: Sequence[str],
                 callbacks: ManageCallbacks, parent=None):
        super().__init__(parent)
        self._snapshot = snapshot
        self._projets = tuple(projets or ())
        self._qgis_projects = tuple(qgis_projects or ())
        self._callbacks = callbacks
        self._collection = None
        self._members = None            # {login: [MemberRow, rôle]} ; None = illisible ou non propriétaire
        self._resource_rows = {}        # resource_id -> (textes, boutons)
        self._member_rows = {}          # login -> (textes, combo)
        style_dialog(self, tr("coll.manage_title"))
        self.resize(*fitted_size(self, MANAGE_DIALOG_SIZE))

        outer = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(QLabel(tr("coll.collection")))
        self.collection_combo = QComboBox()
        header.addWidget(self.collection_combo, 1)
        outer.addLayout(header)
        self.visible_label = QLabel("")
        self.visible_label.setWordWrap(True)
        set_role(self.visible_label, "muted")
        outer.addWidget(self.visible_label)
        self.empty_label = QLabel(tr("coll.none_visible"))
        self.empty_label.setWordWrap(True)
        outer.addWidget(self.empty_label)

        # Corps défilant : utilisable en 1366×768.
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)

        # -- Réglages --
        self.settings_box = QGroupBox(tr("coll.settings"))
        settings = QVBoxLayout(self.settings_box)
        settings.addWidget(QLabel(tr("coll.collection_name")))
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(MAX_NAME_CHARS + 50)
        settings.addWidget(self.name_edit)
        settings.addWidget(QLabel(tr("coll.description")))
        self.description_edit = QLineEdit()
        self.description_edit.setMaxLength(MAX_DESCRIPTION_CHARS)
        settings.addWidget(self.description_edit)
        settings.addWidget(QLabel(tr("coll.projet")))
        self.projet_combo = QComboBox()
        self.projet_combo.setEnabled(False)     # décision 18 : fixé à la création
        self.projet_combo.setToolTip(tr("coll.projet_fixed"))
        settings.addWidget(self.projet_combo)
        self.share_check = QCheckBox(tr("coll.share_project"))
        settings.addWidget(self.share_check)
        settings.addWidget(QLabel(tr("coll.qgis_project")))
        self.qgis_combo = QComboBox()
        settings.addWidget(self.qgis_combo)
        layout.addWidget(self.settings_box)

        # -- Lecteurs et contributeurs (propriétaire seul) --
        self.members_box = QGroupBox(tr("coll.members"))
        members = QVBoxLayout(self.members_box)
        self.members_error = QLabel(tr("coll.members_error"))
        self.members_error.setWordWrap(True)
        set_role(self.members_error, "muted")
        members.addWidget(self.members_error)
        self.members_tree = QTreeWidget()
        self.members_tree.setColumnCount(3)
        self.members_tree.setHeaderHidden(True)
        self.members_tree.setRootIsDecorated(False)
        members_header = self.members_tree.header()
        members_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        members_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        members.addWidget(self.members_tree)
        members.addWidget(QLabel(tr("coll.members_add")))
        self.picker = PeoplePicker(self._search_people, self,
                                   right_labels=(tr("coll.role_reader"), tr("coll.role_contributor")))
        members.addWidget(self.picker)
        layout.addWidget(self.members_box)

        # -- Ressources --
        self.resources_box = QGroupBox(tr("coll.resources"))
        resources = QVBoxLayout(self.resources_box)
        self.resources_empty = QLabel(tr("coll.res_empty"))
        set_role(self.resources_empty, "muted")
        resources.addWidget(self.resources_empty)
        self.resources_tree = QTreeWidget()
        self.resources_tree.setColumnCount(5)
        self.resources_tree.setHeaderHidden(True)
        self.resources_tree.setRootIsDecorated(False)
        resources_header = self.resources_tree.header()
        for column in range(4):
            resources_header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        resources.addWidget(self.resources_tree)
        layout.addWidget(self.resources_box)
        layout.addStretch()

        self.problem_label = QLabel("")
        self.problem_label.setWordWrap(True)
        set_role(self.problem_label, "muted")
        outer.addWidget(self.problem_label)

        # -- Pied --
        footer = QHBoxLayout()
        self.delete_button = QPushButton(tr("coll.delete"))
        self.leave_button = QPushButton(tr("coll.leave"))
        footer.addWidget(self.delete_button)
        footer.addWidget(self.leave_button)
        footer.addStretch()
        self.close_button = QPushButton(tr("coll.close"))
        footer.addWidget(self.close_button)
        self.save_button = QPushButton(tr("coll.save"))
        set_role(self.save_button, "primary")
        footer.addWidget(self.save_button)
        for button in (self.delete_button, self.leave_button, self.close_button, self.save_button):
            button.setAutoDefault(False)   # Entrée dans un champ ne valide jamais
        outer.addLayout(footer)

        self.collection_combo.currentIndexChanged.connect(lambda _index=0: self._on_collection_changed())
        self.name_edit.textChanged.connect(lambda _text="": self._refresh_buttons())
        self.close_button.clicked.connect(lambda _checked=False: self.reject())
        self.save_button.clicked.connect(lambda _checked=False: self._on_save())
        self.delete_button.clicked.connect(lambda _checked=False: self._on_delete())
        self.leave_button.clicked.connect(lambda _checked=False: self._on_leave())

        self.reload(snapshot, selected_id)

    # -- collections --------------------------------------------------------------------------

    def reload(self, snapshot, selected_id: Optional[str], keep_edits: bool = False) -> None:
        """Instantané relu (après une écriture) ; collection gardée si elle est
        encore visible, sinon la première. *keep_edits* (même collection
        toujours visible) : la saisie des réglages et des membres est gardée,
        seuls la visibilité et les ressources sont relues."""
        current = self._collection.id if self._collection is not None else None
        fresh = next((c for c in manageable(snapshot) if c.id == selected_id), None)
        if keep_edits and fresh is not None and current == selected_id:
            self._snapshot = snapshot
            self._collection = fresh
            self.visible_label.setText(tr("coll.visible_from", parts=visibility_text(fresh)))
            self._fill_resources(fresh)
            return
        self._snapshot = snapshot
        collections = manageable(snapshot)
        blocked = self.collection_combo.blockSignals(True)
        try:
            self.collection_combo.clear()
            index = 0
            for i, collection in enumerate(collections):
                caption = collection.name
                if collection.my_role != "owner":
                    caption = f"{collection.name} · {collection.owner_display or collection.owner}"
                self.collection_combo.addItem(caption, collection.id)
                if collection.id == selected_id:
                    index = i
            if collections:
                self.collection_combo.setCurrentIndex(index)
        finally:
            self.collection_combo.blockSignals(blocked)
        self._load(collections[index] if collections else None)

    def selected_id(self) -> Optional[str]:
        return self._collection.id if self._collection is not None else None

    def _on_collection_changed(self) -> None:
        collection_id = self.collection_combo.currentData() if self.collection_combo.count() else None
        collection = next((c for c in manageable(self._snapshot) if c.id == collection_id), None)
        self.show_problem("")
        self._load(collection)

    def _load(self, collection) -> None:
        self._collection = collection
        present = collection is not None
        self.empty_label.setVisible(not present)
        self.collection_combo.setEnabled(present)
        self.scroll.setVisible(present)
        if not present:
            self.visible_label.setText("")
            for button in (self.save_button, self.delete_button, self.leave_button):
                button.setVisible(False)
            self._members = None
            self._resource_rows = {}
            self._member_rows = {}
            self.resources_tree.clear()
            self.members_tree.clear()
            return
        rights = permissions(collection)
        self.visible_label.setText(tr("coll.visible_from", parts=visibility_text(collection)))
        self._fill_settings(collection, rights.edit_settings)
        self.members_box.setVisible(rights.manage_members)
        self._members = None
        if rights.manage_members:
            self._load_members(collection)
        else:
            self.members_tree.clear()
            self._member_rows = {}
        self._fill_resources(collection)
        self.save_button.setVisible(rights.edit_settings)
        self.delete_button.setVisible(rights.delete)
        self.leave_button.setVisible(rights.leave)
        self._refresh_buttons()

    # -- réglages -----------------------------------------------------------------------------

    def _projet_label(self, collection) -> str:
        if not collection.projet_id:
            return tr("coll.projet_none")
        for projet in self._projets:
            if projet.id == collection.projet_id:
                return projet.label
        return collection.projet_label or collection.projet_code or collection.projet_id

    def _fill_settings(self, collection, editable: bool) -> None:
        for widget in (self.name_edit, self.description_edit, self.share_check, self.qgis_combo):
            widget.blockSignals(True)
        try:
            self.name_edit.setText(collection.name or "")
            self.description_edit.setText(collection.description or "")
            self.projet_combo.clear()
            self.projet_combo.addItem(self._projet_label(collection), collection.projet_id)
            self.share_check.setChecked(bool(collection.share_project))
            self.qgis_combo.clear()
            self.qgis_combo.addItem(tr("coll.qgis_none"), None)
            names = list(self._qgis_projects)
            current = collection.attached_qgis_project
            if current and current not in names:
                names.append(current)
            index = 0
            for i, name in enumerate(names):
                self.qgis_combo.addItem(name, name)
                if name == current:
                    index = i + 1
            self.qgis_combo.setCurrentIndex(index)
        finally:
            for widget in (self.name_edit, self.description_edit, self.share_check, self.qgis_combo):
                widget.blockSignals(False)
        self.share_check.setVisible(bool(collection.projet_id))
        for widget in (self.name_edit, self.description_edit, self.share_check, self.qgis_combo):
            widget.setEnabled(editable)

    # -- membres ------------------------------------------------------------------------------

    def _load_members(self, collection) -> None:
        self.picker.clear()
        try:
            rows = self._callbacks.members(collection.id)
        except Exception:  # noqa: BLE001 -- jamais de plantage du dialogue
            rows = None
        if rows is None:
            self._members = None
        else:
            self._members = {m.username: [m, m.role] for m in rows}
        readable = self._members is not None
        self.members_error.setVisible(not readable)
        self.members_tree.setVisible(readable)
        self.picker.setEnabled(readable)
        self._refresh_members()

    def _refresh_members(self) -> None:
        self.members_tree.clear()
        self._member_rows = {}
        owner = self._collection.owner if self._collection is not None else ""
        self.picker.set_excluded([owner, *sorted(self._members or {})])
        for login in sorted(self._members or {}):
            member, role = self._members[login]
            caption = _person_caption(member)
            item = QTreeWidgetItem(self.members_tree, [caption])
            item.setToolTip(0, caption)
            combo = QComboBox()
            combo.addItem(tr("coll.role_reader"), ROLE_READER)
            combo.addItem(tr("coll.role_contributor"), ROLE_CONTRIBUTOR)
            combo.setCurrentIndex(1 if role == ROLE_CONTRIBUTOR else 0)
            combo.currentIndexChanged.connect(
                lambda _index=0, who=login, box=combo: self.set_member_role(who, box.currentData()))
            self.members_tree.setItemWidget(item, 1, combo)
            button = QPushButton(tr("coll.member_remove"))
            set_role(button, "link")
            button.setAutoDefault(False)
            button.clicked.connect(lambda _checked=False, who=login: self.remove_member(who))
            self.members_tree.setItemWidget(item, 2, button)
            self._member_rows[login] = ([caption], combo)

    def set_member_role(self, login: str, role: str) -> None:
        if self._members and login in self._members:
            self._members[login][1] = ROLE_CONTRIBUTOR if role == ROLE_CONTRIBUTOR else ROLE_READER

    def remove_member(self, login: str) -> None:
        if self._members and login in self._members:
            del self._members[login]
            self._refresh_members()

    def member_logins(self) -> list:
        return sorted(self._members or {})

    def member_texts(self, login: str) -> list:
        row = self._member_rows.get(login)
        return list(row[0]) if row else []

    def _search_people(self, prefix: str, exclude: Sequence[str]):
        collection = self._collection
        code = collection.projet_code if collection is not None and collection.projet_id else None
        return self._callbacks.search(code, prefix, exclude)

    # -- ressources ---------------------------------------------------------------------------

    def _fill_resources(self, collection) -> None:
        self.resources_tree.clear()
        self._resource_rows = {}
        rows = manage_rows(self._snapshot, collection.id)
        self.resources_empty.setVisible(not rows)
        self.resources_tree.setVisible(bool(rows))
        for row in rows:
            name = row.name if row.name is not None else tr("coll.res_unknown")
            version = (tr("coll.res_version", version=row.version, date=row.date, sha=row.sha_short)
                       if row.version is not None else "")
            badge = tr("coll.res_widened") if row.widened else ""
            texts = [name, row.author, version, badge]
            item = QTreeWidgetItem(self.resources_tree, texts)
            for column, text in enumerate(texts):
                if text:
                    item.setToolTip(column, text)
            buttons = []
            if row.actions:
                cell = QWidget()
                cell_layout = QHBoxLayout(cell)
                cell_layout.setContentsMargins(0, 0, 0, 0)
                for action in row.actions:
                    if action == ACTION_UPDATE and bridge_publication.publication_suspended():
                        continue   # 2.5.4 : « Mettre à jour » publie une nouvelle version
                    button = QPushButton(_action_label(action))
                    set_role(button, "link")
                    button.setAutoDefault(False)
                    button.clicked.connect(
                        lambda _checked=False, a=action, rid=row.resource_id: self._on_resource_action(a, rid))
                    cell_layout.addWidget(button)
                    buttons.append(button)
                self.resources_tree.setItemWidget(item, 4, cell)
            self._resource_rows[row.resource_id] = ([t for t in texts if t], buttons)

    def _on_resource_action(self, action: str, resource_id: str) -> None:
        collection_id = self.selected_id()
        if collection_id is None:
            return
        if action == ACTION_UPDATE:
            self._callbacks.update_resource(resource_id)
        elif action == ACTION_ACK:
            self._callbacks.acknowledge(collection_id, resource_id)
        elif action == ACTION_REMOVE:
            self._callbacks.remove_item(collection_id, resource_id)

    def row_buttons(self, resource_id: str) -> Optional[list]:
        """Libellés des boutons d'une ressource (None si la ligne est absente)."""
        row = self._resource_rows.get(resource_id)
        return [button.text() for button in row[1]] if row is not None else None

    def row_button_widgets(self, resource_id: str) -> list:
        row = self._resource_rows.get(resource_id)
        return list(row[1]) if row is not None else []

    def row_texts(self, resource_id: str) -> list:
        row = self._resource_rows.get(resource_id)
        return list(row[0]) if row is not None else []

    # -- pied ---------------------------------------------------------------------------------

    def _refresh_buttons(self) -> None:
        self.save_button.setEnabled(self._collection is not None and name_valid(self.name_edit.text()))

    def show_problem(self, text: str) -> None:
        self.problem_label.setText(text)

    def form(self) -> SettingsForm:
        members = None
        if self._members is not None:
            people = [(login, self._members[login][1]) for login in sorted(self._members)]
            taken = set(self._members)
            for login, contributor in self.picker.chosen():
                if login not in taken:
                    people.append((login, ROLE_CONTRIBUTOR if contributor else ROLE_READER))
            members = tuple(people)
        projet = self._collection.projet_id if self._collection is not None else None
        return SettingsForm(
            name=self.name_edit.text().strip(),
            description=self.description_edit.text().strip(),
            share_project=bool(projet) and self.share_check.isChecked(),
            qgis_project=self.qgis_combo.currentData() if self.qgis_combo.count() else None,
            members=members)

    def _on_save(self) -> None:
        if self._collection is not None and self.save_button.isEnabled():
            self._callbacks.save(self._collection.id, self.form())

    def _on_delete(self) -> None:
        if self._collection is not None:
            self._callbacks.delete(self._collection.id)

    def _on_leave(self) -> None:
        if self._collection is not None:
            self._callbacks.leave(self._collection.id)
