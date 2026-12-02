"""Dock « Ressources Constructel » et dialogue Détails (panneau Ressources, lot 2).

Vue seulement : le contrôleur (bridge_resources) calcule un ``DockView`` à
partir du modèle sans Qt (bridge_resources_model) et le passe à ``render``.
Le dock dessine les groupes dans l'ordre reçu (``GROUP_ORDER``) : les lots
suivants ajoutent leurs groupes sans toucher à cette vue.

Mise en forme par la feuille de style du Bridge (objet ``bridgeResources``,
couleurs de la palette QGIS, aucune couleur de fond codée en dur). Le dialogue
Détails montre la copie locale en LECTURE SEULE : il ne l'ouvre dans aucun
éditeur (une copie modifiée ne vérifierait plus son empreinte).

2.4 (lot 4) : groupes par collection (en-tête « nom · visibilité » avec ⚙),
menu contextuel construit à partir de ``row_actions`` / ``group_actions`` ;
la charge utile d'un élément est retrouvée par une CLÉ CHAÎNE posée en
``UserRole`` (un ``QTreeWidgetItem`` n'est jamais une clé de dictionnaire :
plantage 2.0.0) ; badge « visibilité élargie » ; « + Nouvelle collection ».
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .bridge_collections_text import parts_text
from .bridge_home_style import home_style_sheet, set_role
from .bridge_qgis_dialogs import fitted_size, style_dialog
from .bridge_resources_model import COLLECTION_GROUPS, filter_rows, group_actions, row_actions
from .i18n import tr

DOCK_OBJECT_NAME = "ConstructelBridgeResourcesDock"
DETAILS_SIZE = (860, 620)
MAX_SHOWN_BYTES = 2 * 1024 * 1024
TEXT_SUFFIXES = (".py", ".model3", ".qml", ".txt", ".md", ".json", ".csv", ".svg")
_COLUMNS = 4  # nom, détail, état, actions


@dataclass(frozen=True)
class DockView:
    groups: tuple
    status_key: str
    status_params: dict
    syncing: bool
    rs_available: bool
    can_create: bool = False   # 2.4 : « + Nouvelle collection » (base 629, connecté)


def _theme_icon(name: str):
    try:
        icon = QgsApplication.getThemeIcon(name)
    except Exception:  # noqa: BLE001 -- hors QGIS (stubs, fumée)
        return None
    try:
        return None if icon is None or icon.isNull() else icon
    except Exception:  # noqa: BLE001
        return None


def group_title(group) -> str:
    if group.key == "catalogue":
        return tr("res.group_catalogue")
    if group.key == "mine":
        return tr("res.group_mine")
    if group.key in COLLECTION_GROUPS and group.parts:
        return f"{group.title_param} · {parts_text(group.parts)}"
    return group.title_param


def action_label(key: str) -> str:
    """Libellé d'une action de ligne ou d'en-tête (décision 20 : mêmes
    libellés que la boîte à outils et l'Explorateur)."""
    if key == "run":
        return tr("res.run")
    if key == "view_code":
        return tr("res.view_code")
    if key == "details":
        return tr("res.details")
    if key == "update":
        return tr("menu.coll_update")
    if key == "add_to_collection":
        return tr("menu.coll_add")
    if key == "remove_from_collection":
        return tr("res.remove_from_collection")
    if key == "acknowledge":
        return tr("res.acknowledge")
    if key == "delete_resource":
        return tr("res.delete_resource")
    if key == "manage":
        return tr("menu.coll_manage")
    if key == "new_collection":
        return tr("menu.coll_new")
    if key == "add_file":
        return tr("res.add_file")
    return key


def state_label(row) -> str:
    version = row.kept_version
    if row.state == "ok":
        return tr("res.state_ok")
    if row.state == "pending":
        return tr("res.state_pending")
    if row.state == "kept_previous":
        if row.reason == "hash":
            return tr("res.state_kept_hash", version=version)
        return tr("res.state_kept_download", version=version)
    if row.reason == "hash":
        return tr("res.state_unavailable_hash")
    if row.reason == "altered":
        return tr("res.state_unavailable_altered")
    if row.reason == "load_error":
        return tr("res.state_load_error")
    if row.reason == "qgis_version":
        return tr("res.state_qgis_version", version=row.required_qgis)
    if row.reason == "offline_missing":
        return tr("res.state_offline_missing")
    return tr("res.state_unavailable_download")


def duplicate_hint(row, rs_available: bool) -> str:
    """Explication du doublon Resource Sharing (un paragraphe par outil)."""
    hints = []
    for twin in row.duplicate_of:
        name = twin.partition(":")[2]
        if rs_available:
            hints.append(tr("res.duplicate_help_rs", name=name))
        else:
            hints.append(tr("res.duplicate_help_folder", name=name))
    return "\n\n".join(hints)


def kind_label(row) -> str:
    if row.kind == "model":
        return tr("res.kind_model")
    if row.kind == "mixed":
        return tr("res.kind_script") + " · " + tr("res.kind_model")
    return tr("res.kind_script")


def status_text(view: DockView) -> str:
    params = view.status_params
    if view.status_key == "res.status_syncing":
        return tr("res.status_syncing")
    if view.status_key == "res.status_offline":
        return tr("res.status_offline", date=params.get("date", ""))
    if view.status_key == "res.status_read":
        return tr("res.status_read", date=params.get("date", ""))
    return tr("res.status_never")


class ResourcesDock(QDockWidget):
    """Dock caché par défaut ; QGIS mémorise visibilité et position par son
    nom d'objet."""

    def __init__(self, parent, on_refresh: Callable, on_run: Callable, on_action: Callable):
        """*on_run(row, algorithm_id or None)* ; *on_action(key, row or None,
        group or None)* pour toutes les autres actions (clés de
        ``row_actions`` / ``group_actions``)."""
        super().__init__(parent)
        self._on_run = on_run
        self._on_action = on_action
        self._payloads: dict = {}
        self._view = DockView((), "res.status_never", {}, False, False)
        self.setObjectName(DOCK_OBJECT_NAME)
        self.setWindowTitle(tr("res.dock_title"))

        content = QWidget()
        content.setObjectName("bridgeResources")
        content.setMinimumWidth(260)
        layout = QVBoxLayout(content)

        header = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText(tr("res.search"))
        self._search.setClearButtonEnabled(True)
        self._refresh = QToolButton()
        self._refresh.setText("⟳")
        self._refresh.setToolTip(tr("res.refresh"))
        self._refresh.setAutoRaise(True)
        icon = _theme_icon("/mActionRefresh.svg")
        if icon is not None:
            self._refresh.setIcon(icon)
        self._refresh.clicked.connect(lambda *_args: on_refresh())
        header.addWidget(self._search)
        header.addWidget(self._refresh)
        layout.addLayout(header)

        self._tree = QTreeWidget()
        self._tree.setObjectName("bridgeResourcesTree")
        self._tree.setColumnCount(_COLUMNS)
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        tree_header = self._tree.header()
        tree_header.setStretchLastSection(False)
        tree_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        tree_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        tree_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._tree.setColumnWidth(2, 120)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self._tree)

        self._new_collection = QPushButton(tr("res.new_collection"))
        self._new_collection.setAutoDefault(False)
        self._new_collection.clicked.connect(lambda *_args: self._on_action("new_collection", None, None))
        self._new_collection.setVisible(False)
        layout.addWidget(self._new_collection)

        self._empty = QLabel(tr("res.empty_search"))
        set_role(self._empty, "muted")
        self._empty.setWordWrap(True)
        self._empty.setVisible(False)
        layout.addWidget(self._empty)

        self._status = QLabel(tr("res.status_never"))
        set_role(self._status, "muted")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        content.setStyleSheet(home_style_sheet(content.palette()))
        self.setWidget(content)
        self._search.textChanged.connect(lambda _text: self._fill())

    def render(self, view: DockView) -> None:
        self._view = view
        self._refresh.setEnabled(not view.syncing)
        self._status.setText(status_text(view))
        self._new_collection.setVisible(bool(view.can_create))
        self._fill()

    def _fill(self) -> None:
        view = self._view
        self._tree.clear()
        self._payloads = {}
        text = self._search.text()
        groups = filter_rows(list(view.groups), text)
        for group_index, group in enumerate(groups):
            key = f"g{group_index}"
            top = QTreeWidgetItem(self._tree, [group_title(group)])
            top.setData(0, Qt.ItemDataRole.UserRole, key)
            self._payloads[key] = (None, group)
            if group.key in COLLECTION_GROUPS:
                top.setToolTip(0, group_title(group))
                gear = QToolButton()
                gear.setText("⚙")
                gear.setToolTip(tr("res.manage_collection"))
                gear.setAutoRaise(True)
                gear.clicked.connect(lambda *_args, g=group: self._on_action("manage", None, g))
                self._tree.setItemWidget(top, 3, gear)
            else:
                top.setFirstColumnSpanned(True)
            for row_index, row in enumerate(group.rows):
                self._add_row(top, row, group, f"{key}:r{row_index}")
            top.setExpanded(True)
        self._empty.setVisible(bool(view.groups) and not groups and bool(text.strip()))

    # -- menus ------------------------------------------------------------------------

    def _run_row(self, row) -> None:
        if row.trust == "pending":
            self._on_run(row, None)
        elif row.algorithm_ids:
            self._on_run(row, row.algorithm_ids[0])

    def _fill_menu(self, menu, keys, row, group) -> None:
        for key in keys:
            if key == "run" and row is not None and len(row.algorithm_ids) > 1:
                names = list(row.algorithm_names) + [""] * len(row.algorithm_ids)
                for alg_id, name in zip(row.algorithm_ids, names):
                    action = menu.addAction(f"{action_label('run')} — {name or alg_id}")
                    action.triggered.connect(lambda *_args, r=row, a=alg_id: self._on_run(r, a))
                continue
            action = menu.addAction(action_label(key))
            if key == "run":
                if row.trust != "pending" and not row.algorithm_ids:
                    action.setEnabled(False)
                action.triggered.connect(lambda *_args, r=row: self._run_row(r))
            else:
                action.triggered.connect(lambda *_args, k=key, r=row, g=group: self._on_action(k, r, g))

    def context_menu_for(self, item):
        """Menu contextuel d'un élément (None : rien à proposer)."""
        if item is None:
            return None
        payload = self._payloads.get(item.data(0, Qt.ItemDataRole.UserRole))
        if payload is None:
            return None
        row, group = payload
        keys = group_actions(group) if row is None else row_actions(row, group)
        if not keys:
            return None
        menu = QMenu(self._tree)
        self._fill_menu(menu, keys, row, group)
        return menu

    def _on_context_menu(self, pos) -> None:
        menu = self.context_menu_for(self._tree.itemAt(pos))
        if menu is None:
            return
        try:
            menu.exec(self._tree.viewport().mapToGlobal(pos))
        finally:
            menu.deleteLater()

    def _add_row(self, parent, row, group, key: str) -> None:
        state = state_label(row)
        if row.duplicate_of:
            state = state + " · " + tr("res.duplicate")
        if row.widened:
            state = state + " · " + tr("res.badge_widened")
        item = QTreeWidgetItem(parent, [row.name, row.detail, state])
        item.setData(0, Qt.ItemDataRole.UserRole, key)
        self._payloads[key] = (row, group)
        if row.duplicate_of:
            tip = duplicate_hint(row, self._view.rs_available)
            icon = _theme_icon("/mIconWarning.svg")
        else:
            tip = kind_label(row) + (" — " + row.description if row.description else "")
            icon = _theme_icon("/processingModel.svg" if row.kind == "model" else "/processingAlgorithm.svg")
        item.setToolTip(0, tip)
        item.setToolTip(2, state + ("\n" + tr("res.widened_tip") if row.widened else ""))
        if icon is not None:
            item.setIcon(0, icon)

        cell = QWidget()
        cell_layout = QHBoxLayout(cell)
        cell_layout.setContentsMargins(0, 0, 0, 0)
        cell_layout.setSpacing(2)

        run = QToolButton(cell)
        run.setText("▶")
        run.setToolTip(tr("res.run"))
        run.setAutoRaise(True)
        if row.trust == "pending":
            run.clicked.connect(lambda *_args, r=row: self._on_run(r, None))
        elif not row.algorithm_ids:
            run.setEnabled(False)
        elif len(row.algorithm_ids) == 1:
            alg_id = row.algorithm_ids[0]
            run.clicked.connect(lambda *_args, r=row, a=alg_id: self._on_run(r, a))
        else:
            menu = QMenu(run)
            names = list(row.algorithm_names) + [""] * len(row.algorithm_ids)
            for alg_id, name in zip(row.algorithm_ids, names):
                action = menu.addAction(name or alg_id)
                action.triggered.connect(lambda *_args, r=row, a=alg_id: self._on_run(r, a))
            run.setMenu(menu)
            run.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        more = QToolButton(cell)
        more.setText("⋯")
        more.setToolTip(tr("res.more"))
        more.setAutoRaise(True)
        more_menu = QMenu(more)
        self._fill_menu(more_menu, [k for k in row_actions(row, group) if k != "run"], row, group)
        more.setMenu(more_menu)
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        cell_layout.addWidget(run)
        cell_layout.addWidget(more)
        self._tree.setItemWidget(item, 3, cell)


def _copy_files(root: str) -> list:
    """Fichiers de la copie locale (chemins POSIX relatifs, triés), sans
    suivre de lien symbolique ni lister les caches."""
    if not root:
        return []
    base = Path(root)
    files = []
    try:
        for path in base.rglob("*"):
            rel = path.relative_to(base)
            if "__pycache__" in rel.parts or path.is_symlink() or not path.is_file():
                continue
            files.append(rel.as_posix())
    except OSError:
        return []
    return sorted(files)


class ResourceDetailsDialog(QDialog):
    """Version, empreinte, source, copie locale, algorithmes, et fichiers de
    la copie en lecture seule (réutilisable par le dialogue de confiance du
    lot 4)."""

    def __init__(self, parent, row, source: str = None, author: str = None, version_date: str = None,
                 warning: str = None):
        """2.4 : *source* (collections d'une ressource partagée, à la place du
        catalogue), *author* (auteur de la version), *version_date* et
        *warning* (dialogue de confiance) facultatifs."""
        super().__init__(parent)
        self._row = row
        style_dialog(self, tr("res.details_title", name=row.name))
        self.resize(*fitted_size(self, DETAILS_SIZE))
        layout = QVBoxLayout(self)
        self._warning = None
        if warning is not None:
            self._warning = QLabel(warning)
            self._warning.setWordWrap(True)
            set_role(self._warning, "badge")
            layout.addWidget(self._warning)

        form = QFormLayout()
        form.addRow(tr("res.details_version"), QLabel(row.detail))
        form.addRow(tr("res.details_sha"), QLabel(row.sha256))
        self._source_label = QLabel(tr("res.group_catalogue") if source is None else source)
        form.addRow(tr("res.details_source"), self._source_label)
        self._author_label = None
        if author is not None:
            self._author_label = QLabel(author)
            form.addRow(tr("res.details_author"), self._author_label)
        self._date_label = None
        if version_date is not None:
            self._date_label = QLabel(version_date or "—")
            form.addRow(tr("res.details_date"), self._date_label)
        form.addRow(tr("res.details_copy"), QLabel(row.path or "—"))
        form.addRow(tr("res.details_algorithms"), QLabel(", ".join(row.algorithm_ids) or "—"))
        layout.addLayout(form)

        files_title = QLabel(tr("res.details_files"))
        set_role(files_title, "muted")
        layout.addWidget(files_title)
        body = QHBoxLayout()
        self._files = QListWidget()
        self._files.setMaximumWidth(260)
        self._code = QPlainTextEdit()
        self._code.setReadOnly(True)
        self._code.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        body.addWidget(self._files)
        body.addWidget(self._code)
        layout.addLayout(body)

        self._add_buttons(layout)

        self._paths = _copy_files(row.path)
        for rel in self._paths:
            self._files.addItem(rel)
        self._files.currentRowChanged.connect(self._show)
        first = next((i for i, rel in enumerate(self._paths)
                      if rel in ("script.py", "model.model3")
                      or (rel.startswith("processing/") and rel.endswith(".py"))
                      or (rel.startswith("models/") and rel.endswith(".model3"))), 0)
        if self._paths:
            self._files.setCurrentRow(first)

    def _add_buttons(self, layout) -> None:
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _show(self, index: int) -> None:
        if not 0 <= index < len(self._paths):
            self._code.setPlainText("")
            return
        rel = self._paths[index]
        if not rel.lower().endswith(TEXT_SUFFIXES):
            self._code.setPlainText(tr("res.details_binary"))
            return
        try:
            with open(Path(self._row.path) / rel, "rb") as handle:
                data = handle.read(MAX_SHOWN_BYTES)
        except OSError as exc:
            self._code.setPlainText(str(exc))
            return
        self._code.setPlainText(data.decode("utf-8", errors="replace"))


class TrustDialog(ResourceDetailsDialog):
    """Confiance par version (spec Ressources § 8.6) : avertissement, auteur,
    date de la version, collections, empreinte, code complet en LECTURE SEULE
    depuis la copie vérifiée (jamais importé) et liste des joints ; « Faire
    confiance à cette version » accepte, « Annuler » est le bouton par défaut."""

    def __init__(self, parent, row, author: str, version_date: str, collections):
        super().__init__(parent, row, source=", ".join(collections) or "—", author=author or "—",
                         version_date=version_date or "", warning=tr("res.trust_warning", author=author or "—"))
        self.setWindowTitle(tr("res.trust_title", name=row.name))

    def _add_buttons(self, layout) -> None:
        row = QHBoxLayout()
        row.addStretch(1)
        self._trust_button = QPushButton(tr("res.trust_accept"))
        self._trust_button.setAutoDefault(False)
        self._trust_button.clicked.connect(lambda *_args: self.accept())
        self._cancel_button = QPushButton(tr("res.trust_cancel"))
        self._cancel_button.setDefault(True)
        self._cancel_button.clicked.connect(lambda *_args: self.reject())
        row.addWidget(self._trust_button)
        row.addWidget(self._cancel_button)
        layout.addLayout(row)
